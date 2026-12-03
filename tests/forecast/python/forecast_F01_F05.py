"""F01-F05 regression checks against independent NumPy calculations.

Run with the installed gretl4py package (not a source checkout).
Optional arguments select cases, e.g. python forecast_F01_F05.py F03 F05.
"""
import argparse
import sys
import traceback

import gretl
import numpy as np

RTOL = 1e-9
ATOL = 1e-10
N = 44
H = 11
START = "1985:1"
END = "1987:3"
SPEC = "LRM 0 LRY IBO IDE"
DYNAMIC_SPEC = "LRM 0 LRM(-1) LRY IBO IDE"
OPTS = {"plot": "none", "quiet": True}
INTERVAL_KEYS = ("fcast", "fcse", "lower", "upper", "eval_stats")


def close(actual, expected, label="", rtol=RTOL, atol=ATOL):
    np.testing.assert_allclose(actual, expected, rtol=rtol, atol=atol,
                               err_msg=label)


def data():
    # Copy the data before changing the estimation sample.
    d = gretl.get_data("denmark.gdt")
    y = np.asarray(d.get_series("LRM")).ravel().copy()
    X = np.column_stack([
        np.ones(y.size),
        *[np.asarray(d.get_series(v)).ravel()
          for v in ("LRY", "IBO", "IDE")],
    ])
    assert y.size == N + H
    return d, y, X


def fit(d, spec=SPEC, full=False):
    if not full:
        d.sample("1974:1", "1984:4")
    m = gretl.ols(spec, data=d).fit()
    expected_T = (N + H if full else N) - (spec == DYNAMIC_SPEC)
    assert m.T == expected_T, m.T
    d.sample(full=True)
    return m


def ols(y, X):
    beta = np.linalg.lstsq(X, y, rcond=None)[0]
    u = y - X @ beta
    df = len(y) - X.shape[1]
    s2 = (u @ u) / df
    vcv = s2 * np.linalg.inv(X.T @ X)
    return beta, u, df, s2, vcv


def linear_reference(y, X, n, start, stop):
    beta, u, df, s2, vcv = ols(y[:n], X[:n])
    Z = X[start:stop]
    pred = Z @ beta
    se = np.sqrt(s2 + np.einsum("ij,jk,ik->i", Z, vcv, Z))
    crit = gretl.critical("t", 0.025, df)
    return pred, se, pred - crit * se, pred + crit * se


def vec(b, key, size=None):
    mat = b[key]
    assert isinstance(mat, gretl.Matrix), (key, type(mat))
    a = mat.to_numpy()
    if size is not None:
        assert (mat.rows, mat.cols) == (size, 1), (key, mat.rows, mat.cols)
        assert a.shape == (size,), (key, a.shape)
    return np.asarray(a).ravel()


def metadata(b, fig, t1, t2, method="static", transform="none",
             depvar="LRM", intervals=True):
    assert isinstance(b, gretl.Bundle), type(b)
    assert fig is None, type(fig)
    for key, expected in (("t1", t1), ("t2", t2),
                          ("eval_obs", t2-t1+1), ("method", method),
                          ("transform", transform)):
        assert b[key] == expected, (key, b[key], expected)
    if depvar is not None:
        assert b["depvar"] == depvar, b["depvar"]
    vec(b, "fcast", t2-t1+1)
    vec(b, "eval_stats")
    if intervals:
        close(b["alpha"], 0.05, "alpha")
        close(b["coverage"], 0.95, "coverage")


def intervals(b, ref):
    for key, expected in zip(INTERVAL_KEYS[:4], ref):
        close(vec(b, key, len(expected)), expected, key, rtol=1e-8)


def snapshot(b, keys=INTERVAL_KEYS):
    return b, {k: vec(b, k).copy() for k in keys}


def unchanged(*snapshots):
    for b, saved in snapshots:
        for k, a in saved.items():
            np.testing.assert_array_equal(vec(b, k), a, err_msg=k)


def rejects(m, args=(), **kwargs):
    try:
        m.fcast(*args, **OPTS, **kwargs)
    except (ValueError, RuntimeError) as e:
        print(f"  rejected {args} {kwargs}: {type(e).__name__}: {e}")
    else:
        raise AssertionError(f"Invalid forecast accepted: {args} {kwargs}")


def saved_series(d, name, ref, start, stop):
    a = np.asarray(d.get_series(name)).ravel()
    close(a[start:stop], ref, name)
    assert np.all(np.isnan(a[:start])), name
    assert np.all(np.isnan(a[stop:])), name


def F01():
    """Full-sample OLS, named forecasts and a restricted date range."""
    d, y, X = data()
    m = fit(d, full=True)
    ref = linear_reference(y, X, len(y), 0, len(y))
    b, fig = m.fcast(**OPTS)
    metadata(b, fig, 1, len(y))
    intervals(b, ref)
    saved = snapshot(b)
    bn, fig = m.fcast("fc1", **OPTS)
    metadata(bn, fig, 1, len(y))
    intervals(bn, ref)
    saved_series(d, "fc1", ref[0], 0, len(y))
    br, fig = m.fcast("1980:1", "1982:4", **OPTS)
    metadata(br, fig, 25, 36)
    intervals(br, tuple(a[24:36] for a in ref))
    unchanged(saved)
    assert m.T == 55


def F02():
    """Out-of-sample forecasts, equivalent argument forms and recovery."""
    d, y, X = data()
    m = fit(d)
    ref = linear_reference(y, X, N, N, len(y))
    b, fig = m.fcast(out_of_sample=True, **OPTS)
    metadata(b, fig, 45, 55)
    intervals(b, ref)
    saved = snapshot(b)
    for args, kwargs in [((START, END), {}),
                         ((), {"startobs": START, "endobs": END})]:
        bb, fig = m.fcast(*args, **kwargs, **OPTS)
        metadata(bb, fig, 45, 55)
        intervals(bb, ref)
    rejects(m, (START, END), out_of_sample=True)
    bb, fig = m.fcast(out_of_sample=True, **OPTS)
    metadata(bb, fig, 45, 55)
    intervals(bb, ref)
    unchanged(saved)
    assert m.T == N


def F03():
    """Static, dynamic and automatic forecasts in a lagged-y OLS model."""
    d, y, X = data()
    m = fit(d, DYNAMIC_SPEC)
    Z = np.column_stack((X[1:, 0], y[:-1], X[1:, 1:]))
    beta, _, df, s2, vcv = ols(y[1:N], Z[:N-1])
    Zfc = Z[N-1:]
    static = Zfc @ beta
    dynamic = np.empty(H)
    prev = y[N-1]
    for i, t in enumerate(range(N, N+H)):
        dynamic[i] = beta[0] + beta[1] * prev + X[t, 1:] @ beta[2:]
        prev = dynamic[i]
    dyn_se = np.sqrt(s2 * np.cumsum(beta[1] ** (2*np.arange(H))))
    crit = gretl.critical("t", 0.025, df)
    saved = []
    for method, kwargs, ref in [
        ("static", {"static": True}, static),
        ("dynamic", {"dynamic": True}, dynamic),
        ("auto", {}, dynamic),
    ]:
        b, fig = m.fcast(START, END, **kwargs, **OPTS)
        metadata(b, fig, 45, 55, method=method)
        close(vec(b, "fcast", H), ref, method)
        se = vec(b, "fcse", H)
        if method == "static":
            static_se = np.sqrt(s2 + np.einsum("ij,jk,ik->i", Zfc, vcv, Zfc))
            close(se, static_se, method + " standard errors", rtol=1e-8)
        else:
            close(se, dyn_se, method + " standard errors")
        close(vec(b, "lower", H), ref - crit * se, method + " lower")
        close(vec(b, "upper", H), ref + crit * se, method + " upper")
        saved.append(snapshot(b))
        print(f"  {method}: OK")
    unchanged(*saved)
    assert m.T == 43


def F04():
    """Recursive OLS: expanding samples, static and dynamic models."""
    d, y, X = data()
    Z = np.column_stack((X[1:, 0], y[:-1], X[1:, 1:]))
    md = fit(d, DYNAMIC_SPEC)
    ms = fit(d)
    saved = []

    def reference(k, dynamic_model):
        out = np.empty(H)
        for i, t in enumerate(range(N, N+H)):
            origin = t-k
            if dynamic_model:
                beta = np.linalg.lstsq(Z[:origin], y[1:origin+1], rcond=None)[0]
                prev = y[origin]
                for s in range(origin+1, t+1):
                    prev = beta[0] + beta[1]*prev + X[s, 1:] @ beta[2:]
                out[i] = prev
            else:
                beta = np.linalg.lstsq(X[:origin+1], y[:origin+1], rcond=None)[0]
                out[i] = X[t] @ beta
        return out

    def check(b, fig, ref):
        metadata(b, fig, 45, 55, method="k-step", intervals=False)
        close(vec(b, "fcast", H), ref, "recursive forecast")

    for model, dynamic_model, name in [(md, True, "dynamic"), (ms, False, "static")]:
        for k in (1, 2, 3, 4):
            ref = reference(k, dynamic_model)
            b, fig = model.fcast(START, END, k, recursive=True, **OPTS)
            check(b, fig, ref)
            saved.append(snapshot(b, ("fcast", "eval_stats")))
            print(f"  {name}, k={k}: OK; max error = "
                  f"{np.max(np.abs(vec(b, 'fcast')-ref)):.3e}")
        ref = reference(4, dynamic_model)
        b, fig = model.fcast(startobs=START, endobs=END, steps_ahead=4,
                             recursive=True, **OPTS)
        check(b, fig, ref)
        b, fig = model.fcast(4, recursive=True, out_of_sample=True, **OPTS)
        check(b, fig, ref)
        vname = "rfcast_" + name
        b, fig = model.fcast(START, END, 4, vname, recursive=True, **OPTS)
        check(b, fig, ref)
        saved_series(d, vname, ref, N, N+H)

    for args, kwargs in [
        ((), {"recursive": True}), ((0,), {"recursive": True}),
        ((-1,), {"recursive": True}), ((1.5,), {"recursive": True}),
        ((), {"steps_ahead": 4}), ((4,), {"recursive": True, "static": True}),
        ((4,), {"recursive": True, "steps_ahead": 4}),
    ]:
        rejects(md, args, **kwargs)
    b, fig = md.fcast(4, recursive=True, out_of_sample=True, **OPTS)
    check(b, fig, reference(4, True))
    unchanged(*saved)
    assert md.T == 43 and ms.T == 44


def F05():
    """Exponentiation: bias-corrected points and quantile-preserving intervals."""
    d, y, X = data()
    m = fit(d)
    log_ref, se, log_lo, log_hi = linear_reference(y, X, N, N, len(y))
    _, u, _, s2, _ = ols(y[:N], X[:N])
    factors = {1: np.exp(s2/2), 2: np.mean(np.exp(u)), 3: 1.0}
    names = {1: "normal", 2: "smearing", 3: "none"}
    qlo, qhi = np.exp(log_lo), np.exp(log_hi)
    actual = np.exp(y[N:])
    b0, fig = m.fcast(out_of_sample=True, **OPTS)
    metadata(b0, fig, 45, 55)
    intervals(b0, (log_ref, se, log_lo, log_hi))
    saved = [snapshot(b0)]
    results = {}

    def check(b, fig, mode):
        # The forecast variable may be labelled differently after exponentiation.
        metadata(b, fig, 45, 55, transform="exponentiate", depvar=None)
        assert b["correction"] == names[mode], b["correction"]
        a0 = factors[mode]
        close(b["a0"], a0, "a0")
        pred = a0 * np.exp(log_ref)
        # Bias correction affects the point forecast only. Transform
        # the original log-scale interval endpoints monotonically.
        intervals(b, (pred, se, qlo, qhi))
        close(vec(b, "lower"), np.exp(vec(b0, "lower")),
              "exponentiated log lower bound")
        close(vec(b, "upper"), np.exp(vec(b0, "upper")),
              "exponentiated log upper bound")
        print(f"  {names[mode]}: a0={a0:.12f}; "
              f"lower/quantile={np.mean(vec(b, 'lower')/qlo):.12f}; "
              f"upper/quantile={np.mean(vec(b, 'upper')/qhi):.12f}")
        errors = actual - pred
        close(vec(b, "eval_stats")[:3],
              [errors.mean(), np.sqrt(np.mean(errors**2)), np.mean(np.abs(errors))],
              "ME, RMSE, MAE", rtol=1e-8, atol=1e-6)

    for mode in (1, 2, 3):
        b, fig = m.fcast(out_of_sample=True, exponentiate=mode, **OPTS)
        check(b, fig, mode)
        results[mode] = b
        saved.append(snapshot(b))
    b, fig = m.fcast(out_of_sample=True, exponentiate=True, **OPTS)
    # Native F05 on denmark.gdt selected the normal correction.
    check(b, fig, 1)
    for key in INTERVAL_KEYS:
        close(vec(b, key), vec(results[1], key), "automatic vs normal: " + key)
    saved.append(snapshot(b))
    # All correction modes must yield identical interval endpoints and
    # log-scale standard errors, although the point forecasts differ.
    for mode in (1, 2):
        for key in ("fcse", "lower", "upper"):
            close(vec(results[mode], key), vec(results[3], key),
                  f"{names[mode]} vs none: {key}")
        assert not np.allclose(vec(results[mode], "fcast"),
                               vec(results[3], "fcast"), rtol=RTOL, atol=ATOL)
    print("  correction-independent intervals: OK")
    b, fig = m.fcast("fc_level", out_of_sample=True, exponentiate=1, **OPTS)
    check(b, fig, 1)
    saved_series(d, "fc_level", factors[1]*np.exp(log_ref), N, N+H)
    for mode in (-1, 4):
        rejects(m, out_of_sample=True, exponentiate=mode)
    b, fig = m.fcast(out_of_sample=True, exponentiate=3, **OPTS)
    check(b, fig, 3)
    unchanged(*saved)
    assert m.T == N


CASES = {f.__name__: f for f in (F01, F02, F03, F04, F05)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cases", nargs="*", metavar="CASE", help="F01 ... F05; default: all")
    args = parser.parse_args()
    selected = args.cases or list(CASES)
    if any(case not in CASES for case in selected):
        parser.error("Unknown case; choose F01, F02, F03, F04 or F05")
    print("Python:", sys.version.split()[0])
    print("Module:", gretl.__file__)
    print("NumPy:", np.__version__)
    failed = []
    for case in selected:
        print(f"\n===== {case}: {CASES[case].__doc__} =====", flush=True)
        try:
            CASES[case]()
        except Exception:
            failed.append(case)
            traceback.print_exc()
            print(f"{case}: FAIL", flush=True)
        else:
            print(f"{case}: ALL OK", flush=True)
    print(f"\nSUMMARY: {len(selected)-len(failed)}/{len(selected)} PASS")
    if failed:
        print("FAILED:", ", ".join(failed))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
