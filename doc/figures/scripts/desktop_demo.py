#!/usr/bin/env python3
"""Open a native gretl4py plot in a real Matplotlib window for the manual."""

import argparse
from pathlib import Path
import sys

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--backend", choices=("TkAgg", "QtAgg"), default="TkAgg")
    args = parser.parse_args()
    if not sys.platform.startswith("linux"):
        parser.error("The reference GUI screenshot is generated on GNU/Linux.")

    import matplotlib
    matplotlib.use(args.backend)
    import matplotlib.pyplot as plt
    import gretl

    repo = Path(__file__).resolve().parents[3]
    module = Path(gretl.__file__).resolve()
    if module.is_relative_to(repo):
        raise RuntimeError(f"Refusing a source-checkout import: {module}")
    executor = Path(gretl.about()["built_in_strings"]["gnuplot"]).resolve()
    expected = module.parent / ("gp-executor.exe" if sys.platform == "win32"
                                else "gp-executor")
    if executor != expected.resolve() or not executor.is_file():
        raise RuntimeError(f"Expected the installed gp-executor: {expected}")

    d = gretl.get_data("denmark.gdt", quiet=True)
    previous = gretl.get_plot_auto_show()
    gretl.set_plot_auto_show(False)
    try:
        fig = d.plot("LRM", time_series=True, with_lines=True,
                     width=900, height=560)
        fig.canvas.manager.set_window_title(f"gretl4py - {args.backend}")
        plt.show(block=True)
    finally:
        gretl.set_plot_auto_show(previous)
        plt.close("all")


if __name__ == "__main__":
    main()
