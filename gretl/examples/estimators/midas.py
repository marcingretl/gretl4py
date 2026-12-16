import gretl


def run_example():
    # Load dataset.
    d = gretl.get_data("gdp_midas.gdt")

    # Build MIDAS regressors.
    hfvars = [name for name in d.varnames if name.startswith("ld_payems")]
    lags = d.hflags(3, 11, hfvars)
    d.new_list("dXL", " ".join(lags))

    # Define MIDAS weighting parameters.
    gretl.genr(name="theta", value=gretl.Matrix([1, 5]))

    # Estimate MIDAS regression model.
    m = gretl.midasreg(
        formula="ld_qgdp 0 ld_qgdp(-1) ; mdsl(dXL, 2, theta)",
        data=d,
    ).fit()

    print(m)


if __name__ == "__main__":
    run_example()
