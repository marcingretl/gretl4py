# Performance benchmarks

Optional benchmarks, separate from the regression tests. No timing threshold
is used as a correctness criterion. Build and install gretl4py with Meson or
install the wheel before running these scripts. Use the installed package,
not the source checkout. No separate Makefile is needed.

## Files

| Script | Comparison |
| --- | --- |
| `arma_speed.py` | ARMA(2,2) and ARMA(4,4), seeded synthetic series (1024 observations) |
| `arima_speed_bjg.py` | ARIMA(1,1,1) and ARIMA(2,1,2), log airline passengers (bundled `bjg.gdt`) |
| `probit_speed.py` | gretl4py formula vs statsmodels formula and arrays (4096 observations, 24 regressors plus intercept) |
| `gretlmatrix_vs_numpy.py` | Dense double-precision matrix multiplication, identical seeded Fortran-order inputs |
| `genarma22_test.inp`, `genprobit_test.inp` | Reproducible hansl generators of the synthetic inputs |
| `_benchmark.py` | Shared timing, diagnostics and comparison helpers |

## Running

Install the optional benchmark dependencies in the same Python environment:

```sh
python -m pip install numpy pandas statsmodels threadpoolctl
```

From `demo/speed/`, with a suitable native `gretlcli` on PATH:

```sh
gretlcli -b genarma22_test.inp
gretlcli -b genprobit_test.inp
python arma_speed.py
python arima_speed_bjg.py
python probit_speed.py
python gretlmatrix_vs_numpy.py
```

Use `py` in place of `python` on Windows if appropriate. The native CLI is
needed only to regenerate inputs. The generators retain their original seeds
and specifications. The generated `large_arma22.csv`, `large_probit.csv` and
`prob_frml.txt` are intentionally not versioned. Python scripts locate them
relative to their own directory. The other benchmarks need no generated data.

For a quick smoke test or a longer run:

```sh
python arma_speed.py --reps 1
python arima_speed_bjg.py --reps 1
python probit_speed.py --reps 1
python gretlmatrix_vs_numpy.py --size 64 --reps 2
python gretlmatrix_vs_numpy.py --size 750 --reps 1000 --threads 1
```

All scripts accept `--reps`, `--warmup` and `--threads` (positive integers).
Default repetitions: 10 for synthetic ARMA, 20 for airline ARIMA and probit,
100 for matrix multiplication. The earlier matrix benchmark's 1000 calls
remain available via `--reps 1000`. Matrix inputs also accept `--size` and
`--seed`. Default warm-up and requested thread count are both 1.

## Methodology and interpretation

- Time wall-clock construction plus estimation, or multiplication plus result
  allocation, using `time.perf_counter()`. Data loading, input preparation,
  validation and formatting are outside the measured calls. Model-result
  construction and each library's own internal bookkeeping remain included.
- Warm up each case, then interleave measured runs, rotating the starting case.
  Report median, minimum and maximum in milliseconds per call. Ratios are
  gretl4py time divided by comparator time; the inverse is the speedup.
- Set thread-related environment variables before importing numerical libraries.
  `threadpoolctl` additionally limits recognized BLAS pools and reports detected
  libraries and actual thread counts after warm-up. Not all BLAS/OpenMP runtimes
  (e.g. statically linked or unrecognized ones) can be detected or controlled.
  These are requested limits, not proof of identical threading. Record the
  runtime configuration, hardware and toolchain before publishing timings.
- Successful gretl fits must have `estimated=True` and finite coefficients and
  log-likelihood. This is not an independent optimizer-convergence indicator.
  Statsmodels' own convergence flag is checked on every run, including warm-up;
  ratios are withheld for a comparator if any of its fits did not converge.
  ARIMA may be particularly sensitive to starting values and over-specification.
- ARIMA uses native exact ML in gretl and state-space ML in statsmodels with
  up to 500 iterations. Constant/mean for d=0 and no drift for d=1 are explicit.
  Compare coefficient and likelihood differences but do not assert identical
  estimates: initialization, stationarity/invertibility constraints, covariance
  estimators and optimizer defaults can differ. These timings are comparisons
  of the public APIs, not isolated equal-algorithm solver timings.
- Probit uses the same observations and explicitly aligns the intercept and
  regressors. Check coefficients (rtol 1e-5, atol 1e-6) and log-likelihood
  difference per observation (1e-6). Non-converged fits do not qualify for
  a timing ratio. Formula processing is included in formula timings; the
  preconstructed statsmodels array input is an additional comparison.
- Matrix multiplication checks identical input values and the resulting
  products (rtol/atol 1e-10). Input conversion is outside the measured section.
  Native BLAS, allocator and wrapper overhead may differ.

Keep raw logs from the same machine and build when comparing versions.
Do not treat these measurements as a universal performance ranking or as
part of the standard pytest suite.
