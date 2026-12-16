import gretl


def run_example():
    # Load dataset.
    d1 = gretl.get_data("longley.csv")

    # Specify logistic model using series names, a formula string, or series IDs.
    m1 = gretl.logistic(["employ", "const", "prdefl", "gnp"], data=d1).fit()
    m2 = gretl.logistic("employ ~ const + prdefl + gnp", data=d1).fit()
    m3 = gretl.logistic([1, 0, 2, 3], data=d1).fit()

    print(m1)
    print(m2)
    print(m3)

    # Compute robust covariance matrix.
    m = gretl.logistic(["employ", "const", "prdefl", "gnp"], robust=True, data=d1).fit()
    print(m)

    # Print covariance matrix.
    m = gretl.logistic(["employ", "const", "prdefl", "gnp"], vcv=True, data=d1).fit()
    print(m)

    # Estimate with group fixed effects (requires panel data).
    # m = gretl.logistic(["employ", "const", "prdefl", "gnp"], fixed_effects=True, data=d1).fit()
    # print(m)


if __name__ == "__main__":
    run_example()
