#!/usr/bin/env python3
"""F12: forecast ownership, object lifetime, and bounded stress tests.

Use only the installed gretl4py runtime and its bundled gp-executor.
Each group runs in a fresh subprocess with Python's faulthandler enabled.
This tests retained values and native crashes, not proof of absence of leaks.
"""
import argparse
import gc
import io
import os
from pathlib import Path
import subprocess
import sys

import numpy as np
import gretl

EST = ('1974:1','1984:4')
START,END = '1985:1','1987:3'
OPTS = dict(quiet=True)
ERRORS = (ValueError,RuntimeError,TypeError,OverflowError)
TOL = dict(rtol=1e-9,atol=1e-9)


def array(m):
    assert isinstance(m,gretl.Matrix),type(m)
    return np.asarray(m.to_numpy()).reshape(m.rows,m.cols).copy()


def snapshot(b):
    assert isinstance(b,gretl.Bundle),type(b)
    out={}
    for k in b.keys():
        v=b[k]
        out[k]=array(v) if isinstance(v,gretl.Matrix) else v
    return out


def equal(b,ref,exact=True):
    now=snapshot(b)
    assert now.keys()==ref.keys(),(now.keys(),ref.keys())
    for k,v in ref.items():
        if isinstance(v,str):
            assert now[k]==v,(k,now[k],v)
        elif exact:
            np.testing.assert_array_equal(now[k],v,err_msg=k)
        else:
            np.testing.assert_allclose(now[k],v,err_msg=k,**TOL)


def fc(m,*args,**kw):
    b,fig=m.fcast(*args,**(OPTS|kw))
    assert fig is None,type(fig)
    return b


def setup(kind='ols',d=None):
    if d is None: d=gretl.get_data('denmark.gdt')
    d.sample(*EST)
    if kind=='ols': m=gretl.ols('LRM 0 LRY IBO IDE',data=d).fit()
    elif kind=='dynamic': m=gretl.ols('LRM 0 LRM(-1) LRY IBO IDE',data=d).fit()
    elif kind=='var': m=gretl.var(order=2,ylist='LRM LRY',data=d).fit()
    elif kind=='vecm': m=gretl.vecm(order=2,rank=1,ylist='LRM LRY',data=d).fit()
    elif kind=='sur': m=gretl.system(method='sur',equations=[
        'LRM 0 LRM(-1) LRY(-1)','LRY 0 LRM(-1) LRY(-1)'],data=d).fit()
    else: raise ValueError(kind)
    d.sample(full=True)
    return d,m


def reject(m,*args,**kw):
    try: fc(m,*args,**kw)
    except ERRORS: return
    raise AssertionError(f'invalid forecast accepted: {args!r}, {kw!r}')


def bundle_switching():
    # Interleave models with different coefficients, dimensions, and datasets.
    d,m=setup('ols')
    _,md=setup('dynamic',d)
    dv,mv=setup('var')
    _,mc=setup('vecm',dv)
    ds,ms=setup('sur')
    models=[(m,(START,END),{}),(md,(START,END),dict(dynamic=True)),
            (mv,(START,END),{}),(mc,(START,END,'LRY'),{}),
            (ms,(START,END),{}),(m,(START,END),dict(exponentiate=2))]
    refs=[]; retained=[]
    for model,args,kw in models:
        b=fc(model,*args,**kw)
        refs.append(snapshot(b)); retained.append((b,refs[-1]))
    assert refs[0]['fcast'].shape==(11,1)
    assert refs[2]['fcast'].shape==(11,2)
    assert refs[3]['fcast'].shape==(11,1)
    assert not np.allclose(refs[0]['fcast'],refs[1]['fcast'])
    assert not np.allclose(refs[0]['fcast'],refs[5]['fcast'])
    for _ in range(5):
        for (model,args,kw),ref in zip(reversed(models),reversed(refs)):
            equal(fc(model,*args,**kw),ref,exact=False)
            reject(model,startobs=45)
        gc.collect()
        for b,ref in retained: equal(b,ref)
    # A fresh result must be independently writable. Mutating its bundle or
    # a matrix extracted from it must not alter other results or the model.
    b=fc(m,START,END); other=fc(m,START,END)
    changed=b['fcast']; original=array(changed)
    changed.numpy_view[...] += 1.0
    np.testing.assert_array_equal(array(changed),original+1.0)
    np.testing.assert_array_equal(array(b['fcast']),original)
    b['fcast']=changed
    np.testing.assert_array_equal(array(b['fcast']),original+1.0)
    equal(other,refs[0]); equal(fc(m,START,END),refs[0],exact=False)
    # Drop Python references to the models and datasets; saved bundles must
    # remain usable even if libgretl releases/replaces the last-model object.
    del model,models,m,md,mv,mc,ms,d,dv,ds,changed,b,other
    gc.collect()
    for _ in range(3):
        tmp,model=setup('ols')
        fc(model,START,END,exponentiate=3)
        del tmp,model
        gc.collect()
        for b,ref in retained: equal(b,ref)
    print('  interleaved models, independent bundles, surviving results: OK')


def matrix_ownership():
    d,m=setup('ols')
    b=fc(m,START,END)
    ref=snapshot(b)
    held={k:b[k] for k in ('fcast','fcse','lower','upper','eval_stats')}
    # numpy_view should keep the underlying matrix alive after Python drops
    # both the matrix and the bundle. Keep the view itself, not a copied array.
    views={k:held[k].numpy_view for k in held}
    viewrefs={k:np.array(v,copy=True) for k,v in views.items()}
    independent=held['fcast'].to_numpy()
    independent_ref=np.array(independent,copy=True)
    del b,held,m,d
    gc.collect()
    for _ in range(8):
        d,m=setup('var')
        fc(m,START,END)
        del d,m
        gc.collect()
        for k,v in views.items(): np.testing.assert_array_equal(v,viewrefs[k],err_msg=k)
        np.testing.assert_array_equal(independent,independent_ref)
    views['fcast'][...] += 2.0
    np.testing.assert_array_equal(views['fcast'],viewrefs['fcast']+2.0)
    np.testing.assert_array_equal(independent,independent_ref)
    del views,independent
    gc.collect()
    print('  child matrices and NumPy views outlive their parent bundle: OK')


def named_series():
    d,m=setup('ols')
    b1=fc(m,START,END,'f12_saved')
    ref1=snapshot(b1)
    y1=np.asarray(d.get_series('f12_saved')).ravel().copy()
    np.testing.assert_allclose(y1[44:55],ref1['fcast'].ravel(),**TOL)
    b2=fc(m,'1984:1','1984:4','f12_saved')
    ref2=snapshot(b2)
    y2=np.asarray(d.get_series('f12_saved')).ravel().copy()
    np.testing.assert_allclose(y2[40:44],ref2['fcast'].ravel(),**TOL)
    assert np.isnan(y2[44:55]).all(),y2
    equal(b1,ref1)
    # Reuse the name, but switch to a differently transformed result.
    b3=fc(m,START,END,'f12_saved',exponentiate=3)
    ref3=snapshot(b3)
    y3=np.asarray(d.get_series('f12_saved')).ravel().copy()
    np.testing.assert_allclose(y3[44:55],ref3['fcast'].ravel(),**TOL)
    assert not np.allclose(ref3['fcast'],ref1['fcast'])
    del m,d
    gc.collect()
    d,m=setup('dynamic'); fc(m,START,END)
    for b,ref in ((b1,ref1),(b2,ref2),(b3,ref3)): equal(b,ref)
    print('  named-series overwrite does not mutate prior bundles: OK')


def probability_matrices():
    d=gretl.get_data('greene22_2.gdt')
    d.sample(1,450)
    m=gretl.logit('Z8 Z1 Z2',data=d).fit()
    d.sample(full=True)
    a=fc(m,451,601,all_probs=True)
    b=fc(m,451,601,'f12_probs',all_probs=True)
    r=array(a); rb=array(b)
    assert r.shape==(151,5)
    np.testing.assert_allclose(rb,r,**TOL)
    np.testing.assert_allclose(r.sum(axis=1),1.0,**TOL)
    c=fc(m,25,40,'f12_probs',all_probs=True)
    rc=array(c)
    assert rc.shape==(16,5)
    # Named return is a copy; extracting the user variable must not steal
    # storage from any of the previously returned Matrix objects.
    native=gretl.get_uservar('f12_probs')
    np.testing.assert_array_equal(array(native),rc)
    native.numpy_view[...] = 0.0
    np.testing.assert_array_equal(array(c),rc)
    np.testing.assert_array_equal(array(b),rb)
    view=a.numpy_view; rv=np.array(view,copy=True)
    reject(m,451,601,'Z1',all_probs=True)
    for _ in range(5):
        assert isinstance(fc(m,451,601),gretl.Bundle)
        np.testing.assert_allclose(array(fc(m,451,601,all_probs=True)),r,**TOL)
        gc.collect()
    del a,m,d,native
    gc.collect()
    d,m=setup('ols'); fc(m,START,END)
    np.testing.assert_array_equal(view,rv)
    np.testing.assert_array_equal(array(b),rb)
    np.testing.assert_array_equal(array(c),rc)
    print('  probability matrices, named overwrite, user variable and view: OK')


def figure_state(fig):
    # The saved figure should keep all numerical plot artists alive. Use
    # converted coordinates so the check works on numeric and date axes.
    out=[]
    for ax in fig.axes:
        for line in ax.lines:
            out.append(np.array(line.get_xydata(),copy=True))
        for coll in ax.collections:
            if hasattr(coll,'get_segments'):
                out.extend(np.array(s,copy=True) for s in coll.get_segments())
    assert out
    return out


def figure_lifetime():
    import matplotlib
    import matplotlib.pyplot as plt
    from matplotlib.figure import Figure
    home=Path(gretl.__file__).resolve().parent
    assert Path(gretl.gretldir).resolve()==home
    executor=home/('gp-executor.exe' if os.name=='nt' else 'gp-executor')
    assert executor.is_file(),executor
    print('  backend:',matplotlib.get_backend(),'executor:',executor)
    previous=gretl.get_plot_auto_show()
    gretl.set_plot_auto_show(False)
    saved=[]
    try:
        d,m=setup('ols'); dv,mv=setup('var')
        for model,args in ((m,(START,END)),(mv,(START,END,'LRM'))):
            b,fig=model.fcast(*args,plot='display')
            assert isinstance(fig,Figure),type(fig)
            fig.canvas.draw()
            saved.append((fig,figure_state(fig),b,snapshot(b)))
            plt.close(fig)
        assert saved[0][0] is not saved[1][0]
        del model,args,b,fig,m,mv,d,dv
        gc.collect()
        for j in range(10):
            d,m=setup('ols')
            b,fig=m.fcast(START,END,exponentiate=1+(j%3),plot='display')
            assert isinstance(fig,Figure)
            fig.canvas.draw(); plt.close(fig)
            del fig,b,m,d
            gc.collect()
        for fig,ref,b,bref in saved:
            equal(b,bref)
            now=figure_state(fig)
            assert len(now)==len(ref)
            for x,y in zip(now,ref): np.testing.assert_array_equal(x,y)
            fig.canvas.draw()
            # Rendering to a file-like object also exercises a closed figure
            # after the originating model and dataset references were dropped.
            with io.BytesIO() as buf:
                fig.savefig(buf,format='png')
                assert buf.getvalue().startswith(b'\x89PNG\r\n\x1a\n')
        print('  closed figures still draw and save after later forecasts: OK')
    finally:
        for fig,_,_,_ in saved: plt.close(fig)
        gretl.set_plot_auto_show(previous)


def stress(reps):
    # A bounded repeated-call/GC test. No platform-dependent RSS threshold:
    # allocator caches and native libraries can legitimately retain memory.
    d,m=setup('ols'); _,md=setup('dynamic',d); _,mv=setup('var',d)
    models=(m,md,mv)
    cases=[(m,(START,END),{}),(md,(START,END,2),dict(recursive=True)),
           (mv,(START,END),{}),(m,(START,END),dict(exponentiate=2))]
    refs=[snapshot(fc(model,*args,**kw)) for model,args,kw in cases]
    anchors=[fc(model,*args,**kw) for model,args,kw in cases]
    recent=[]
    for i in range(reps):
        j=i%len(cases); model,args,kw=cases[j]
        b=fc(model,*args,**kw)
        equal(b,refs[j],exact=False)
        recent.append(b)
        if len(recent)>8: recent.pop(0)
        if i%5==0: reject(model,startobs=45)
        if i%10==0:
            gc.collect()
            for anchor,ref in zip(anchors,refs): equal(anchor,ref)
        if (i+1)%50==0: print(f'  stress: {i+1}/{reps}',flush=True)
    del b,model,cases,models,m,md,mv,d,recent
    gc.collect()
    for anchor,ref in zip(anchors,refs): equal(anchor,ref)
    print(f'  {reps} repeated forecasts, interleaved errors and GC: OK')


GROUPS={'bundles':bundle_switching,'matrix-views':matrix_ownership,
        'named-series':named_series,'probabilities':probability_matrices,
        'figures':figure_lifetime,'stress':stress}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--child',choices=tuple(GROUPS))
    p.add_argument('--reps',type=int,default=250)
    a=p.parse_args()
    if a.reps<1: p.error('--reps must be positive')
    if a.child:
        print(f'\n===== F12: {a.child} =====',flush=True)
        if a.child=='stress': stress(a.reps)
        else: GROUPS[a.child]()
        print('F12 group OK:',a.child,flush=True)
        return
    print('Python:',sys.version.split()[0],'NumPy:',np.__version__,'Module:',gretl.__file__,flush=True)
    failed=[]
    for group in GROUPS:
        cmd=[sys.executable,'-u','-X','faulthandler',str(Path(__file__).resolve()),
             '--child',group,'--reps',str(a.reps)]
        try: rc=subprocess.run(cmd,timeout=300).returncode
        except subprocess.TimeoutExpired: rc=124
        if rc!=0: failed.append((group,rc))
        print('GROUP', 'OK:' if rc==0 else 'FAIL:',group,'exit=',rc,flush=True)
    print(f'F12: {len(GROUPS)-len(failed)}/{len(GROUPS)} PASS',flush=True)
    if failed: print('F12 failed groups:',failed,flush=True); raise SystemExit(1)
    print('F12: ALL OK',flush=True)


if __name__=='__main__': main()
