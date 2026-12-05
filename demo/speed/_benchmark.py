"""Shared, optional benchmark infrastructure (not a regression test)."""

import argparse
import os
import platform
import statistics
import sys
import time
from pathlib import Path


DATA_DIR = Path(__file__).resolve().parent


def positive_int(value):
    n = int(value)
    if n < 1:
        raise argparse.ArgumentTypeError("expected a positive integer")
    return n


def parser(description, reps):
    p = argparse.ArgumentParser(description=description)
    p.add_argument("--reps", type=positive_int, default=reps)
    p.add_argument("--warmup", type=positive_int, default=1)
    p.add_argument("--threads", type=positive_int, default=1,
                   help="requested BLAS/OpenMP threads (default: 1)")
    return p


def configure(args):
    # Set thread limits before importing NumPy, statsmodels or gretl.
    for key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS",
                "BLIS_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
        os.environ[key] = str(args.threads)
    os.environ["OMP_DYNAMIC"] = "FALSE"
    os.environ["MKL_DYNAMIC"] = "FALSE"


def environment(args, gretl, np, statsmodels=None):
    # Do not silently benchmark the uninstalled source checkout.
    module = Path(gretl.__file__).resolve()
    checkout = DATA_DIR.parents[1] / "gretl"
    if module.is_relative_to(checkout):
        raise RuntimeError(f"Use installed gretl, not the source checkout: {module}")
    print(f"Platform: {platform.platform()} ({platform.machine()})")
    print(f"Python: {sys.version.split()[0]} ({sys.executable})")
    print(f"gretl4py: {gretl.version} ({module})")
    print(f"NumPy: {np.__version__}")
    if statsmodels is not None:
        print(f"statsmodels: {statsmodels.__version__}")
    print(f"Repetitions: {args.reps}; warm-up: {args.warmup}; "
          f"requested threads: {args.threads}")


def input_file(name, generator):
    path = DATA_DIR / name
    if not path.is_file():
        raise FileNotFoundError(f"Missing {path}; run gretlcli -b {generator} "
                                "from demo/speed first")
    return path


def bench(cases, args, validators=None):
    """Warm-up, then median/min/max over runs; rotate the starting case."""
    from threadpoolctl import threadpool_info, threadpool_limits

    validators = validators or {}
    names = list(cases)
    samples = {name: [] for name in names}
    results = {}
    failures = {name: 0 for name in names}

    def run(name, measured):
        # Release the previous result before timing; validate outside timing.
        results.pop(name, None)
        t = time.perf_counter()
        result = cases[name]()
        elapsed = time.perf_counter() - t
        ok = validators[name](result) if name in validators else True
        if not ok:
            failures[name] += 1
        results[name] = result
        if measured:
            samples[name].append(elapsed)

    with threadpool_limits(limits=args.threads, user_api="blas"):
        for i in range(args.warmup):
            for name in names:
                run(name, False)
        # Reapply limits after warm-up to include any newly loaded BLAS pools.
        with threadpool_limits(limits=args.threads, user_api="blas"):
            # Report actual limits for the runtimes threadpoolctl can identify.
            print("Detected thread pools after warm-up:")
            pools = threadpool_info()
            for pool in pools:
                print(f"  {pool.get('internal_api')}: {pool.get('num_threads')} threads; "
                      f"{pool.get('filepath')}")
            if not pools:
                print("  none detected")
            for i in range(args.reps):
                start = i % len(names)
                for name in names[start:] + names[:start]:
                    run(name, True)

    print(f"\n{'':32s}{'median':>12s}{'min':>12s}{'max':>12s}   (ms/call)")
    medians = {}
    for name in names:
        ts = samples[name]
        medians[name] = statistics.median(ts)
        print(f"{name:32s}{medians[name]*1e3:12.3f}"
              f"{min(ts)*1e3:12.3f}{max(ts)*1e3:12.3f}")
        if failures[name]:
            print(f"  WARNING: {failures[name]} non-converged fits (including warm-up)")
    return medians, results, failures


def ratios(medians, failures, baseline="gretl4py"):
    for name, median in medians.items():
        if name == baseline:
            continue
        if failures[baseline] or failures[name]:
            print(f"{baseline}/{name}: ratio withheld (non-converged fits)")
        else:
            print(f"{baseline}/{name}: {medians[baseline]/median:.3f}; "
                  f"speedup {median/medians[baseline]:.3f}x")


def validate_gretl(model):
    import numpy as np

    # fit() raises on a libgretl estimation error; estimated records success.
    # This is not a separate optimizer-convergence flag.
    if not model.estimated or not np.isfinite(model.coeff.to_numpy()).all():
        raise RuntimeError("gretl estimation failed or returned non-finite coefficients")
    if not np.isfinite(model.lnl):
        raise RuntimeError("Non-finite gretl log-likelihood")
    return True


def validate_statsmodels(model):
    import numpy as np

    if not np.isfinite(model.params).all() or not np.isfinite(model.llf):
        raise RuntimeError("Non-finite statsmodels estimation result")
    return bool(model.mle_retvals["converged"])


def compare_arima(data, y_name, orders, args, *, nc):
    import numpy as np
    import gretl
    from statsmodels.tsa.arima.model import ARIMA

    y = data.to_pandas()[y_name].to_numpy(dtype=float)
    if not np.isfinite(y).all():
        raise ValueError("ARIMA benchmark requires complete, finite data")
    print(f"Series: {y_name}; observations: {len(y)}; constant: {not nc}")
    for order in orders:
        print(f"\nARIMA{order}")
        # ARMA model via gretl and statsmodels: time model creation plus fit.
        # Use native exact ML in gretl and state-space ML in statsmodels.
        cases = {
            "gretl4py": lambda: gretl.arima(y_name, order=order, data=data,
                                            nc=nc, quiet=True).fit(),
            "statsmodels": lambda: ARIMA(y, order=order, trend="n" if nc else "c")
            .fit(method="statespace", method_kwargs={"maxiter": 500, "disp": False}),
        }
        medians, models, failures = bench(cases, args, {
            "gretl4py": validate_gretl, "statsmodels": validate_statsmodels,
        })
        g, s = models["gretl4py"], models["statsmodels"]
        gc = g.coeff.to_numpy().ravel()
        # Drop sigma2; order is constant (if used), AR, then MA in both.
        # Check the statsmodels names and dimensions before comparing.
        p, _, q = order
        expected = ([] if nc else ["const"]) + [f"ar.L{i}" for i in range(1, p+1)]
        expected += [f"ma.L{i}" for i in range(1, q+1)]
        names = list(s.param_names)
        if [n for n in names if n != "sigma2"] != expected or len(gc) != len(expected):
            raise RuntimeError(f"Unexpected coefficient layout: {g.parnames}, {names}")
        sp = np.asarray(s.params)[[i for i, n in enumerate(names) if n != "sigma2"]]
        print("gretl params:", dict(zip(g.parnames, gc)))
        print("statsmodels :", dict(zip(expected, sp)))
        print(f"max |coef diff|: {np.max(np.abs(gc-sp)):.6g}")
        print(f"gretl lnl: {g.lnl:.10g}; statsmodels llf: {s.llf:.10g}; "
              f"difference: {g.lnl-s.llf:.6g}")
        print("statsmodels converged (last fit):", s.mle_retvals["converged"])
        print("gretl estimated (last fit):", g.estimated)
        # Distinct likelihood initialization/optimizers may give different estimates.
        # These differences are diagnostics, not numerical regression assertions.
        ratios(medians, failures)
