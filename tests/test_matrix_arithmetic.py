#!/usr/bin/env python3
"""Regression tests for GretlMatrix arithmetic (run against installed gretl4py).

Usage: python test_matrix_arithmetic.py [--section inplace|scalar|matrix|all]
NumPy is the numerical reference, except that matrix / matrix is right division.
"""
import argparse
import operator
import sys
import traceback

import gretl
import numpy as np

RTOL = ATOL = 1e-12
REAL = np.array([[1., 3., 5.], [2., 4., 6.]])
COMPLEX = REAL + 1j * np.array([[2., 4., 1.], [3., 5., 2.]])
REAL_SCALARS = (2, 2.0, -2.0, 0.5)
COMPLEX_SCALARS = (2 + 0j, 2 + 1j)
OPS = {
    '+': operator.add, '-': operator.sub, '*': operator.mul,
    '/': operator.truediv, '**': operator.pow,
}
INPLACE = {
    '+': operator.iadd, '-': operator.isub, '*': operator.imul,
    '/': operator.itruediv, '**': operator.ipow,
}


def check_values(actual, expected):
    """Check shape and numerical values without broadcasting."""
    actual = np.asarray(actual)
    expected = np.asarray(expected)
    assert actual.shape == expected.shape, (actual.shape, expected.shape)
    np.testing.assert_allclose(actual, expected, rtol=RTOL, atol=ATOL)


def check_inplace(a, rhs, expected, op):
    # Hold a view created before the operation and check identity and storage.
    view = a.numpy_view
    result = op(a, rhs)
    assert result is a, 'In-place operation changed object identity'
    check_values(a, expected)
    # Check sharing before reading the old view, which could be invalid if
    # the implementation unexpectedly replaced the backing storage.
    current_view = a.numpy_view
    assert np.shares_memory(view, current_view), 'Backing storage changed'
    assert view.dtype == current_view.dtype, 'Backing dtype changed'
    check_values(view, expected)


def check_outofplace(a, rhs, expected, op, original, reflected=False):
    # A non-in-place operation must not mutate or alias its matrix operand.
    result = op(rhs, a) if reflected else op(a, rhs)
    assert isinstance(result, gretl.Matrix), f'Unexpected result type: {type(result)}'
    assert result is not a, 'Non-in-place operation returned the original object'
    check_values(result, expected)
    check_values(a, original)
    assert not np.shares_memory(a.numpy_view, result.numpy_view), 'Result aliases input'


def inplace_scalar_cases():
    for kind, z in [('real', REAL), ('complex', COMPLEX)]:
        scalars = REAL_SCALARS + (COMPLEX_SCALARS if kind == 'complex' else ())
        for symbol, op in INPLACE.items():
            for rhs in scalars:
                def case(z=z, rhs=rhs, op=op, symbol=symbol):
                    a = gretl.Matrix(z.copy())
                    check_inplace(a, rhs, OPS[symbol](z, rhs), op)
                yield f'{kind} A {symbol}= {rhs!r}', case

    # A real matrix cannot store genuinely complex results in-place.
    # The current API rejects complex scalar operands, including 2+0j.
    for symbol, op in INPLACE.items():
        for rhs in COMPLEX_SCALARS:
            def case(op=op, rhs=rhs):
                a = gretl.Matrix(REAL.copy())
                try:
                    op(a, rhs)
                except (ValueError, TypeError, RuntimeError):
                    check_values(a, REAL)
                else:
                    raise AssertionError('Expected rejection of a complex scalar')
            yield f'real A {symbol}= {rhs!r} (expected rejection)', case


def scalar_cases():
    # Unlike in-place arithmetic, ordinary operations may promote real to complex.
    for kind, z in [('real', REAL), ('complex', COMPLEX)]:
        for symbol, op in OPS.items():
            for rhs in REAL_SCALARS + COMPLEX_SCALARS:
                def case(z=z, rhs=rhs, op=op):
                    a = gretl.Matrix(z.copy())
                    check_outofplace(a, rhs, op(z, rhs), op, z)
                yield f'{kind} A {symbol} {rhs!r}', case

                # The inspected bindings have no __rpow__.
                if symbol == '**':
                    continue
                def reflected_case(z=z, rhs=rhs, op=op):
                    a = gretl.Matrix(z.copy())
                    check_outofplace(a, rhs, op(rhs, z), op, z, reflected=True)
                yield f'{kind} {rhs!r} {symbol} A', reflected_case


def matrix_cases():
    # Nonsymmetric, invertible square right operands for right division.
    # Rectangular A also catches row/column and storage-layout mistakes.
    b_real = np.array([[2., 1., 0.5], [0.5, 3., 1.], [1., 0.25, 4.]])
    b_complex = b_real + 1j * np.array([[0.5, 0.2, 0.1], [0.1, 0.4, 0.3], [0.2, 0.1, 0.5]])
    for kind, z, b in [('real', REAL, b_real), ('complex', COMPLEX, b_complex)]:
        same_shape = b[:2, :].copy()
        for rhs_kind in ('Matrix', 'ndarray'):
            def make_rhs(data, rhs_kind=rhs_kind):
                return gretl.Matrix(data.copy()) if rhs_kind == 'Matrix' else data.copy()

            for symbol in ('+', '-', '*', '**', '@', '/'):
                def case(z=z, b=b, same_shape=same_shape, symbol=symbol, make_rhs=make_rhs):
                    a = gretl.Matrix(z.copy())
                    data = b if symbol in ('@', '/') else same_shape
                    rhs = make_rhs(data)
                    if symbol == '/':
                        # X B = A, not element-wise division. Use a solve rather
                        # than explicitly forming an inverse.
                        expected = np.linalg.solve(b.T, z.T).T
                        op = operator.truediv
                    else:
                        op = operator.matmul if symbol == '@' else OPS[symbol]
                        expected = op(z, data)
                    check_outofplace(a, rhs, expected, op, z)
                    check_values(rhs, data)
                yield f'{kind} A {symbol} {rhs_kind}', case

            # Only these matrix-operand in-place overloads are exposed.
            for symbol in ('+', '-', '**'):
                def case(z=z, data=same_shape, symbol=symbol, make_rhs=make_rhs):
                    a = gretl.Matrix(z.copy())
                    rhs = make_rhs(data)
                    check_inplace(a, rhs, OPS[symbol](z, data), INPLACE[symbol])
                    check_values(rhs, data)
                yield f'{kind} A {symbol}= {rhs_kind}', case


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--section', choices=('all', 'inplace', 'scalar', 'matrix'), default='all')
    parser.add_argument('--traceback', action='store_true', help='Show complete tracebacks on failure')
    args = parser.parse_args()

    print(f'Python: {sys.version.split()[0]} ({sys.executable})')
    print(f'gretl4py: {gretl.__file__}')
    print(f'NumPy: {np.__version__}')
    print(f'Tolerance: rtol={RTOL:g}, atol={ATOL:g}')

    sections = {'inplace': inplace_scalar_cases, 'scalar': scalar_cases, 'matrix': matrix_cases}
    passed = failed = 0
    for name, generator in sections.items():
        if args.section not in ('all', name):
            continue
        print(f'\n=== {name.upper()} ===')
        p = f = 0
        for label, case in generator():
            try:
                case()
            except Exception as exc:
                f += 1
                print(f'FAIL: {label}: {type(exc).__name__}: {exc}', flush=True)
                if args.traceback:
                    traceback.print_exc()
            else:
                p += 1
                print(f'PASS: {label}', flush=True)
        print(f'{name}: PASS={p}; FAIL={f}')
        passed += p
        failed += f
    print(f'\nTOTAL: PASS={passed}; FAIL={failed}')
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
