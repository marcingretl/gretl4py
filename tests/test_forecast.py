"""Run the unchanged F01–F12 Python cases through the standalone runner.

Each pytest item uses an isolated working directory and the same checks as
run_python.py, including the native exit status and F11 output validation.
"""
from pathlib import Path

import pytest

from conftest import run_in_subprocess
from forecast.run_regression import PY_CASES, describe_returncode


RUNNER = Path(__file__).resolve().parent / "forecast" / "run_python.py"


@pytest.mark.parametrize("case", PY_CASES)
def test_forecast_regression(case, tmp_path):
    # Reuse the runner instead of duplicating its marker/output checks.
    # The subprocess import guard in conftest supplies the exact package
    # location; the runner checks it again before each Python script.
    logs = tmp_path / "logs"
    script = (
        "import runpy, sys\n"
        f"sys.argv = [{str(RUNNER)!r}, '--cases', {case!r}, "
        f"'--logs', {str(logs)!r}, '--expected-gretl', "
        "str(Path(gretl.__file__).resolve())]\n"
        f"sys.path.insert(0, {str(RUNNER.parent)!r})\n"
        f"runpy.run_path({str(RUNNER)!r}, run_name='__main__')\n"
    )
    result = run_in_subprocess(script, timeout=3700)
    logfile = logs / f"python_{case}.txt"
    output = result.stdout + "\n" + result.stderr
    if logfile.exists():
        output += "\n" + logfile.read_text(encoding="utf-8", errors="replace")
    assert result.returncode == 0, (
        f"exit={describe_returncode(result.returncode)}\n{output}"
    )
    assert "REGRESSION: ALL OK" in result.stdout, output
