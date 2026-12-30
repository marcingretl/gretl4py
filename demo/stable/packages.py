from pathlib import Path
import gretl

def load_gretl_package(pkg_name: str = None) -> gretl.Package:
    if pkg_name is None:
        raise ValueError("empty package name")
    pkg = None
    try:
        pkg = gretl.include(pkg_name)
    except FileNotFoundError:
        pkg_file = Path(__file__).resolve().parents[1] / "functions" / pkg_name
        gretl.pkg("install", str(pkg_file) + ".zip", local=True)
        pkg = gretl.include(pkg_name)
    finally:
        if pkg is None:
            raise RuntimeError(f'unable to load {pkg_name} package')
    return pkg

def run_example():
    # force libgretl to use the decimal point character
    gretl.set('force_decpoint', 'on')

    # we load packages
    extra = gretl.include("extra")
    CRIT = gretl.include("criteria")
    StrucTiSM = load_gretl_package("StrucTiSM")
    BMA = load_gretl_package("BMA")

    # load datasets
    d1 = gretl.get_data('longley.csv')
    d2 = gretl.get_data("FLS_41t72.gdt", frompkg="BMA")

    # let's try out criteria
    print('##################################################')
    print(f'\t\tcriteria')
    print('##################################################')
    CRIT.show_functions()
    # OLS
    m1 = gretl.ols([1, 0, 2, 3, 4, 5, 6, 7], data=d1, simple_print=True).fit()
    print(m1)
    res1 = gretl.criteria(n=m1.T, k=m1.ncoeff, ess=m1.ess) # arbitrary parameters order!!!!
    print(res1)

    # let's try out BMA
    print('##################################################')
    print(f'\t\tBMA')
    print('##################################################')
    OPT = gretl.Bundle()
    # Python uses ** for exponentiation (not ^).
    OPT['Nrep'] = 10**5
    OPT['model_prior'] = "binomial"
    OPT['Nrank'] = 5
    res2 = gretl.BMA(Y="GDP_growth", X_list=list(range(2, 14)), data=d2, quiet=True, Options=OPT)
    gretl.BMA_Print(res2, data=d2)

    # let's try out StrucTiSM
    print('##################################################')
    print(f'\t\tStrucTiSM')
    print('##################################################')
    StrucTiSM.show_functions()
    setup = gretl.STSM_setup(data=d1, y="gnp", epsilon=True, trend=1, slope=1)
    print(setup)
    err = gretl.STSM_estimate(mod=setup, data=d1)
    if err:
        print(f'STSM_estimate() error: {err}')
    else:
        comps = gretl.STSM_components(mod=setup, data=d1)
        print(f'components: {comps}')

    # let's try out extra
    print('##################################################')
    print(f'\t\textra')
    print('##################################################')
    m = gretl.Matrix(4, 1 , "normal")
    print(f'\npassed as .numpy_view:\n{gretl.combinations(m.numpy_view, 1)}')
    print(f'\npassed as GretlMatrix:\n{gretl.combinations(m, 1)}')

if __name__ == "__main__":
    run_example()
