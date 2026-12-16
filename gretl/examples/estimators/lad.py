import gretl


def run_example():
    # Load dataset.
    d1 = gretl.get_data("longley.csv")

    # Specify LAD model using series names, a formula string, or series IDs.
    m1 = gretl.lad(["employ", "const", "prdefl", "gnp"], data=d1).fit()
    m2 = gretl.lad("employ ~ const + prdefl + gnp", data=d1).fit()
    m3 = gretl.lad([1, 0, 2, 3], data=d1).fit()

    print(m1)
    print(m2)
    print(m3)

    # Print covariance matrix.
    m = gretl.lad(["employ", "const", "prdefl", "gnp"], vcv=True, data=d1).fit()
    print(m)

    # Do not compute covariance matrix.
    m = gretl.lad(["employ", "const", "prdefl", "gnp"], no_vcv=True, data=d1).fit()
    print(m)


if __name__ == "__main__":
    run_example()
