import gretl


def run_example():
    # Load dataset.
    d1 = gretl.get_data("longley.csv")

    # Estimate AR(2) model. Residual lag orders are integers.
    m = gretl.ar([[1, 2], ["employ", "const", "prdefl", "gnp", "armfrc"]], data=d1).fit()
    print(m)

    # Estimate the same model printing the covariance matrix.
    m = gretl.ar(
        [[1, 2], ["employ", "const", "prdefl", "gnp", "armfrc"]],
        data=d1,
        vcv=True
    ).fit()
    print(m)

    # Compute correlogram diagnostic.
    m.corrgm(plot="none")


if __name__ == "__main__":
    run_example()
