"""Model-state guards and native object lifetime regressions.

A rejected call must raise the model-state exception, leave the dataset and
model untouched, and permit normal process teardown. In December 2026 an
unfitted OLS forecast raised an exception but corrupted the Windows heap.
Fresh subprocesses and their exit codes are therefore part of the contract.
"""
import inspect

import pytest

from conftest import run_in_subprocess
from forecast.run_regression import describe_returncode


# Exercise the exact native entry points for the overloaded/shared guards.
# Some operations (e.g. save_h on OLS) are not applicable after estimation;
# here the model-state check must precede any estimator-specific validation.
COMMON = ('m.fcast(45, 55, quiet=True)',)
NSE = COMMON + (
    'm.restrict(["b[2] = 0"])',
    'm._test("reset")',
    'm._test("omit", varlist="IDE")',
    'm._add_auto(varlist="IDE", auto="AIC")',
    'm._omit_auto(auto="AIC")',
    'm.save_yhat("lc_yhat")',
    'm.save_uhat("lc_uhat")',
    'm.save_uhat_sq("lc_uhat2")',
    'm.save_ahat("lc_ahat")',
    'm.save_h("lc_h")',
    'm.adj_rsq',
    'm.confidence_intervals()',
    'm.anova()',
    'm.bootstrap("LRY", reps=20)',
    'm._plot("residuals")',
    'm._plot_confidence_ellipse(0, 1)',
)
VAR = COMMON + (
    'm.save_uhat(1, "lc_uhat")',
    'm._test("autocorr", order=1)',
    'm.irf(1, 1)',
    'm.irf("LRM", "LRM")',
    'm.set_cholesky_order("LRY LRM")',
    'm.set_cholesky_order(["LRY", "LRM"])',
    'm._plot("residuals")',
)
OPERATIONS = {
    'ols': NSE,
    'var': VAR,
    'vecm': VAR + (
        'm.restrict(["b[1] = 1"])',
        'm.save_ec_term(1, "lc_ec")',
        'm._plot_ec()',
    ),
    'sur': COMMON + (
        'm.restrict(["b[1,2] = 0"])',
        'm.save_uhat(1, "lc_uhat")',
    ),
}


def _setup(kind):
    d = gretl.get_data('denmark.gdt')
    d.sample('1974:1', '1984:4')
    if kind == 'ols':
        m = gretl.ols('LRM 0 LRY IBO IDE', data=d)
    elif kind == 'var':
        m = gretl.var(order=2, ylist='LRM LRY', data=d)
    elif kind == 'vecm':
        m = gretl.vecm(order=2, rank=1, ylist='LRM LRY', data=d)
    elif kind == 'sur':
        m = gretl.system(method='sur', equations=[
            'LRM 0 LRM(-1) LRY(-1)', 'LRY 0 LRM(-1) LRY(-1)'], data=d)
    else:
        raise AssertionError(kind)
    return d, m


def _state(d, m):
    return (m.estimated, m.dataset.id, tuple(d.varnames),
            d.get_accessor('$t1'), d.get_accessor('$t2'), repr(m))


def _reject(m, operation, message):
    # The expressions are fixed, trusted test cases declared in this module.
    # Evaluate properties as well as methods without binding a model globally.
    print('REJECT:', operation, flush=True)
    try:
        eval(operation, {}, {'m': m})
    except RuntimeError as exc:
        assert message in str(exc), (operation, str(exc))
    else:
        raise AssertionError(f'Unexpected success: {operation}')


def _forecast_snapshot(m):
    b, fig = m.fcast(45, 55, quiet=True)
    assert isinstance(b, gretl.Bundle) and fig is None
    return {key: np.asarray(b[key].to_numpy()).copy()
            for key in ('fcast', 'fcse', 'lower', 'upper')}


def _exercise(kind, operations, phase):
    if phase == 'destroy':
        # Destroy an unestimated model after every rejected call; fitting it
        # first could conceal a bug in the unestimated-object destructor.
        for operation in operations:
            d, m = _setup(kind)
            before = _state(d, m)
            assert not m.estimated and repr(m) == '<Model: not fitted>'
            _reject(m, operation, 'no model has been estimated yet')
            assert _state(d, m) == before
            del m, d
            gc.collect()
    else:
        # The same object must still be usable after all rejected operations.
        d, m = _setup(kind)
        before = _state(d, m)
        for operation in operations:
            _reject(m, operation, 'no model has been estimated yet')
            assert _state(d, m) == before
        m.fit()
        assert m.estimated and m.dataset.id == d.id
        d.sample(full=True)
        actual = _forecast_snapshot(m)
        # Compare with an independently constructed, normally fitted model.
        d_ref, ref = _setup(kind)
        ref.fit()
        d_ref.sample(full=True)
        expected = _forecast_snapshot(ref)
        for key in actual:
            np.testing.assert_allclose(actual[key], expected[key], rtol=1e-9, atol=1e-9)

        before = _state(d, m)
        _reject(m, 'm.fit()', 'model already estimated')
        assert _state(d, m) == before
        for key, value in _forecast_snapshot(m).items():
            np.testing.assert_allclose(value, expected[key], rtol=1e-9, atol=1e-9)

        # Representative fitted calls verify that guards are not inverted.
        # Estimator-specific numerical and plot coverage remains elsewhere.
        d.sample('1974:1', '1984:4')
        if kind == 'ols':
            assert np.isfinite(m.adj_rsq)
            assert isinstance(m.confidence_intervals(), gretl.Matrix)
            assert m.save_yhat('lc_yhat') == 'lc_yhat'
            assert m.save_uhat('lc_uhat') == 'lc_uhat'
            assert m.save_uhat_sq('lc_uhat2') == 'lc_uhat2'
            assert isinstance(m._test('reset'), gretl.Bundle)
            assert isinstance(m._test('omit', varlist='IDE', test_only=True), gretl.Bundle)
            assert isinstance(m.restrict(['b[2] = 0']), gretl.Bundle)
        else:
            assert m.save_uhat(1, 'lc_uhat') == 'lc_uhat'
            if kind in ('var', 'vecm'):
                m.set_cholesky_order('')
                m.set_cholesky_order([])
                # Native IRF indices are zero-based, as is name resolution.
                irf_index = m.irf(0, 0)
                irf_name = m.irf('LRM', 'LRM')
                np.testing.assert_allclose(irf_index.to_numpy(), irf_name.to_numpy(),
                                           rtol=1e-9, atol=1e-9)
                assert isinstance(m._test('autocorr', order=1), gretl.Bundle)
            if kind == 'vecm':
                assert m.save_ec_term(1, 'lc_ec') == 'lc_ec'
        del m, d, ref, d_ref
        gc.collect()
    print('MODEL LIFECYCLE: ALL OK', flush=True)


def _run(script):
    # Preserve the shared installed-package check and expose native failures
    # even if a caught Python exception was followed by a teardown crash.
    body = 'import faulthandler, gc\nimport numpy as np\nfaulthandler.enable()\n'
    result = run_in_subprocess(body + script, timeout=300)
    output = result.stdout + '\n' + result.stderr
    assert result.returncode == 0, f'exit={describe_returncode(result.returncode)}\n{output}'
    assert 'MODEL LIFECYCLE: ALL OK' in result.stdout, output


@pytest.mark.parametrize('kind', tuple(OPERATIONS))
@pytest.mark.parametrize('phase', ('destroy', 'recover'))
def test_model_estimation_state(kind, phase):
    functions = (_setup, _state, _reject, _forecast_snapshot, _exercise)
    script = '\n\n'.join(inspect.getsource(fn) for fn in functions)
    script += f'\n_exercise({kind!r}, {OPERATIONS[kind]!r}, {phase!r})\n'
    _run(script)


# The specialized fit() implementations also use check_if_needs_estimation_.
# Reuse specifications from existing estimator tests and the NLS demo.
SPECIAL_FITS = {
    'arima': ('bjg.gdt', 'gretl.arima(depvar="lg", order=(0, 1, 2), seasonal=(0, 1, 1), nc=True, data=d)'),
    'quantreg': ('denmark.gdt', 'gretl.quantreg(tau=0.5, formula="LRM 0 LRY IBO IDE", data=d)'),
    'dpanel': ('abdata.gdt', 'gretl.dpanel(p=2, formula="n w k ; GMM(k,2,3) k GMM(w,2,3)", data=d)'),
    'tobit': ('tobit.gdt', 'gretl.tobit([5, 0, 2, 3, 8, 7], llimit=400, rlimit=600.7, data=d)'),
    'nls': ('greene11_3.gdt', 'gretl.nls("C = a + b * Y^g", deriv=["a = 1", "b = Y^g", "g = b * Y^g * log(Y)"], initvals={"a": 1, "b": -1, "g": 1}, data=d)'),
}


@pytest.mark.parametrize('kind', tuple(SPECIAL_FITS))
def test_specialized_fit_guard(kind):
    filename, factory = SPECIAL_FITS[kind]
    script = inspect.getsource(_reject) + f'\nd = gretl.get_data({filename!r})\nm = {factory}\n'
    script += '''
assert not m.estimated
m.fit()
assert m.estimated and m.dataset.id == d.id
before = repr(m)
_reject(m, 'm.fit()', 'model already estimated')
assert m.estimated and repr(m) == before
assert m.dataset.id == d.id
del m, d
gc.collect()
print('MODEL LIFECYCLE: ALL OK', flush=True)
'''
    _run(script)


@pytest.mark.parametrize('operation', ('add', 'omit'))
def test_stepwise_fit_guard(operation):
    # The returned model was fitted inside add_omit_auto(), not by the
    # caller. Its specialized fit() must reject another estimation too.
    # For Denmark 1974:1--1984:4, AIC strongly favors adding IBO to LRY
    # and favors dropping IDE from the full model.
    script = inspect.getsource(_reject) + f'\noperation = {operation!r}\n'
    script += '''
d = gretl.get_data('denmark.gdt')
d.sample('1974:1', '1984:4')
if operation == 'add':
    source = gretl.ols('LRM 0 LRY', data=d).fit()
    result, m = source.add('IBO', auto='AIC')
else:
    source = gretl.ols('LRM 0 LRY IBO IDE', data=d).fit()
    result, m = source.omit(auto='AIC')
assert isinstance(result, gretl.Bundle)
assert source.estimated and m.estimated and m.dataset.id == d.id
before = repr(m)
_reject(m, 'm.fit()', 'model already estimated')
assert m.estimated and repr(m) == before
assert m.dataset.id == d.id
del m, source, result, d
gc.collect()
print('MODEL LIFECYCLE: ALL OK', flush=True)
'''
    _run(script)
