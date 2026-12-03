"""F09b: equation-system forecasts, using the installed gretl4py runtime."""
import sys
import traceback
import numpy as np
import gretl

N = 44
NAMES = ('LRM', 'LRY')
START, END, MIXED = '1985:1', '1987:3', '1984:1'
OPTS = dict(quiet=True, plot='none')
KEYS = ('fcast', 'fcse', 'lower', 'upper')


def array(mat):
    assert isinstance(mat, gretl.Matrix), type(mat)
    return np.asarray(mat.to_numpy()).reshape(mat.rows, mat.cols).copy()


def close(actual, expected, label):
    np.testing.assert_allclose(actual, expected, rtol=1e-8, atol=1e-9,
                               err_msg=label)


def run(dynamic):
    print('\n===== F09b: SUR '+('lagged' if dynamic else 'exogenous')+' =====')
    d = gretl.get_data('denmark.gdt')
    y = np.column_stack([np.asarray(d.get_series(v)).ravel() for v in NAMES])
    if dynamic:
        # Common regressors make equation-by-equation OLS equivalent to SUR.
        p = 1
        X = np.column_stack((np.ones(len(y)-p), y[:-p]))
        rhs = '0 LRM(-1) LRY(-1)'
    else:
        p = 0
        X = np.column_stack((np.ones(len(y)),
                             np.asarray(d.get_series('IBO')).ravel(),
                             np.asarray(d.get_series('IDE')).ravel()))
        rhs = '0 IBO IDE'
    B = np.linalg.lstsq(X[:N-p], y[p:N], rcond=None)[0]
    # SUR with common regressors: residual covariance uses divisor T.
    T = N-p
    U = y[p:N] - X[:T] @ B
    S = U.T @ U / T
    cv = gretl.critical('t', .025, T-X.shape[1])
    se1 = np.sqrt(np.diag(S))
    dynse = np.tile(se1, (len(y)-N, 1))
    if dynamic:
        A = B[1:].T
        V = np.zeros_like(S)
        for h in range(len(dynse)):
            V = A @ V @ A.T + S
            dynse[h] = np.sqrt(np.diag(V))
    static = X @ B
    dyn = static[N-p:].copy()
    if dynamic:
        prev = y[N-1].copy()
        for i in range(len(dyn)):
            prev = np.r_[1., prev] @ B
            dyn[i] = prev
    mixed = np.vstack((static[40-p:N-p], dyn))
    d.sample('1974:1', '1984:4')
    m = gretl.system(method='sur', equations=[v+' '+rhs for v in NAMES],
                     data=d).fit()
    d.sample(full=True)
    close(array(m.sigma), S, 'SUR residual covariance')
    print(f'  T={T}, df={T-X.shape[1]}, critical={cv:.10g}')
    saved = []

    def check(label, result, expected, first):
        b, fig = result
        assert isinstance(b, gretl.Bundle), (label, type(b))
        assert fig is None, (label, type(fig))
        assert (b['t1'], b['t2']) == (first, first+len(expected)-1), label
        f = array(b['fcast'])
        assert f.shape == expected.shape, (label, f.shape, expected.shape)
        close(f, expected, label+' point forecasts')
        keys = set(b.keys())
        assert not ({'method','transform','eval_stats','eval_obs','depvar'} & keys), keys
        # Independently validate forecast uncertainty, not just interval symmetry.
        assert {'fcse','lower','upper','alpha','coverage'} <= keys, keys
        e, lo, hi = (array(b[k]) for k in ('fcse','lower','upper'))
        if label.startswith(('selected ', 'keyword ')):
            j = NAMES.index(label.split()[-1])
            ref = dynse[:, j:j+1]
        elif label in ('static', 'mixed static'):
            ref = np.tile(se1, (len(f),1))
        elif label == 'mixed auto':
            ref = np.vstack((np.tile(se1, (N-first+1,1)), dynse))
        else:
            ref = dynse[:len(f)]
        assert e.shape == lo.shape == hi.shape == ref.shape, (label,e.shape,ref.shape)
        close(e, ref, label+' forecast standard errors')
        close(lo, expected-cv*ref, label+' lower bound')
        close(hi, expected+cv*ref, label+' upper bound')
        close(b['alpha'], .05, label+' alpha')
        close(b['coverage'], .95, label+' coverage')
        print(f'  {label}: max SE error={np.max(np.abs(e-ref)):.3e}')
        saved.append((b, {k:array(b[k]) for k in KEYS if k in keys}))
        print(f'  {label}: OK; fcast={f.shape}; max error={np.max(np.abs(f-expected)):.3e}')
        return b

    base = check('out of sample', m.fcast(out_of_sample=True, **OPTS), dyn, N+1)
    check('explicit auto', m.fcast(START, END, **OPTS), dyn, N+1)
    check('static', m.fcast(START, END, static=True, **OPTS), static[N-p:], N+1)
    if dynamic:
        check('dynamic', m.fcast(START, END, dynamic=True, **OPTS), dyn, N+1)
    check('mixed auto', m.fcast(MIXED, END, **OPTS), mixed, 41)
    check('mixed static', m.fcast(MIXED, END, static=True, **OPTS), static[40-p:], 41)
    for j, name in enumerate(NAMES):
        for label, result in (
            ('selected '+name, m.fcast(START, END, name, **OPTS)),
            ('keyword '+name, m.fcast(vname=name, out_of_sample=True, **OPTS))):
            b = check(label, result, dyn[:, j:j+1], N+1)
            for key in ('fcse', 'lower', 'upper'):
                if key in base.keys():
                    assert key in b.keys(), (label, key)
                    close(array(b[key]), array(base[key])[:, j:j+1], label+' '+key)
    check('single observation', m.fcast(START, START, **OPTS), dyn[:1], N+1)
    for args, kw in [(('IBO',), {}), (('f09_missing',), {}),
                     ((), {'integrate':True}), ((1,), {'recursive':True})]:
        try:
            m.fcast(*args, **OPTS, **kw)
        except (ValueError, RuntimeError) as exc:
            print(f'  rejected {args} {kw}: {type(exc).__name__}: {exc}')
        else:
            raise AssertionError(('invalid system forecast accepted', args, kw))
    check('recovery', m.fcast(out_of_sample=True, **OPTS), dyn, N+1)
    for b, snapshot in saved:
        for key, value in snapshot.items():
            np.testing.assert_array_equal(array(b[key]), value)
    print('  result lifetime: OK')
    return saved


if __name__ == '__main__':
    print('Python:', sys.version.split()[0])
    print('Module:', gretl.__file__)
    print('NumPy:', np.__version__)
    failed, retained = [], []
    for dynamic in (False, True):
        try:
            retained.extend(run(dynamic))
        except Exception:
            traceback.print_exc()
            failed.append('lagged' if dynamic else 'exogenous')
    for b, snapshot in retained:
        for key, value in snapshot.items():
            np.testing.assert_array_equal(array(b[key]), value)
    if failed:
        raise AssertionError('F09b failed: '+', '.join(failed))
    print('\nF09b: ALL OK')
