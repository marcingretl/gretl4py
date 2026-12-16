import gretl


def run_example():
    # Load dataset.
    d1 = gretl.get_data("rac3d.gdt")

    # Specify Poisson model using series names, a formula string, or series IDs.
    m1 = gretl.poisson(["DVISITS", "const", "SEX", "AGE"], data=d1).fit()
    m2 = gretl.poisson("DVISITS ~ const + SEX + AGE", data=d1).fit()
    m3 = gretl.poisson([13, 0, 1, 2], data=d1).fit()

    print(m1)
    print(m2)
    print(m3)

    # Compute robust covariance matrix.
    m = gretl.poisson(["DVISITS", "const", "SEX", "AGE"], robust=True, data=d1).fit()
    print(m)

    # Print covariance matrix.
    m = gretl.poisson(["DVISITS", "const", "SEX", "AGE"], vcv=True, data=d1).fit()
    print(m)

    # Display verbose estimation output.
    m = gretl.poisson(["DVISITS", "const", "SEX", "AGE"], verbose=True, data=d1).fit()
    print(m)


if __name__ == "__main__":
    run_example()
