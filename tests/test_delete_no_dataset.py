"""Deletion of libgretl user variables is independent of Dataset lifetime."""

import pytest
from conftest import run_in_subprocess


@pytest.mark.parametrize("expired_dataset", [False, True])
@pytest.mark.parametrize("bulk", [False, True])
def test_delete_uservar_without_dataset(expired_dataset, bulk):
    result = run_in_subprocess(f'''
import faulthandler
import gc
faulthandler.enable()
if {expired_dataset!r}:
    d = gretl.get_data("denmark.gdt")
    del d
    gc.collect()
gretl.genr(name="delete_matrix_a", value=gretl.Matrix.ones(2, 2))
gretl.genr(name="delete_matrix_b", value=gretl.Matrix.ones(2, 2))
gretl.genr(name="keep_scalar", value=42.)
if {bulk!r}:
    gretl.delete(type="matrix")
    deleted = ("delete_matrix_a", "delete_matrix_b")
else:
    gretl.delete("delete_matrix_a")
    deleted = ("delete_matrix_a",)
    assert gretl.get_uservar("delete_matrix_b")[0, 0] == 1.
for name in deleted:
    try:
        gretl.get_uservar(name)
    except ValueError:
        pass
    else:
        raise AssertionError(name + " was not deleted")
assert gretl.get_uservar("keep_scalar") == 42.
# Ensure the name can be registered again after deletion.
gretl.genr(name="delete_matrix_a", value=gretl.Matrix.ones(1, 1))
assert gretl.get_uservar("delete_matrix_a")[0, 0] == 1.
''')
    assert result.returncode == 0, result.stdout + "\n" + result.stderr


def test_delete_unknown_without_dataset():
    result = run_in_subprocess('''
try:
    gretl.delete("nonexistent_series")
except ValueError:
    pass
else:
    raise AssertionError("missing series was not rejected")
''')
    assert result.returncode == 0, result.stdout + "\n" + result.stderr


def test_delete_series_with_dataset():
    result = run_in_subprocess('''
d = gretl.get_data("denmark.gdt")
d.new_series("temporary_series", "LRM * 2")
assert "temporary_series" in d.varnames
gretl.delete("temporary_series", data=d)
assert "temporary_series" not in d.varnames
assert "LRM" in d.varnames
''')
    assert result.returncode == 0, result.stdout + "\n" + result.stderr
