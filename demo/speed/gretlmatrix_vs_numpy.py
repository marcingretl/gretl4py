"""Matrix multiplication benchmark with identical double-precision inputs."""

from _benchmark import bench, configure, environment, parser, positive_int, ratios


def main():
    p = parser(__doc__, reps=100)
    p.add_argument("--size", type=positive_int, default=750)
    p.add_argument("--seed", type=int, default=20261205)
    args = p.parse_args()
    configure(args)
    import gretl
    import numpy as np

    environment(args, gretl, np)
    # Use a reproducible generator and the same column-major inputs.
    rng = np.random.default_rng(args.seed)
    shape = (args.size, args.size)
    A_np = np.asfortranarray(rng.standard_normal(shape))
    B_np = np.asfortranarray(rng.standard_normal(shape))
    A = gretl.Matrix(A_np)
    B = gretl.Matrix(B_np)
    np.testing.assert_array_equal(A.to_numpy(), A_np)
    np.testing.assert_array_equal(B.to_numpy(), B_np)
    print(f"Shape: {shape}; dtype: {A_np.dtype}; order: F; seed: {args.seed}")
    # Time allocation of the result plus multiplication, not input conversion.
    medians, results, failures = bench({
        "GretlMatrix": lambda: A @ B,
        "NumPy": lambda: A_np @ B_np,
    }, args)
    actual = results["GretlMatrix"].to_numpy()
    reference = results["NumPy"]
    print(f"max |matrix diff|: {np.max(np.abs(actual-reference)):.6g}")
    np.testing.assert_allclose(actual, reference, rtol=1e-10, atol=1e-10)
    ratios(medians, failures, baseline="GretlMatrix")


if __name__ == "__main__":
    main()
