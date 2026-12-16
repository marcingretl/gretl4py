#!/usr/bin/env python3
"""Check release wheel structure without importing gretl or extracting files.

Requires packaging. Run after platform-specific repair/signing.
This is not a substitute for dependency, signature or runtime testing.
"""

import argparse
from email.parser import BytesParser
from pathlib import Path, PurePosixPath
import re
import stat
import zipfile

from packaging.requirements import Requirement
from packaging.tags import parse_tag
from packaging.utils import parse_wheel_filename
from packaging.version import Version

PYTHONS = ("cp312", "cp313", "cp314")
PLATFORMS = ("linux", "macos", "win_amd64", "win_arm64")
DEPENDENCIES = {
    Requirement(text) for text in (
        "numpy>=1.22", "matplotlib>=3.7", "pandas>=2.3",
        "PySide6>=6.7; sys_platform == 'win32'",
        "PyQt5>=5.15.10; sys_platform == 'darwin'",
    )
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def validate_wheel(path, version):
    name, actual_version, _, tags = parse_wheel_filename(path.name)
    require(name == "gretl4py", "Unexpected distribution name")
    require(actual_version == Version(version), f"Unexpected version: {actual_version}")
    interpreters = {tag.interpreter for tag in tags}
    require(len(interpreters) == 1, "Expected one Python interpreter tag")
    python = next(iter(interpreters))
    require(python in PYTHONS and all(t.abi == python for t in tags),
            "Expected CPython 3.12–3.14 with matching ABI")
    platforms = {tag.platform for tag in tags}
    if platforms == {"manylinux_2_28_x86_64"}:
        platform = "linux"
        suffix = f".cpython-{python[2:]}-x86_64-linux-gnu.so"
    elif all(re.fullmatch(r"macosx_\d+_\d+_universal2", p) for p in platforms):
        platform = "macos"
        suffix = f".cpython-{python[2:]}-darwin.so"
    elif len(platforms) == 1 and next(iter(platforms)) in PLATFORMS[2:]:
        platform = next(iter(platforms))
        suffix = f".{python}-{platform}.pyd"
    else:
        raise ValueError(f"Unsupported release platform tags: {sorted(platforms)}")
    windows = platform.startswith("win_")
    exe = ".exe" if windows else ""
    other = "" if windows else ".exe"
    with zipfile.ZipFile(path) as wheel:
        infos = wheel.infolist()
        require(len(infos) == len({i.filename for i in infos}), "Duplicate ZIP members")
        for info in infos:
            member = PurePosixPath(info.filename)
            require(not member.is_absolute() and ".." not in member.parts
                    and "\\" not in info.filename and ":" not in info.filename,
                    f"Unsafe wheel member: {info.filename}")
            require(not stat.S_ISLNK(info.external_attr >> 16),
                    f"Unexpected symbolic link: {info.filename}")
        members = {i.filename for i in infos if not i.is_dir()}
        require(not any(n.startswith("gretl/tmp/") or "__pycache__" in PurePosixPath(n).parts
                        or n.endswith((".pyc", ".pyo")) for n in members),
                "Temporary files or Python bytecode in wheel")
        extensions = {n for n in members if n.startswith("gretl/_gretl")
                      and n.count("/") == 1
                      and PurePosixPath(n).suffix.lower() in (".so", ".pyd", ".dll", ".dylib")}
        require(extensions == {"gretl/_gretl" + suffix},
                f"Wrong or multiple native extensions: {sorted(extensions)}")
        for n in ("__init__.py", "_gretl4py_classes.py", "_gretl4py_model_api.py",
                  "_gretl4py_addons.py", "_bundled_addons.txt", "COPYING",
                  "curl-ca-bundle.crt", "gp-executor" + exe, "gretlmpi" + exe):
            require("gretl/" + n in members, f"Missing gretl/{n}")
        for n in ("gp-executor", "gretlmpi"):
            require("gretl/" + n + other not in members, f"Foreign-platform {n}")
        for directory in ("lib", "data", "functions", "examples"):
            require(any(n.startswith(f"gretl/{directory}/") for n in members),
                    f"Missing gretl/{directory} resources")
        if platform == "win_amd64":
            require(not any(n.startswith("gretl/mpi/") for n in members),
                    "Unexpected private MPI runtime for Windows x86-64")
        elif platform == "win_arm64":
            for n in ("lib/msmpi.dll", "mpi/bin/mpiexec.exe", "mpi/bin/smpd.exe"):
                require("gretl/" + n in members, f"Missing private MS-MPI file: {n}")
        else:
            require("gretl/mpi/bin/mpiexec" in members, "Missing private MPI launcher")
            require(any(n.startswith(("gretl/mpi/lib/", "gretl/mpi/lib64/")) for n in members),
                    "Missing private MPI libraries")
            for n in ("gretl/gp-executor", "gretl/gretlmpi", "gretl/mpi/bin/mpiexec"):
                require(wheel.getinfo(n).external_attr >> 16 & 0o111,
                        f"Missing executable permissions: {n}")
        dist_infos = {n.split("/")[0] for n in members if n.split("/")[0].endswith(".dist-info")}
        expected_info = f"gretl4py-{actual_version}.dist-info"
        require(dist_infos == {expected_info}, f"Unexpected metadata directories: {dist_infos}")
        for n in ("METADATA", "WHEEL", "RECORD", "licenses/LICENSE"):
            require(f"{expected_info}/{n}" in members, f"Missing metadata file: {n}")
        metadata = BytesParser().parsebytes(wheel.read(f"{expected_info}/METADATA"))
        require(metadata.get("Name", "").lower() == "gretl4py", "Incorrect metadata Name")
        require(metadata.get("Version") == str(actual_version), "Incorrect metadata Version")
        require(metadata.get("Requires-Python") == ">=3.12", "Incorrect Requires-Python")
        require(metadata.get("License-Expression") == "GPL-3.0-or-later", "Incorrect license")
        requirements = {Requirement(r) for r in metadata.get_all("Requires-Dist", [])}
        require(requirements == DEPENDENCIES, "Unexpected runtime dependencies")
        wheel_metadata = BytesParser().parsebytes(wheel.read(f"{expected_info}/WHEEL"))
        require(wheel_metadata.get("Root-Is-Purelib", "").lower() == "false", "Pure-Python wheel")
        metadata_tags = set().union(*(parse_tag(t) for t in wheel_metadata.get_all("Tag", [])))
        require(metadata_tags == tags, "WHEEL tags disagree with filename")
        bad = wheel.testzip()
        require(bad is None, f"Corrupted ZIP member: {bad}")
    return platform, python


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("wheels", nargs="+", type=Path)
    parser.add_argument("--version", default=(Path(__file__).resolve().parents[1] / "version.cfg").read_text().strip())
    parser.add_argument("--matrix", action="store_true", help="Require all 12 release builds exactly once")
    args = parser.parse_args()
    seen = set()
    failures = 0
    for path in args.wheels:
        try:
            key = validate_wheel(path, args.version)
            require(not args.matrix or key not in seen, f"Duplicate release build: {key}")
            seen.add(key)
            print(f"PASS {path.name}")
        except (ValueError, OSError, zipfile.BadZipFile, KeyError) as error:
            failures += 1
            print(f"FAIL {path.name}: {error}")
    if args.matrix:
        missing = {(p, py) for p in PLATFORMS for py in PYTHONS} - seen
        if missing:
            failures += 1
            print("Missing builds: " + ", ".join(f"{p}/{py}" for p, py in sorted(missing)))
    print(f"Validated {len(seen)} distinct release builds; {failures} errors")
    return int(bool(failures))


if __name__ == "__main__":
    raise SystemExit(main())
