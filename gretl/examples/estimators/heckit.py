import gretl


def run_example():
    # Load dataset.
    d1 = gretl.get_data("mroz87.gdt")

    formula = [["WW", "const", "AX", "WE", "CIT"],
               ["LFP", "const", "WA", "FAMINC", "WE"]]

    # Estimate Heckman selection model.
    m = gretl.heckit(formula, data=d1).fit()
    print(m)

    # Perform two-step estimation.
    m = gretl.heckit(formula, two_step=True, data=d1).fit()
    print(m)

    # Print covariance matrix.
    m = gretl.heckit(formula, vcv=True, data=d1).fit()
    print(m)

    # Use the outer product of gradients (OPG).
    m = gretl.heckit(formula, opg=True, data=d1).fit()
    print(m)

    # Compute robust covariance matrix.
    m = gretl.heckit(formula, robust=True, data=d1).fit()
    print(m)

    # Display verbose estimation output.
    m = gretl.heckit(formula, verbose=True, data=d1).fit()
    print(m)


if __name__ == "__main__":
    run_example()

