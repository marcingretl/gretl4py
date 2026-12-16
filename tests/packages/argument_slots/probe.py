"""Run with the installed gretl4py, from the directory containing autoprobe.gfn."""
from pathlib import Path
from contextlib import redirect_stdout
from io import StringIO
import os
import gretl

print('Module:', gretl.__file__)
os.chdir(Path(__file__).resolve().parent)
pkg = gretl.include('autoprobe.gfn')
X = gretl.Matrix([[1.0], [2.0]])
cases = [
    ('auto_probe()', lambda: gretl.auto_probe(), 10),
    ('auto_probe(k=9)', lambda: gretl.auto_probe(k=9), 12),
    ('auto_probe(X, 9)', lambda: gretl.auto_probe(X, 9), 11),
    ('auto_probe(None, 9)', lambda: gretl.auto_probe(None, 9), 12),
    ('auto_gap()', lambda: gretl.auto_gap(), 739),
    ('auto_gap(a=8)', lambda: gretl.auto_gap(a=8), 839),
    ('auto_gap(k=5)', lambda: gretl.auto_gap(k=5), 735),
    ('auto_gap(X=X)', lambda: gretl.auto_gap(X=X), 729),
    ('auto_gap(7,X,9)', lambda: gretl.auto_gap(7, X, 9), 729),
    ('null_probe(k=9)', lambda: gretl.null_probe(k=9), 9),
    ('null_probe(None,9)', lambda: gretl.null_probe(None, 9), 9),
    ('default_gap(k=5)', lambda: gretl.default_gap(k=5), 705),
    ('auto_gap(X=X,k=5)', lambda: gretl.auto_gap(X=X, k=5), 725),
    ('auto_gap(k=5,X=X)', lambda: gretl.auto_gap(k=5, X=X), 725),
    ('auto_gap(8,k=5)', lambda: gretl.auto_gap(8, k=5), 835),
    ('auto_gap(8,None,k=5)', lambda: gretl.auto_gap(8, None, k=5), 835),
    ('auto_gap(quiet=True)', lambda: gretl.auto_gap(quiet=True), 739),
    ('default_gap(None,5)', lambda: gretl.default_gap(None, 5), 705),
    ('default_gap(7,k=5)', lambda: gretl.default_gap(7, k=5), 705),
    ('default_gap(k=5,a=7)', lambda: gretl.default_gap(k=5, a=7), 705),
    ('typed_gap()', lambda: gretl.typed_gap(), 220),
    ('typed_gap(k=5)', lambda: gretl.typed_gap(k=5), 216),
    ('typed_gap(i=3,b=False,k=5)', lambda: gretl.typed_gap(i=3,b=False,k=5), 306),
    ('typed_gap(None,None,None,5)', lambda: gretl.typed_gap(None,None,None,5), 216),
    ('required_gap(k=5)', lambda: gretl.required_gap(k=5), None),
    ('required_gap(None,5)', lambda: gretl.required_gap(None,5), None),
    ('required_gap(7,k=5) after error', lambda: gretl.required_gap(7,k=5), 705),
    ('required_gap()', lambda: gretl.required_gap(), None),
    ('required_matrix(k=5)', lambda: gretl.required_matrix(k=5), None),
    ('required_matrix(None,5)', lambda: gretl.required_matrix(None,5), None),
    ('required_matrix(X,k=5) after error', lambda: gretl.required_matrix(X,k=5), 7),
    ('default_gap(7,a=8)', lambda: gretl.default_gap(7,a=8), None),
    ('default_gap(unknown=5)', lambda: gretl.default_gap(unknown=5), None),
    ('default_gap(k=5) after error', lambda: gretl.default_gap(k=5), 705),
]
# None in the expected column means the call must raise an exception.
failed = 0
for label, call, expected in cases:
    try:
        got = call()
        ok = expected is not None and got == expected
        print(f'{"PASS" if ok else "FAIL"}: {label}: {got}, expected {expected}')
    except Exception as exc:
        ok = expected is None and isinstance(exc, (ValueError, RuntimeError, TypeError))
        print(f'{"PASS" if ok else "FAIL"}: {label}: {type(exc).__name__}: {exc}; expected {expected}')
    failed += not ok
with redirect_stdout(StringIO()) as capture:
    pkg.show_functions('auto_probe')
output = capture.getvalue()
ok = '[auto]' in output
print(f'{"PASS" if ok else "FAIL"}: show_functions marks [auto]')
failed += not ok
count = len(cases) + 1
print(f'SUMMARY: {count-failed}/{count} PASS')
raise SystemExit(bool(failed))
