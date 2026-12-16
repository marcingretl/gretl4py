import gretl

def run_example():
  if float(gretl.version) < 0.31:
    exit("required gretl4py 0.31 or higher")

  # switch of verbosity
  gretl.set('verbose', 'off')

  # force libgretl to use the decimal point character
  gretl.set('force_decpoint', 'on')

  # we load gig addon
  GIG = gretl.include("gig")

  # datasets
  DATA_PATH = gretl.gretldir + '/examples/Principles_of_Econometrics_4th_edition/data/'
  byd = gretl.get_data(DATA_PATH + 'byd.gdt')

  ############################################
  # 14.3. Testing, Estimating, and Forecasting
  ############################################
  print("\n14.3.2. Estimating ARCH Models")
  byd.summary()
  ARCH_1 = gretl.garch([[0, 1], ['r']], data=byd).fit()                               # (14.4a-14.4b)
  print(ARCH_1)

  ############################################
  # 14.4. Extensions
  ############################################
  print("\n14.4.1. The GARCH Model -- Generalized ARCH")
  GARCH_1_1 = gretl.garch([[1, 1], ['r']], data=byd).fit()                            # (14.4a-14.4b)
  print(GARCH_1_1)

  print("\n14.4.2. Allowing For an Asymmetric Effect")
  # Preserve the explicit empty Hansl list required by gig_setup.
  byd.new_list(name='Y', value='null')
  GARCH_1_1_asym_setup = gretl.gig_setup(y='r', type=3, X=['const'], Y='Y',
                                       ARlags=0, data=byd)
  GARCH_1_1_asym = gretl.gig_estimate(model=GARCH_1_1_asym_setup, verbose=1, data=byd)

if __name__ == "__main__":
    run_example()
