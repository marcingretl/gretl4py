import gretl


def run_example():
    # Load dataset.
    d1 = gretl.get_data("greene22_2.gdt")

    # Create an ordered response variable with values from 0 to 4.
    d1.new_series("rat = Z8 - 1")
    d1.discrete("rat")

    # Specify probit model using series names, a formula string, or series IDs.
    m1 = gretl.probit(["rat", "const", "Z1", "Z2"], data=d1).fit()
    m2 = gretl.probit("rat ~ const + Z1 + Z2", data=d1).fit()
    # rat is the tenth series (after the nine original series).
    m3 = gretl.probit([10, 0, 2, 3], data=d1).fit()

    print(m1)
    print(m2)
    print(m3)

    # Compute robust covariance matrix.
    m = gretl.probit(["rat", "const", "Z1", "Z2"], robust=True, data=d1).fit()
    print(m)

    # Print covariance matrix.
    m = gretl.probit(["rat", "const", "Z1", "Z2"], vcv=True, data=d1).fit()
    print(m)

    # Display verbose estimation output.
    m = gretl.probit(["rat", "const", "Z1", "Z2"], verbose=True, data=d1).fit()
    print(m)

    # Show p-values instead of coefficient estimates.
    m = gretl.probit(["rat", "const", "Z1", "Z2"], p_values=True, data=d1).fit()
    print(m)

    # Use alternative pseudo-R² measure (Estrella).
    m = gretl.probit(["rat", "const", "Z1", "Z2"], estrella=True, data=d1).fit()
    print(m)

    # Random effects probit model.
    d2 = gretl.get_data("union_wooldridge.gdt")
    m = gretl.probit(
        ["union", "const", "black", "married", "educ", "dummify(year)"],
        data=d2,
        random_effects=True
    ).fit()
    print(m)
    fig = m.plot.fitted_actual()

    # uncomment to plot figure
    #import matplotlib.pyplot as plt
    #plt.show(block=True)


if __name__ == "__main__":
    run_example()
