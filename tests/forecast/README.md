# gretl4py — forecast regression suite (F01–F12)

Run against the official libgretl upstream including the forecast fixes
(among them `e64cc42` and `91557d`), and the installed gretl4py build with
the finalized F11 argument guards. Do not apply the experimental patches again.

## Run

The Python cases are also collected by the repository's existing pytest
suite (`tests/test_forecast.py`). From the repository root:

```sh
python -m pytest tests/test_forecast.py -v
```

Pytest reuses the runner below, not a separate copy of the numerical tests.
It checks that the child resolves the same installed package as the parent.
Standalone Python runs reject a gretl import from the source checkout.
Native failures retain the decimal exit code and, for common Windows
NTSTATUS values, the hexadecimal code and symbolic name. F11/F12 nested
Windows exceptions reported by faulthandler are also identified.


From this directory, using the Python interpreter into which gretl4py was
installed:

```sh
python run_hansl.py
python run_python.py
```

Or run both in one command:

```sh
python run_regression.py
```

The runners use only the standard library. The Python tests additionally
require installed gretl4py, NumPy, Matplotlib and the plotting runtime used
by the installed package. F10 and F12 require a working Matplotlib backend;
run these in a suitable graphical session, especially on Windows and macOS.
The runners do not force a backend or substitute another gp-executor.

Native CLI not on PATH? Use `--gretlcli /absolute/path/to/gretlcli` (or the
path to `gretlcli.exe` on Windows). Run the native and Python suites against
matching libgretl revisions: the CLI and the Python extension may use
separate library installations. The logs show the actual Python module path
and the plotting tests report the bundled executor path.

Examples:

```sh
python run_hansl.py --cases F09 F09b F09c
python run_python.py --cases F11 F11_output
python run_python.py --cases F12 --reps 2000
python run_regression.py --suite python --logs ./logs/linux-final
```

`--logs` must specify a new directory. Without it, each run creates its own
timestamped log directory. The default stress test has 250 iterations.
The default outer timeout is 3600 seconds per script; F11 and F12 also
retain their own child-process timeouts. All selected scripts run even if a
previous script fails. Every script gets its own working directory. The
runner clears `PYTHONPATH` to avoid imports from a source checkout, clears
`PYTHONOPTIMIZE` to keep assertions enabled, and requests English output
for the print checks. It does not alter installed datasets or install any
executables. Make sure the interpreter can import the installed package
without `PYTHONPATH`.

## Coverage

| Script | Hansl | Python | Focus |
|---|---|---|---|
| F01_F05 | yes | yes | OLS, ranges, dynamic forecasts, recursive k-step, exponentiation and corrected intervals |
| F06 | yes | yes | Integrated forecasts |
| F07 | yes | yes | Ordered/multinomial probabilities |
| F08 | yes | yes | VAR and VECM |
| F09 | yes | yes | SUR point forecasts, mixed auto forecasts |
| F09b | yes | yes | Independent SUR standard errors and intervals |
| F09c | yes | yes | Klein model, reduced-form covariance recursion and identity variances |
| F10 | — | yes | Plot data and prediction intervals; bundled executor only |
| F11 | yes | yes | Native option rejection, Python argument contract and recovery |
| F11_output | included in F11 | yes | Actual output of default, stats-only, no-stats, quiet |
| F12 | — | yes | Bundle/matrix/view/figure ownership and bounded stress |

Expected summary: **8/8** native scripts, **11/11** Python scripts, or
**19/19** combined. These counts refer to scripts, not individual assertions.
A run passes only with a zero exit status, required success markers and no
explicit FAIL markers. The new F11 output tests additionally count forecast
rows and evaluation-statistics sections for each of OLS, VAR, VECM and SUR.
The checks require English output and the standard quarterly observation
labels. They verify the presence/absence of tables and statistics, not
identity of every printed statistic across different print modes. See the
individual logs if localization or formatting changes cause a discrepancy.

## Finalization changes

- F01–F05 use the updated quantile-preserving interval reference.
- F06 uses the corrected loop index and `open --preserve` to retain counters.
- F07 uses the fixed version, with the counters initialized after `open`.
- F08–F09c and F12 retain their original numerical checks and tolerances.
- F10 retains the same plot tests; its obsolete comment about pending system
  variance patches is updated.
- F11 retains the original diagnostic cases as mandatory checks, adds
  system-option rejection to VAR, VECM and SUR groups, and explicitly checks
  that `True` is equivalent to observation 1. Fitted-model probes now check
  recovery and dataset identity. `--skip-probes` is not a full pass.
- The new native F11 and Python F11_output check output-control regression
  and numerical invariance for all four modes. The native script alone
  checks numerical invariance; use the runner to check actual printed output.

No numerical tolerances were relaxed. Unresolved policy questions about
other option combinations are intentionally not promoted into mandatory
checks. F12 does not establish absence of memory leaks; that would require
separate profiling.

## Historical validation of the original standalone package

Python syntax compilation passed for all included scripts. The runner's
success/failure handling and output checker were exercised with synthetic
logs and a mock CLI. No real gretlcli or gretl4py runtime was available in the
packaging environment, so this consolidated package, including the new F11
checks, still requires execution on the target installations. Earlier
individual test results are not a substitute for this final regression run.

The complete standalone campaign subsequently passed on Linux and Windows
AMD64, including F11 after the model-state guard fix. The integration
adds pytest adapters and runner diagnostics; it does not change the 19
original test scripts. Re-run the integrated tests on target platforms.
