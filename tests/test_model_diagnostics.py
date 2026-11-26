"""Model diagnostics and split-by regressions migrated from examples.

Use the installed package and fresh processes so native crashes, plot state,
and default datasets cannot affect other pytest cases.
"""
import inspect

from conftest import run_in_subprocess


def _check_model_corrgm():
  """Regression checks for the residual correlogram."""
  d = gretl.get_data("denmark.gdt")

  # Compare model diagnostics with the correlogram of saved residuals.
  m = gretl.ols("LRM 0 LRY IBO IDE", data=d).fit()
  names = list(d.varnames)
  sample = (d.get_accessor("$t1"), d.get_accessor("$t2"))
  r0 = m.corrgm(12, plot="none")
  assert list(d.varnames) == names
  assert (d.get_accessor("$t1"), d.get_accessor("$t2")) == sample

  m.save_uhat("resid_check")
  ref = d.corrgm("resid_check", 12, plot="none")
  np.testing.assert_allclose(r0["test"], ref["test"])
  np.testing.assert_allclose(r0["pvalue"], ref["pvalue"], atol=0)

  # Check the plotting API without automatically displaying new figures.
  auto_show = gretl.get_plot_auto_show()
  figures = set(plt.get_fignums())
  try:
    gretl.set_plot_auto_show(False)
    names = list(d.varnames)

    r, fig = m.corrgm(12, plot="display")
    assert isinstance(fig, Figure)
    np.testing.assert_allclose(r["test"], r0["test"])
    np.testing.assert_allclose(r["pvalue"], r0["pvalue"], atol=0)

    fig2 = m.plot.correlogram(12)
    assert isinstance(fig2, Figure)

    # The ACF-only and Bartlett options do not change the Q statistic.
    for options in ({"acf_only": True}, {"bartlett": True}):
      r = m.corrgm(12, plot="none", **options)
      np.testing.assert_allclose(r["test"], r0["test"])
      np.testing.assert_allclose(r["pvalue"], r0["pvalue"], atol=0)

    # Explicit zero and omitted order both select the default lag order.
    r = m.corrgm(plot="none")
    r_auto = m.corrgm(0, plot="none")
    np.testing.assert_allclose(r["test"], r_auto["test"])
    np.testing.assert_allclose(r["pvalue"], r_auto["pvalue"], atol=0)
    assert list(d.varnames) == names
    assert (d.get_accessor("$t1"), d.get_accessor("$t2")) == sample
  finally:
    # Preserve existing figures and restore the caller's display setting.
    try:
      for number in set(plt.get_fignums()) - figures:
        plt.close(number)
    finally:
      gretl.set_plot_auto_show(auto_show)

  # For ARIMA(1,1,1), the Ljung-Box statistic has 12 - 1 - 1 degrees
  # of freedom. Use the chi-square survival function for even df = 10.
  ma = gretl.arima("LRM", (1, 1, 1), data=d).fit()
  r = ma.corrgm(12, plot="none")
  q = float(r["test"])
  assert np.isfinite(q) and q > 0
  x = q / 2
  expected = math.exp(-x) * math.fsum(x**j / math.factorial(j) for j in range(5))
  np.testing.assert_allclose(r["pvalue"], expected, rtol=1e-10, atol=0)

  # The model must retain its estimation sample after restoring the
  # full dataset sample. Explicit data= avoids the default-dataset trap.
  try:
    d.sample("1976:1", "1985:4")
    ms = gretl.ols("LRM 0 LRY IBO IDE", data=d).fit()
    assert ms.dataset.id == d.id
    assert ms.get_accessor("$nobs") == 40
    r1 = ms.corrgm(12, plot="none")
    assert not np.isclose(r0["test"], r1["test"])
  finally:
    d.sample(full=True)

  names = list(d.varnames)
  sample = (d.get_accessor("$t1"), d.get_accessor("$t2"))
  r2 = ms.corrgm(12, plot="none")
  np.testing.assert_allclose(r1["test"], r2["test"])
  np.testing.assert_allclose(r1["pvalue"], r2["pvalue"], atol=0)
  assert list(d.varnames) == names
  assert (d.get_accessor("$t1"), d.get_accessor("$t2")) == sample

  print("MODEL CORRGM: ALL OK")


def _check_split_by():
  """Regression checks for split-by two-sample tests."""
  d = gretl.get_data("ooballot.gdt")

  # Prepare a binary grouping variable and two independent reference samples.
  d.new_series("group = (Vote > 1)")
  d.new_series("x0 = (group == 0) ? CPI : NA")
  d.new_series("x1 = (group == 1) ? CPI : NA")
  d.new_series("badgroup = 2 * group")
  names = list(d.varnames)
  sample = (d.get_accessor("$t1"), d.get_accessor("$t2"))

  def check_state():
    # Neither successful nor rejected tests may change the dataset structure or sample.
    assert list(d.varnames) == names
    assert (d.get_accessor("$t1"), d.get_accessor("$t2")) == sample

  def check_result(result, reference):
    # Both interfaces must produce finite and numerically equivalent results.
    for key in ("test", "pvalue"):
      assert np.isfinite(reference[key])
      assert np.isfinite(result[key])
      np.testing.assert_allclose(result[key], reference[key], rtol=1e-10, atol=0)
    check_state()

  def expect_error(fun, args, options, label, errors):
    # Catch only expected API exceptions; unexpected success must fail the test.
    try:
      fun(*args, quiet=True, **options)
    except errors:
      pass
    else:
      raise AssertionError(f"Unexpected success: {label}")
    check_state()

  # Compare all six supported variants with the traditional two-series API.
  variants = (
    ("meantest", {}),
    ("meantest", {"unequal_vars": True}),
    ("vartest", {}),
    ("vartest", {"robust": "mean"}),
    ("vartest", {"robust": "median"}),
    ("difftest", {"rank_sum": True}),
  )
  for method, options in variants:
    fun = getattr(d, method)
    reference = fun("x0", "x1", quiet=True, **options)
    check_state()
    result = fun("CPI", split_by="group", quiet=True, **options)
    check_result(result, reference)

  # Exercise Python validation and native error paths, including the former
  # libgretl vars_test() crash when the grouping variable does not exist.
  invalid = (
    ("missing y and split_by", ("CPI",), {}, (ValueError,)),
    ("both y and split_by", ("x0", "x1"), {"split_by": "group"}, (ValueError,)),
    ("unknown grouping variable", ("CPI",), {"split_by": "nonexistent"}, (ValueError,)),
    ("non-binary grouping variable", ("CPI",), {"split_by": "badgroup"}, (ValueError, RuntimeError)),
    ("empty grouping variable", ("CPI",), {"split_by": ""}, (ValueError,)),
    ("invalid grouping variable type", ("CPI",), {"split_by": 123}, (ValueError,)),
  )
  for method, options in (variants[0], variants[2], variants[5]):
    fun = getattr(d, method)
    reference = fun("x0", "x1", quiet=True, **options)
    check_state()
    for label, args, extra, errors in invalid:
      expect_error(fun, args, {**options, **extra}, f"{method}: {label}", errors)

      # A failed call must not leak options into either subsequent interface.
      check_result(fun("x0", "x1", quiet=True, **options), reference)
      check_result(fun("CPI", split_by="group", quiet=True, **options), reference)

  # Incompatible options must be rejected, and robust means tests require
  # time-series data. The time-series split-by/robust combination is not
  # asserted here while the upstream HAC ordering issue is unresolved.
  incompatible = (
    ("meantest", {"paired": True}),
    ("meantest", {"robust": True}),
    ("difftest", {}),
    ("difftest", {"sign": True}),
    ("difftest", {"signed_rank": True}),
  )
  for method, options in incompatible:
    fun = getattr(d, method)
    # Use the supported variant as a reference for recovery after the error.
    valid = {"rank_sum": True} if method == "difftest" else {}
    reference = fun("x0", "x1", quiet=True, **valid)
    check_state()
    expect_error(fun, ("CPI",), {"split_by": "group", **options},
                 f"{method}: {options}", (ValueError, RuntimeError))
    check_result(fun("x0", "x1", quiet=True, **valid), reference)
    check_result(fun("CPI", split_by="group", quiet=True, **valid), reference)

  print("SPLIT_BY: ALL OK")


def _run_check(check, imports, marker):
  # Execute the existing regression in a clean interpreter, using the same
  # installed package as the rest of the suite (enforced by conftest).
  script = "import faulthandler\nfaulthandler.enable()\n" + imports
  script += "\n" + inspect.getsource(check) + "\n" + check.__name__ + "()\n"
  result = run_in_subprocess(script, timeout=120)
  assert result.returncode == 0, result.stdout + "\n" + result.stderr
  assert marker in result.stdout, result.stdout + "\n" + result.stderr


def test_model_corrgm():
  _run_check(_check_model_corrgm,
             "import math\nimport numpy as np\n"
             "import matplotlib.pyplot as plt\nfrom matplotlib.figure import Figure\n",
             "MODEL CORRGM: ALL OK")


def test_split_by():
  _run_check(_check_split_by, "import numpy as np\n", "SPLIT_BY: ALL OK")
