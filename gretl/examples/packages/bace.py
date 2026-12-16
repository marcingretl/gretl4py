import gretl


def run_example():
    # Load the BACE package, installing it if necessary.
    try:
        package = gretl.include("BACE")
    except FileNotFoundError:
        print("Installing the 'BACE' package...")
        gretl.pkg("install", "BACE")
        package = gretl.include("BACE")

    # Display the functions exported by the package.
    package.show_functions()

    # Load the example dataset bundled with the package.
    d = gretl.get_data("nels.gdt", frompkg="BACE", quiet=True)

    # Set the random seed for reproducibility.
    gretl.set("seed", 1000000)

    # Measure execution time.
    gretl.set("stopwatch")
    
    # We force generating plots
    gretl.set_plot_auto_show(True)

    # Run Bayesian Averaging of Classical Estimates (BACE).
    result = gretl.BACE(
        "psechoice",
        list(range(2, 15)),
        gretl.Bundle(model_type="probit"),
        data=d,
    )

    # Equivalent keyword-based call:
    #
    # result = gretl.BACE(
    #     Y="psechoice",
    #     X_list=list(range(2, 15)),
    #     Options=gretl.Bundle(model_type="probit"),
    #     data=d,
    # )

    elapsed = gretl.get_accessor("$stopwatch")
    print(f"\nTotal execution time: {elapsed:.2f} seconds")

    return


if __name__ == "__main__":
    run_example()
    
    if gretl.get_plot_auto_show():
        import matplotlib.pyplot as plt
        plt.show()

