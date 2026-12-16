import gretl


def run_example():
    # Load dataset.
    d1 = gretl.get_data("longley.csv")

    # Specify AR(1) model using series names, a formula string, or series IDs.
    m1 = gretl.ar1(["employ", "const", "prdefl", "gnp"], data=d1).fit()
    m2 = gretl.ar1("employ ~ const + prdefl + gnp", data=d1).fit()
    m3 = gretl.ar1([1, 0, 2, 3], data=d1).fit()

    print(m1)
    print(m2)
    print(m3)

    # Hildreth–Lu estimator.
    m = gretl.ar1(
        ["employ", "const", "prdefl", "gnp"],
        hilu=True,
        data=d1,
    ).fit()
    print(m)

    # Prais–Winsten estimator.
    m = gretl.ar1(
        ["employ", "const", "prdefl", "gnp"],
        pwe=True,
        data=d1,
    ).fit()
    print(m)

    # Estimate printing the covariance matrix.
    m = gretl.ar1(
        ["employ", "const", "prdefl", "gnp"],
        vcv=True,
        data=d1,
    ).fit()
    print(m)


if __name__ == "__main__":
    run_example()
