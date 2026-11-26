import math
import gretl
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.figure import Figure

def run_example():
  # datasets used
  d1 = gretl.get_data('denmark.gdt')
  d2 = gretl.get_data('bjg.csv')
  d3 = gretl.get_data('grunfeld.gdt')
  d4 = gretl.get_data('data4-10.gdt')
  d5 = gretl.get_data('ooballot.gdt')
  gretl.show_data_status()

  ###############################################################
  # dataset based tests
  ###############################################################
  print("\n****************************")
  print("adf")
  res_adf = d1.adf(varlist="LRM", order=1, quiet=True)
  print(res_adf['summary'])

  print("\n****************************")
  print("bds")
  res_bds = d1.bds(order=4, x="LRY", quiet=False)

  print("\n****************************")
  print("coint")
  res_coint = d1.coint(depvar="LRM", indepvars="LRY IBO", order=4)

  print("\n****************************")
  print("corrgm")
  res_corrgm = d1.corrgm(y="LRM", order=8, plot="none")
  print(res_corrgm['pvalue'])

  print("\n****************************")
  print("difftest")
  d5.new_series("capp = (Vote > 1) ? CPI : NA")
  d5.new_series("cdis = (Vote == 0) ? CPI : NA")
  res_difftest = d5.difftest(x="capp", y="cdis", rank_sum=True)

  print("\n****************************")
  print("fractint")
  res_fractint = d1.fractint(series="LRM")

  print("\n****************************")
  print("johansen")
  res_johansen = d1.johansen(order=4, varlist="LRM LRY IBO IDE", rc=True)

  print("\n****************************")
  print("kpss")
  res_kpss = d1.kpss(order=1, varlist="LRM", seasonals=True, trend=True)

  print("\n****************************")
  print("levinlin")
  res_levinlin = d3.levinlin(series="invest", order=[2,2,3,3,4,4,2,3,2,1])

  print("\n****************************")
  print("meantest")
  res_meantest = d3.meantest(x="invest", y="firm")
  print(res_meantest['pvalue'])

  print("\n****************************")
  print("normtest")
  res_normtest = d1.normtest(series="LRY", swilk=True)

  print("\n****************************")
  print("runs")
  res_runs = d1.runs(series="LRY", difference=True)

  print("\n****************************")
  print("vartest")
  res_vartest = d1.vartest(x="LRM", y="IBO")

  ###############################################################
  # model based tests
  ###############################################################

  # OLS
  m1 = gretl.ols(formula='1 0 2 3', data=d1).fit()
  print(m1)

  print("\n****************************")
  res_add, new_m1 = m1.add(varlist=[4], auto="BIC", quiet=True)
  print(res_add['type'])
  print(res_add['options'])
  print(res_add['test'])
  print(res_add['pvalue'])
  print(new_m1)

  print("\n****************************")
  print("bkw")
  res_bkw = m1.bkw()

  print("\n****************************")
  print("breusch-pagan")
  res_breusch_pagan = m1.breusch_pagan(robust=True)

  print("\n****************************")
  print("chow")
  res_chow = m1.chow(target="1980:1")

  print("\n****************************")
  print("cusum")
  res_cusum, f = m1.cusum(quiet=True, plot="display")
  print(res_cusum['pvalue'])

  print("\n****************************")
  print("leverage")
  res_leverage, f_lev = m1.leverage(plot="display")
  print(res_leverage)

  print("\n****************************")
  print("nonlinearity")
  res_nonlinearity = m1.nonlinearity(mode="squares")

  print("\n****************************")
  print("normality")
  res_normality = m1.normality()
  print(res_normality)

  print("\n****************************")
  print("omit")
  res_omit = m1.omit(varlist=[3])

  print("\n****************************")
  print("qlrtest")
  res_qlrtest = m1.qlrtest()

  print("\n****************************")
  print("reset")
  res_reset = m1.reset(cubes_only=True, robust=True)

  print("\n****************************")
  print("white")
  res_white = m1.white(white_nocross=True)

  print("\n****************************")
  print("vif")
  res_vif = m1.vif()

  # ARIMA
  m2 = gretl.arima(depvar='lg', order=(2,0,0), data=d2).fit()
  print(m2)

  print("\n****************************")
  res_arch = m2.arch(quiet=True)
  print(res_arch)

  print("\n****************************")
  print("autocorr")
  res_autocorr = m2.autocorr(order=4)

  print("\n****************************")
  print("corrgm")
  m2.corrgm()

  ######################
  # PANEL specific
  ######################
  m3 = gretl.ols(formula="invest ~ const value kstock", data=d3).fit()
  print(m3)
  print("\n****************************")
  print("panel")
  res_panel = m3.groupwise_heteroskedasticity()

  print("\n****************************")
  print("panspec")
  res_panspec = m3.panspec()
  print(res_panspec)

  print("\n****************************")
  print("xdepend")
  res_xdepend = m3.xdepend()

  ######################
  # RESTRICT
  ######################
  m4 = gretl.ols(formula='1 0 2 3 4 5', data=d4).fit()
  print(m4)
  print("\n****************************")
  print("coeffsum")
  res_coeffsum = m4.coeffsum(varlist="WHITE ADMEXP")

  print("\n****************************")
  print("restrict")
  res_restrict_ols = m4.restrict(impose=['b[4] - b[5] = 0', 'b[3] = 0'])
  print(res_restrict_ols['pvalue'])

  m5 = gretl.vecm(order=2, rank=1, ylist='LRM LRY', xlist='IBO IDE', rc=True, seasonals=True, data=d1).fit()
  res_restrict_vecm = m5.restrict(impose=['b[2] = 0'], verbose=True)
  print(res_restrict_vecm['pvalue'])

  ######################
  # AR1 specific
  ######################
  m6 = gretl.ar1(formula="1 0 2 3 4", data=d1).fit()
  print("\n****************************")
  print("comfac")
  res_comfac = m6.comfac()

  ###############################################################
  # summary
  ###############################################################
  print("\n*************************************************")
  print(f'In m1 there is total of {len(m1.tests):d} tests')
  print(f'In m2 there is total of {len(m2.tests):d} tests')
  print(f'In m3 there is total of {len(m3.tests):d} tests')
  print(f'In m4 there is total of {len(m4.tests):d} tests')
  print(f'In m6 there is total of {len(m6.tests):d} tests')
  print(f'In m4 there is total of {len(m4.restrictions):d} restrictions')
  print(f'In m5 there is total of {len(m5.restrictions):d} restrictions')
  print("*************************************************")

def test_model_corrgm():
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


def test_split_by():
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


if __name__ == "__main__":
    run_example()
    test_model_corrgm()
    test_split_by()
    plt.show()
