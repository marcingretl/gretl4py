import gretl


def run_example():
    # Load dataset.
    d1 = gretl.get_data("greene22_2.gdt")

    # Specify logit model using series names, a formula string, or series IDs.
    m1 = gretl.logit(["Y", "const", "Z1", "Z2"], data=d1).fit()
    m2 = gretl.logit("Y ~ const + Z1 + Z2", data=d1).fit()
    m3 = gretl.logit([1, 0, 2, 3], data=d1).fit()

    print(m1)
    print(m2)
    print(m3)

    # Compute robust covariance matrix.
    m = gretl.logit(["Y", "const", "Z1", "Z2"], robust=True, data=d1).fit()
    print(m)

    # Estimate multinomial logit model.
    m = gretl.logit(["Y", "const", "Z1", "Z2"], multinomial=True, data=d1).fit()
    print(m)

    # Print covariance matrix.
    m = gretl.logit(["Y", "const", "Z1", "Z2"], vcv=True, data=d1).fit()
    print(m)

    # Display verbose estimation output.
    m = gretl.logit(["Y", "const", "Z1", "Z2"], verbose=True, data=d1).fit()
    print(m)

    # Show p-values instead of coefficient estimates.
    m = gretl.logit(["Y", "const", "Z1", "Z2"], p_values=True, data=d1).fit()
    print(m)

    # Use alternative pseudo-R² measure (Estrella).
    m = gretl.logit(["Y", "const", "Z1", "Z2"], estrella=True, data=d1).fit()
    print(m)

    # Odds ratios analysis.
    d2 = gretl.get_data("rac3d.gdt")
    m = gretl.logit(["SEX", "const", "AGE", "AGESQ", "INCOME", "LEVYPLUS"], data=d2).fit()
    print(m)
    print(m.oddsratios)


if __name__ == "__main__":
    run_example()
