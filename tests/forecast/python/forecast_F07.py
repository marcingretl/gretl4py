"""F07: categorical forecast probabilities, checked independently with NumPy.
Run using the installed gretl4py package, not the source checkout.
"""
import math
import sys
import traceback
import numpy as np
import gretl

N, TOTAL, K = 450, 601, 5
TOL = 1e-9
OPTS = {"all_probs": True, "quiet": True}


def array(obj):
    return np.asarray(obj.to_numpy() if isinstance(obj, gretl.Matrix) else obj)


def close(actual, expected, label):
    np.testing.assert_allclose(actual, expected, rtol=TOL, atol=1e-10,
                               err_msg=label)


def reject(m, label, *args, **kwargs):
    try:
        m.fcast(*args, **kwargs)
    except (ValueError, RuntimeError) as e:
        print(f"  rejected {label}: {type(e).__name__}: {e}")
    else:
        raise AssertionError(f"Invalid forecast accepted: {label}")


def load():
    d = gretl.get_data("greene22_2.gdt")
    y = array(d.get_series("Z8")).ravel().copy()
    X = np.column_stack([array(d.get_series(v)).ravel() for v in ("Z1", "Z2")])
    assert len(y) == TOTAL
    np.testing.assert_array_equal(np.unique(y[:N]), np.arange(1, K+1))
    np.testing.assert_array_equal(np.unique(y[N:]), np.arange(1, K+1))
    return d, X


def reference(m, X, kind):
    # Use estimated coefficients, but compute probabilities independently.
    # This is a forecasting test, not an independent MLE estimation test.
    b = array(m.coeff)
    print(f"  coefficient shape: {b.shape}")
    if kind == "multinomial logit":
        # First outcome is the reference category; coefficients are grouped
        # by non-reference outcome, with constant first within each group.
        Z = np.column_stack((np.ones(len(X)), X))
        p = Z.shape[1]
        if b.shape == (K-1, p):
            B = b.T
        else:
            assert b.size == p*(K-1), b.shape
            B = b.reshape((p, K-1), order="F")
        eta = np.column_stack((np.zeros(len(X)), Z @ B))
        eta -= eta.max(axis=1, keepdims=True)
        e = np.exp(eta)
        return e / e.sum(axis=1, keepdims=True)

    # Ordered models have no separate intercept; cut points follow slopes.
    b = b.ravel(order="F")
    assert b.size == X.shape[1] + K-1, b.shape
    cuts = b[X.shape[1]:]
    assert np.all(np.diff(cuts) > 0), cuts
    z = cuts[None, :] - (X @ b[:X.shape[1]])[:, None]
    if kind == "ordered logit":
        F = np.exp(-np.logaddexp(0, -z))
    else:
        F = np.vectorize(lambda v: 0.5 * math.erfc(-v / math.sqrt(2)),
                         otypes=[float])(z)
    return np.diff(np.column_stack((np.zeros(len(X)), F, np.ones(len(X)))), axis=1)


def test(kind):
    print(f"\n===== F07: {kind} =====")
    d, X = load()
    d.sample(1, N)
    if kind == "ordered logit":
        m = gretl.logit("Z8 Z1 Z2", data=d).fit()
    elif kind == "ordered probit":
        m = gretl.probit("Z8 Z1 Z2", data=d).fit()
    else:
        m = gretl.logit("Z8 0 Z1 Z2", multinomial=True, data=d).fit()
    assert m.T == N, m.T
    d.sample(full=True)
    ref = reference(m, X, kind)
    saved = []

    def check(ret, start, stop, label):
        P, fig = ret
        assert isinstance(P, gretl.Matrix), type(P)
        assert fig is None, type(fig)
        assert (P.rows, P.cols) == (stop-start, K), (P.rows, P.cols)
        a = array(P).reshape(P.rows, P.cols, order="F")
        assert a.shape == (stop-start, K), a.shape
        assert np.all(np.isfinite(a))
        assert np.all((a >= -1e-12) & (a <= 1+1e-12))
        close(a.sum(axis=1), np.ones(stop-start), label + ": row sums")
        close(a, ref[start:stop], label + ": probabilities")
        print(f"  {label}: OK; {P.rows}x{P.cols}; max error={np.max(np.abs(a-ref[start:stop])):.3e}")
        saved.append((P, a.copy()))
        return P

    check(m.fcast(**OPTS), 0, TOTAL, "full range")
    check(m.fcast(451, 601, **OPTS), N, TOTAL, "explicit range")
    check(m.fcast(out_of_sample=True, **OPTS), N, TOTAL, "out of sample")
    check(m.fcast(startobs=25, endobs=40, **OPTS), 24, 40, "keyword range")
    check(m.fcast(451, 451, **OPTS), N, N+1, "single observation")

    # Named output is a matrix in libgretl, not a dataset series.
    name = "f07_named"
    check(m.fcast(451, 601, name, **OPTS), N, TOTAL, "named matrix")
    check(m.fcast(vname=name, startobs=25, endobs=40, **OPTS), 24, 40,
          "overwrite named matrix")
    # get_uservar transfers ownership out of the libgretl stack.
    native = gretl.get_uservar(name)
    assert isinstance(native, gretl.Matrix), type(native)
    close(array(native), ref[24:40], "named matrix in libgretl")
    reject(m, "all_probs with plot", 451, 601, plot="display", **OPTS)
    reject(m, "name collides with series", 451, 601, "Z1", **OPTS)
    check(m.fcast(451, 601, **OPTS), N, TOTAL, "recovery after errors")

    # Switching to ordinary forecasting must not invalidate probability matrices.
    ordinary, fig = m.fcast(451, 601, quiet=True)
    assert isinstance(ordinary, gretl.Bundle), type(ordinary)
    assert fig is None
    assert (ordinary["fcast"].rows, ordinary["fcast"].cols) == (TOTAL-N, 1)
    assert ordinary["t1"] == 451 and ordinary["t2"] == 601
    for P, snapshot in saved:
        np.testing.assert_array_equal(array(P).reshape(P.rows, P.cols, order="F"), snapshot)
    print("  probability matrix lifetime: OK")


def invalid_models():
    print("\n===== F07: unsupported models =====")
    d, _ = load()
    d.new_series("f07_binary = (Z8 >= 4)")
    d.discrete("f07_binary")
    for label, factory in (("binary logit", gretl.logit), ("binary probit", gretl.probit),
                           ("OLS", gretl.ols)):
        m = factory("f07_binary 0 Z1 Z2", data=d).fit()
        reject(m, label, 25, 40, **OPTS)
        b, fig = m.fcast(25, 40, quiet=True)
        assert isinstance(b, gretl.Bundle) and fig is None
    print("  unsupported models: OK")


def main():
    print("Python:", sys.version.split()[0])
    print("Module:", gretl.__file__)
    print("NumPy:", np.__version__)
    failures = []
    for kind in ("ordered logit", "ordered probit", "multinomial logit", "unsupported models"):
        try:
            invalid_models() if kind == "unsupported models" else test(kind)
        except Exception:
            failures.append(kind)
            traceback.print_exc()
    if failures:
        raise AssertionError("F07: FAIL: " + ", ".join(failures))
    print("\nF07: ALL OK")


if __name__ == "__main__":
    main()
