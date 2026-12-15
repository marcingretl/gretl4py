"""Matrix-based k-means does not require a default Dataset."""

import pytest
from conftest import run_in_subprocess


@pytest.mark.parametrize("expired_dataset", [False, True])
@pytest.mark.parametrize("initial_centers", [False, True])
def test_kmeans_without_dataset(expired_dataset, initial_centers):
    result = run_in_subprocess(f'''
import faulthandler
import gc
import math
faulthandler.enable()
if {expired_dataset!r}:
    d = gretl.get_data("denmark.gdt")
    del d
    gc.collect()
X = gretl.Matrix([[0., 0.], [0., 2.], [10., 10.], [10., 12.]])
opts = gretl.Bundle(init="pc", n_draws=0, verbosity=0)
centers = gretl.Matrix([[0., 1.], [10., 11.]]) if {initial_centers!r} else 2
res = gretl.kmeans(X, centers, opts)
assert isinstance(res, gretl.Bundle)
assert res["cluster_id"].rows == 4
assert res["centroids"].rows == 2
assert math.isclose(res["within_variation"], 4., abs_tol=1e-10)
''')
    assert result.returncode == 0, result.stdout + "\n" + result.stderr
