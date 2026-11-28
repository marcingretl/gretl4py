"""Regression checks for the 0.7 public API and dynamic package exports."""
import gretl
import pytest

from conftest import run_in_subprocess


# Independent snapshot of the stable API; do not derive this from gretl.__all__.
EXPECTED_EXPORTS = set("""
    about version gretldir set_mpi_launcher Bundle Matrix Dataset Model Package
    delete genr include pkg print set summary varlist run_script run_hansl
    run_gnuplot get_uservar pvalue critical pdf cdf invcdf corr cov get_accessor
    tdisagg kpsscrit kmeans set_plot_auto_show get_plot_auto_show
    print_module_source modeltab df2dict nparray2dict series2dict mle nls gmm
    NLSpec MESpec get_data show_data_status arima ols wls logit probit poisson
    negbin biprobit duration heckit logistic ar ar1 lad garch mpols panel tsls
    tobit quantreg var vecm hsk dpanel intreg midasreg system
""".split())


def test_public_exports():
    assert len(gretl.__all__) == len(set(gretl.__all__))
    assert set(gretl.__all__) == EXPECTED_EXPORTS
    assert EXPECTED_EXPORTS <= set(dir(gretl))
    namespace = {}
    exec("from gretl import *", namespace)
    assert set(namespace) - {"__builtins__"} == EXPECTED_EXPORTS
    for name in EXPECTED_EXPORTS:
        assert hasattr(gretl, name), name


@pytest.mark.parametrize("name", [
    "np", "pd", "csv", "subprocess", "inspect", "importlib", "webbrowser",
    "TypedDict", "ModuleType", "_model_corrgm", "_two_sample_varlist",
])
def test_accidental_export_rejected(name):
    assert not hasattr(gretl, name)


def test_public_native_classes():
    data = gretl.get_data("denmark.gdt")
    model = gretl.ols("LRM 0 LRY IBO IDE", data=data).fit()
    assert isinstance(data, gretl.Dataset)
    assert isinstance(model, gretl.Model)
    assert issubclass(type(model), gretl.Model)
    with pytest.raises(TypeError):
        gretl.Model()


def test_native_kmeans_and_addon_coexist():
    # Loading a package mutates the public module; keep it in a fresh process.
    result = run_in_subprocess('''
import faulthandler
faulthandler.enable()
import numpy as np

iris = gretl.get_data("iris")
X = iris.to_matrix([1, 2, 3, 4])
opts = gretl.Bundle(init="hw", n_draws=0, verbosity=0)
assert gretl.kmeans is gretl._gretl.kmeans
assert not hasattr(gretl, "kmeans_fit")

# Check both native overloads and compare their objective values.
C0 = gretl.Matrix(3, 4)
for i in range(3):
    C0.numpy_view[i, :] = X.numpy_view[i*50:(i+1)*50, :].mean(axis=0)
for centers in (3, C0):
    a = iris.kmeans([1, 2, 3, 4], centers, opts)
    b = gretl.kmeans(X, centers, opts)
    for key in ("within_variation", "total_variation"):
        np.testing.assert_allclose(a[key], b[key])

native = gretl.kmeans
before = native(X, 3, opts)
km = gretl.include("kmeans")
assert isinstance(km, gretl.Package)
assert callable(gretl.kmeans_fit)
assert "kmeans_fit" in dir(gretl)
assert "kmeans_fit" not in gretl.__all__
assert gretl.kmeans is native
again = gretl.kmeans(X, 3, opts)
for key in ("within_variation", "total_variation"):
    np.testing.assert_allclose(before[key], again[key])
print("KMEANS ADDON COEXISTENCE: ALL OK")
''', timeout=120)
    assert result.returncode == 0, result.stdout + "\n" + result.stderr
    assert "KMEANS ADDON COEXISTENCE: ALL OK" in result.stdout
