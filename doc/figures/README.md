# Manual figures

The plotting pipeline and model-class hierarchy are drawn in TikZ.
The statistical figures are generated from the installed gretl4py package,
using the bundled `denmark.gdt` dataset and the same specifications as
`usage_plotting.tex`. No numerical output is simulated or transcribed
from a terminal screenshot.

From `doc/`, with the intended Python interpreter and installed gretl4py:

```sh
make figures PYTHON=python
make rebuild
```

Generate the reference figures on Linux (Agg backend). The script checks
that gretl is imported from outside the source checkout and that the
configured plotting executor is the copy bundled with that installation.
It disables automatic display, saves each Figure as PDF and SVG, and closes it.
The plots and the generated LaTeX table are written to `figures/generated/`:

- `money_timeseries.pdf`: time-series plot of LRM;
- `confidence_ellipse.pdf`: joint 95% confidence region for two OLS coefficients;
- `var_irfs.pdf`: combined impulse responses for the two-variable VAR(2);
- the corresponding three `.svg` files for web documentation;
- `ols_coefficients.tex`: six-decimal coefficient estimates from the same
  OLS fit used for the confidence ellipse.

The manual can still be compiled without a working Python runtime. If a
figure or table is absent, LaTeX emits a warning and omits it. Before a
release, generate and visually review the plots and table, rebuild the manual,
and commit the generated files together with their source script.
The earlier PNG files are retained in the source tree as historical assets.

## Optional Jupyter example

The notebook is a separate executable example, not a screenshot source.
Use a kernel with the installed package and run all cells:

```sh
jupyter lab figures/scripts/gretl4py_demo.ipynb
```

## GUI screenshot (PNG)

The desktop screenshot documents the graphical user interface itself.
Capture a real window, including its toolbar; never simulate a GUI or
substitute a screenshot of a saved PDF.

For the desktop window, use a graphical session on GNU/Linux with
Tkinter available to Matplotlib:

```sh
python -P figures/scripts/desktop_demo.py --backend TkAgg
```

The reference capture is a real TkAgg window, with title bar and toolbar,
obtained from the installed gretl4py wheel under Xvfb and Openbox. Save a
replacement capture as `figures/generated/tkagg_window.png`.
Alternatively, use `--backend QtAgg` with a compatible Qt binding and
capture the corresponding window separately; update the caption and file
reference if substituting it in the manual. On KDE, Spectacle's
active-window capture is suitable. The script checks the installed runtime
and does not modify the package or its binaries. GUI behaviour is
backend-dependent: `fig.show()` may not work as expected, and a running
GUI event loop may be required. The script uses `plt.show(block=True)`.

Use `make rebuild` after adding the PNG file. It is optional at build
time, with a warning if absent, but should be reviewed before release.
Commit the screenshot and the generated numerical assets with their
source scripts. No notebook screenshot is required.
