#!/usr/bin/env python3
"""Run documented gretl4py examples against the installed package on Linux.

This is a manual smoke-test campaign, not part of pytest. Each example runs
unchanged in a fresh interpreter and work directory. Exit status is not a
numerical correctness or graphical fidelity assertion.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass


ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = 'gretl/examples'


@dataclass(frozen=True)
class Case:
    group: str
    path: str
    args: tuple[str, ...] = ()
    timeout: int = 120


def cases() -> list[Case]:
    # Explicit inventory: do not accidentally execute developer scratch files.
    result = []

    def add(group, directory, names, timeout=120):
        result.extend(Case(group, f'{directory}/{name}.py', timeout=timeout)
                      for name in names.split())

    add('estimators', f'{EXAMPLES}/estimators',
        'ar ar1 arima biprobit dpanel duration garch heckit hsk intreg lad '
        'logistic logit midas mpols negbin ols panel poisson probit quantreg '
        'tobit tsls var vecm wls')
    add('packages', f'{EXAMPLES}/packages',
        'bace baytool bma bvar criteria gig parma svar tvc', 900)
    add('packages', 'demo/stable', 'GFE packages', 900)
    add('stable', 'demo/stable',
        'accessors bundles data_management estimators forecast matrices '
        'matrices_slicing module_related_tools plots summary tdisagg', 300)
    add('principles', f'{EXAMPLES}/Principles_of_Econometrics_4th_edition',
        ' '.join(f'chapter_{i}' for i in range(5, 17)), 300)
    result.append(Case('plots', f'{EXAMPLES}/plots/gretl4py_plot_gallery.py',
                       ('--mode', 'test', '--verbose'), 300))
    add('plots', f'{EXAMPLES}/plots', 'midas_plot plots_bars')
    add('interop', f'{EXAMPLES}/data_management',
        'df2dict nparray2dict sample series2dict slice')
    add('interop', f'{EXAMPLES}/hansl', 'scripts uservar')
    add('interop', f'{EXAMPLES}/module_related_tools', 'set')
    add('interop', f'{EXAMPLES}/filters', 'filters')
    add('interop', f'{EXAMPLES}/tests', 'tests')
    for name in ('Linear Regression Models/ols',
                 'Time Series Analysis/arima_artificial',
                 'Time Series Analysis/arima_sunspot'):
        result.append(Case('interop', f'{EXAMPLES}/statsmodels/{name}.py',
                           timeout=300))
    add('mpi', 'demo/stable', 'mpi', 300)
    for name in ('arma_speed', 'arima_speed_bjg', 'probit_speed',
                 'gretlmatrix_vs_numpy'):
        args = ('--reps', '1', '--warmup', '1')
        if name == 'gretlmatrix_vs_numpy':
            args += ('--size', '64')
        result.append(Case('speed', f'demo/speed/{name}.py', args, 300))
    return result


# Execute the actual source example without pre-importing gretl: some examples
# configure verbosity or BLAS threads before importing it. Guard the first
# import and verify the runtime after execution.
WORKER = r'''
import importlib.machinery
import importlib.util
import json
import runpy
import sys
from pathlib import Path

root, metadata, script, *args = sys.argv[1:]
root = Path(root).resolve()
metadata = Path(metadata)
spec = importlib.util.find_spec('gretl')
if spec is None or spec.origin is None:
    raise RuntimeError('Install gretl4py into the selected Python environment')
origin = Path(spec.origin).resolve()
if origin.is_relative_to(root):
    raise RuntimeError(f'Refusing source-tree gretl import: {origin}')
expected_record = json.loads(metadata.read_text(encoding='utf-8')) if script else None
if expected_record is not None and origin != Path(expected_record['package']):
    raise RuntimeError(f'Unexpected gretl import: {origin}')

class GuardGretlImport:
    def find_spec(self, fullname, path=None, target=None):
        if fullname == 'gretl':
            spec = importlib.machinery.PathFinder.find_spec(fullname, path, target)
            if spec is None or spec.origin is None or Path(spec.origin).resolve() != origin:
                raise ImportError(f'Refusing unexpected gretl import: {spec}')
            return spec
        return None

sys.meta_path.insert(0, GuardGretlImport())

def runtime_record():
    import gretl
    import gretl._gretl as native
    package = origin.parent
    native_path = Path(native.__file__).resolve()
    if Path(gretl.__file__).resolve() != origin or not native_path.is_relative_to(package):
        raise RuntimeError(f'Unexpected native extension: {native_path}')
    info = gretl.about()
    paths = info['built_in_strings']
    for key, expected in (('gretldir', package), ('dotdir', package / 'tmp'),
                          ('gnuplot', package / 'gp-executor')):
        actual = Path(paths[key]).resolve()
        if actual != expected.resolve():
            raise RuntimeError(f'Unexpected {key}: {actual}; expected {expected}')
    if not (package / 'gp-executor').is_file():
        raise RuntimeError('Missing bundled gp-executor')
    return dict(package=str(origin), native=str(native_path),
                version=str(info['mod_ver']), libgretl=str(info['lg_ver']),
                executor=str(paths['gnuplot']), dotdir=str(paths['dotdir']),
                python=sys.executable)

if not script:
    metadata.write_text(json.dumps(runtime_record(), indent=2) + '\n', encoding='utf-8')
else:
    print(f'[expected runtime] {origin}', flush=True)
    script = Path(script).resolve()
    if not script.is_relative_to(root):
        raise RuntimeError(f'Unexpected example path: {script}')
    sys.argv = [str(script), *args]
    sys.path.insert(0, str(script.parent))
    try:
        runpy.run_path(str(script), run_name='__main__')
    except SystemExit as exc:
        if exc.code not in (0, None):
            raise
    if 'gretl' not in sys.modules:
        raise RuntimeError('Example did not import gretl')
    if runtime_record() != expected_record:
        raise RuntimeError('Installed runtime changed during the campaign')
    print('[runtime verified]', flush=True)
'''


def child_env() -> dict[str, str]:
    env = os.environ.copy()
    # Let the installed package initialize its own paths, rather than inheriting
    # overrides from a native gretl session or another gretl4py checkout.
    for name in ('PYTHONPATH', 'PYTHONHOME', 'GRETL_HOME', 'GRETL_DATA_PATH',
                 'GRETL_PLUGIN_PATH', 'GRETL_LIB_NAME', 'GRETL4PY_DOTDIR',
                 'GRETL4PY_PLOT_QUEUE'):
        env.pop(name, None)
    env['MPLBACKEND'] = 'Agg'
    return env


def run_child(command, cwd: Path, log: Path, timeout: int, env):
    start = time.monotonic()
    with log.open('wb') as output:
        p = subprocess.Popen(command, cwd=cwd, env=env, stdin=subprocess.DEVNULL,
                             stdout=output, stderr=subprocess.STDOUT,
                             start_new_session=True)
        try:
            rc = p.wait(timeout=timeout)
            status = 'PASS' if rc == 0 else 'FAIL'
            if rc < 0:
                status = 'SIGNAL'
        except (subprocess.TimeoutExpired, KeyboardInterrupt) as exc:
            # Kill the process group, including child gp-executor/MPI processes
            # which have not themselves moved into another process group.
            try:
                os.killpg(p.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            rc = p.wait()
            if isinstance(exc, KeyboardInterrupt):
                raise
            status = 'TIMEOUT'
    return status, rc, time.monotonic() - start


def main() -> int:
    inventory = cases()
    groups = sorted({case.group for case in inventory})
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--group', choices=groups, action='append',
                        help='repeat to select multiple groups (default: estimators)')
    parser.add_argument('--filter', default='', help='substring of relative example path')
    parser.add_argument('--list', action='store_true', help='list cases without importing gretl')
    parser.add_argument('--timeout', type=int, help='override per-example timeout in seconds')
    parser.add_argument('--output-dir', type=Path, help='new directory for logs and results')
    args = parser.parse_args()
    if args.timeout is not None and args.timeout <= 0:
        parser.error('--timeout must be positive')
    chosen = args.group or (groups if args.list else ['estimators'])
    selected = [c for c in inventory if c.group in chosen
                and args.filter.lower() in c.path.lower()]
    if args.list:
        for c in selected:
            print(f'{c.group:12} {c.path}')
        print(f'{len(selected)} selected; experimental demo/unstable is not run.')
        return 0
    if not selected:
        parser.error('no matching examples')
    if sys.platform != 'linux':
        parser.error('this headless campaign is intended for Linux; GUI/platform testing is separate')
    if sys.version_info < (3, 12):
        parser.error('Python 3.12 or later required')
    if args.output_dir:
        out = args.output_dir.resolve()
        if out.is_relative_to(ROOT / 'gretl'):
            parser.error('do not write campaign output inside the source package')
        out.mkdir(parents=True, exist_ok=False)
    else:
        out = Path(tempfile.mkdtemp(prefix='gretl4py-examples-')).resolve()
    print(f'Output: {out}', flush=True)
    if set(chosen) & {'packages', 'principles', 'mpi'}:
        print('Selected examples may install function packages in the installed runtime.',
              flush=True)
    env = child_env()
    metadata = out / 'runtime.json'
    base = [sys.executable, '-E', '-P', '-u', '-c', WORKER, str(ROOT), str(metadata)]
    preflight = out / 'preflight'
    preflight.mkdir()
    status, _, _ = run_child(base + [''], preflight, out / 'preflight.log', 60, env)
    if status != 'PASS' or not metadata.is_file():
        print(f'Preflight {status}: see {out / "preflight.log"}', file=sys.stderr)
        return 2
    print(metadata.read_text(encoding='utf-8').strip(), flush=True)
    counts = {}
    fields = ['group', 'path', 'status', 'returncode', 'seconds', 'log']
    with (out / 'results.csv').open('w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        for i, c in enumerate(selected, 1):
            case_dir = out / f'{i:03d}_{Path(c.path).stem}'
            case_dir.mkdir()
            log = case_dir / 'run.log'
            work = case_dir / 'work'
            work.mkdir()
            print(f'[{i:02d}/{len(selected):02d}] {c.path}', flush=True)
            script = ROOT / c.path
            if not script.is_file():
                log.write_text(f'Missing source example: {script}\n', encoding='utf-8')
                status, rc, elapsed = 'MISSING', None, 0.0
            else:
                status, rc, elapsed = run_child(base + [str(script), *c.args], work,
                                                log, args.timeout or c.timeout, env)
            counts[status] = counts.get(status, 0) + 1
            writer.writerow(dict(group=c.group, path=c.path, status=status,
                                 returncode=rc, seconds=f'{elapsed:.3f}',
                                 log=str(log.relative_to(out))))
            f.flush()
            print(f'  {status} ({elapsed:.2f}s)' +
                  (f' — {log}' if status != 'PASS' else ''), flush=True)
    print('Summary: ' + ', '.join(f'{k}={v}' for k, v in sorted(counts.items())))
    print(f'Results: {out / "results.csv"}')
    return 0 if counts.get('PASS', 0) == len(selected) else 1


if __name__ == '__main__':
    raise SystemExit(main())
