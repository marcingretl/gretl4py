#!/usr/bin/env python3
"""Run the consolidated forecast regression suite, keeping per-script logs."""
import argparse
from datetime import datetime
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
REPO_ROOT = ROOT.parent.parent
CORE = ('F01_F05', 'F06', 'F07', 'F08', 'F09', 'F09b', 'F09c')
PY_CASES = CORE + ('F10', 'F11', 'F11_output', 'F12')
HANS_CASES = CORE + ('F11',)
MODELS = {'OLS': 1, 'VAR': 2, 'VECM': 2, 'SUR': 2}
MODES = {'default': (True, True), 'stats-only': (False, True),
         'no-stats': (True, False), 'quiet': (False, False)}


# Windows returns NTSTATUS values for native crashes, not Python exceptions.
# Retain the decimal code for comparison with existing regression logs.
_NTSTATUS = {
    0xC0000005: 'STATUS_ACCESS_VIOLATION',
    0xC000001D: 'STATUS_ILLEGAL_INSTRUCTION',
    0xC0000094: 'STATUS_INTEGER_DIVIDE_BY_ZERO',
    0xC00000FD: 'STATUS_STACK_OVERFLOW',
    0xC0000135: 'STATUS_DLL_NOT_FOUND',
    0xC0000139: 'STATUS_ENTRYPOINT_NOT_FOUND',
    0xC0000374: 'STATUS_HEAP_CORRUPTION',
    0xC0000409: 'STATUS_STACK_BUFFER_OVERRUN',
}


def describe_returncode(rc):
    """Keep the original return code and identify common native crashes."""
    if os.name == 'nt':
        code = rc & 0xFFFFFFFF
        if code >= 0x80000000:
            return f'{rc} (0x{code:08X}, {_NTSTATUS.get(code, "NTSTATUS")})'
    elif rc < 0:
        import signal
        try:
            return f'{rc} ({signal.Signals(-rc).name})'
        except ValueError:
            pass
    return str(rc)


def python_command(script, expected_origin=None):
    # Resolve gretl before running the original script, without importing the
    # native extension early or altering its NumPy/gretl import order.
    # Each script retains its own __file__, argv and working directory.
    guard = (
        'import importlib.util, runpy, sys\n'
        'from pathlib import Path\n'
        'script = Path(sys.argv[1]).resolve()\n'
        'sys.argv = sys.argv[1:]\n'
        'sys.path[0] = str(script.parent)\n'
        'spec = importlib.util.find_spec("gretl")\n'
        'if spec is None or spec.origin is None:\n'
        '    raise RuntimeError("An installed gretl package is required")\n'
        'origin = Path(spec.origin).resolve()\n'
        f'if origin.is_relative_to(Path({str(REPO_ROOT)!r})):\n'
        '    raise RuntimeError(f"Tests must use installed gretl: {origin}")\n'
    )
    if expected_origin is not None:
        guard += (
            f'if origin != Path({str(expected_origin)!r}):\n'
            '    raise RuntimeError(f"Subprocess imported a different gretl package: {origin}")\n'
        )
    guard += 'runpy.run_path(str(script), run_name="__main__")\n'
    return [sys.executable, '-u', '-X', 'faulthandler', '-c', guard, str(script)]


def expected_markers(suite, case):
    if case == 'F01_F05':
        if suite == 'hansl':
            return ['F01-F05: ALL OK']
        return [f'F{i:02}: ALL OK' for i in range(1, 6)]
    if case == 'F11' and suite == 'hansl':
        return ['F11-native: ALL OK']
    if case == 'F11_output':
        return ['F11-output: ALL OK']
    return [f'{case}: ALL OK']


def check_output(text):
    """Verify actual printed forecast rows and statistics in each marked block."""
    lines = text.splitlines()
    errors = []
    for model, count in MODELS.items():
        for mode, (tables, stats) in MODES.items():
            label = f'{model} {mode}'
            starts = [i for i, line in enumerate(lines) if line.strip() == f'F11_OUTPUT_BEGIN {label}']
            ends = [i for i, line in enumerate(lines) if line.strip() == f'F11_OUTPUT_END {label}']
            if len(starts) != 1 or len(ends) != 1 or starts[0] >= ends[0]:
                errors.append(f'{label}: missing, duplicate or reversed output markers')
                continue
            block = lines[starts[0]+1:ends[0]]
            nrows = sum(bool(re.match(r'^\s*198[567]:[1-4]\s+[-+\d.]', line)) for line in block)
            nstats = sum('Forecast evaluation statistics' in line for line in block)
            want_rows, want_stats = (11 * count if tables else 0), (count if stats else 0)
            if (nrows, nstats) != (want_rows, want_stats):
                errors.append(f'{label}: rows={nrows} (expected {want_rows}), '
                              f'statistics={nstats} (expected {want_stats})')
    return errors


def main(default_suite='both'):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--suite', choices=('hansl', 'python', 'both'), default=default_suite)
    p.add_argument('--cases', nargs='+', choices=PY_CASES, help='Default: all cases for the selected suite')
    p.add_argument('--gretlcli', default='gretlcli', help='Native gretlcli executable or absolute path')
    p.add_argument('--expected-gretl', type=Path, help=argparse.SUPPRESS)
    p.add_argument('--reps', type=int, default=250, help='F12 stress iterations')
    p.add_argument('--timeout', type=int, default=3600, help='Per-script timeout in seconds')
    p.add_argument('--logs', type=Path, help='New directory for logs (default: timestamped directory)')
    a = p.parse_args()
    if a.reps < 1 or a.timeout < 1:
        p.error('--reps and --timeout must be positive')
    suites = ('hansl', 'python') if a.suite == 'both' else (a.suite,)
    tasks = [(s, c) for s in suites for c in (HANS_CASES if s == 'hansl' else PY_CASES)
             if a.cases is None or c in a.cases]
    if not tasks:
        p.error('No selected cases apply to this suite')
    if a.cases and any(c not in {case for _, case in tasks} for c in a.cases):
        p.error('One or more selected cases do not apply to the selected suite')
    exe = shutil.which(a.gretlcli) if any(s == 'hansl' for s, _ in tasks) else None
    if any(s == 'hansl' for s, _ in tasks) and not exe:
        p.error(f'gretlcli not found: {a.gretlcli}; pass --gretlcli /path/to/gretlcli or use --suite python')
    if exe:
        exe = str(Path(exe).resolve())
    logdir = (a.logs or ROOT / 'logs' / datetime.now().strftime('%Y%m%d-%H%M%S-%f')).resolve()
    logdir.mkdir(parents=True, exist_ok=False)
    env = os.environ.copy()
    # English output is required for the F11 statistics-heading check.
    env.update(LC_ALL='C', LANG='C', LANGUAGE='C')
    # Keep assertions enabled and avoid accidental imports from a checkout.
    env.pop('PYTHONOPTIMIZE', None)
    env.pop('PYTHONPATH', None)
    failed = []
    summary = [f'Python runner: {sys.executable}', f'Native CLI: {exe or "not selected"}',
               f'Cases: {len(tasks)}', f'Logs: {logdir}']
    for line in summary:
        print(line, flush=True)
    for suite, case in tasks:
        name = f'{suite}_{case}'
        work = logdir / 'work' / name
        work.mkdir(parents=True)
        logfile = logdir / f'{name}.txt'
        if suite == 'hansl':
            cmd = [exe, '-b', str(ROOT / 'hansl' / f'forecast_{case}.inp')]
        else:
            cmd = python_command(ROOT / 'python' / f'forecast_{case}.py', a.expected_gretl)
            if case == 'F12':
                cmd += ['--reps', str(a.reps)]
        print(f'RUN  {name}', flush=True)
        errors = []
        try:
            with logfile.open('wb') as out:
                rc = subprocess.run(cmd, cwd=work, env=env, stdout=out,
                                    stderr=subprocess.STDOUT, timeout=a.timeout).returncode
            if rc != 0:
                errors.append(f'exit={describe_returncode(rc)}')
        except (OSError, subprocess.TimeoutExpired) as exc:
            errors.append(str(exc))
        text = logfile.read_text(encoding='utf-8', errors='replace') if logfile.exists() else ''
        # F11/F12 have their own child processes: identify Windows crashes
        # reported by faulthandler even when the outer script exits with 1.
        for status in dict.fromkeys(re.findall(r'Windows fatal exception: code (0x[0-9a-fA-F]+)', text)):
            code = int(status, 16)
            errors.append(f'child native exception: {status} ({_NTSTATUS.get(code, "NTSTATUS")})')
        actual_lines = {line.strip() for line in text.splitlines()}
        for marker in expected_markers(suite, case):
            if marker not in actual_lines:
                errors.append(f'missing success marker: {marker}')
        # Native scripts can report failed assertions without a nonzero exit.
        if re.search(r'^\s*(?!\?)[^\n]*:\s*FAIL\s*$', text, flags=re.MULTILINE):
            errors.append('explicit FAIL marker')
        if (suite, case) in (('hansl', 'F11'), ('python', 'F11_output')):
            errors += check_output(text)
        if errors:
            failed.append(name)
            line = f'FAIL {name}: ' + '; '.join(errors)
        else:
            line = f'PASS {name}'
        print(line, flush=True)
        summary.append(line)
    last = f'REGRESSION: {len(tasks)-len(failed)}/{len(tasks)} PASS'
    summary.append(last)
    if failed:
        summary.append('FAILED: ' + ', '.join(failed))
    else:
        summary.append('REGRESSION: ALL OK')
    (logdir / 'summary.txt').write_text('\n'.join(summary)+'\n', encoding='utf-8')
    print('\n'.join(summary[-2:]), flush=True)
    return int(bool(failed))


if __name__ == '__main__':
    sys.exit(main())
