# Example execution campaign

`run_examples.py` is a manual Linux smoke-test runner for the documented
examples in `gretl/examples/` and `demo/`. It does not extend the pytest
regression suite or change any example. Use Python 3.12 or later and install
an appropriate gretl4py build before running it.

From the repository root:

```sh
python tests/run_examples.py --list
python tests/run_examples.py --group estimators
python tests/run_examples.py --group packages
python tests/run_examples.py --group stable
python tests/run_examples.py --group principles
python tests/run_examples.py --group plots
python tests/run_examples.py --group interop
python tests/run_examples.py --group mpi
python tests/run_examples.py --group speed
```

Without `--group`, only the estimator examples are executed. `--list` lists
all documented cases unless restricted by `--group`. Groups can be repeated;
`--filter` selects cases by a case-insensitive substring of their relative
paths. For example, to rerun an individual failure:

```sh
python tests/run_examples.py --group estimators --filter /ar.py
python tests/run_examples.py --group packages --filter /parma.py --timeout 1800
```

Optional requirements:

- Package examples (including GFE and ParMA) may install function packages
  into the installed gretl runtime, and may require Internet access and a
  working MPI launcher. The Principles of Econometrics chapter 15 can also
  install `hausman_taylor`; chapters 15 and 16 require `tabulate`.
- The MPI example explicitly installs the local `mpitestpack.gfn` and
  requires a working MPI configuration. These actions are part of the
  unmodified examples, not of the runner's preflight.
- The statsmodels examples need the corresponding Python dependencies.
- For the speed group, follow `demo/speed/README.md` to prepare the generated
  inputs and install optional dependencies. The runner requests a single
  measured repetition, a single warm-up and a small matrix. These are smoke
  runs, not performance results suitable for publication.
- Experimental examples in `demo/unstable/`, scratch files, and the manual
  plot diagnostic in `demo/diagnostics/` are excluded from this inventory.

## Isolation and reporting

The runner checks the installed Python package, native extension and
libgretl's `gretldir`, `dotdir` and `gnuplot` paths before the campaign. It
rejects imports from the checkout, removes inherited gretl path overrides,
ignores `PYTHONPATH`, and requires the `gp-executor` bundled in the installed
package. It does not copy native binaries into the checkout. The installed
package's own runtime directory remains in use, including its `tmp` and
function-package resources. Each source example runs in a fresh Python
process and separate working directory, with `MPLBACKEND=Agg`. Its original
source, arguments (except the explicitly documented gallery and speed
options), settings and main entry point are preserved. The runner is not a
security sandbox; in particular, package installation can change installed
resources. Do not run independent campaigns against the same installation
concurrently. No display server is required for the Linux Agg campaign;
actual GUI interaction and non-Linux platforms are tested separately.

Each invocation creates a new temporary output directory and prints its
path. Alternatively, pass `--output-dir /path/to/new-directory` (must not
already exist). It contains `runtime.json`, `preflight.log`, individual
case directories with `run.log` and `work/`, and `results.csv`. Timeouts are
120 seconds for ordinary cases, 300 for longer examples and 900 for package
examples, unless overridden by `--timeout`. On timeout or interruption the
runner kills the process group, but detached MPI workers may need separate
cleanup. Cases execute sequentially and failures do not stop the campaign.

`PASS` means a zero exit status and successful post-run runtime verification;
`FAIL`, `SIGNAL`, `TIMEOUT` and `MISSING` distinguish failure modes. Missing
optional dependencies are not silently counted as passes. The runner returns
0 only when all selected examples pass, 1 on example failure and 2 on
preflight/configuration failure. A pass establishes that the example runs;
it does not establish numerical correctness beyond the example's own checks,
or visual correctness of a plot. The gallery runs its existing `--mode test`
validation (including rendering); inspect other example logs and figures
where appropriate. Inspect warnings and messages even for successful cases.
