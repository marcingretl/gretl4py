"""Numeric model parameters must not be interpreted as dataset series IDs."""

import pytest

from conftest import run_in_subprocess


@pytest.mark.parametrize("spec", [
    [[1, 12], ["g", "lg"]],
    [[1, 12], "g lg"],
    [["1", "12"], ["g", "lg"]],
    [1, 12, ";", "g", "lg"],
    "1 12 ; g lg",
])
def test_ar_numeric_lags(spec):
    script = f'''
import numpy as np

d = gretl.get_data("bjg.gdt")
assert len(d.varnames) <= 12
m = gretl.ar({spec!r}, data=d, quiet=True)
assert m.get_formula().split() == ["1", "12", ";", "g", "lg"]
m.fit()
assert m.maxlag == 12
assert m.get_formula().split() == ["1", "12", ";", "g", "lg"]
ref = gretl.ar("1 12 ; g lg", data=d, quiet=True).fit()
np.testing.assert_allclose(np.asarray(m.coeff), np.asarray(ref.coeff),
                           rtol=1e-8, atol=1e-10)
'''
    result = run_in_subprocess(script)
    assert result.returncode == 0, result.stdout + "\n" + result.stderr


@pytest.mark.parametrize("spec", [
    [[0, 4], ["g"]],
    [["0", "4"], ["g"]],
    [0, 4, ";", "g"],
    "0 4 ; g",
])
def test_garch_numeric_orders(spec):
    script = f'''
d = gretl.get_data("bjg.gdt")
m = gretl.garch({spec!r}, data=d)
assert m.get_formula().split() == ["0", "4", ";", "g"]
'''
    result = run_in_subprocess(script)
    assert result.returncode == 0, result.stdout + "\n" + result.stderr


@pytest.mark.parametrize("spec", [
    [["g", 0, "lg"], [2, 12]],
    [["g", 0, "lg"], ["2", "12"]],
    ["g", 0, "lg", ";", 2, 12],
    "g const lg ; 2 12",
])
def test_mpols_numeric_powers(spec):
    script = f'''
d = gretl.get_data("bjg.gdt")
m = gretl.mpols({spec!r}, data=d)
assert m.get_formula().split() == ["g", "const", "lg", ";", "2", "12"]
'''
    result = run_in_subprocess(script)
    assert result.returncode == 0, result.stdout + "\n" + result.stderr


def test_garch_integer_orders_fit():
    result = run_in_subprocess('''
import numpy as np

d = gretl.get_data("b-g")
m = gretl.garch([[1, 1], ["Y"]], data=d, quiet=True).fit()
assert m.get_formula().split() == ["1", "1", ";", "Y"]
ref = gretl.garch("1 1 ; Y", data=d, quiet=True).fit()
np.testing.assert_allclose(np.asarray(m.coeff), np.asarray(ref.coeff),
                           rtol=1e-8, atol=1e-10)
''')
    assert result.returncode == 0, result.stdout + "\n" + result.stderr


def test_ordinary_model_series_ids():
    result = run_in_subprocess('''
d = gretl.get_data("bjg.gdt")
g = list(d.varnames).index("g")
lg = list(d.varnames).index("lg")
for model in (gretl.ols, gretl.mpols):
    m = model([g, 0, lg], data=d)
    assert m.get_formula().split() == ["g", "const", "lg"]
''')
    assert result.returncode == 0, result.stdout + "\n" + result.stderr
