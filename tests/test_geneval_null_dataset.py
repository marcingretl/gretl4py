"""Regression tests for native package calls with and without a dataset.

Each invocation runs in a fresh process: a libgretl crash must be reported
as an individual test failure, not terminate the pytest session.
"""

from pathlib import Path
from shutil import copy2

import pytest

from conftest import run_in_subprocess


# (exported function suffix, matrix input, expected scalar result)
VECTOR = [[1.0], [2.0], [3.0]]
FIVE = [[1.0], [2.0], [3.0], [4.0], [5.0]]
CASES = [
    ("sum", VECTOR, 6.0),
    ("min", VECTOR, 1.0),
    ("max", VECTOR, 3.0),
    ("mean", VECTOR, 2.0),
    ("sd", VECTOR, 1.0),
    ("median", VECTOR, 2.0),
    ("npv", VECTOR, 6.0),
    ("npv_scalar", VECTOR, 5.0),
    ("lrvar", VECTOR, 2.0 / 3.0),
    ("meanc", VECTOR, 2.0),
    ("sum_matrix", [[1.0, 2.0], [3.0, 4.0]], 10.0),
    ("var", VECTOR, 1.0),
    ("sst", VECTOR, 2.0),
    ("sumall", VECTOR, 6.0),
    ("skewness", FIVE, 0.0),
    ("kurtosis", FIVE, -1.3),
    ("gini", VECTOR, 2.0 / 9.0),
    ("nobs", VECTOR, 3.0),
    ("isconst", [[2.0], [2.0], [2.0]], 1.0),
    ("isdummy", [[0.0], [1.0], [0.0]], 1.0),
]


@pytest.fixture
def probe_dir(tmp_path, monkeypatch):
    """Set the child's initial working directory before libgretl is imported."""
    source = Path(__file__).resolve().parent / "packages" / "geneval_null"
    copy2(source / "nullprobe.gfn", tmp_path / "nullprobe.gfn")
    # gretl.include() searches by package name; do not rely on absolute paths.
    monkeypatch.chdir(tmp_path)


def _check_probe(body):
    preamble = (
        "import math\n"
        "import os\n"
        "if os.name == 'posix':\n"
        "    import resource\n"
        "    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))\n"
        "gretl.include('nullprobe.gfn')\n"
    )
    result = run_in_subprocess(
        preamble + body +
        "\nprint(f'RESULT={float(value):.17g}', flush=True)\n"
        "assert math.isfinite(value)\n"
        "assert math.isclose(value, expected, rel_tol=1e-12, abs_tol=1e-12), "
        "(value, expected)\n"
        "print('PROBE_OK', flush=True)\n",
        timeout=30,
    )
    diagnostics = (
        f"Probe exit status: {result.returncode}\n"
        f"stdout:\n{result.stdout}\nstderr:\n{result.stderr}"
    )
    assert result.returncode == 0, diagnostics
    assert "PROBE_OK" in result.stdout.splitlines(), diagnostics


@pytest.mark.parametrize("mode", ["with-data", "without-data"])
@pytest.mark.parametrize("name, values, expected", CASES,
                         ids=[case[0] for case in CASES])
def test_geneval_scalar_function(probe_dir, name, values, expected, mode):
    """A vector-only calculation must not require a default dataset."""
    body = f"x = gretl.Matrix({values!r})\n"
    if mode == "with-data":
        body += "d = gretl.get_data('denmark.gdt', quiet=True)\n"
        body += f"value = gretl.nullprobe_{name}(x, data=d)\n"
    else:
        body += f"value = gretl.nullprobe_{name}(x)\n"
    body += f"expected = {expected!r}\n"
    _check_probe(body)


@pytest.mark.parametrize("name, expected_expr", [
    ("mean", "3.0"),
    ("sd", "1.0"),
    ("median", "3.0"),
    ("sum", "d.n * (d.n + 1) / 2"),
    ("npv", "d.n * (d.n + 1) / 2"),
], ids=["mean", "sd", "median", "sum", "npv"])
def test_geneval_restricted_sample(probe_dir, name, expected_expr):
    """Preserve sample-aware statistics and global matrix aggregations."""
    _check_probe(
        "d = gretl.get_data('denmark.gdt', quiet=True)\n"
        "x = gretl.Matrix([[float(i)] for i in range(1, d.n + 1)])\n"
        "d.sample(2, 4, quiet=True)\n"
        "assert (d.get_accessor('$t1'), d.get_accessor('$t2')) == (2, 4)\n"
        f"value = gretl.nullprobe_{name}(x, data=d)\n"
        f"expected = {expected_expr}\n"
    )
