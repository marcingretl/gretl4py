"""F06: integrated OLS forecasts, independently checked with NumPy.
Run with the installed gretl4py package.
"""
import sys
import numpy as np
import gretl

OPTS = {"plot": "none", "quiet": True}
N, H = 44, 11
START, END = "1985:1", "1987:3"
MIXED_START = "1984:1"
MIXED = 40


def close(actual, expected, label):
    np.testing.assert_allclose(actual, expected, rtol=1e-8, atol=1e-10,
                               err_msg=label)


def vec(b, key, n=None):
    mat = b[key]
    assert isinstance(mat, gretl.Matrix), (key, type(mat))
    a = mat.to_numpy()
    if n is not None:
        assert (mat.rows, mat.cols) == (n, 1), (key, mat.rows, mat.cols, n)
        assert a.shape == (n,), (key, a.shape)
    return np.asarray(a).ravel()


def reject(model, **kwargs):
    try:
        model.fcast(START, END, **OPTS, **kwargs)
    except (ValueError, RuntimeError) as e:
        print(f"  rejected {kwargs}: {type(e).__name__}: {e}")
    else:
        raise AssertionError(f"Invalid forecast accepted: {kwargs}")


def main():
    print("Python:", sys.version.split()[0])
    print("Module:", gretl.__file__)
    print("NumPy:", np.__version__)
    d = gretl.get_data("denmark.gdt")
    y = np.asarray(d.get_series("LRM")).ravel().copy()
    X = np.column_stack([np.asarray(d.get_series(v)).ravel()
                         for v in ("LRY", "IBO", "IDE")])
    assert len(y) == N + H

    # NumPy reference: no dependence on gretl's transformations or OLS.
    dy = np.diff(y)
    Z = np.column_stack((np.ones(len(dy)), np.diff(X, axis=0)))
    beta = np.linalg.lstsq(Z[:N-1], dy[:N-1], rcond=None)[0]
    u = dy[:N-1] - Z[:N-1] @ beta
    df = len(u) - len(beta)
    sigma = np.sqrt(u @ u / df)
    crit = gretl.critical("t", 0.025, df)
    delta = Z @ beta
    print(f"Reference sigma={sigma:.12g}, df={df}")

    # Generate recognized first differences via libgretl, preserving parent metadata.
    d.diff("LRM LRY IBO IDE")
    close(np.asarray(d.get_series("d_LRM")).ravel()[1:], dy, "first difference")
    for i, name in enumerate(("d_LRY", "d_IBO", "d_IDE")):
        close(np.asarray(d.get_series(name)).ravel()[1:], Z[:, i+1], name)
    d.sample("1974:1", "1984:4")
    m = gretl.ols("d_LRM 0 d_LRY d_IBO d_IDE", data=d).fit()
    assert m.T == N-1, m.T
    d.sample(full=True)
    saved = []

    def check(b, fig, start, method, transform="integrate"):
        assert isinstance(b, gretl.Bundle), type(b)
        assert fig is None, type(fig)
        for key, expected in (("t1", start+1), ("t2", N+H),
                              ("eval_obs", N+H-start), ("method", method),
                              ("transform", transform),
                              ("depvar", "LRM" if transform == "integrate" else "d_LRM")):
            assert b[key] == expected, (key, b[key], expected)
        keys = set(b.keys())
        if transform == "none":
            ref = delta[start-1:]
            actual = dy[start-1:]
            # Conventional linear OLS forecast errors include parameter uncertainty.
            vcv = sigma**2 * np.linalg.inv(Z[:N-1].T @ Z[:N-1])
            zz = Z[start-1:]
            se = np.sqrt(sigma**2 + np.einsum("ij,jk,ik->i", zz, vcv, zz))
            interval_start = start
        else:
            actual = y[start:]
            # Static forecasts are anchored to the preceding actual level.
            ref = y[start-1:-1] + delta[start-1:]
            interval_start = None
            se = None
            if method in ("dynamic", "auto"):
                interval_start = start if method == "dynamic" else N
                ref[interval_start-start:] = (y[interval_start-1] +
                                               np.cumsum(delta[interval_start-1:]))
                # Current libgretl convention: accumulation of innovation variance.
                se = sigma * np.sqrt(np.arange(1, N+H-interval_start+1))
            assert not ({"a0", "correction"} & keys), keys
        close(vec(b, "fcast", len(ref)), ref, "point forecasts")
        if se is None:
            assert not ({"fcse", "lower", "upper", "alpha", "coverage"} & keys), keys
        else:
            tail = ref[interval_start-start:]
            close(vec(b, "fcse", len(se)), se, "forecast standard errors")
            close(vec(b, "lower", len(se)), tail-crit*se, "lower bound")
            close(vec(b, "upper", len(se)), tail+crit*se, "upper bound")
            close(b["alpha"], 0.05, "alpha")
            close(b["coverage"], 0.95, "coverage")
        errors = actual-ref
        close(vec(b, "eval_stats")[:3], [errors.mean(), np.sqrt(np.mean(errors**2)),
                                        np.mean(np.abs(errors))], "ME, RMSE, MAE")
        saved.append((b, {k: vec(b, k).copy() for k in
                          ("fcast", "fcse", "lower", "upper", "eval_stats") if k in keys}))
        print(f"  {transform}/{method}, t1={start+1}: OK; "
              f"fcast={len(ref)}, fcse={0 if se is None else len(se)}")
        return ref

    print("\n===== F06: Integrated forecasts =====")
    # Baseline: forecasts of the first difference itself.
    b, fig = m.fcast(out_of_sample=True, **OPTS)
    check(b, fig, N, "static", "none")

    # Explicit static, dynamic and automatic forecasts out of sample.
    for method, kwargs in (("static", {"static": True}),
                           ("dynamic", {"dynamic": True}), ("auto", {})):
        b, fig = m.fcast(START, END, integrate=True, **kwargs, **OPTS)
        check(b, fig, N, method)

    # Automatic mixed range: static within sample, dynamic outside.
    for method, kwargs in (("static", {"static": True}),
                           ("dynamic", {"dynamic": True}), ("auto", {})):
        b, fig = m.fcast(MIXED_START, END, integrate=True, **kwargs, **OPTS)
        check(b, fig, MIXED, method)

    # Equivalent calling forms and a named level forecast.
    b, fig = m.fcast(out_of_sample=True, integrate=True, **OPTS)
    ref = check(b, fig, N, "auto")
    b, fig = m.fcast(startobs=START, endobs=END, integrate=True, **OPTS)
    check(b, fig, N, "auto")
    b, fig = m.fcast("fc_integrated", out_of_sample=True, integrate=True, **OPTS)
    check(b, fig, N, "auto")
    series = np.asarray(d.get_series("fc_integrated")).ravel()
    close(series[N:], ref, "named level series")
    # libgretl may retain an extra initial actual observation for integration.
    print(f"  named series: OK; initial anchor={series[N-1]}")

    print("\n===== Invalid options =====")
    reject(m, integrate=True, exponentiate=True)
    reject(m, exponentiate=True)
    reject(m, integrate=True, static=True, dynamic=True)
    d.sample("1974:1", "1984:4")
    ml = gretl.ols("LRM 0 LRY IBO IDE", data=d).fit()
    d.sample(full=True)
    reject(ml, integrate=True)

    # Recovery and lifetime of previous bundles after subsequent calls.
    b, fig = m.fcast(out_of_sample=True, integrate=True, **OPTS)
    check(b, fig, N, "auto")
    for old, snapshot in saved:
        for key, expected in snapshot.items():
            np.testing.assert_array_equal(vec(old, key), expected, err_msg=key)
    assert m.T == N-1 and ml.T == N
    print("  forecast result lifetime: OK")
    print("\nF06: ALL OK")


if __name__ == "__main__":
    main()
