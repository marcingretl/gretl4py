import gretl


def run_example():
    # Load dataset.
    d1 = gretl.get_data("penngrow.gdt")

    # Different ways to specify panel model.
    m1 = gretl.panel(["Y", "const", "Y(-1)", "X"], data=d1).fit()
    m2 = gretl.panel("Y const Y(-1) X", data=d1).fit()

    print(m1)
    print(m2)

    # Print covariance matrix.
    m = gretl.panel(["Y", "const", "Y(-1)", "X"], vcv=True, data=d1).fit()
    print(m)

    # Fixed effects model.
    m = gretl.panel(["Y", "const", "Y(-1)", "X"], fixed_effects=True, data=d1).fit()
    print(m)

    # Random effects (GLS) model.
    m = gretl.panel(["Y", "const", "Y(-1)", "X"], random_effects=True, data=d1).fit()
    print(m)

    # Nerlove transformation.
    m = gretl.panel(["Y", "const", "Y(-1)", "X"], random_effects=True, nerlove=True, data=d1).fit()
    print(m)

    # Pooled OLS model.
    m = gretl.panel(["Y", "const", "Y(-1)", "X"], pooled=True, data=d1).fit()
    print(m)

    # Between-groups model.
    m = gretl.panel(["Y", "const", "Y(-1)", "X"], between=True, data=d1).fit()
    print(m)

    # Compute robust covariance matrix.
    m = gretl.panel(["Y", "const", "Y(-1)", "X"], robust=True, data=d1).fit()
    print(m)

    # Add time dummies.
    m = gretl.panel(["Y", "const", "Y(-1)", "X"], time_dummies=True, data=d1).fit()
    print(m)

    # Apply unit weights.
    m = gretl.panel(["Y", "const", "Y(-1)", "X"], unit_weights=True, data=d1).fit()
    print(m)

    # Iterative estimation.
    m = gretl.panel(["Y", "const", "Y(-1)", "X"], iterate=True, data=d1).fit()
    print(m)

    # Hausman test via matrix difference.
    m = gretl.panel(["Y", "const", "Y(-1)", "X"], matrix_diff=True, data=d1).fit()
    print(m)

    # Display verbose estimation output.
    m = gretl.panel(["Y", "const", "Y(-1)", "X"], verbose=True, data=d1).fit()
    print(m)


if __name__ == "__main__":
    run_example()
