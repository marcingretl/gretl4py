"""Regression tests for the libgretl probability-distribution parameter buffer."""

import pytest
from conftest import run_in_subprocess


def run_case(code):
    result = run_in_subprocess("import faulthandler; faulthandler.enable()\n" + code)
    assert result.returncode == 0, result.stdout + "\n" + result.stderr


@pytest.mark.parametrize("func, x, expected", [
    ("pvalue", 0., 0.5), ("cdf", 0., 0.5),
    ("pdf", 0., 0.3989422804014327),
    ("critical", 0.5, 0.), ("invcdf", 0.5, 0.),
])
def test_normal_without_parameters(func, x, expected):
    run_case(f'''
import math
import numpy as np
f = gretl.{func}
for params in (None, [], (), np.array([], dtype=float)):
    assert math.isclose(f("z", {x}, params), {expected}, abs_tol=1e-12)
''')


@pytest.mark.parametrize("func", ["pvalue", "cdf", "pdf", "critical", "invcdf"])
def test_missing_distribution_parameters(func):
    run_case(f'''
import numpy as np
f = gretl.{func}
for dist, params in [("t", None), ("t", []), ("t", np.array([])),
                     ("F", None), ("F", 5), ("F", [5]),
                     ("F", np.array([5])), ("g", [2]), ("b", [0.5]),
                     ("w", [2]), ("l", [0])]:
    try:
        f(dist, 0.5, params)
    except ValueError as exc:
        assert "parameter" in str(exc), str(exc)
    else:
        raise AssertionError((dist, params))
''')


def test_numeric_parameter_representations():
    run_case('''
import math
import numpy as np
for params in (1, 1.0, [1], (1,), np.array([1]), np.array([1.], dtype=np.float32)):
    assert math.isclose(gretl.cdf("t", 0., params), 0.5, abs_tol=1e-12)
    assert math.isclose(gretl.pvalue("t", 0., params), 0.5, abs_tol=1e-12)
for params in ([1, 1], (1, 1), np.array([1, 1]),
               np.array([1., 99., 1., 99.])[::2],
               np.array([[1., 1.]]), np.array([[1.], [1.]])):
    assert math.isclose(gretl.cdf("F", 1., params), 0.5, abs_tol=1e-12)
    assert math.isclose(gretl.pvalue("F", 1., params), 0.5, abs_tol=1e-12)
    assert math.isclose(gretl.invcdf("F", 0.5, params), 1., abs_tol=1e-10)
''')


def test_bivariate_normal_parameter_representations():
    run_case('''
import math
import numpy as np
for params in ([0., 0.], (0., 0.), np.array([0., 0.]),
               np.array([0., 9., 0., 9.])[::2]):
    assert math.isclose(gretl.cdf("D", 0., params), 0.25, abs_tol=1e-12)
for params in (None, [0.], [0., 0., 0.], np.array([0.])):
    try:
        gretl.cdf("D", 0., params)
    except ValueError:
        pass
    else:
        raise AssertionError(params)
''')


def test_matrix_distribution_wrapper():
    run_case('''
import numpy as np
m = gretl.Matrix([[-1.], [0.], [1.]])
r = gretl.cdf("z", m)
np.testing.assert_allclose(r.to_numpy().reshape(-1),
                           [0.15865525393145707, 0.5, 0.8413447460685429])
try:
    gretl.cdf("F", m, [1])
except ValueError:
    pass
else:
    raise AssertionError("missing parameters not rejected")
''')
