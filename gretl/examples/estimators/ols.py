import gretl


def run_example():
    # Load dataset.
    d1 = gretl.get_data("longley.csv")

    # Specify OLS model using series names, a formula string, or series IDs.
    m1 = gretl.ols(["employ", "const", "prdefl", "gnp"], data=d1).fit()
    m2 = gretl.ols("employ ~ const + prdefl + gnp", data=d1).fit()
    m3 = gretl.ols([1, 0, 2, 3], data=d1).fit()

    print(m1)
    print(m2)
    print(m3)

    # Print covariance matrix.
    m = gretl.ols(["employ", "const", "prdefl", "gnp"], vcv=True, data=d1).fit()
    print(m)

    # Compute robust covariance matrix.
    m = gretl.ols(["employ", "const", "prdefl", "gnp"], robust=True, data=d1).fit()
    print(m)

    # Robust covariance matrix with jackknife correction.
    m = gretl.ols(
        ["employ", "const", "prdefl", "gnp"],
        robust=True,
        jackknife=True,
        data=d1,
    ).fit()
    print(m)

    # Clustered standard errors.
    m = gretl.ols(["employ", "const", "prdefl", "gnp"], cluster="gnp", data=d1).fit()
    print(m)

    # Suppress auxiliary output.
    m = gretl.ols(["employ", "const", "prdefl", "gnp"], simple_print=True, data=d1).fit()
    print(m)

    # Print ANOVA table.
    m = gretl.ols(["employ", "const", "prdefl", "gnp"], anova=True, data=d1).fit()
    print(m)

    # No degrees-of-freedom correction.
    m = gretl.ols(["employ", "const", "prdefl", "gnp"], no_df_corr=True, data=d1).fit()
    print(m)


if __name__ == "__main__":
    run_example()
