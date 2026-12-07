"""Regression tests for materialization of virtual Bundle members."""
import copy
import subprocess
import sys
import textwrap

import numpy as np
import pytest

import gretl


def make_bundle():
    # Dependencies are ordinary matrices, not other virtual members.
    return gretl.Bundle(X=gretl.Matrix([[1, 2], [3, 4], [5, 6]]))


def test_virtual_matrix_lazy_evaluation():
    b = make_bundle()
    b["XX"] = "virtual_matrix:X'X"
    first = b["XX"]
    assert isinstance(first, gretl.Matrix)
    np.testing.assert_array_equal(first.numpy_view, [[35, 44], [44, 56]])
    b["X"] = 2 * b["X"]
    np.testing.assert_array_equal(b["XX"].numpy_view, [[140, 176], [176, 224]])
    np.testing.assert_array_equal(first.numpy_view, [[35, 44], [44, 56]])


def test_virtual_series_without_dataset():
    b = gretl.Bundle(x=gretl.Matrix([[1], [2], [3], [4], [5]]))
    b["y"] = "virtual_series:2*x"
    y = b["y"]
    assert isinstance(y, gretl.Matrix)
    assert (y.rows, y.cols) == (5, 1)
    np.testing.assert_array_equal(y.numpy_view, [2, 4, 6, 8, 10])
    b["x"] = 3 * b["x"]
    np.testing.assert_array_equal(b["y"].numpy_view, [6, 12, 18, 24, 30])


def test_virtual_constructor_and_to_dict():
    b = gretl.Bundle(X=gretl.Matrix([[1, 2], [3, 4]]),
                     XX="virtual_matrix:X'X", label="ordinary string")
    d = b.to_dict()
    assert d["label"] == "ordinary string"
    np.testing.assert_array_equal(d["XX"].numpy_view, [[10, 14], [14, 20]])


@pytest.mark.parametrize("copier", [copy.copy, copy.deepcopy])
def test_virtual_copy_preserves_expression(copier):
    b = make_bundle()
    b["XX"] = "virtual_matrix:X'X"
    c = copier(b)
    c["X"] = 2 * c["X"]
    np.testing.assert_array_equal(c["XX"].numpy_view, [[140, 176], [176, 224]])
    np.testing.assert_array_equal(b["XX"].numpy_view, [[35, 44], [44, 56]])


def test_virtual_pop_and_result_lifetime():
    b = make_bundle()
    b["XX"] = "virtual_matrix:X'X"
    result = b.pop("XX")
    assert "XX" not in b.keys()
    del b
    np.testing.assert_array_equal(result.numpy_view, [[35, 44], [44, 56]])


def test_virtual_matrix_result_is_independent():
    b = make_bundle()
    b["XX"] = "virtual_matrix:X'X"
    result = b["XX"]
    result.numpy_view[0, 0] = -1
    np.testing.assert_array_equal(b["XX"].numpy_view, [[35, 44], [44, 56]])


def test_invalid_virtual_series_releases_matrix():
    b = make_bundle()
    # A two-column result is invalid for a virtual series. The native
    # evaluator can return a non-null matrix alongside an error code.
    b["bad"] = "virtual_series:X"
    for _ in range(100):
        with pytest.raises((ValueError, RuntimeError)):
            _ = b["bad"]
    b["XX"] = "virtual_matrix:X'X"
    np.testing.assert_array_equal(b["XX"].numpy_view, [[35, 44], [44, 56]])


@pytest.mark.parametrize("copier", [copy.copy, copy.deepcopy])
def test_virtual_series_copy_preserves_expression(copier):
    b = gretl.Bundle(x=gretl.Matrix([[1], [2], [3], [4], [5]]),
                     y="virtual_series:2*x")
    c = copier(b)
    c["x"] = 3 * c["x"]
    np.testing.assert_array_equal(c["y"].numpy_view, [6, 12, 18, 24, 30])
    np.testing.assert_array_equal(b["y"].numpy_view, [2, 4, 6, 8, 10])


@pytest.mark.parametrize("copier", [copy.copy, copy.deepcopy])
def test_nested_bundle_virtual_members(copier):
    inner = make_bundle()
    inner["XX"] = "virtual_matrix:X'X"
    inner["x"] = gretl.Matrix([[1], [2], [3], [4], [5]])
    inner["y"] = "virtual_series:2*x"
    a = gretl.Bundle(inner=inner)
    b = copier(a)
    c = b["inner"]
    c["X"] = 2 * c["X"]
    c["x"] = 3 * c["x"]
    b["inner"] = c
    np.testing.assert_array_equal(b["inner"]["XX"].numpy_view,
                                  [[140, 176], [176, 224]])
    np.testing.assert_array_equal(b["inner"]["y"].numpy_view,
                                  [6, 12, 18, 24, 30])
    for original in (inner, a["inner"]):
        np.testing.assert_array_equal(original["XX"].numpy_view,
                                      [[35, 44], [44, 56]])
        np.testing.assert_array_equal(original["y"].numpy_view,
                                      [2, 4, 6, 8, 10])
    np.testing.assert_array_equal(b.to_dict()["inner"]["y"].numpy_view,
                                  [6, 12, 18, 24, 30])


@pytest.mark.parametrize("dependency, expression", [
    ("virtual_matrix:2*x", "virtual_matrix:Y'Y"),
    ("virtual_series:2*x", "virtual_series:3*Y"),
    ("virtual_matrix:2*x", "virtual_matrix:2*Z"),
], ids=["matrix-dependency", "series-dependency", "self-reference"])
def test_virtual_dependency_is_rejected(dependency, expression):
    # Run in a fresh process: older libgretl versions may segfault here.
    script = textwrap.dedent(f"""\
        import gretl
        import numpy as np

        b = gretl.Bundle(x=gretl.Matrix([[1], [2], [3]]))
        b["Y"] = {dependency!r}
        b["Z"] = {expression!r}
        np.testing.assert_array_equal(b["Y"].numpy_view, [2, 4, 6])
        for _ in range(2):
            try:
                _ = b["Z"]
            except (ValueError, RuntimeError) as exc:
                assert "virtual" in str(exc).lower(), str(exc)
            else:
                raise AssertionError("Virtual dependency was not rejected")
            # A failed evaluation must not corrupt subsequent evaluations.
            np.testing.assert_array_equal(b["Y"].numpy_view, [2, 4, 6])
        b["Z"] = "virtual_matrix:3*x"
        np.testing.assert_array_equal(b["Z"].numpy_view, [3, 6, 9])
        """)
    result = subprocess.run([sys.executable, "-c", script],
                            capture_output=True, text=True, timeout=60)
    assert result.returncode == 0, (
        f"Child exit code: {result.returncode}\n"
        f"stdout:\n{result.stdout}\nstderr:\n{result.stderr}"
    )
