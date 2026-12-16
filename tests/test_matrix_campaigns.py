"""Expose the standalone matrix regression campaigns to pytest.

Reuse their case definitions and preserve the standalone command-line runners.
Exploratory probes remain available from the interop runner, but do not count
as passing API-contract regressions until their expected behavior is settled.
"""
from pathlib import Path

import numpy as np
import pytest

from conftest import run_in_subprocess
from test_matrix_arithmetic import (
    inplace_scalar_cases, scalar_cases, matrix_cases,
)
from test_matrix_interop import CASES


# Reuse the already validated numerical cases, without duplicating assertions.
@pytest.mark.parametrize(
    "check",
    [pytest.param(fn, id=f"{section}: {label}")
     for section, generator in (
         ("inplace", inplace_scalar_cases),
         ("scalar", scalar_cases),
         ("matrix", matrix_cases),
     )
     for label, fn in generator()],
)
def test_matrix_arithmetic_campaign(check):
    check()


INTEROP_RUNNER = Path(__file__).with_name("test_matrix_interop.py").resolve()


@pytest.mark.parametrize(
    "index",
    [pytest.param(i, id=f"{section}: {label}")
     for i, (section, label, _, _, probe) in enumerate(CASES)
     if not probe],
)
def test_matrix_interop_campaign(index):
    section, label, check, isolated, _ = CASES[index]
    if section == "numpy" and np.lib.NumpyVersion(np.__version__) < "2.0.0":
        pytest.skip("NumPy 2 required for the array protocol campaign")
    if section == "pandas":
        pytest.importorskip("pandas")
    # Native edge cases run in a fresh process with the same installed package.
    if isolated:
        script = (
            "import runpy\n"
            f"ns = runpy.run_path({str(INTEROP_RUNNER)!r})\n"
            f"ns['execute'](ns['CASES'][{index}])\n"
        )
        result = run_in_subprocess(script, timeout=60)
        assert result.returncode == 0, (
            f"{section}: {label}; child exit={result.returncode}\n"
            f"{result.stdout}\n{result.stderr}"
        )
    else:
        check()
