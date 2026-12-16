```text
                _   _   ___
               | | | | /   |
  __ _ _ __ ___| |_| |/ /| |_ __  _   _
 / _` | '__/ _ \ __| / /_| | '_ \| | | |
| (_| | | |  __/ |_| \___  | |_) | |_| |
 \__, |_|  \___|\__|_|   |_/ .__/ \__, |
  __/ |                    | |     __/ |
 |___/                     |_|    |___/
```

# gretl4py: Python Bindings for gretl

Python bindings for the [gretl](https://gretl.sourceforge.net/) econometrics library.

gretl4py provides a Python interface to **libgretl**, the numerical and econometric engine underlying gretl. It brings gretl's econometric functionality, numerical routines, and data-handling capabilities into Python while providing Python-oriented interfaces for matrices, datasets, models, bundles, and other gretl objects.

gretl4py is not a separate econometrics library. It is a bridge between Python and `libgretl`: estimation and many numerical operations are performed by the mature gretl engine, while Python provides the programming environment and ecosystem around it.

The overall architecture is:

```text
+------------------+      +----------------------+      +------------------+
|      Python      | <--> |       gretl4py       | <--> |     libgretl     |
+------------------+      +----------------------+      +------------------+
|                         |                             |
| User writes             | C++ bindings via            | C API for data,
| Python code             | pybind11                    | econometrics,
|                         |                             | models, matrices,
| Python objects          | Conversion between          | bundles, function
| (NumPy, pandas,         | Python and libgretl         | packages, etc.
| lists, dicts, etc.)     | types and objects           |
|                         |                             |
```

> **Supported Python versions:** 3.12, 3.13, and 3.14.
>
> **Windows users:** gretl4py requires the appropriate Microsoft Visual C++ 2022
> Redistributable (v14.x). See Microsoft's
> [latest supported Visual C++ Redistributable downloads](https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist).
> On Windows x86-64 (AMD64), MPI functionality additionally requires
> [Microsoft MPI (MS-MPI)](https://learn.microsoft.com/en-us/message-passing-interface/microsoft-mpi),
> installed separately. MS-MPI is not required for ordinary, non-MPI use of gretl4py.

---

## Highlights

gretl4py provides:

- Native econometric estimation, including OLS, weighted and least-absolute-deviation regression, IV/2SLS, quantile regression, and various limited-dependent-variable models. General nonlinear least-squares, maximum-likelihood, GMM and system interfaces are preliminary.
- Time-series and multivariate methods, including AR/ARIMA, GARCH, VAR and VECM models, and related tests.
- Panel-data methods, including dynamic-panel and instrumental-variable estimators.
- Mixed-frequency modelling, including MIDAS regression.
- Econometric tests, covering unit roots, cointegration, heteroskedasticity, autocorrelation, specification, parameter restrictions, structural stability, and other commonly used procedures.
- Native gretl matrices and datasets, exposed as Python objects with Python-friendly indexing and conversion facilities.
- Bundles and other gretl objects, allowing Python code to interact directly with objects used by `libgretl`.
- NumPy and pandas interoperability, including conversion to NumPy arrays and pandas DataFrames and, where appropriate, zero-copy views of matrix data.
- gretl's hansl language, allowing Python programs to execute hansl code and exchange user-defined variables with `libgretl`.
- [gretl function packages](https://packages.gretlconference.org/), making specialized methods, including Bayesian model averaging, structural VARs, regularized regression and machine learning, directly usable from Python.
- MPI-based computations through compatible function packages and native gretl runtimes, without requiring mpi4py.
- Matplotlib figures from native gretl plots, including model diagnostics and impulse responses, through [gptranslate](https://github.com/marcingretl/gptranslate).

The package is designed to allow users to combine the econometric functionality of gretl with the broader Python ecosystem, including NumPy, pandas, matplotlib, and other scientific and statistical libraries.

---

## Installation

For normal use, installing a pre-built gretl4py package is recommended.

### PyPI

Use the Python interpreter in which gretl4py will run, preferably in a virtual
environment:

```bash
python -m pip install --only-binary=gretl4py gretl4py
```

Use `python3` on GNU/Linux or macOS, or `python.exe` on Windows, where appropriate.
The binary package does not require a separate installation of the gretl desktop
application. Supported Python versions are 3.12–3.14; choose a wheel matching
the interpreter, operating system and architecture.

The declared Python dependencies are NumPy >= 1.22, pandas >= 2.3, and
Matplotlib >= 3.7. The platform-specific dependencies are PySide6 >= 6.7 on
Windows and PyQt5 >= 5.15.10 on macOS (QtAgg). Linux uses the configured
Matplotlib backend. pip selects versions compatible with the Python interpreter.
`tabulate` is optional and is used by `gretl.modeltab()`.

### Conda

Where a compatible build is available, install into the intended Conda environment:

```bash
conda install -c marcin_gretlconference.org gretl4py
```

### Development snapshots

Pre-built development snapshots are available from the
[gretl4py snapshots area](https://sourceforge.net/projects/gretl/files/gretl4py/snapshots/).

Download the wheel matching the Python version, operating system and architecture,
then install it with the intended interpreter:

```bash
python -m pip install "path/to/downloaded-wheel.whl"
```

Use a virtual environment where the system Python installation is managed by the
operating system or Python distribution. Do not use `--user` in a standard virtual
environment.

### Verifying the installation

From outside the source checkout:

```bash
python -c "import gretl; print(gretl.__file__); gretl.about(1)"
```

Check that the imported module and reported runtime paths refer to the intended
installation. The bundled plotting translator (`gp-executor`) is initialized
on import; a separate gnuplot installation is not needed for supported plot
specifications. A successful import
alone does not verify all native plugins, graphical backends or MPI support.

For platform-specific requirements and distributions, see the
[gretl4py project page](https://gretl.sourceforge.net/gretl4py.html).

---

## A quick example

A typical gretl4py workflow consists of loading a dataset, estimating a model, and working with the resulting Python object:

```python
import gretl

data = gretl.get_data("denmark.gdt", quiet=True)
model = gretl.ols(["LRM", "const", "LRY", "IBO", "IDE"],
                  data=data, quiet=True).fit()

print(model)
```

The model estimates a money-demand equation using the Danish dataset distributed
with gretl. The list specifies the dependent variable followed by the regressors;
`const` denotes the intercept. Python lists of series names or IDs are preferred
where supported. Estimators may also accept formula strings or native gretl
specifications. Passing `data=` explicitly avoids dependence on the default dataset.

---

## Working with datasets

gretl datasets are represented by the `gretl.Dataset` class. Datasets can be loaded
from a number of formats supported by gretl, including:

- `.gdt`
- `.gdtb`
- `.csv`
- `.dta`
- `.wf1`
- `.xls`
- `.xlsx`
- `.ods`

For example:

```python
import importlib.resources as resources
import gretl

data_dir = resources.files("gretl").joinpath("data")
data = gretl.get_data(str(data_dir.joinpath("bjg.gdt")))

print(data)
```

Datasets can be manipulated directly from Python, including adding and transforming
series, working with lists, and passing datasets to estimators.

gretl4py also provides conversion to pandas:

```python
df = data.to_pandas()
```

---

## Matrices

The `gretl.Matrix` class provides a Python interface to gretl's native matrix objects.

Matrices support:

- Python-style indexing and slicing;
- real and complex matrix arithmetic, including element-wise operations and
  matrix multiplication with `@`;
- row and column names;
- conversion to NumPy;
- conversion to pandas;
- zero-copy NumPy views where appropriate.

For example:

```python
import gretl

m = gretl.Matrix.ones(3, 3)
m[0, 0] = 10

print(m)
```

NumPy interoperability is available both through copying and through zero-copy views:

```python
a = m.to_numpy()       # independent NumPy array
v = m.numpy_view       # view of the underlying gretl matrix
```

A pandas representation is also available:

```python
df = m.to_pandas()
```

The distinction between copies and views is important when modifying data; see the
documentation for details.

---

## Estimation

gretl4py exposes a range of gretl estimators through Python. Estimator functions return
model objects; estimation is performed by calling `.fit()`. Depending on the model,
the available estimators include:

- OLS and weighted least squares
- AR and ARIMA
- GARCH-type models
- IV / 2SLS
- LAD and quantile regression
- logit, probit, tobit and related limited-dependent-variable models
- count and duration models
- sample-selection models
- panel-data estimators
- dynamic-panel estimators
- MIDAS regression
- VAR and VECM
- general nonlinear least squares, maximum likelihood, GMM and system estimation
  (preliminary interfaces)

Additional methods, such as structural VARs (`SVAR`) and regularized regression
(`regls`, including LASSO, Ridge and Elastic Net), are available through gretl
function packages rather than native estimator factories. See the Function
packages section below. The preliminary general estimation interfaces (`nls()`,
`mle()`, `gmm()` and `system()`) are distinct from specialized estimators such as
MIDAS and dynamic-panel GMM.

The resulting objects are instances of gretl4py model classes and provide access to
estimation results, coefficients, covariance matrices, residuals, fitted values,
forecasts, tests, and other model-specific information.

For example:

```python
import gretl

data = gretl.get_data("denmark.gdt", quiet=True)
model = gretl.ols(["LRM", "const", "LRY", "IBO", "IDE"],
                  data=data, quiet=True).fit()

print(model.coeff)
print(model.vcv)
```

The available methods depend on the particular model class. For example, VAR and VECM
models provide functionality specific to multivariate time-series analysis,
including impulse-response analysis.

### Forecasting

For supported models, `model.fcast()` returns a pair containing the forecast
results and an optional Matplotlib Figure. The usual numerical result is a
`gretl.Bundle`, with the forecast matrix under `"fcast"` and standard errors,
interval bounds and other metadata when available. For ordered or multinomial
response models, `all_probs=True` returns a matrix of outcome probabilities
instead. See the manual for model-specific options and restrictions.

---

## Econometric tests

Many of gretl's statistical and econometric tests are available directly from Python.
These include tests for, among other things:

- unit roots and stationarity;
- cointegration;
- autocorrelation;
- heteroskedasticity;
- normality;
- structural stability;
- parameter restrictions;
- specification;
- omitted variables;
- functional form;
- multicollinearity;
- panel-data dependence and specification.

Tests may operate either on a dataset or on a fitted model, depending on the
particular procedure. Use the dedicated test methods documented in the manual;
the older generic `test()` interfaces are deprecated.

---

## Plotting

gretl4py translates the gnuplot scripts produced by libgretl into Matplotlib
code using its bundled `gp-executor`. Supported plotting methods return a
`matplotlib.figure.Figure` that can be customized, displayed or exported.
Interactive display depends on the Matplotlib backend and its GUI event loop.

For example, the following script generates a joint 95% confidence ellipse and
exports it as PDF and SVG. On Linux, select the `Agg` backend before importing
gretl for a non-interactive workflow.

```python
import gretl
import matplotlib.pyplot as plt

data = gretl.get_data("denmark.gdt", quiet=True)
model = gretl.ols(["LRM", "const", "LRY", "IBO", "IDE"],
                  data=data, quiet=True).fit()

previous = gretl.get_plot_auto_show()
gretl.set_plot_auto_show(False)
try:
    fig = model.plot.confidence_ellipse("LRY", "IBO", alpha=0.05)
    try:
        fig.savefig("confidence_ellipse.pdf", bbox_inches="tight")
        fig.savefig("confidence_ellipse.svg", bbox_inches="tight")
    finally:
        plt.close(fig)
finally:
    gretl.set_plot_auto_show(previous)
```

Automatic figure display and the printing of estimation results are independent.
For interactive use, select an appropriate backend and allow its event loop to
run (for example, with `plt.show()`). Existing gnuplot scripts can also be
rendered with `gretl.run_gnuplot()`; not every gnuplot feature is supported.
The manual contains examples of dataset, matrix, model and package plots.

---

## Function packages

One of gretl's distinctive features is its **function-package system**. Function
packages extend gretl by providing additional functionality implemented in hansl,
gretl's scripting language.

gretl4py provides a bridge to this ecosystem: **functions defined in gretl function
packages can be loaded and used as Python functions**. This means that the Python
interface is not limited to functionality implemented directly in the gretl4py
bindings. A gretl function package can effectively extend the Python API.

### Loading a package

A package is loaded with `gretl.include()`:

```python
import gretl

gretl.pkg("install", "BMA")
bma = gretl.include("BMA")
```

The returned package object can be inspected, for example:

```python
bma.show_functions()
```

After a package has been included, its functions are available through the `gretl`
module. For example:

```python
import gretl

# BMA must already be installed (see above).
bma = gretl.include("BMA")

data = gretl.get_data("FLS_41t72.gdt", frompkg="BMA")

opt = gretl.Bundle()
opt["Nrep"] = 1000  # illustrative run, not a substantive empirical analysis
opt["model_prior"] = "binomial"
opt["Nrank"] = 5

result = gretl.BMA(
    Y="GDP_growth",
    X_list=list(range(2, 14)),
    data=data,
    quiet=True,
    Options=opt
)

gretl.BMA_Print(result, data=data)
```

The same dataset is supplied to estimation and reporting: the result bundle may
contain series IDs that must be resolved against the original dataset. The `data=`
keyword selects the dataset for the current call without changing the default.
The wrapper also accepts `quiet=True` or `silent=True` to suppress printing of
captured native output; these options do not by themselves disable plotting.

Here `list(range(2, 14))` supplies series IDs 2 through 13 directly.
For new Python code, prefer Python lists of series names or IDs where
the API accepts them; named hansl lists and formula strings remain
useful for interoperability and specialized specifications.

The important point is that `BMA()` and `BMA_Print()` are functions supplied by the
gretl function package rather than native gretl4py bindings.

### Package functions and gretl objects

Package functions can exchange gretl4py objects with the underlying hansl code. For
example, a package function can receive a `gretl.Matrix`, a NumPy view, a `gretl.Bundle`,
a dataset, or other supported gretl objects.

For example, the `extra` package can be used with both a gretl matrix and its NumPy
view:

```python
import gretl

extra = gretl.include("extra")

m = gretl.Matrix(4, 1, "normal")

print(gretl.combinations(m, 1))
print(gretl.combinations(m.numpy_view, 1))
```

This allows package functions to participate naturally in Python workflows while
retaining the functionality implemented in the original hansl package.

### Virtual bundle members

Bundles can also contain virtual matrices and series defined by hansl
expressions. These are evaluated on retrieval rather than stored as numerical
results:

```python
import gretl

b = gretl.Bundle(X=gretl.Matrix([[1, 2], [3, 4], [5, 6]]),
                 XX="virtual_matrix:X'X")
print(b["XX"])
```

Changing `b["X"]` changes the result of subsequent evaluations of `b["XX"]`.
Previously retrieved results remain independent. Direct dependencies on other
virtual members and expressions requiring an external dataset are not supported.

### Packages demonstrated by gretl4py

Examples in the repository illustrate packages such as:

| Package | Main functionality |
|---|---|
| `BACE` | Bayesian Averaging of Classical Estimates |
| `BayTool` | Bayesian regression methods |
| `BMA` | Bayesian Model Averaging |
| `BVAR` | Bayesian VAR models |
| `criteria` | Model-selection criteria |
| `gig` | GARCH models |
| `ParMA` | Parallel Bayesian Model Averaging |
| `SVAR` | Structural VAR models |
| `TVC` | Time-varying coefficient models |

The corresponding examples are located in:

```text
gretl/examples/packages/
```

The repository also contains a combined package demonstration in:

```text
demo/stable/packages.py
```

These examples are intended to show not only how a package is loaded, but also how
package functions interact with native gretl4py objects.

### Package ecosystem

The gretl function-package ecosystem is considerably larger than the examples
included with gretl4py. It contains official gretl add-ons as well as a large
collection of contributed packages covering, among other areas:

- Bayesian methods and model averaging;
- unit-root, stationarity and structural-break tests;
- cointegration and long-run analysis;
- univariate time-series models;
- VAR, SVAR and factor models;
- volatility and financial econometrics;
- panel-data models;
- discrete and limited-dependent-variable models;
- hypothesis testing and diagnostics;
- estimation and regression tools;
- forecasting and prediction;
- machine learning and nonparametric methods;
- spatial econometrics;
- graphics and visualization;
- data access and management;
- programming utilities and GUI tools.

The package mechanism is therefore an important part of the overall gretl4py
architecture: it allows the Python interface to benefit from the existing and
continuously growing gretl function-package ecosystem without requiring every
package to be reimplemented as a separate Python extension.

---

## NumPy and pandas interoperability

gretl4py is intended to work naturally with the Python scientific-computing ecosystem.

For matrices, the following interfaces are provided:

```python
numpy_array = matrix.to_numpy()
numpy_view = matrix.numpy_view

dataframe = matrix.to_pandas()
dataframe_view = matrix.to_pandas(view=True)  # or matrix.pandas_view
```

`to_numpy()` and `to_pandas()` (with its default `view=False`) create independent
copies. In contrast, `numpy_view` exposes the underlying matrix storage directly
without copying. The pandas view interface uses a NumPy view when possible, but
pandas does not guarantee that subsequent operations or assignments will retain
shared storage. Consult the manual for ownership and lifetime considerations.

Datasets can be converted to pandas DataFrames with:

```python
dataframe = dataset.to_pandas()
```

This makes it possible to use gretl for estimation while using NumPy, pandas,
matplotlib, or other Python packages for subsequent processing and visualization.

---

## Interoperability with hansl

gretl4py also provides an additional interoperability layer with hansl, gretl's
scripting language.

Python code can execute hansl code directly:

```python
import gretl

gretl.run_hansl("""
function void foo (void)
    print "Hello from hansl"
end function

foo()
""")
```

An existing hansl script can be executed with:

```python
gretl.run_script("my_script.inp")
```

This functionality is particularly useful for testing existing hansl code, accessing
functionality implemented in gretl function packages, and using parts of gretl that
are naturally expressed in hansl.

### User-defined variables

gretl4py can also exchange user-defined variables with `libgretl`.

For example, a matrix created in Python can be placed in the gretl namespace:

```python
import gretl

m = gretl.Matrix.ones(2, 2)

gretl.genr(name="mat", value=m)
gretl.run_hansl("mat = mat .* 2")

m = gretl.get_uservar("mat")
```

These variables live in the `libgretl` namespace rather than in Python's namespace.
`genr(name=..., value=...)` copies a native matrix into that namespace;
`get_uservar()` transfers the named object out of it and removes the name.
The script executor maintains its own dataset across calls, independently of
Python `Dataset` objects. For details of shared execution state and ownership,
see the manual.

> **Important:** hansl execution and user-defined-variable interoperability are
> supplementary features of gretl4py. They are provided primarily to facilitate
> interoperability with existing gretl/hansl code and should not be regarded as the
> primary programming interface of the package. For new Python applications, the
> native gretl4py API is generally preferable.

---

## Examples and demonstrations

The source repository contains a growing collection of examples and demonstrations.

### Estimator examples

Estimator examples are located in:

```text
gretl/examples/estimators/
```

They provide small, self-contained examples of individual estimators. For example:

```python
import gretl.examples.estimators.ols

gretl.examples.estimators.ols.run_example()
```

The source of an example can also be inspected directly from Python:

```python
import inspect
import gretl.examples.estimators.ols

print(inspect.getsource(
    gretl.examples.estimators.ols.run_example
))
```

### Package examples

Examples demonstrating gretl function packages are located in:

```text
gretl/examples/packages/
```

They provide focused examples of loading and using individual packages.

### Feature demonstrations

More extensive demonstrations are located in:

```text
demo/
```

These cover not only estimation, but also data handling, matrices, bundles,
user-defined variables, hansl interoperability, forecasting, VAR/VECM functionality,
function packages, filters, nonlinear models, and other gretl4py features.

The examples and demonstrations are often the best starting point for seeing how a
particular feature is intended to be used. The `demo/stable/` directory contains
maintained demonstrations; `demo/unstable/` contains work in progress, and
`demo/diagnostics/` contains diagnostic scripts.

### Performance benchmarks

The `demo/speed/` directory contains reproducible benchmark scripts for ARMA,
ARIMA, probit and matrix operations. They compare selected workloads against
statsmodels or NumPy. Some scripts require generated input files; follow the
README in that directory. Run the benchmarks using the installed package and
comparable numerical settings. Timings depend on the machine, BLAS implementation,
thread configuration and estimator convergence; they are not universal speedups.

---

## Package contents

A gretl4py installation contains:

1. the compiled `_gretl` Python extension module providing the binding to `libgretl`;
2. native runtime libraries and gretl plugins as provided by the distribution
   (local source builds may use an existing libgretl installation);
3. Python-level helper modules and utilities;
4. example modules and scripts;
5. bundled datasets and other supporting resources;
6. the `COPYING` file containing the GNU GPL v3 license text;
7. the bundled `gp-executor` plotting translator (`gp-executor.exe` on Windows);
8. the `gretlmpi` executable (`gretlmpi.exe` on Windows), when MPI support files are staged.

The Python extension is implemented using C++ and pybind11, while the underlying
econometric functionality is provided by `libgretl`. Some functionality provided by
individual gretl plugins may require additional runtime libraries; the exact requirements
depend on the platform and the functionality being used.

### MPI support

The `gretlmpi` executable is included when MPI support files are enabled.
The MPI runtime itself is platform-dependent:

- **GNU/Linux:** a local build can use the system MPI installation; a distributable
  wheel can include a private Open MPI runtime under `gretl/mpi/`.
- **macOS:** the package can include a bundled Open MPI runtime under `gretl/mpi/`.
- **Windows x86-64:** `gretlmpi.exe` requires an external Microsoft MPI (MS-MPI)
  installation.
- **Windows ARM64:** a package can include private MPI launcher files; native
  MPI libraries and the worker must match the target architecture.

The launcher is normally selected during initialization. Inspect
`gretl.about(1)` and `gretl.about()["sysinfo"]["mpi"]`, or select a compatible
launcher with `gretl.set_mpi_launcher(path)`. This does not change the MPI library
used by the worker. Package-level parallel computation does not require mpi4py.

When building from source, `meson install -C build` installs the prepared
`gretlmpi` executable and any staged MPI runtime files. Set `-DNOMPI=true`
to omit these MPI support files.

---

## Building from source

For normal use, pre-built packages are recommended. Source builds use Meson and Ninja
and require a suitable `libgretl` development environment, C++17 and pybind11.
The compatible pre-built gptranslate executable can be selected using
`-DGP_EXECUTOR_PATH=path` for staging with the installed package. A local Meson
installation is not the same as a distributable, runtime-bundled wheel.

Meson (>= 1.4) and Ninja compile the C++17 extension and stage the runtime
files. Setuptools (>= 77) packages the prebuilt extension; it does not compile
it. After preparing the correct native binaries, build a wheel using
`python -m build --wheel` with the same Python interpreter used by Meson.
Platform-specific runtime-library repair and verification may still be needed.
Use a clean staging tree for each Python ABI and architecture.

For a virtual environment, configure Meson with `-DLOCAL_INST=false` and
`-DPYTHON_EXE` pointing to its interpreter. Note that `LOCAL_INST=false` also
selects bundled MPI staging on Linux and Windows ARM64 when MPI is enabled;
provide the corresponding `MPI_PATH`, or select `-DNOMPI=true` if MPI is not
needed.

On MS Windows (x86-64 and ARM64), native builds use the Microsoft Windows SDK,
LLVM/Clang, and the
[libgretl for MS SDK](https://sourceforge.net/projects/libgretl-for-ms-sdk/) stack.
MSVC cannot currently be used to build gretl4py because of an ABI incompatibility
arising from the representation of complex numbers. Additional libraries required by
individual gretl plugins must be supplied separately where needed.

The PDF manual contains build instructions for GNU/Linux, macOS, and MS Windows.
Run the regression tests against the installed package from the `tests` directory
with the selected interpreter (`python -m pytest`), not against an import from
the source checkout.

---

## Documentation

The main documentation is available at:

<https://gretl.sourceforge.net/gretl4py.html>

The current PDF documentation is available from the
[SourceForge files area](https://sourceforge.net/projects/gretl/files/gretl4py/gretl4py.pdf/download).

The manual includes installation and build instructions, API signatures,
econometric examples, statistical tests, function packages, MPI and plotting.
Reference plots and numerical tables can be reproduced from the installed
package using `make figures` in `doc/` on Linux. See `doc/figures/README.md`.

The source code, examples, demonstrations, and development history are available in
the [gretl4py repository](https://sourceforge.net/p/gretl/gretl4py/).

---

## License

gretl4py is distributed under the GNU General Public License, version 3 or later
(GPL-3.0-or-later).

gretl and its components are distributed under their respective free-software
licenses. See the accompanying license files and the gretl documentation for details.

---

## Development status

gretl4py is under active development. Release 0.70 consolidates the Python
interface, examples and documentation and introduces three major changes
relative to the previous public release (0.63): MPI support, a new plotting
infrastructure based on gp-executor and Matplotlib, and an exclusively
Meson/Ninja-based native build system. The general NLS, MLE, GMM and
system-estimation interfaces remain preliminary.

The project aims to keep the Python interface consistent and Pythonic while retaining
close correspondence with gretl's established econometric functionality.

For current functionality, examples, and API details, consult the documentation and
source tree rather than relying solely on this README.
