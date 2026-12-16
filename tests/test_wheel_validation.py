"""Structural release-wheel tests; fixtures contain no real native code."""

from pathlib import Path
import runpy
import subprocess
import sys
import zipfile

import pytest

validate_wheel = runpy.run_path(
    str(Path(__file__).resolve().parents[1] / "scripts" / "validate_wheel.py")
)["validate_wheel"]

PLATFORMS = {
    "linux": "manylinux_2_28_x86_64",
    "macos": "macosx_11_0_universal2",
    "win_amd64": "win_amd64",
    "win_arm64": "win_arm64",
}


def make_wheel(tmp_path, platform, python, *, add=(), remove=(), pure=False,
               bad_mode=False, wrong_tag=False, missing_dependency=False):
    tag = f"{python}-{python}-{PLATFORMS[platform]}"
    path = tmp_path / f"gretl4py-0.64-{tag}.whl"
    windows = platform.startswith("win_")
    exe = ".exe" if windows else ""
    suffix = (f".{python}-{platform}.pyd" if windows else
              f".cpython-{python[2:]}-" +
              ("darwin.so" if platform == "macos" else "x86_64-linux-gnu.so"))
    names = ["__init__.py", "_gretl4py_classes.py", "_gretl4py_model_api.py",
             "_gretl4py_addons.py", "_bundled_addons.txt", "COPYING",
             "curl-ca-bundle.crt", "gp-executor" + exe, "gretlmpi" + exe,
             "_gretl" + suffix, "lib/plugin", "data/example.gdt",
             "functions/example.gfn", "examples/example.py"]
    if platform == "win_arm64":
        names += ["lib/msmpi.dll", "mpi/bin/mpiexec.exe", "mpi/bin/smpd.exe"]
    elif not windows:
        names += ["mpi/bin/mpiexec", "mpi/lib/libmpi.so"]
    files = {f"gretl/{name}": b"fixture" for name in names}
    info = "gretl4py-0.64.dist-info"
    files.update({
        f"{info}/METADATA": (b"Name: gretl4py\nVersion: 0.64\nRequires-Python: >=3.12\n"
                             b"License-Expression: GPL-3.0-or-later\n"
                             b"Requires-Dist: numpy>=1.22\n"
                             b"Requires-Dist: matplotlib>=3.7\n"
                             b"Requires-Dist: PySide6>=6.7; sys_platform == 'win32'\n"
                             b"Requires-Dist: PyQt5>=5.15.10; sys_platform == 'darwin'\n"
                             + (b"" if missing_dependency else b"Requires-Dist: pandas>=2.3\n")),
        f"{info}/WHEEL": (f"Root-Is-Purelib: {str(pure).lower()}\nTag: "
                          f"{'py3-none-any' if wrong_tag else tag}\n").encode(),
        f"{info}/RECORD": b"",
        f"{info}/licenses/LICENSE": b"fixture",
    })
    files.update({name: b"fixture" for name in add})
    for name in remove:
        del files[name]
    with zipfile.ZipFile(path, "w") as archive:
        for name, content in files.items():
            entry = zipfile.ZipInfo(name)
            entry.create_system = 3
            entry.external_attr = (0o644 if bad_mode else 0o755) << 16
            archive.writestr(entry, content)
    return path


@pytest.mark.parametrize("platform", PLATFORMS)
@pytest.mark.parametrize("python", ("cp312", "cp313", "cp314"))
def test_release_matrix(tmp_path, platform, python):
    assert validate_wheel(make_wheel(tmp_path, platform, python), "0.64") == (platform, python)


@pytest.mark.parametrize("options, message", [
    ({"add": ["gretl/tmp/private.csv"]}, "Temporary files"),
    ({"add": ["gretl/_gretl.cp314-win_amd64.pyd"]}, "native extensions"),
    ({"add": ["gretl/gp-executor.exe"]}, "Foreign-platform"),
    ({"remove": ["gretl/mpi/bin/mpiexec"]}, "MPI launcher"),
    ({"bad_mode": True}, "executable permissions"),
    ({"pure": True}, "Pure-Python"),
    ({"wrong_tag": True}, "tags disagree"),
    ({"missing_dependency": True}, "runtime dependencies"),
    ({"add": ["../outside"]}, "Unsafe wheel member"),
    ({"add": ["gretl/__pycache__/example.pyc"]}, "Temporary files"),
])
def test_reject_invalid_wheel(tmp_path, options, message):
    path = make_wheel(tmp_path, "linux", "cp313", **options)
    with pytest.raises(ValueError, match=message):
        validate_wheel(path, "0.64")


def test_reject_wrong_version(tmp_path):
    path = make_wheel(tmp_path, "linux", "cp313")
    with pytest.raises(ValueError, match="Unexpected version"):
        validate_wheel(path, "0.70")


@pytest.mark.parametrize("mode", ("complete", "missing", "duplicate"))
def test_matrix_cli(tmp_path, mode):
    paths = [make_wheel(tmp_path, platform, python)
             for platform in PLATFORMS for python in ("cp312", "cp313", "cp314")]
    if mode == "missing":
        paths.pop()
    elif mode == "duplicate":
        paths.append(paths[0])
    script = Path(__file__).resolve().parents[1] / "scripts" / "validate_wheel.py"
    result = subprocess.run([sys.executable, str(script), "--version", "0.64",
                             "--matrix", *map(str, paths)],
                            capture_output=True, text=True, timeout=30)
    assert result.returncode == (0 if mode == "complete" else 1), result.stdout + result.stderr
