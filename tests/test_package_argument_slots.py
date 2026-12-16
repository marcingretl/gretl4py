"""Regression coverage for binding optional and named package arguments."""

from pathlib import Path
from shutil import copy2

from conftest import run_in_subprocess


def test_package_argument_slots(tmp_path):
    """Run all 35 cases in order, preserving same-process error recovery."""
    source = Path(__file__).resolve().parent / "packages" / "argument_slots"
    for name in ("autoprobe.gfn", "probe.py"):
        copy2(source / name, tmp_path / name)

    probe = tmp_path / "probe.py"
    result = run_in_subprocess(
        "import runpy\n"
        f"runpy.run_path({str(probe)!r}, run_name='__main__')\n",
        timeout=120,
    )
    diagnostics = (
        f"Probe exit status: {result.returncode}\n"
        f"stdout:\n{result.stdout}\nstderr:\n{result.stderr}"
    )
    assert result.returncode == 0, diagnostics
    assert "SUMMARY: 35/35 PASS" in result.stdout.splitlines(), diagnostics
