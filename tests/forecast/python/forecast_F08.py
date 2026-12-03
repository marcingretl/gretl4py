"""F08: VAR/VECM forecasts, using the installed gretl4py runtime only."""
import sys
import numpy as np
import gretl

N, P, K = 44, 2, 2
START, END, MIXED = '1985:1', '1987:3', '1984:1'
NAMES = ('LRM', 'LRY')
OPTS = dict(plot='none', quiet=True)
KEYS = ('fcast', 'fcse', 'lower', 'upper')


def close(a, b, label):
    np.testing.assert_allclose(a, b, rtol=1e-8, atol=1e-9, err_msg=label)


def array(mat):
    assert isinstance(mat, gretl.Matrix), type(mat)
    return np.asarray(mat.to_numpy()).reshape(mat.rows, mat.cols).copy()


def design(y):
    # Rows are [1, y(t-1)', y(t-2)']; coefficients map rows to levels.
    return np.column_stack((np.ones(len(y)-P), y[P-1:-1], y[P-2:-2]))


def reference(y, B, S, start, end):
    # Dynamic forecasts and innovation covariance via the companion form.
    z = y.copy()
    A = np.block([[B[1:3].T, B[3:5].T], [np.eye(K), np.zeros((K, K))]])
    Q = np.zeros_like(A)
    Q[:K, :K] = S
    V = np.zeros_like(A)
    se = []
    for t in range(start, end):
        z[t] = np.r_[1., z[t-1], z[t-2]] @ B
        V = A @ V @ A.T + Q
        se.append(np.sqrt(np.diag(V)[:K]))
    return z[start:end], np.asarray(se)


def run(kind):
    print(f'\n===== F08: {kind} =====')
    d = gretl.get_data('denmark.gdt')
    y = np.column_stack([np.asarray(d.get_series(v)).ravel() for v in NAMES])
    X = design(y)
    d.sample('1974:1', '1984:4')
    factory = gretl.var if kind == 'VAR' else gretl.vecm
    extra = {} if kind == 'VAR' else {'rank': 1}
    m = factory(order=P, ylist=' '.join(NAMES), data=d, **extra).fit()
    U = array(m.get_accessor('$uhat'))
    S = array(m.get_accessor('$sigma'))
    assert U.shape == (N-P, K), ('residuals', U.shape)
    assert S.shape == (K, K), S.shape
    assert np.all(np.linalg.eigvalsh(S) > 0), S
    if kind == 'VAR':
        # Independently estimate unrestricted VAR coefficients using NumPy.
        B = np.linalg.lstsq(X[:N-P], y[P:N], rcond=None)[0]
        close(U, y[P:N]-X[:N-P] @ B, 'VAR residuals')
        df = N-P-X.shape[1]
        # Report covariance normalization independently, without assuming ML vs df.
        print('  Sigma normalization (effective divisor):', np.trace(U.T @ U)/np.trace(S))
        cv = gretl.critical('t', .025, df)
    else:
        # Recover the fitted VECM in equivalent levels-VAR form. This is NOT
        # independent Johansen estimation: only forecasting is validated here.
        fitted = y[P:N]-U
        B = np.linalg.lstsq(X[:N-P], fitted, rcond=None)[0]
        close(X[:N-P] @ B, fitted, 'VECM equivalent levels representation')
        cv = gretl.critical('z', .025)
    d.sample(full=True)
    static = X @ B
    dyn, se = reference(y, B, S, N, len(y))
    print(f'  T={len(U)}, critical value={cv:.10g}')
    snapshots = []

    def check(label, result, ref, t1, cols=(0,1), stderr=None, mixed=False):
        b, fig = result
        assert isinstance(b, gretl.Bundle), type(b)
        assert fig is None, type(fig)
        assert b['t1'] == t1 and b['t2'] == t1+len(ref)-1, (b['t1'], b['t2'])
        keys = set(b.keys())
        # System bundles currently have no single-equation metadata.
        assert not ({'method','depvar','transform','eval_stats','eval_obs'} & keys), keys
        actual = array(b['fcast'])
        target = ref[:, list(cols)]
        assert actual.shape == target.shape, (actual.shape, target.shape)
        close(actual, target, label+' point forecasts')
        if stderr is not None:
            E = array(b['fcse'])
            expected = stderr[:, list(cols)]
            if mixed:
                # Leading in-sample SEs, if supplied, are not the dynamic tail.
                assert len(expected) <= len(E) <= len(ref), E.shape
            else:
                assert E.shape == expected.shape, (E.shape, expected.shape)
            close(E[-len(expected):], expected, label+' forecast SEs')
        if 'fcse' in keys:
            E = array(b['fcse'])
            assert 0 < len(E) <= len(actual) and E.shape[1] == len(cols)
            # Intervals are aligned to the tail if the leading SEs are absent.
            tail = target[-len(E):]
            close(array(b['lower']), tail-cv*E, label+' lower')
            close(array(b['upper']), tail+cv*E, label+' upper')
            close(b['alpha'], .05, label+' alpha')
            close(b['coverage'], .95, label+' coverage')
        else:
            assert not ({'lower','upper','alpha','coverage'} & keys), keys
        snapshots.append((b, {k:array(b[k]) for k in KEYS if k in keys}))
        print(f'  {label}: OK; fcast={actual.shape}, fcse='+
              (str(array(b['fcse']).shape) if 'fcse' in keys else 'absent')+
              f'; max error={np.max(np.abs(actual-target)):.3e}')
        return b

    check('dynamic', m.fcast(START, END, dynamic=True, **OPTS), dyn, N+1, stderr=se)
    check('auto', m.fcast(START, END, **OPTS), dyn, N+1, stderr=se)
    check('out of sample', m.fcast(out_of_sample=True, **OPTS), dyn, N+1, stderr=se)
    check('static', m.fcast(START, END, static=True, **OPTS), static[N-P:], N+1)
    check('mixed auto', m.fcast(MIXED, END, **OPTS),
          np.vstack((static[40-P:N-P], dyn)), 41, stderr=se, mixed=True)
    check('mixed static', m.fcast(MIXED, END, static=True, **OPTS), static[40-P:], 41)
    for j, name in enumerate(NAMES):
        check('selected '+name, m.fcast(START, END, name, **OPTS), dyn, N+1, (j,), se)
        check('keyword '+name, m.fcast(vname=name, out_of_sample=True, **OPTS), dyn, N+1, (j,), se)
    check('single observation', m.fcast(START, START, **OPTS), dyn[:1], N+1, stderr=se[:1])
    # In a system, vname selects a variable; it is not a new series name.
    for args, kw in [(('IBO',), {}), (('f08_missing',), {}), ((), {'integrate':True}),
                     ((1,), {'recursive':True})]:
        try:
            m.fcast(*args, **OPTS, **kw)
        except (ValueError, RuntimeError) as e:
            print(f'  rejected {args} {kw}: {type(e).__name__}: {e}')
        else:
            raise AssertionError(('invalid system forecast accepted', args, kw))
    check('recovery', m.fcast(out_of_sample=True, **OPTS), dyn, N+1, stderr=se)
    for b, saved in snapshots:
        for key, value in saved.items():
            np.testing.assert_array_equal(array(b[key]), value)
    print('  result lifetime: OK')
    return snapshots


if __name__ == '__main__':
    print('Python:', sys.version.split()[0])
    print('Module:', gretl.__file__)
    print('NumPy:', np.__version__)
    import traceback
    failed = []
    retained = []
    for kind in ('VAR', 'VECM'):
        try:
            retained.extend(run(kind))
        except Exception:
            traceback.print_exc()
            failed.append(kind)
    for b, saved in retained:
        for key, value in saved.items():
            np.testing.assert_array_equal(array(b[key]), value)
    if failed:
        raise AssertionError('F08 failed: '+', '.join(failed))
    print('\nF08: ALL OK')
