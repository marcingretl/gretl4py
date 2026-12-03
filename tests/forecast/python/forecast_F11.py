#!/usr/bin/env python3
"""F11: fcast argument contract, invalid inputs, and recovery.

Run against installed gretl4py. Each model group and each experimental
contract probe runs in a fresh subprocess (native crashes cannot abort the
remaining groups). The finalized API guards are mandatory regression checks. Boolean
observation indices retain Python integer semantics. No on-disk datasets are changed.
"""
import argparse
from pathlib import Path
import subprocess
import sys
import traceback

import numpy as np
import gretl

START, END = '1985:1', '1987:3'
EST = ('1974:1', '1984:4')
OPTS = dict(quiet=True)  # --all-probs rejects even an explicit --plot=none
ERRORS = (ValueError, RuntimeError, TypeError, OverflowError)


def array(x):
    return np.asarray(x.to_numpy()).reshape(x.rows, x.cols).copy()


def snapshot(b):
    assert isinstance(b, gretl.Bundle), type(b)
    return {k: array(b[k]) if isinstance(b[k], gretl.Matrix) else b[k]
            for k in b.keys()}


def equal(b, ref):
    a = snapshot(b)
    assert a.keys() == ref.keys(), (a.keys(), ref.keys())
    for k, v in ref.items():
        if isinstance(v, str):
            assert a[k] == v, (k, a[k], v)
        else:
            np.testing.assert_allclose(a[k], v, rtol=1e-9, atol=1e-9, err_msg=k)


def fc(m, args=(), **kw):
    b, fig = m.fcast(*args, **(OPTS | kw))
    assert fig is None, type(fig)
    return b


def setup(kind):
    d = gretl.get_data('denmark.gdt')
    d.sample(*EST)
    if kind == 'ols':
        m = gretl.ols('LRM 0 LRY IBO IDE', data=d).fit()
    elif kind == 'dynamic':
        m = gretl.ols('LRM 0 LRM(-1) LRY IBO IDE', data=d).fit()
    elif kind == 'var':
        m = gretl.var(order=2, ylist='LRM LRY', data=d).fit()
    elif kind == 'vecm':
        m = gretl.vecm(order=2, rank=1, ylist='LRM LRY', data=d).fit()
    elif kind == 'sur':
        m = gretl.system(method='sur', equations=[
            'LRM 0 LRM(-1) LRY(-1)', 'LRY 0 LRM(-1) LRY(-1)'], data=d).fit()
    else:
        raise ValueError(kind)
    d.sample(full=True)
    return d, m


class Checks:
    def __init__(self):
        self.passed = 0
        self.failed = []

    def run(self, label, fn):
        try:
            fn()
        except Exception:
            self.failed.append(label)
            traceback.print_exc(file=sys.stdout)
            print('  FAIL:', label, flush=True)
        else:
            self.passed += 1
            print('  OK:', label, flush=True)

    def reject(self, label, m, args=(), recovery=None, **kw):
        def test():
            try:
                fc(m, args, **kw)
            except ERRORS as e:
                print(f'    rejected: {type(e).__name__}: {e}')
            else:
                raise AssertionError('invalid arguments accepted')
            finally:
                if recovery is not None:
                    recovery()
        self.run(label, test)

    def finish(self):
        print(f'  checks: {self.passed} PASS, {len(self.failed)} FAIL', flush=True)
        if self.failed:
            raise AssertionError(', '.join(self.failed))


def ordinary(kind):
    d, m = setup(kind)
    c = Checks()
    baseline = fc(m, (START, END))
    ref = snapshot(baseline)
    full = snapshot(fc(m))
    # A bad request must not change the stored model, dataset, or earlier result.
    original_id = d.id
    def recover():
        assert m.dataset.id == original_id
        equal(fc(m, (START, END)), ref)
        equal(baseline, ref)
        equal(fc(m), full)
    for label, args, kw in [
        ('integer observations', (45, 55), {}),
        ('integral floats', (45.0, 55.0), {}),
        ('keyword dates', (), dict(startobs=START, endobs=END)),
        ('keyword integers', (), dict(startobs=45, endobs=55)),
        ('explicit None name', (START, END, None), {}),
        ('out of sample', (), dict(out_of_sample=True)),
        ('out of sample hyphenated', (), {'out-of-sample': True}),
        ('false flags', (START, END), dict(recursive=False, static=False,
             dynamic=False, out_of_sample=False)),
    ]:
        c.run(label, lambda args=args, kw=kw: equal(fc(m, args, **kw), ref))
    c.run('None range and name', lambda: equal(fc(m, (None, None, None)), full))
    c.run('single observation', lambda: single(m))
    for label, args, kw in [
        ('too many positional arguments', (45,55,1,'x','extra'), {}),
        ('four arguments without recursive', (45,55,1,'x'), {}),
        ('duplicate startobs', (45,55), dict(startobs=45)),
        ('duplicate endobs', (45,55), dict(endobs=55)),
        ('duplicate vname', (45,55,None), dict(vname=None)),
        ('start only', (), dict(startobs=45)),
        ('end only', (), dict(endobs=55)),
        ('partial positional range', (None,55), {}),
        ('range with out_of_sample', (45,55), dict(out_of_sample=True)),
        ('steps without recursive', (), dict(steps_ahead=2)),
        ('unknown option', (45,55), dict(f11_nonexistent_option=True)),
        ('unsupported flag type', (45,55), dict(dynamic=[])),
        ('fractional observation', (45.5,55), {}),
        ('NaN observation', (float('nan'),55), {}),
        ('infinite observation', (45,float('inf')), {}),
        ('huge float observation', (1e100,55), {}),
        ('list observation', ([45],55), {}),
        ('empty observation', ('',55), {}),
        ('whitespace observation', ('45 46',55), {}),
        ('newline in name', (45,55,'f11_x\nf11_y'), {}),
        ('reversed range', (55,45), {}),
        ('zero start', (0,55), {}),
        ('negative start', (-1,55), {}),
        ('end beyond dataset', (45,56), {}),
        ('unknown date', ('no_such_obs',55), {}),
    ]:
        c.reject(label, m, args, recovery=recover, **kw)
    if kind in ('ols','dynamic'):
        c.reject('static + dynamic', m, (45,55), recovery=recover, static=True,dynamic=True)
        c.reject('integrate non-differenced y', m, (45,55), recovery=recover, integrate=True)
        c.reject('all_probs OLS', m, (45,55), recovery=recover, all_probs=True)
        for mode in (-1,4,1.5,'invalid'):
            c.reject(f'exponentiate={mode!r}', m, (45,55), recovery=recover, exponentiate=mode)
        c.run('exponentiate=False restores ordinary forecast',
              lambda: equal(fc(m,(45,55),exponentiate=False),ref))
        if kind == 'ols':
            c.reject('dynamic without lagged y', m, (45,55), recovery=recover, dynamic=True)
    else:
        c.reject('unknown endogenous', m, (45,55,'f11_unknown'), recovery=recover)
        c.reject('exogenous selection', m, (45,55,'IBO'), recovery=recover)
        c.reject('recursive system', m, (45,55,2), recovery=recover, recursive=True)
        c.reject('integrate system', m, (45,55), recovery=recover, integrate=True)
        # Both options are now rejected by upstream for all system types.
        c.reject('exponentiate system', m, (45,55), recovery=recover, exponentiate=True)
        c.reject('all_probs system', m, (45,55), recovery=recover, all_probs=True)
    c.finish()


def single(m):
    b = fc(m,(45,45))
    assert (b['t1'],b['t2'],b['fcast'].rows) == (45,45,1)


def recursive():
    d,m = setup('dynamic')
    c = Checks()
    b = fc(m,(START,END,2),recursive=True)
    ref = snapshot(b)
    ordinary_ref = snapshot(fc(m,(START,END)))
    def recover():
        equal(fc(m,(2,),recursive=True,out_of_sample=True),ref)
        equal(fc(m,(START,END)),ordinary_ref)
        equal(b,ref)
    for label,args,kw in [
        ('keyword form',(),dict(startobs=45,endobs=55,steps_ahead=2)),
        ('integer form',(45,55,2),{}),
        ('integral floats',(45.0,55.0,2.0),{}),
        ('mixed keyword range',(2,),dict(startobs=45,endobs=55)),
        ('out of sample',(2,),dict(out_of_sample=True)),
        ('None optional name',(45,55,2,None),{}),
        ('named range',(45,55,2,'f11_rec'),{}),
        ('named out of sample',(2,'f11_rec'),dict(out_of_sample=True)),
    ]:
        c.run(label,lambda args=args,kw=kw: equal(fc(m,args,recursive=True,**kw),ref))
    for label,args,kw in [
        ('missing horizon',(),{}), ('None horizon',(None,),{}),
        ('zero horizon',(0,),{}), ('negative horizon',(-1,),{}),
        ('fractional horizon',(1.5,),{}), ('invalid horizon string',('abc',),{}),
        ('NaN horizon',(float('nan'),),{}), ('infinite horizon',(float('inf'),),{}),
        ('infeasible horizon',(45,55,100),{}),
        ('duplicate horizon',(2,),dict(steps_ahead=2)),
        ('duplicate name',(2,'f11_rec'),dict(vname='f11_rec')),
        ('partial range',(None,55,2),{}),
        ('explicit range and out_of_sample',(45,55,2),dict(out_of_sample=True)),
        ('static and recursive',(2,),dict(static=True)),
    ]:
        c.reject(label,m,args,recovery=recover,recursive=True,**kw)
    c.finish()


def categorical():
    d = gretl.get_data('greene22_2.gdt')
    d.sample(1,450)
    m = gretl.logit('Z8 Z1 Z2',data=d).fit()
    d.sample(full=True)
    c = Checks()
    p = fc(m,(451,601),all_probs=True)
    assert isinstance(p,gretl.Matrix)
    ref = array(p)
    assert ref.shape == (151,5)
    def check(args=(),**kw):
        q=fc(m,args,all_probs=True,**kw)
        np.testing.assert_allclose(array(q),ref,rtol=1e-9,atol=1e-9)
    def recover():
        check((451,601))
        np.testing.assert_array_equal(array(p),ref)
        assert isinstance(fc(m,(451,601)),gretl.Bundle)
    c.run('out of sample',lambda:check(out_of_sample=True))
    c.run('keyword range',lambda:check(startobs=451,endobs=601))
    c.run('named matrix',lambda:check((451,601,'f11_prob')))
    c.reject('all_probs with display',m,(451,601),recovery=recover,all_probs=True,plot='display')
    c.reject('all_probs with existing series name',m,(451,601,'Z1'),recovery=recover,all_probs=True)
    c.reject('recursive non-OLS',m,(451,601,2),recovery=recover,recursive=True)
    c.finish()


def transforms():
    d = gretl.get_data('denmark.gdt')
    d.diff('LRM LRY IBO IDE')
    d.sample(*EST)
    m = gretl.ols('d_LRM 0 d_LRY d_IBO d_IDE',data=d).fit()
    d.sample(full=True)
    c=Checks()
    b=fc(m,(START,END),integrate=True)
    ref=snapshot(b)
    def recover():
        equal(fc(m,(START,END),integrate=True),ref)
        equal(b,ref)
    c.reject('exponentiate first difference',m,(START,END),recovery=recover,exponentiate=True)
    c.reject('integrate plus exponentiate',m,(START,END),recovery=recover,integrate=True,exponentiate=True)
    c.finish()


def no_holdout():
    d=gretl.get_data('denmark.gdt')
    m=gretl.ols('LRM 0 LRY IBO IDE',data=d).fit()
    c=Checks(); ref=snapshot(fc(m))
    c.reject('no holdout observations',m,recovery=lambda:equal(fc(m),ref),out_of_sample=True)
    c.finish()


def probe(label):
    # Mandatory guards. Test each in isolation and check recovery for fitted models.
    # Boolean observation indices are explicitly allowed as Python integers.
    if label.startswith('unfitted-'):
        kind=label.split('-',1)[1]
        d=gretl.get_data('denmark.gdt')
        if kind=='ols': m=gretl.ols('LRM 0 LRY IBO IDE',data=d)
        elif kind=='var': m=gretl.var(order=2,ylist='LRM LRY',data=d)
        else: m=gretl.system(method='sur',equations=['LRM 0 IBO IDE','LRY 0 IBO IDE'],data=d)
        args,kw=(45,55),{}
    elif label.startswith('system-'):
        d,m=setup('var'); args=(45,55); kw={label.split('-',1)[1]:True}
    else:
        d,m=setup('ols'); args=(45,55); kw={}
        if label=='foreign-data':
            kw['data']=gretl.get_data('denmark.gdt')
        elif label=='null-data': kw['data']=None
        elif label=='embedded-nul': args=(45,55,'f11_nul\0suffix')
        elif label=='long-name': args=(45,55,'f11_'+('a'*40))
        elif label=='bool-observation': args=(True,55)
        else: raise ValueError(label)
    if label == 'bool-observation':
        ref = snapshot(fc(m,(1,55)))
        equal(fc(m,args,**kw),ref)
        print('PROBE ACCEPTED: bool-observation: equivalent to integer 1',flush=True)
        return
    fitted = not label.startswith('unfitted-')
    if fitted:
        baseline = fc(m,(45,55))
        ref = snapshot(baseline)
        original_id = d.id
    try:
        fc(m,args,**kw)
    except ERRORS as e:
        print(f'PROBE REJECTED: {label}: {type(e).__name__}: {e}',flush=True)
    else:
        raise AssertionError(f'Invalid arguments accepted: {label}')
    if fitted:
        assert m.dataset.id == original_id
        equal(fc(m,(45,55)),ref)
        equal(baseline,ref)
        print('  recovery: OK',flush=True)


GROUPS={**{k:(lambda k=k:ordinary(k)) for k in ('ols','dynamic','var','vecm','sur')},
        'recursive':recursive,'categorical':categorical,'transforms':transforms,'no-holdout':no_holdout}
PROBES=('unfitted-ols','unfitted-var','unfitted-sur','foreign-data','null-data',
        'embedded-nul','long-name','bool-observation','system-exponentiate','system-all_probs')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--child',choices=tuple(GROUPS)+PROBES)
    p.add_argument('--skip-probes',action='store_true')
    a=p.parse_args()
    if a.child:
        print(f'\n===== F11: {a.child} =====',flush=True)
        if a.child in GROUPS: GROUPS[a.child]()
        else: probe(a.child)
        return
    print('Python:',sys.version.split()[0],'NumPy:',np.__version__,'Module:',gretl.__file__,flush=True)
    failed=[]; probe_failed=[]
    for group in tuple(GROUPS)+( () if a.skip_probes else PROBES ):
        cmd=[sys.executable,'-u','-X','faulthandler',str(Path(__file__).resolve()),'--child',group]
        try: rc=subprocess.run(cmd,timeout=120).returncode
        except subprocess.TimeoutExpired: rc=124
        if rc==0: print('GROUP OK:',group,flush=True)
        elif group in PROBES: probe_failed.append((group,rc))
        else: failed.append((group,rc))
    print('F11 established contract:',len(GROUPS)-len(failed),'/',len(GROUPS),'PASS',flush=True)
    if not a.skip_probes:
        print('F11 mandatory probes:',len(PROBES)-len(probe_failed),'/',len(PROBES),'PASS',flush=True)
    else:
        print('F11 mandatory probes: SKIPPED',flush=True)
    if failed: print('F11 failed groups:',failed,flush=True)
    if probe_failed: print('F11 failed probes:',probe_failed,flush=True)
    if failed or probe_failed: raise SystemExit(1)
    if a.skip_probes:
        print('F11: PARTIAL OK',flush=True)
        return
    print('F11: ALL OK',flush=True)


if __name__=='__main__': main()
