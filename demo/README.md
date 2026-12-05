# gretl4py examples

The examples are organized by API maturity and purpose. They are separate
from the automated regression suite in `../tests/`.

| Directory | Contents |
| --- | --- |
| `stable/` | Examples of the stable API, including forecasting (`fcast`), matrix and bundle operations, datasets, estimators, plotting, packages and MPI. |
| `unstable/` | Examples of experimental model interfaces: simultaneous equation systems (`klein.py`) and nonlinear estimation (`nl_models.py`: NLS, MLE and GMM). |
| `speed/` | Optional benchmarks; execution times are not regression criteria. |
| `data/` | Local fixtures not supplied with gretl4py: `data9-7.csv` and `tdisagg.gdt`. |
| `functions/` | Example gretl function packages, including the MPI test package. |
| `diagnostics/` | Manually run diagnostics, not automatically collected by pytest. |

## Running examples

Build and install gretl4py using the project's Meson-based build or install an
appropriate wheel. No Makefile or separate build system is needed for these
Python examples. Run from `demo/` (not the repository root) so that Python
uses the installed `gretl` package instead of the source checkout:

```sh
python -c "import gretl; print(gretl.__file__)"
python stable/module_related_tools.py
python stable/data_management.py
python stable/estimators.py
python stable/forecast.py
```

On Windows, use `py` in place of `python` if appropriate. Local example data
and the MPI package are located relative to the script, rather than the
current working directory. Standard datasets are loaded directly from the installed
`gretl` package rather than duplicated in `demo/`. Do not copy native binaries or `gp-executor` into this tree;
use the executor bundled with the installed package.

`stable/forecast.py` covers ordinary, recursive, out-of-sample, exponentiated
and integrated forecasts, ARIMA, VAR/VECM and categorical probabilities.
Plotting examples open Matplotlib windows; close them to finish the example.

Some examples have additional requirements:

- `stable/packages.py`: install the `criteria`, `BMA`, `StrucTiSM` and `extra`
  packages into the installed gretl runtime first. The BMA example uses
  100,000 replications and can take longer than the other examples.
- `stable/GFE.py`: installs GFE if it is missing, so may require Internet
  access and write permission to the package directory.
- `stable/mpi.py`: requires a working MPI launcher. Running it explicitly
  installs `functions/mpitestpack.gfn` into the installed runtime.
- `stable/tdisagg.py`: uses the local `data/tdisagg.gdt` fixture.
- The matrix and data-management examples may require NumPy and pandas.

The `stable` label describes API maturity, not whether an example is a
self-contained, fast, unattended test. In particular, package and MPI examples
have optional prerequisites. The `unstable` label does not mean that every
operation in the example is experimental: system forecasts themselves are
part of the verified forecast API.

## Benchmarks

From `demo/speed/`, generate the benchmark data with an installed native
`gretlcli` and then run the corresponding Python benchmark. These scripts
may require statsmodels and pandas.

```sh
cd speed
gretlcli -b genarma22_test.inp
python arma_speed.py
gretlcli -b genprobit_test.inp
python probit_speed.py
python gretlmatrix_vs_numpy.py
```

The generated CSV and formula files are written in `speed/` when the above
commands are used. They can be removed manually when no longer needed.

## Regression and diagnostic tests

Run the automated API and forecast tests from the repository's `tests/`
directory, using the installed package:

```sh
cd ../tests
python -m pytest -v
```

The independent native forecasting campaign is available via
`python forecast/run_hansl.py` from `tests/` (use `--gretlcli` to select the
appropriate native executable). See `../tests/README.md` and
`../tests/forecast/README.md` for the regression suite.

The manual dataset plot-option diagnostic is kept separately from the pytest
and package-plot campaigns. From `demo/`:

```sh
python diagnostics/plot_options.py
python diagnostics/plot_options.py --output-dir plot_diagnostics
```

It checks returned figure types, saves PNGs for visual inspection and retains
failed gnuplot scripts where possible. It does not assert visual correctness.
Without `--output-dir`, it creates a fresh temporary output directory and
prints its location. It uses the installed gretl runtime and its configured
plotting backend, with automatic display disabled during the diagnostic.

Developer-specific scratch files may coexist in `demo/`; they are not part
of the documented examples or the automated regression suite.
