#!/usr/bin/env python3
"""F10: forecast plots, using only the installed gretl4py runtime.

No external gnuplot/gptranslate executable, no changes to installed data.
The numerical baseline is the same forecast without plotting (F01-F09
validate the forecasting algorithms independently). Plot coordinates are
checked against the returned bundle, including both prediction bounds.
"""
import os
from pathlib import Path
import sys
import tempfile
import traceback
from unittest.mock import patch

import numpy as np
import gretl
import matplotlib
import matplotlib.pyplot as plt
from matplotlib.figure import Figure
from matplotlib.collections import LineCollection

START, END = '1985:1', '1987:3'
MIXED = '1984:1'
EST = ('1974:1', '1984:4')
# gnuplot serializes forecast data with ten significant digits.
PLOT_TOL = dict(rtol=2e-9, atol=2e-8)
NUM_TOL = dict(rtol=1e-9, atol=1e-9)
FAILURES = []


def array(x):
    if isinstance(x, gretl.Matrix):
        return np.asarray(x.to_numpy()).reshape(x.rows, x.cols).copy()
    return np.asarray(x).copy()


def compare(a, b, label, **tol):
    np.testing.assert_allclose(a, b, err_msg=label, **tol)


def snapshot(b):
    assert isinstance(b, gretl.Bundle), type(b)
    return {k: array(b[k]) if isinstance(b[k], gretl.Matrix) else b[k]
            for k in ('fcast', 'fcse', 'lower', 'upper', 'alpha', 'coverage',
                      't1', 't2', 'method', 'transform', 'correction', 'a0',
                      'depvar', 'eval_obs', 'eval_stats') if k in b.keys()}


def same_bundle(b, ref):
    now = snapshot(b)
    assert now.keys() == ref.keys(), (now.keys(), ref.keys())
    for k, expected in ref.items():
        if isinstance(expected, str):
            assert now[k] == expected, (k, now[k], expected)
        else:
            compare(now[k], expected, k, **NUM_TOL)


def line_xy(line):
    # Converted x coordinates work with numeric and date axes alike.
    x = np.asarray(line.get_xdata(orig=False), dtype=float).ravel()
    y = np.asarray(line.get_ydata(orig=False), dtype=float).ravel()
    keep = np.isfinite(x) & np.isfinite(y)
    return x[keep], y[keep]


def matching_line(ax, values, label):
    values = np.asarray(values).ravel()
    assert np.all(np.isfinite(values)), label
    for line in ax.lines:
        x, y = line_xy(line)
        if len(y) == len(values) and np.allclose(y, values, **PLOT_TOL):
            return x
    raise AssertionError(f'{label}: no matching line; line sizes='
                         f'{[len(line_xy(line)[1]) for line in ax.lines]}')


def check_figure(fig, b, actual):
    assert isinstance(fig, Figure), type(fig)
    assert len(fig.axes) == 1, len(fig.axes)
    ax = fig.axes[0]
    values = array(b['fcast']).ravel()
    x = matching_line(ax, values, 'forecast line')
    xa = matching_line(ax, actual, 'observed line')
    compare(x, xa, 'forecast/observed x coordinates', rtol=0, atol=1e-7)
    assert np.all(np.diff(x) > 0), x

    # For these short samples libgretl uses vertical error bars, not bands.
    # Read the actual endpoints from Matplotlib collections (not labels,
    # which depend on the locale). Ignore empty/missing-value segments.
    bars = []
    for collection in ax.collections:
        if isinstance(collection, LineCollection):
            for segment in collection.get_segments():
                a = np.asarray(segment, dtype=float)
                if a.shape == (2, 2) and np.all(np.isfinite(a)):
                    if abs(a[0, 0] - a[1, 0]) <= 1e-7:
                        bars.append((a[0, 0], min(a[:, 1]), max(a[:, 1])))
    if 'lower' in b.keys():
        lo = array(b['lower']).ravel()
        hi = array(b['upper']).ravel()
        assert 0 < len(lo) == len(hi) <= len(x)
        expected = np.column_stack((x[-len(lo):], lo, hi))
        bars = np.asarray(sorted(bars), dtype=float).reshape(-1, 3)
        assert bars.shape == expected.shape, ('error bars', bars.shape, expected.shape)
        compare(bars[:, 0], expected[:, 0], 'interval x coordinates', rtol=0, atol=1e-7)
        compare(bars[:, 1:], expected[:, 1:], 'prediction bounds', **PLOT_TOL)
    else:
        assert not bars, 'unexpected prediction intervals'
    fig.canvas.draw()
    print(f'    plotted points={len(values)}, intervals={len(bars)}')


def attempt(label, fn):
    print(f'\n--- {label} ---', flush=True)
    before = set(plt.get_fignums())
    try:
        fn()
        print(f'  {label}: OK', flush=True)
    except Exception:
        FAILURES.append(label)
        traceback.print_exc(file=sys.stdout)
        print(f'  {label}: FAIL', flush=True)
    finally:
        for number in set(plt.get_fignums()) - before:
            plt.close(number)


def check_no_plot(m, args, opts, ref):
    before = set(plt.get_fignums())
    for extra in ({}, {'plot': 'none'}, {'plot': 'display', 'quiet': True}):
        b, fig = m.fcast(*args, **opts, **extra)
        assert fig is None, (extra, type(fig))
        same_bundle(b, ref)
        assert set(plt.get_fignums()) == before, extra


def plot_case(m, d, name, args, opts, transform=False, policy=False):
    # A quiet baseline does not exercise the plot-generation code path.
    b0, fig0 = m.fcast(*args, quiet=True, plot='none', **opts)
    assert fig0 is None
    ref = snapshot(b0)
    actual = array(d.get_series(name)).ravel()[int(b0['t1'])-1:int(b0['t2'])]
    if transform:
        actual = np.exp(actual)
    before = set(plt.get_fignums())
    b, fig = m.fcast(*args, plot='display', quiet=False, **opts)
    same_bundle(b, ref)
    check_figure(fig, b, actual)
    assert len(set(plt.get_fignums()) - before) == 1
    if policy:
        # A plot with no explicit quiet option must also create a Figure.
        b2, fig2 = m.fcast(*args, plot='display', **opts)
        same_bundle(b2, ref)
        check_figure(fig2, b2, actual)
        assert fig2 is not fig
        check_no_plot(m, args, opts, ref)
        # Auto-show controls GUI presentation, not figure creation.
        # Spy on pyplot.show to avoid opening interactive windows in tests.
        with patch.object(plt, 'show') as show:
            gretl.set_plot_auto_show(False)
            b3, fig3 = m.fcast(*args, plot='display', **opts)
            assert isinstance(fig3, Figure)
            show.assert_not_called()
            same_bundle(b3, ref)
            try:
                gretl.set_plot_auto_show(True)
                b4, fig4 = m.fcast(*args, plot='display', **opts)
                assert isinstance(fig4, Figure)
                show.assert_called_once_with(block=False)
                same_bundle(b4, ref)
            finally:
                gretl.set_plot_auto_show(False)
        # Prior figures and bundles must remain valid after subsequent calls.
        same_bundle(b0, ref)
        same_bundle(b, ref)
        check_figure(fig, b, actual)
        print('    plot policy, auto-show and figure lifetime: OK')
    return b, fig


def denmark(factory, **kw):
    d = gretl.get_data('denmark.gdt')
    d.sample(*EST)
    m = factory(data=d, **kw).fit()
    d.sample(full=True)
    return d, m


def main():
    home = Path(gretl.__file__).resolve().parent
    executor = home / ('gp-executor.exe' if os.name == 'nt' else 'gp-executor')
    print('Python:', sys.version.split()[0])
    print('Module:', gretl.__file__)
    print('NumPy:', np.__version__, 'Matplotlib:', matplotlib.__version__)
    print('Backend:', matplotlib.get_backend())
    print('Bundled executor:', executor)
    assert executor.is_file(), executor
    assert Path(gretl.gretldir).resolve() == home, (gretl.gretldir, home)
    original = gretl.get_plot_auto_show()
    gretl.set_plot_auto_show(False)
    try:
        d, m = denmark(lambda **kw: gretl.ols('LRM 0 LRY IBO IDE', **kw))
        attempt('OLS / static / plot policy',
                lambda: plot_case(m,d,'LRM',(START,END),{},policy=True))
        for mode in (1, 2, 3):
            attempt(f'OLS / exponentiate={mode}', lambda mode=mode:
                    plot_case(m,d,'LRM',(START,END),{'exponentiate':mode},transform=True))

        def saved_plot():
            # Explicit filename is a native script-output request; no Figure.
            # Do not assume a .py sidecar: only display is routed through
            # GretlPlot::filename() by the supplied FCAST wrapper.
            with tempfile.TemporaryDirectory(prefix='f10_') as tmp:
                path = Path(tmp) / 'forecast.gp'
                b0, _ = m.fcast(START,END,quiet=True,plot='none')
                b, fig = m.fcast(START,END,plot=str(path),quiet=False)
                assert fig is None, type(fig)
                assert path.is_file() and path.stat().st_size > 0, path
                same_bundle(b,snapshot(b0))
                print('    saved native script:', path.name, path.stat().st_size, 'bytes')
        attempt('OLS / explicit plot filename', saved_plot)

        def named_plot():
            b0, _ = m.fcast(START,END,quiet=True,plot='none')
            b, fig = m.fcast(START,END,'f10_saved',plot='display')
            # Named NSE forecasts imply --quiet in libgretl.
            assert fig is None, type(fig)
            same_bundle(b,snapshot(b0))
            actual = array(d.get_series('f10_saved')).ravel()[44:55]
            compare(actual,array(b['fcast']).ravel(),'named series',**NUM_TOL)
        attempt('OLS / named forecast suppresses plot', named_plot)

        d, m = denmark(lambda **kw: gretl.ols('LRM 0 LRM(-1) LRY IBO IDE', **kw))
        attempt('OLS / dynamic', lambda: plot_case(m,d,'LRM',(START,END),{'dynamic':True}))
        attempt('OLS / mixed auto', lambda: plot_case(m,d,'LRM',(MIXED,END),{}))
        attempt('OLS / recursive k=2', lambda: plot_case(m,d,'LRM',(START,END,2),{'recursive':True}))

        d = gretl.get_data('denmark.gdt')
        d.diff('LRM LRY IBO IDE')
        d.sample(*EST)
        m = gretl.ols('d_LRM 0 d_LRY d_IBO d_IDE',data=d).fit()
        d.sample(full=True)
        for mode in ('static','dynamic','auto'):
            opts = {'integrate':True}
            if mode != 'auto': opts[mode] = True
            attempt('OLS / integrate / '+mode,lambda opts=opts:
                    plot_case(m,d,'LRM',(MIXED,END),opts))

        factories = (
            ('VAR',gretl.var,dict(order=2,ylist='LRM LRY')),
            ('VECM',gretl.vecm,dict(order=2,rank=1,ylist='LRM LRY')),
            ('SUR',gretl.system,dict(method='sur',equations=[
                'LRM 0 LRM(-1) LRY(-1)','LRY 0 LRM(-1) LRY(-1)'])),
        )
        for label, factory, kw in factories:
            d,m = denmark(factory,**kw)
            for name in ('LRM','LRY'):
                attempt(label+' / '+name, lambda name=name:
                        plot_case(m,d,name,(START,END,name),{},policy=name=='LRM'))
            attempt(label+' / mixed auto',lambda:plot_case(m,d,'LRM',(MIXED,END,'LRM'),{}))
            def full_system():
                b0,_ = m.fcast(START,END,quiet=True,plot='none')
                b,fig = m.fcast(START,END,plot='display')
                assert fig is None, type(fig)
                same_bundle(b,snapshot(b0))
                assert array(b['fcast']).shape == (11,2)
            attempt(label+' / no selected variable',full_system)

        # Compare the Klein plot with its own bundle; F09c independently
        # verifies the now-merged forecast variance corrections.
        d = gretl.get_data('klein.gdt')
        d.new_series('W = Wp + Wg')
        d.new_series('A = t + (1918 - 1931)')
        d.new_series('K1 = K(-1)')
        d.sample('1921','1937')
        m = gretl.system(method='3sls', equations=['C 0 P P(-1) W',
            'I 0 P P(-1) K1','Wp 0 X X(-1) A'], identities=[
            'P = X - T - Wp','W = Wp + Wg','X = C + I + G','K = K1 + I'],
            endogs='C I Wp P W X K',data=d).fit()
        d.sample(full=True)
        for name in ('C','K'):
            attempt('Klein / '+name,lambda name=name:
                    plot_case(m,d,name,('1938','1941',name),{}))
    finally:
        gretl.set_plot_auto_show(original)
    if FAILURES:
        print('\nF10: FAIL:', ', '.join(FAILURES))
        raise SystemExit(1)
    print('\nF10: ALL OK')


if __name__ == '__main__':
    main()
