#!/usr/bin/env python3
"""F11: print options through the Python wrapper; runner checks the output."""
from forecast_F11 import setup, snapshot, equal
import gretl


def main():
    for kind in ('ols', 'var', 'vecm', 'sur'):
        d, m = setup(kind)
        base, fig = m.fcast(45, 55, quiet=True)
        assert isinstance(base, gretl.Bundle) and fig is None
        ref = snapshot(base)
        for mode, options in [('default', {}), ('stats-only', {'stats_only': True}),
                              ('no-stats', {'no_stats': True}), ('quiet', {'quiet': True})]:
            print(f'F11_OUTPUT_BEGIN {kind.upper()} {mode}', flush=True)
            b, fig = m.fcast(45, 55, **options)
            print(f'F11_OUTPUT_END {kind.upper()} {mode}', flush=True)
            assert fig is None
            equal(b, ref)
            equal(base, ref)
    print('F11-output: ALL OK', flush=True)


if __name__ == '__main__':
    main()
