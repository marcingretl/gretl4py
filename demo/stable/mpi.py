from pathlib import Path
import gretl

d = gretl.get_data("denmark")
# Install the bundled example package into the installed gretl runtime.
pkg_file = Path(__file__).resolve().parents[1] / "functions" / "mpitestpack.gfn"
gretl.pkg("install", str(pkg_file), local=True)
f = gretl.include("mpitestpack")
b = gretl.mpitest(data=d)
print(b)
