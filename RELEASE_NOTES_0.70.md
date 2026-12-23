# gretl4py 0.70

Since 0.63, gretl4py has gained Matplotlib graphics, MPI support for compatible gretl function packages, and a revised forecasting interface. The official wheels include the plot translator, so you can create and export figures without installing gnuplot separately.

## Upgrading from 0.63

Check two places in existing scripts first.

- **Forecasts.** For both single-equation and multivariate models, `fcast()` returns a forecast bundle or, for outcome probabilities, a probability matrix. A plot request can also return a Matplotlib figure. Review how your code unpacks and uses the result.
- **Matrix indexing.** Selecting a single element with `A[i, j]` returns a scalar. Check any code that expects a matrix from this operation. Negative indices and slice bounds now follow Python conventions more closely.

If you build from source, use Meson and Ninja. The legacy `install.py` script has been removed. Native builds require libgretl ABI 57 or later.

## Graphics in Python

The bundled `gp-executor` translates plot commands into Matplotlib code. This works with plots from datasets, matrices, fitted models, statistical tests, hansl scripts, and supported contributed packages. You can customize the returned figure or save it directly.

```python
import gretl

gretl.set_plot_auto_show(False)
d = gretl.get_data("denmark.gdt", quiet=True)
fig = d.plot("LRY", time_series=True, with_lines=True)
fig.savefig("LRY.pdf", bbox_inches="tight")
```

The example disables automatic display for the rest of the session. Use `gretl.set_plot_auto_show(True)` to turn it back on. On Windows and macOS, direct plot translation requests QtAgg. PyQt5 5.15.10 has been tested on macOS Catalina; a compatible PySide6 binding can also be used on newer macOS releases.

Depending on the model, `Model.plot` provides fitted values, residuals, correlograms, periodograms, Q–Q plots, confidence ellipses, and leverage diagnostics. VAR and VECM plots include impulse responses, forecast error variance decompositions, inverse roots, and residuals. VECM users can also plot error-correction terms.

## Estimation and diagnostics

- OLS gains ANOVA output. OLS and WLS support bootstrap inference, and confidence intervals are available for supported models.
- VAR users can set the Cholesky ordering with `set_cholesky_order()`.
- `Model.corrgm()` exposes the corrected residual correlogram calculation.
- Fixes cover integer lag orders and powers in AR, GARCH, and MPOLS specifications, as well as option handling in statistical tests and calls to `bds()` and `difftest()`.

## Function packages and MPI

Compatible contributed packages can now use MPI. The official macOS universal2 wheels bundle a relocatable Open MPI runtime, including PRRTE and PMIx resources, so no separate Open MPI installation is required on Intel or Apple Silicon. Use `gretl.set_mpi_launcher()` to select the launcher if the default is unsuitable for your system.

Package calls preserve argument positions when optional arguments are omitted or passed as `None`. This matters when you supply a later argument by keyword and leave an earlier one unspecified. The revised manual explains how these cases map to gretl function parameters.

## Data handling and reliability

- Matrix fixes cover complex arithmetic, in-place powers, scalar division, and empty matrices. Conversion to NumPy and pandas handles data ownership and orientation more reliably.
- `Dataset.hflags()` and `Dataset.freq()` are now available. `genr()` can create gretl arrays from nested Python lists.
- Copying a bundle preserves the expressions behind lazily evaluated matrix and series members.
- Fixes address memory leaks in native objects, matrix calculations in package functions called without a dataset, and a path-handling error that could prevent R code from running.

## Documentation and examples

The revised PDF manual covers installation, estimation, forecasting, statistical tests, function packages, and graphics. Executable examples generate the manual’s figures and numerical tables. The demo collection separates stable examples from experimental ones and includes reproducible benchmarks against statsmodels and NumPy.

## Bundled software

All official gretl4py 0.70 wheels use the same libgretl source revision across platforms and architectures.

| Component | Source revision or release |
| --- | --- |
| libgretl | `7f441023f7256f0f1463361b7ea90e277fe80a7f` |
| gptranslate (`gp-executor`) | `0.20.0` |

For the full list of changes, see `changelog.txt`.
