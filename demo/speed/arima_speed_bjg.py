"""ARIMA speed comparison on the bundled Box-Jenkins airline data."""

from _benchmark import compare_arima, configure, environment, parser


def main():
    args = parser(__doc__, reps=20).parse_args()
    configure(args)
    import gretl
    import numpy as np
    import statsmodels

    environment(args, gretl, np, statsmodels)
    data = gretl.get_data("bjg.gdt")
    compare_arima(data, "lg", [(1, 1, 1), (2, 1, 2)], args, nc=True)


if __name__ == "__main__":
    main()
