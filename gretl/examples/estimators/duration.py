import gretl


def run_example():
    # Load dataset.
    d1 = gretl.get_data("kennan.gdt")

    # Specify the duration model using series names, a formula string, or series IDs.
    m1 = gretl.duration(["Ti", "const", "Prod"], data=d1).fit()
    m2 = gretl.duration("Ti ~ const + Prod", data=d1).fit()
    m3 = gretl.duration([1, 0, 2], data=d1).fit()

    print(m1)
    print(m2)
    print(m3)

    # Estimate exponential duration model.
    m = gretl.duration(["Ti", "const", "Prod"], exponential=True, data=d1).fit()
    print(m)

    # Estimate log-logistic duration model.
    m = gretl.duration(["Ti", "const", "Prod"], loglogistic=True, data=d1).fit()
    print(m)

    # Estimate log-normal duration model.
    m = gretl.duration(["Ti", "const", "Prod"], lognormal=True, data=d1).fit()
    print(m)

    # Report median durations.
    m = gretl.duration(["Ti", "const", "Prod"], medians=True, data=d1).fit()
    print(m)

    # Compute robust covariance matrix.
    m = gretl.duration(["Ti", "const", "Prod"], robust=True, data=d1).fit()
    print(m)

    # Print covariance matrix.
    m = gretl.duration(["Ti", "const", "Prod"], vcv=True, data=d1).fit()
    print(m)

    # Display verbose estimation output.
    m = gretl.duration(["Ti", "const", "Prod"], verbose=True, data=d1).fit()
    print(m)


if __name__ == "__main__":
    run_example()
