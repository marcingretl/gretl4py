import gretl


def run_example():
    # Load dataset.
    d1 = gretl.get_data("greene25_1.gdt")

    # Estimate bivariate probit model.
    m = gretl.biprobit(
        [['anydrg', 'cardhldr', 'const', 'age', 'avgexp'], ['const', 'age', 'income', 'ownrent', 'selfempl']],
        data=d1,
    ).fit()
    print(m)

    # Print covariance matrix.
    m = gretl.biprobit(
        [["anydrg", "cardhldr", "const", "age", "avgexp"],
         ["const", "age", "income", "ownrent", "selfempl"]],
        vcv=True,
        data=d1,
    ).fit()
    print(m)

    # Compute robust covariance matrix.
    m = gretl.biprobit(
        [["anydrg", "cardhldr", "const", "age", "avgexp"],
         ["const", "age", "income", "ownrent", "selfempl"]],
        robust=True,
        data=d1,
    ).fit()
    print(m)

    # Use the outer product of gradients (OPG).
    m = gretl.biprobit(
        [["anydrg", "cardhldr", "const", "age", "avgexp"],
         ["const", "age", "income", "ownrent", "selfempl"]],
        opg=True,
        data=d1,
    ).fit()
    print(m)

    # Save fitted latent indices.
    m = gretl.biprobit(
        [["anydrg", "cardhldr", "const", "age", "avgexp"],
         ["const", "age", "income", "ownrent", "selfempl"]],
        save_xbeta=True,
        data=d1,
    ).fit()
    print(m)
    print(m.bp_yhat)

    # Display verbose estimation output.
    m = gretl.biprobit(
        [["anydrg", "cardhldr", "const", "age", "avgexp"],
         ["const", "age", "income", "ownrent", "selfempl"]],
        verbose=True,
        data=d1,
    ).fit()
    print(m)


if __name__ == "__main__":
    run_example()
