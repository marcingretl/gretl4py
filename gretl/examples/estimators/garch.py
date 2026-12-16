import gretl


def run_example():
    # Load dataset.
    d1 = gretl.get_data("b-g.gdt")

    # GARCH orders are integers.
    spec = [[1, 1], ["Y"]]

    # Estimate GARCH(1,1) model.
    m = gretl.garch(spec, data=d1).fit()
    print(m)

    # Compute robust covariance matrix.
    m = gretl.garch(spec, robust=True, data=d1).fit()
    print(m)

    # Display verbose estimation output.
    m = gretl.garch(spec, verbose=True, data=d1).fit()
    print(m)

    # Print covariance matrix.
    m = gretl.garch(spec, vcv=True, data=d1).fit()
    print(m)

    # Estimate model without a constant term.
    m = gretl.garch(spec, nc=True, data=d1).fit()
    print(m)

    # Standardized residuals.
    m = gretl.garch(spec, stdresid=True, data=d1).fit()
    print(m)

    # Use the Fiorentini–Calzolari–Panattoni (FCP) algorithm.
    m = gretl.garch(spec, fcp=True, data=d1).fit()
    print(m)

    # Initialize variance parameters from an ARMA model.
    m = gretl.garch(spec, arma_init=True, data=d1).fit()
    print(m)
    # Disable automatic display only while creating this figure.
    auto_show = gretl.get_plot_auto_show()
    gretl.set_plot_auto_show(False)
    try:
        fig = m.plot.residuals()
    finally:
        gretl.set_plot_auto_show(auto_show)

    # uncomment to plot figure
    #import matplotlib.pyplot as plt
    #plt.show(block=True)


if __name__ == "__main__":
    run_example()
