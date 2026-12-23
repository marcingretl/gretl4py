"""
 *
 *  gretl -- Gnu Regression, Econometrics and Time-series Library
 *  Copyright (C) 2001 Allin Cottrell and Riccardo "Jack" Lucchetti
 *
 *  gretl4py -- Python bindings for gretl
 *  Copyright (C) 2024 Marcin Błażejowski
 *
 *  This program is free software: you can redistribute it and/or modify
 *  it under the terms of the GNU General Public License as published by
 *  the Free Software Foundation, either version 3 of the License, or
 *  (at your option) any later version.
 *
 *  This program is distributed in the hope that it will be useful,
 *  but WITHOUT ANY WARRANTY; without even the implied warranty of
 *  MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
 *  GNU General Public License for more details.
 *
 *  You should have received a copy of the GNU General Public License
 *  along with this program.  If not, see <http://www.gnu.org/licenses/>.
 *
 """

"""This module imports all necessary files
and sets some required environmental variables."""

import os
import sys
import site as _site
import sysconfig
import platform
from pathlib import Path

# --- Basic paths and platform info ---
package_dir = os.path.dirname(__file__)
data_dir = os.path.join(package_dir, 'data')
lib_dir = os.path.join(package_dir, 'lib')
user_site = os.path.join(_site.getusersitepackages(), 'gretl')

# --- Set essential environment variables ---
GRETL_HOME = Path(package_dir).resolve()
os.environ.setdefault('GRETL_HOME', str(GRETL_HOME))
os.environ.setdefault('GRETL_DATA_PATH', data_dir)
os.environ.setdefault('GRETL_PLUGIN_PATH', lib_dir)
os.environ.setdefault('CURL_CA_BUNDLE', str(GRETL_HOME / "curl-ca-bundle.crt"))

# --- Ensure 'tmp' exists in GRETL_HOME ---
(GRETL_HOME / "tmp").mkdir(exist_ok=True)

# --- Add lib_dir to PATH if not already present ---
current_path = os.environ.get('PATH', '').split(os.pathsep)
if lib_dir not in current_path:
    os.environ['PATH'] = lib_dir + os.pathsep + os.environ['PATH']

# --- Windows-specific DLL handling ---
if sys.platform == "win32":
    os.add_dll_directory(lib_dir)

# --- Locate bundled libgretl in auditwheel-repaired Linux wheels ---
if sys.platform == "linux":
    libs_dir = Path(__file__).parent.parent / "gretl4py.libs"
    if libs_dir.is_dir():
        for file in libs_dir.iterdir():
            if "libgretl" in file.name:
                os.environ.setdefault('GRETL_LIB_NAME', str(file.resolve()))
                break

# --- Ensure user site-packages include gretl ---
if user_site not in sys.path:
    sys.path.insert(0, user_site)

# --- Configure MPI runtime if gretlmpi is available ---
gretlmpi = GRETL_HOME / (
    "gretlmpi.exe" if sys.platform == "win32" else "gretlmpi"
)

if gretlmpi.is_file():
    if not os.access(gretlmpi, os.X_OK):
        raise RuntimeError(f"Invalid gretlmpi executable: {gretlmpi}")

    # Make gretlmpi available to child processes on all platforms.
    current_path = os.environ.get("PATH", "").split(os.pathsep)
    if str(GRETL_HOME) not in current_path:
        os.environ["PATH"] = str(GRETL_HOME) + os.pathsep + os.environ.get("PATH", "")

    # Configure the bundled Open MPI runtime on Linux.
    if sys.platform == "linux":
        mpi_home = GRETL_HOME / "mpi"
        mpi_bin = mpi_home / "bin"

        if (mpi_bin / "mpiexec").is_file():
            # Override the original Open MPI and PRRTE installation prefixes.
            os.environ["OPAL_PREFIX"] = str(mpi_home)
            os.environ["PRTE_PREFIX"] = str(mpi_home)

            # Make bundled MPI launchers and gretlmpi available to child processes.
            current_path = os.environ.get("PATH", "").split(os.pathsep)
            for directory in (str(mpi_bin), str(GRETL_HOME)):
                if directory not in current_path:
                    current_path.insert(0, directory)

            os.environ["PATH"] = os.pathsep.join(current_path)

    # Configure the private Open MPI runtime on macOS.
    elif sys.platform == "darwin":
        mpi_home = GRETL_HOME / "mpi"
        mpi_bin = mpi_home / "bin"
        if (mpi_bin / "mpiexec").is_file():
            # Pass the bundled MPI launcher path to the native extension.
            os.environ["GRETL_MPIEXEC"] = str(mpi_bin / "mpiexec")

            # Relocate the bundled Open MPI runtime.
            os.environ["OPAL_PREFIX"] = str(mpi_home)
            os.environ["PRTE_PREFIX"] = str(mpi_home)
            os.environ["PMIX_INSTALL_PREFIX"] = str(mpi_home)
            os.environ["OMPI_PRTERUN"] = str(mpi_bin / "prterun")

            current_path = os.environ.get("PATH", "").split(os.pathsep)
            if str(mpi_bin) not in current_path:
                os.environ["PATH"] = str(mpi_bin) + os.pathsep + os.environ.get("PATH", "")

    # Configure the bundled MS-MPI launchers on Windows ARM64.
    # Windows x86_64 uses a separately installed MS-MPI runtime.
    elif sys.platform == "win32":
        mpi_bin = GRETL_HOME / "mpi" / "bin"
        if (mpi_bin / "mpiexec.exe").is_file():
            current_path = os.environ.get("PATH", "").split(os.pathsep)
            if str(mpi_bin) not in current_path:
                os.environ["PATH"] = str(mpi_bin) + os.pathsep + os.environ.get("PATH", "")

# ###########################################
# gretl4py stuff
# ###########################################
def vc_redist_message():
    arch = platform.machine().lower()

    if arch == "arm64":
        url = "https://aka.ms/vs/17/release/vc_redist.arm64.exe"
        arch_name = "ARM64"
    else:
        url = "https://aka.ms/vs/17/release/vc_redist.x64.exe"
        arch_name = "x64"

    return (
        f"gretl4py on Windows requires the Microsoft Visual C++ 2022 "
        f"Redistributable ({arch_name}).\n\n"
        f"Download:\n{url}"
    )
try:
    from . import _gretl
except ImportError as e:
    if sys.platform == "win32":
        raise RuntimeError(vc_redist_message()) from e
    raise
from . import _gretl4py_addons
from . import _gretl4py_classes

# #####################################################
# Explicit symbols import
# #####################################################
from ._gretl import (about, version, gretldir, set_mpi_launcher)            # module-related
from ._gretl import (Bundle, Matrix)                                        # constructors
# Expose the native types for type annotations and isinstance() checks.
from ._gretl import (Dataset, Model, Package)
from ._gretl import (delete, genr, include, pkg, print, set, summary)       # libgretl's commands interfaces
from ._gretl import (varlist, run_script, run_hansl, run_gnuplot, get_uservar)
from ._gretl import (pvalue, critical, pdf, cdf, invcdf, corr, cov)         # libgretl's functions interfaces
from ._gretl import (get_accessor, tdisagg, kpsscrit, kmeans)
from ._gretl import (set_plot_auto_show, get_plot_auto_show)

from ._gretl4py_addons import print_module_source, modeltab
from ._gretl4py_addons import df2dict, nparray2dict, series2dict

from ._gretl4py_classes import _attrs, mle, nls, gmm, NLSpec, MESpec
from ._gretl4py_classes import get_data, show_data_status
from ._gretl4py_classes import _dataset_to_pandas
from ._gretl4py_classes import _matrix_functions_wrapper, _package_get_help
from ._gretl4py_classes import _matrix_to_pandas, _ones
from ._gretl4py_classes import _adf, _bds, _coint, _corrgm, _difftest, _fractint
from ._gretl4py_classes import _johansen, _kpss, _levinlin, _meantest, _normtest
from ._gretl4py_classes import _runs, _vartest

from ._gretl4py_model_api import setup_model_api

# #####################################################
# Explicit symbols attach to certain classes
# #####################################################
for fun in ['cdf', 'pdf', 'invcdf', 'pvalue', 'critical']:  # wrapper for matrix-based functions
    setattr(_gretl.Dataset, fun, _matrix_functions_wrapper(func_name=fun))

# gretl.Model class
setattr(_gretl.Model, "attrs", _attrs)                  # for listing all object's attributes
setup_model_api(_gretl)                                 # model-based tests and plotting interfaces
del setup_model_api

# gretl.Dataset class
setattr(_gretl.Dataset, "to_pandas", _dataset_to_pandas)    # gretl data to Pandas DataFrame converter
setattr(_gretl.Dataset, "adf", _adf)
setattr(_gretl.Dataset, "bds", _bds)
setattr(_gretl.Dataset, "coint", _coint)
setattr(_gretl.Dataset, "corrgm", _corrgm)
setattr(_gretl.Dataset, "difftest", _difftest)
setattr(_gretl.Dataset, "fractint", _fractint)
setattr(_gretl.Dataset, "johansen", _johansen)
setattr(_gretl.Dataset, "kpss", _kpss)
setattr(_gretl.Dataset, "levinlin", _levinlin)
setattr(_gretl.Dataset, "meantest", _meantest)
setattr(_gretl.Dataset, "normtest", _normtest)
setattr(_gretl.Dataset, "runs", _runs)
setattr(_gretl.Dataset, "vartest", _vartest)

# gretl.Package class
setattr(_gretl.Package, "get_help", _package_get_help)      # display help (either PDF or txt)

# gretl.Matrix class
setattr(_gretl.Matrix, "ones", staticmethod(_ones))
setattr(_gretl.Matrix, "pandas_view",
        property(lambda self:
                     _matrix_to_pandas(self, True)))        # view matrix as Pandas DataFrame
setattr(_gretl.Matrix, "to_pandas", _matrix_to_pandas)      # export matrix to Pandas DataFrame

# #####################################################
# Dynamically resolvable estimators
# #####################################################
_stable_estimators = ["arima", "ols", "wls", "logit",
    "probit", "poisson", "negbin", "biprobit", "duration",
    "heckit", "logistic", "ar", "ar1", "lad", "garch", "mpols",
    "panel", "tsls", "tobit", "quantreg", "var", "vecm",
    "hsk", "dpanel", "intreg", "midasreg", "system"]

# Public core API. Functions registered by include() remain available
# as module attributes but are not part of the stable wildcard exports.
__all__ = [
    "about", "version", "gretldir", "set_mpi_launcher",
    "Bundle", "Matrix", "Dataset", "Model", "Package",
    "delete", "genr", "include", "pkg", "print", "set", "summary",
    "varlist", "run_script", "run_hansl", "run_gnuplot", "get_uservar",
    "pvalue", "critical", "pdf", "cdf", "invcdf", "corr", "cov",
    "get_accessor", "tdisagg", "kpsscrit", "kmeans",
    "set_plot_auto_show", "get_plot_auto_show",
    "print_module_source", "modeltab",
    "df2dict", "nparray2dict", "series2dict",
    "mle", "nls", "gmm", "NLSpec", "MESpec",
    "get_data", "show_data_status",
] + _stable_estimators

# #####################################################
# Direct use of gretl.Model for the model instantiation
# #####################################################
def __model_initializer(model_name: str, *args, **kwargs):
    """
    Instantiate a model using a registered native estimator factory.
    """
    model_class = getattr(_gretl, model_name, None)
    if model_class:
        return model_class(*args, **kwargs)
    else:
        raise AttributeError(f"Model {model_name} not found in _gretl module.")

def __getattr__(fun):
    # Only the registered estimators require dynamic attribute resolution.
    if fun not in _stable_estimators:
        raise AttributeError(f"module 'gretl' has no attribute '{fun}'")

    model_class = getattr(_gretl, fun, None)

    if model_class is None:
        raise AttributeError(f"Model {fun} not found in _gretl module.")

    def wrapper(*args, **kwargs):
        return __model_initializer(fun, *args, **kwargs)

    wrapper.__name__ = fun
    wrapper.__qualname__ = fun
    wrapper.__doc__ = model_class.__doc__

    return wrapper

def __dir__():
    """
    Extend the module's __dir__() so that dynamic model
    functions appear in auto-completion.
    """
    # Include functions registered dynamically by gretl.include().
    return sorted({*globals(), *_stable_estimators})

if __name__ == "__main__":
    pass
