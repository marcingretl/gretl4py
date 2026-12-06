#!/usr/bin/env python3
"""GretlMatrix regression tests: construction, indexing, ownership and interop.

Run against the installed package, not the source tree. Cases that exercise
native edge conditions or object lifetime run in isolated child processes.
NumPy 2 is required for the copy= protocol tests; pandas is optional.
"""
import argparse
import copy
import faulthandler
import gc
import subprocess
import sys
import traceback
import weakref
from pathlib import Path

import gretl
import numpy as np

faulthandler.enable()
REAL = np.arange(1., 21.).reshape(4, 5)
COMPLEX = REAL + 1j * (REAL[::-1] + 0.25)
ERRORS = (ValueError, TypeError, RuntimeError, IndexError, OverflowError)
CASES = []


def case(section, name, fn, isolated=False, probe=False):
    CASES.append((section, name, fn, isolated, probe))


def eq(actual, expected):
    actual, expected = np.asarray(actual), np.asarray(expected)
    assert actual.shape == expected.shape, (actual.shape, expected.shape)
    np.testing.assert_allclose(actual, expected, rtol=1e-12, atol=1e-12)


def flattened(z):
    # GretlMatrix exports row and column vectors as one-dimensional arrays.
    return z.ravel() if z.ndim == 2 and 1 in z.shape else z


def check_matrix(a, z, dims=None):
    assert isinstance(a, gretl.Matrix), type(a)
    dims = dims or (z.shape if z.ndim == 2 else (z.size, 1))
    assert (a.rows, a.cols) == dims, ((a.rows, a.cols), dims)
    assert bool(a.is_complex) == bool(np.iscomplexobj(z))
    expected = flattened(z)
    eq(a.to_numpy(), expected)
    eq(a.numpy_view, expected)
    assert a.numpy_view.dtype == np.dtype('complex128' if a.is_complex else 'float64')
    assert a.numpy_view.flags.f_contiguous
    assert len(a) == a.rows


def reject(fn, errors=ERRORS):
    try:
        fn()
    except errors:
        return
    raise AssertionError('Expected an exception')


def constructor_array(z):
    # Preserve the input's original stride layout (including negative strides).
    expected = z.copy()
    a = gretl.Matrix(z)
    check_matrix(a, expected)
    assert not np.shares_memory(a.numpy_view, z)
    if z.size:
        a.numpy_view.flat[0] = 77 + 3j if a.is_complex else 77.
        eq(z, expected)


def constructor_sequence(seq, expected, dims=None):
    check_matrix(gretl.Matrix(seq), np.asarray(expected), dims)


for kind, base in [('real', REAL), ('complex', COMPLEX)]:
    for layout, z in [('C', np.array(base, order='C')), ('F', np.array(base, order='F')),
                      ('transpose', base.T), ('strided', base[::2, 1::2]),
                      ('negative strides', base[::-1, ::-2]),
                      ('row vector', base[:1, :]), ('column vector', base[:, :1]),
                      ('1D vector', base[0, :]), ('scalar matrix', base[:1, :1])]:
        case('constructors', f'{kind} ndarray {layout}', lambda z=z: constructor_array(z), True)
    case('constructors', f'{kind} nested list', lambda base=base: constructor_sequence(base.tolist(), base))
    case('constructors', f'{kind} nested tuple', lambda base=base: constructor_sequence(tuple(map(tuple, base.tolist())), base))
    case('constructors', f'{kind} flat list is row vector', lambda base=base: constructor_sequence(base[0].tolist(), base[0], (1, 5)))

for dtype in ('float32', 'int32', 'int64'):
    case('constructors', f'ndarray {dtype}', lambda dtype=dtype: constructor_array(REAL.astype(dtype)))

for name, fn, z in [
    ('zero real', lambda: gretl.Matrix(2, 3), np.zeros((2, 3))),
    ('filled real', lambda: gretl.Matrix(2, 3, 2.5), np.full((2, 3), 2.5)),
    ('zero complex', lambda: gretl.Matrix(2, 3, 0., 'complex'), np.zeros((2, 3), complex)),
    ('unit complex', lambda: gretl.Matrix(2, 3, 1., 'complex'), np.ones((2, 3), complex)),
    ('filled complex', lambda: gretl.Matrix(2, 3, 2.5, 'complex'), np.full((2, 3), 2.5, complex)),
    ('identity', lambda: gretl.Matrix(3), np.eye(3)),
    ('eye square', lambda: gretl.Matrix.eye(3), np.eye(3)),
    ('eye wide', lambda: gretl.Matrix.eye(2, 4), np.eye(2, 4)),
    ('diag', lambda: gretl.Matrix.diag([2., 3., 4.]), np.diag([2., 3., 4.])),
    ('zeros', lambda: gretl.Matrix.zeros(2, 3), np.zeros((2, 3))),
    ('ones', lambda: gretl.Matrix.ones(2, 3), np.ones((2, 3))),
    ('sequence', lambda: gretl.Matrix(a=1., b=5., k=2.), np.array([[1., 3., 5.]])),
]:
    case('constructors', name, lambda fn=fn, z=z: check_matrix(fn(), z), True)


def null_matrix():
    a = gretl.Matrix()
    check_matrix(a, np.empty((0, 0)))
    assert np.asarray(a).size == 0


case('constructors', 'default null matrix', null_matrix, True)
for name, fn in [
    ('ragged real', lambda: gretl.Matrix([[1., 2.], [3.]])),
    ('ragged complex', lambda: gretl.Matrix([[1j, 2j], [3j]])),
    ('0D array', lambda: gretl.Matrix(np.array(1.))),
    ('3D array', lambda: gretl.Matrix(np.ones((2, 2, 2)))),
    ('unsupported dtype object', lambda: gretl.Matrix(np.array([[object()]], dtype=object))),
    ('negative rows', lambda: gretl.Matrix(-1, 3)),
    ('invalid matrix type', lambda: gretl.Matrix(2, 3, 0., 'invalid')),
]:
    case('constructors', name + ' (expected rejection)', lambda fn=fn: reject(fn), True)


def probe_constructor(fn):
    try:
        a = fn()
    except ERRORS as exc:
        print(f'REJECTED: {type(exc).__name__}: {exc}')
        return
    print(f'ACCEPTED: shape=({a.rows}, {a.cols}), dtype={a.numpy_view.dtype}, array={a.to_numpy()!r}')


# Edge cases with no established contract in the inspected source/docs.
for name, fn in [
    ('empty list', lambda: gretl.Matrix([])),
    ('empty ndarray 0x3', lambda: gretl.Matrix(np.empty((0, 3)))),
    ('empty ndarray 3x0', lambda: gretl.Matrix(np.empty((3, 0)))),
    ('complex64 ndarray', lambda: gretl.Matrix(COMPLEX.astype('complex64'))),
    ('int16 ndarray', lambda: gretl.Matrix(REAL.astype('int16'))),
    ('mixed real/complex sequence', lambda: gretl.Matrix([[1., 2j], [3., 4.]])),
]:
    case('constructors', name, lambda fn=fn: probe_constructor(fn), True, True)


def read_index(z, idx):
    a = gretl.Matrix(z)
    eq(a[idx], z[idx])


def write_index(z, idx):
    a = gretl.Matrix(z)
    view = a.numpy_view
    expected = z.copy()
    value = 99 + 7j if a.is_complex else 99.
    a[idx] = value
    expected[idx] = value
    eq(a, expected)
    assert np.shares_memory(view, a.numpy_view)
    eq(view, expected)
    eq(z, COMPLEX if np.iscomplexobj(z) else REAL)


def invalid_index(z, idx, write=False):
    a = gretl.Matrix(z)
    if write:
        reject(lambda: a.__setitem__(idx, 99 + 7j if a.is_complex else 99.))
    else:
        reject(lambda: a[idx])
    eq(a, flattened(z))


def vector_index(z, idx, write=False):
    a = gretl.Matrix(z)
    expected = z.ravel().copy()
    if write:
        value = 99 + 7j if a.is_complex else 99.
        a[idx] = value
        expected[idx] = value
        eq(a, expected)
    else:
        eq(a[idx], expected[idx])


for kind, z in [('real', REAL), ('complex', COMPLEX)]:
    for idx in [(0, 0), (3, 4), (-1, -1), (-4, -5), (1, -2)]:
        case('indexing', f'{kind} get {idx}', lambda z=z, idx=idx: read_index(z, idx))
        case('indexing', f'{kind} set {idx}', lambda z=z, idx=idx: write_index(z, idx))
    for idx in [(4, 0), (0, 5), (-5, 0), (0, -6), (-2147483648, 0), (0, -2147483648), 0]:
        for write in (False, True):
            case('indexing', f'{kind} invalid {"set" if write else "get"} {idx}',
                 lambda z=z, idx=idx, write=write: invalid_index(z, idx, write), True)
    for orientation, v in [('row', z[:1]), ('col', z[:, :1])]:
        for idx in (0, -1, -v.size):
            for write in (False, True):
                case('indexing', f'{kind} {orientation} vector {"set" if write else "get"} {idx}',
                     lambda v=v, idx=idx, write=write: vector_index(v, idx, write))
        for idx in (v.size, -v.size-1, -2147483648):
            for write in (False, True):
                case('indexing', f'{kind} {orientation} vector invalid {"set" if write else "get"} {idx}',
                     lambda v=v, idx=idx, write=write: invalid_index(v, idx, write), True)


def slice_case(z, idx, expected):
    a = gretl.Matrix(z)
    b = a[idx]
    check_matrix(b, expected)
    assert not np.shares_memory(a.numpy_view, b.numpy_view)
    b.numpy_view.flat[0] = 123 + 2j if b.is_complex else 123.
    eq(a, flattened(z))
    # A rejected slice must not leave the temporary native variable registered.
    c = a[:, :] if z.ndim == 2 else a[:]
    eq(c, flattened(z))


def bad_slice(z, idx):
    a = gretl.Matrix(z)
    reject(lambda: a[idx])
    eq(a, flattened(z))
    eq(a[:, :], flattened(z))


def probe_slice(z, idx):
    a = gretl.Matrix(z)
    try:
        b = a[idx]
        print(f'ACCEPTED: shape=({b.rows}, {b.cols}), value={b.to_numpy()!r}')
    except ERRORS as exc:
        print(f'REJECTED: {type(exc).__name__}: {exc}')
    eq(a, flattened(z))
    eq(a[:, :], flattened(z))


for kind, z in [('real', REAL), ('complex', COMPLEX)]:
    for label, idx, expected in [
        ('all', np.s_[:, :], z), ('rectangle', np.s_[1:3, 1:4], z[1:3, 1:4]),
        ('negative bounds', np.s_[-3:-1, -4:-1], z[-3:-1, -4:-1]),
        ('single row', np.s_[1, :], z[1:2, :]), ('single column', np.s_[:, -1], z[:, -1:]),
        ('one element slice', np.s_[1:2, 2:3], z[1:2, 2:3]),
        ('row range', np.s_[1:3], z[1:3]), ('full single slice', np.s_[:], z),
    ]:
        case('slicing', f'{kind} {label}', lambda z=z, idx=idx, expected=expected: slice_case(z, idx, expected), True)
    for label, idx in [('step 2', np.s_[::2]), ('negative step', np.s_[:, ::-1]), ('step zero', np.s_[::0])]:
        case('slicing', f'{kind} {label} rejection', lambda z=z, idx=idx: bad_slice(z, idx), True)
    for label, idx in [('empty start', np.s_[:0, :]), ('empty interior', np.s_[2:2, :]),
                       ('outside', np.s_[20:25, :]), ('clipped', np.s_[-20:20, :])]:
        case('slicing', f'{kind} {label}', lambda z=z, idx=idx: probe_slice(z, idx), True, True)


# Vector slicing preserves the native row/column orientation.
for kind, z in [('real', REAL), ('complex', COMPLEX)]:
    for orientation, v in [('row', z[:1]), ('column', z[:, :1])]:
        for label, idx in [('range', slice(1, 3)), ('negative range', slice(-3, -1)), ('full', slice(None))]:
            expected = v[:, idx] if orientation == 'row' else v[idx, :]
            case('slicing', f'{kind} {orientation} vector {label}',
                 lambda v=v, idx=idx, expected=expected: slice_case(v, idx, expected), True)


def view_case(z, factory, shares):
    a = gretl.Matrix(z)
    b = factory(a)
    expected = flattened(z).copy()
    eq(b, expected)
    assert np.shares_memory(b, a.numpy_view) == shares
    assert b.flags.writeable
    val = 123 + 4j if a.is_complex else 123.
    b.flat[0] = val
    if shares:
        expected.flat[0] = val
    eq(a, expected)
    # Check propagation in the opposite direction.
    a.numpy_view.flat[-1] = val
    if shares:
        assert b.flat[-1] == val
    else:
        assert b.flat[-1] == flattened(z).flat[-1]


def owner_lifetime(z, factory):
    a = gretl.Matrix(z)
    ref = weakref.ref(a)
    view = factory(a)
    del a
    gc.collect()
    # Check ownership before accessing memory that could otherwise be dangling.
    assert ref() is not None, 'View does not keep GretlMatrix alive'
    eq(view, flattened(z))
    view.flat[0] = 123 + 4j if np.iscomplexobj(z) else 123.
    assert ref().numpy_view.flat[0] == view.flat[0]
    del view
    gc.collect()
    assert ref() is None, 'Owner retained after final view was released'


def dtype_copy(z, dtype):
    a = gretl.Matrix(z)
    b = np.asarray(a, dtype=dtype)
    assert b.dtype == np.dtype(dtype)
    eq(b, flattened(z).astype(dtype))
    assert not np.shares_memory(b, a.numpy_view)
    reject(lambda: np.array(a, dtype=dtype, copy=False), (ValueError,))
    reject(lambda: a.__array__(dtype=dtype, copy=False), (ValueError,))


for kind, z in [('real', REAL), ('complex', COMPLEX)]:
    for orientation, data in [('matrix', z), ('row', z[:1]), ('column', z[:, :1])]:
        for label, fn, shares in [
            ('numpy_view', lambda a: a.numpy_view, True),
            ('to_numpy', lambda a: a.to_numpy(), False),
            ('asarray', np.asarray, True),
            ('array copy=True', lambda a: np.array(a, copy=True), False),
            ('array copy=False', lambda a: np.array(a, copy=False), True),
            ('__array__ copy=None', lambda a: a.__array__(copy=None), True),
            ('__array__ copy=True', lambda a: a.__array__(copy=True), False),
            ('__array__ same dtype copy=False', lambda a: a.__array__(dtype=a.numpy_view.dtype, copy=False), True),
        ]:
            case('numpy', f'{kind} {orientation} {label}', lambda data=data, fn=fn, shares=shares: view_case(data, fn, shares))
        case('numpy', f'{kind} {orientation} dtype conversion',
             lambda data=data: dtype_copy(data, 'complex64' if np.iscomplexobj(data) else 'float32'))
    for label, fn in [('numpy_view', lambda a: a.numpy_view), ('asarray', np.asarray),
                      ('array copy=False', lambda a: np.array(a, copy=False)),
                      ('derived view', lambda a: a.numpy_view[1:, 1:])]:
        if label == 'derived view':
            # Check lifetime of a view of a view with its own offset and strides.
            def derived(z=z):
                a = gretl.Matrix(z)
                ref = weakref.ref(a)
                v = a.numpy_view[1:, 1:]
                del a
                gc.collect()
                assert ref() is not None
                eq(v, z[1:, 1:])
                v[0, 0] = 123.
                assert ref().numpy_view[1, 1] == 123.
                del v
                gc.collect()
                assert ref() is None
            case('ownership', f'{kind} {label}', derived, True)
        else:
            case('ownership', f'{kind} {label} lifetime', lambda z=z, fn=fn: owner_lifetime(z, fn), True)


def detached_array(z, fn):
    a = gretl.Matrix(z)
    ref = weakref.ref(a)
    b = fn(a)
    assert not np.shares_memory(a.numpy_view, b)
    del a
    gc.collect()
    assert ref() is None, 'Independent NumPy copy retains matrix owner'
    eq(b, flattened(z))
    b.flat[0] = 123.
    assert b.flat[0] == 123.


for kind, z in [('real', REAL), ('complex', COMPLEX)]:
    for label, fn in [('to_numpy', lambda a: a.to_numpy()), ('np.array copy=True', lambda a: np.array(a, copy=True))]:
        case('ownership', f'{kind} detached {label}', lambda z=z, fn=fn: detached_array(z, fn), True)


def copy_case(z, fn):
    a = gretl.Matrix(z)
    b = fn(a)
    assert b is not a
    check_matrix(b, z)
    assert not np.shares_memory(a.numpy_view, b.numpy_view)
    b.numpy_view.flat[0] = 123 + 4j if b.is_complex else 123.
    eq(a, z)
    del a
    gc.collect()
    assert b.numpy_view.flat[0] == (123 + 4j if b.is_complex else 123.)


for kind, z in [('real', REAL), ('complex', COMPLEX)]:
    for label, fn in [('copy()', lambda a: a.copy()), ('copy.copy', copy.copy), ('copy.deepcopy', copy.deepcopy), ('unary +', lambda a: +a)]:
        case('ownership', f'{kind} {label}', lambda z=z, fn=fn: copy_case(z, fn), True)
    def rebind(z=z):
        a = gretl.Matrix(z)
        v = a.numpy_view
        ref = weakref.ref(a)
        a = a @ gretl.Matrix(np.eye(z.shape[1], 2, dtype=z.dtype))
        assert (a.rows, a.cols) == (z.shape[0], 2)
        assert ref() is not None
        eq(v, z)
        assert not np.shares_memory(a.numpy_view, v)
        del v
        gc.collect()
        assert ref() is None
    case('ownership', f'{kind} rebinding to different shape', rebind, True)


def named_matrix():
    a = gretl.Matrix(REAL)
    a.rnameset(['r1', 'r2', 'r3', 'r4'])
    a.cnameset(['a', 'b', 'c', 'd', 'e'])
    return a


def names_case():
    a = named_matrix()
    assert list(a.rnameget()) == ['r1', 'r2', 'r3', 'r4']
    assert list(a.cnameget()) == ['a', 'b', 'c', 'd', 'e']
    assert a.rnameget(0) == 'r1' and a.cnameget(4) == 'e'
    reject(lambda: a.rnameset(['short']))
    reject(lambda: a.cnameset(['short']))
    a.rnameset([])
    a.cnameset([])
    assert not a.rnameget() and not a.cnameget()


case('names', 'get, set, validate, clear labels', names_case)
for label, fn in [('row negative', lambda a: a.rnameget(-1)), ('row upper bound', lambda a: a.rnameget(4)),
                  ('column upper bound', lambda a: a.cnameget(5)), ('unnamed row', lambda a: gretl.Matrix(REAL).rnameget(0))]:
    case('names', label + ' rejection', lambda fn=fn: reject(lambda: fn(named_matrix())), True)


def names_copy():
    a = named_matrix()
    b = a.copy()
    assert list(b.rnameget()) == list(a.rnameget())
    assert list(b.cnameget()) == list(a.cnameget())
    b.rnameset(['x'] * 4)
    assert a.rnameget(0) == 'r1'


case('names', 'copy preserves independent labels', names_copy, True)


def pandas_case(z, view, named=False):
    a = named_matrix() if named else gretl.Matrix(z)
    df = a.pandas_view if view else a.to_pandas()
    expected = z.reshape((a.rows, a.cols), order="F")
    eq(df.to_numpy(), expected)
    if named:
        assert list(df.index) == list(a.rnameget())
        assert list(df.columns) == list(a.cnameget())
    sharing = np.shares_memory(df.to_numpy(), a.numpy_view)
    if not view:
        assert not sharing
    # pandas documents conditional sharing: do not require a zero-copy view.
    val = 123 + 4j if a.is_complex else 123.
    df.iloc[0, 0] = val
    if not view:
        eq(a, flattened(z))
    print(f'pandas sharing before write={sharing}; write propagated={a.numpy_view.flat[0] == val}')
    del a
    gc.collect()
    assert df.iloc[0, 0] == val


for kind, z in [('real', REAL), ('complex', COMPLEX)]:
    for view in (False, True):
        for orientation, data in [('matrix', z), ('column', z[:, :1]), ('row', z[:1])]:
            case('pandas', f'{kind} {orientation} view={view}', lambda data=data, view=view: pandas_case(data, view), True)
for view in (False, True):
    case('pandas', f'named matrix view={view}', lambda view=view: pandas_case(REAL, view, True), True)


def pandas_named_row():
    a = gretl.Matrix(REAL[:1])
    a.rnameset(['row'])
    a.cnameset(['a', 'b', 'c', 'd', 'e'])
    # Both conversion modes preserve the matrix orientation and labels.
    for view in (False, True):
        df = a.pandas_view if view else a.to_pandas()
        eq(df.to_numpy(), REAL[:1])
        assert list(df.index) == ['row']
        assert list(df.columns) == ['a', 'b', 'c', 'd', 'e']
        if not view:
            assert not np.shares_memory(df.to_numpy(), a.numpy_view)


case('pandas', 'named row-vector orientation', pandas_named_row, True)

# Additional dimension-validation regressions. Append to preserve existing IDs.
for name, fn in [
    ('negative columns', lambda: gretl.Matrix(3, -1)),
    ('both dimensions negative', lambda: gretl.Matrix(-1, -1)),
    ('negative complex rows', lambda: gretl.Matrix(-1, 3, 0., 'complex')),
    ('negative random rows', lambda: gretl.Matrix(-1, 3, dist='normal')),
    ('negative random columns', lambda: gretl.Matrix(3, -1, dist='uniform')),
    ('negative identity dimension', lambda: gretl.Matrix(-1)),
    ('negative eye rows', lambda: gretl.Matrix.eye(-1, 3)),
    ('negative eye rows with zero columns', lambda: gretl.Matrix.eye(-1, 0)),
    ('negative eye columns', lambda: gretl.Matrix.eye(3, -1)),
    ('negative zeros dimension', lambda: gretl.Matrix.zeros(-1, 3)),
    ('negative ones dimension', lambda: gretl.Matrix.ones(3, -1)),
]:
    case('constructors', name + ' (expected rejection)', lambda fn=fn: reject(fn), True)


# Empty arrays must never expose or index non-existent backing elements.
# Retain the original case IDs by appending these regressions.
def check_empty_exports(a, shape, dtype):
    assert (a.rows, a.cols) == shape
    for arr in (a.numpy_view, a.to_numpy(), np.asarray(a),
                np.array(a, copy=False), np.array(a, copy=True)):
        assert arr.shape == shape, (arr.shape, shape)
        assert arr.size == arr.nbytes == 0
        assert arr.dtype == np.dtype(dtype), (arr.dtype, dtype)
        assert arr.flags.f_contiguous

    def write(index):
        a[index] = 1 + 1j if a.is_complex else 1.0

    # Both orientations, including the two-index API, must reject reads/writes.
    for index in ((0, 0), (-1, -1)):
        reject(lambda index=index: a[index], (IndexError,))
        reject(lambda index=index: write(index), (IndexError,))
    if 1 in shape:
        for index in (0, -1):
            reject(lambda index=index: a[index], (IndexError,))
            reject(lambda index=index: write(index), (IndexError,))


def empty_array_case(shape, dtype, probe=False):
    z = np.empty(shape, dtype=dtype, order='F')
    try:
        a = gretl.Matrix(z)
    except ERRORS as exc:
        if not probe:
            raise
        print(f'REJECTED by constructor: {type(exc).__name__}: {exc}')
        return
    dims = shape if len(shape) == 2 else (0, 1)
    check_empty_exports(a, dims, dtype)
    if probe:
        print(f'ACCEPTED: shape={dims}, dtype={dtype}')


for shape in ((0, 0), (0, 1), (1, 0), (0, 3), (3, 0), (0,)):
    case('numpy', f'empty real ndarray {shape}',
         lambda shape=shape: empty_array_case(shape, 'float64'), True)
    # The behavior of the native complex allocator for empty matrices has
    # not yet been established. If it accepts the input, validate the result.
    case('numpy', f'empty complex ndarray {shape}',
         lambda shape=shape: empty_array_case(shape, 'complex128', True), True, True)


# Unsupported dtypes must still be rejected after the RAII/empty-copy changes.
def unsupported_dtype_case(dtype):
    bad = np.zeros((2, 3), dtype=dtype)
    reject(lambda: gretl.Matrix(bad), (RuntimeError,))
    reject(lambda: gretl.Matrix(np.empty((0, 3), dtype=dtype)), (RuntimeError,))
    a = gretl.Matrix(np.ones((2, 3)))
    reject(lambda: a + bad, (RuntimeError,))
    eq(a, np.ones((2, 3)))


for dtype in ('int16', 'complex64'):
    case('constructors', f'unsupported {dtype}: constructor and operand rejection',
         lambda dtype=dtype: unsupported_dtype_case(dtype), True)


def execute(entry):
    _, _, fn, _, _ = entry
    fn()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sections = tuple(dict.fromkeys(c[0] for c in CASES))
    parser.add_argument('--section', choices=('all', *sections), default='all')
    parser.add_argument('--traceback', action='store_true')
    parser.add_argument('--isolate-all', action='store_true', help='Run every case in a child process')
    parser.add_argument('--list', action='store_true', help='List cases without running tests')
    parser.add_argument('--case', type=int, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.case is not None:
        execute(CASES[args.case])
        return 0
    selected = [(i, c) for i, c in enumerate(CASES) if args.section in ('all', c[0])]
    if args.list:
        for i, c in selected:
            print(f'{i:03d} {c[0]}: {c[1]}' + (' [PROBE]' if c[4] else ''))
        print(f'{len(selected)} cases')
        return 0
    print(f'Python: {sys.version.split()[0]} ({sys.executable})')
    print(f'gretl4py: {gretl.__file__}; NumPy: {np.__version__}', flush=True)
    if np.lib.NumpyVersion(np.__version__) < '2.0.0':
        print('NumPy 2 or later required', file=sys.stderr)
        return 2
    counts = dict.fromkeys(('PASS', 'FAIL', 'PROBE', 'SKIP'), 0)
    for section in sections:
        group = [(i, c) for i, c in selected if c[0] == section]
        if not group:
            continue
        print(f'\n=== {section.upper()} ===', flush=True)
        local = dict.fromkeys(counts, 0)
        for i, c in group:
            _, name, _, isolated, probe = c
            status = 'PROBE' if probe else 'PASS'
            detail = ''
            if section == 'pandas' and __import__('importlib.util', fromlist=['find_spec']).find_spec('pandas') is None:
                status, detail = 'SKIP', 'pandas not installed'
            elif isolated or args.isolate_all:
                cmd = [sys.executable, '-X', 'faulthandler', str(Path(__file__).resolve()), '--case', str(i)]
                try:
                    p = subprocess.run(cmd, capture_output=True, text=True, timeout=60, errors='replace')
                    if p.returncode:
                        status = 'FAIL'
                        detail = f'child exit={p.returncode}\n' + p.stderr.strip()
                    if p.stdout.strip():
                        detail += ('\n' if detail else '') + p.stdout.strip()
                except subprocess.TimeoutExpired:
                    status, detail = 'FAIL', 'child timed out after 60 seconds'
            else:
                try:
                    execute(c)
                except Exception as exc:
                    status = 'FAIL'
                    detail = traceback.format_exc() if args.traceback else f'{type(exc).__name__}: {exc}'
            print(f'{status}: [{i:03d}] {name}' + (f'\n{detail}' if detail else ''), flush=True)
            local[status] += 1
            counts[status] += 1
        print(f'{section}: ' + '; '.join(f'{k}={v}' for k, v in local.items()), flush=True)
    print('\nTOTAL: ' + '; '.join(f'{k}={v}' for k, v in counts.items()), flush=True)
    return int(counts['FAIL'] > 0)


if __name__ == '__main__':
    sys.exit(main())
