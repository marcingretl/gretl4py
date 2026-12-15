"""Plot-size regressions against the installed gretl4py runtime."""

import pytest

from conftest import run_in_subprocess


# Isolate the native plotting state and Matplotlib's figure registry.
# Linux can use Agg; Windows and macOS exercise the requested QtAgg backend.
_SETUP = """
import sys
import matplotlib
if sys.platform.startswith("linux"):
    matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.figure import Figure

gretl.set_plot_auto_show(False)

def check_size(fig, expected):
    assert isinstance(fig, Figure), type(fig)
    try:
        actual = fig.canvas.get_width_height()
        assert actual == expected, (expected, actual)
    finally:
        plt.close(fig)

def dataset():
    return gretl.get_data("denmark.gdt", quiet=True)
"""


def _run(body):
    result = run_in_subprocess(_SETUP + "\n" + body, timeout=60)
    assert result.returncode == 0, result.stdout + "\n" + result.stderr


@pytest.mark.parametrize("width,height", [
    (1200, 800), (1600, 600), (1004, 1004), (1237, 719),
])
def test_dataset_plot_size(width, height):
    _run(f"""
d = dataset()
fig = d.plot("LRM", time_series=True, with_lines=True,
             width={width}, height={height})
check_size(fig, ({width}, {height}))
""")


def test_plot_size_does_not_leak():
    _run("""
d = dataset()
check_size(d.plot("LRM", time_series=True, with_lines=True), (800, 600))
check_size(d.plot("LRM", time_series=True, with_lines=True,
                  width=1237, height=719), (1237, 719))
check_size(d.plot("LRM", time_series=True, with_lines=True), (800, 600))
""")


def test_matrix_plot_size():
    _run("""
m = gretl.Matrix([[1, 2], [2, 4], [3, 6], [4, 8]])
check_size(m.plot(width=1237, height=719), (1237, 719))
""")


@pytest.mark.parametrize("options,message", [
    ({"width": 1200}, "The options --width and --height must be given together"),
    ({"height": 800}, "The options --width and --height must be given together"),
    ({"width": 0, "height": 800}, "The plot width and height must be positive"),
    ({"width": 1200, "height": -800}, "The plot width and height must be positive"),
])
def test_invalid_plot_size(options, message):
    _run(f"""
d = dataset()
try:
    d.plot("LRM", time_series=True, **{options!r})
except (ValueError, RuntimeError) as exc:
    assert {message!r} in str(exc), str(exc)
else:
    raise AssertionError("Invalid dimensions were accepted")

# A failed request must not affect a subsequent valid plot.
check_size(d.plot("LRM", time_series=True, with_lines=True), (800, 600))
""")
