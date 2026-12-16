
"""
Packaging support for gretl4py.

Native extensions are compiled separately using Meson/Ninja.
Setuptools packages the prebuilt binaries without compiling them.
"""

import sys
import sysconfig
from pathlib import Path

from setuptools import setup
from setuptools.command.bdist_wheel import bdist_wheel
from setuptools.dist import Distribution


ROOT = Path(__file__).resolve().parent
PACKAGE_DIR = ROOT / "gretl"
VERSION_FILE = ROOT / "version.cfg"


class BinaryDistribution(Distribution):
    """Mark gretl4py wheels as platform-specific."""

    def has_ext_modules(self):
        return True


def get_version():
    """Read the package version from version.cfg."""
    return VERSION_FILE.read_text(encoding="utf-8").strip()


def check_binary():
    """Require exactly the native extension and executables for this platform."""
    suffix = sysconfig.get_config_var("EXT_SUFFIX")

    if not suffix:
        raise RuntimeError("Cannot determine Python extension suffix")

    binary = PACKAGE_DIR / f"_gretl{suffix}"

    if not binary.is_file():
        raise RuntimeError(
            f"Missing prebuilt extension: {binary}\n"
            "Compile gretl4py with Meson/Ninja before building a wheel."
        )


    unexpected = sorted(
        p.name for p in PACKAGE_DIR.iterdir()
        if p.name.startswith("_gretl")
        and p.suffix.lower() in (".so", ".pyd", ".dll", ".dylib")
        and p != binary
    )
    exe_suffix = ".exe" if sys.platform == "win32" else ""
    other_suffix = "" if exe_suffix else ".exe"
    for name in ("gp-executor", "gretlmpi"):
        other = PACKAGE_DIR / (name + other_suffix)
        if other.exists() or other.is_symlink():
            unexpected.append(other.name)
    if unexpected:
        raise RuntimeError(
            "Stale or foreign-platform binaries in gretl/: "
            + ", ".join(unexpected)
            + "\nUse a clean staging tree for the intended Python and platform."
        )
    translator = PACKAGE_DIR / ("gp-executor" + exe_suffix)
    if not translator.is_file():
        raise RuntimeError(f"Missing staged plotting translator: {translator}")


class CheckedWheel(bdist_wheel):
    """Reject cached setuptools output rather than silently reusing it."""

    def run(self):
        check_binary()
        if self.skip_build:
            raise RuntimeError("--skip-build is not supported for gretl4py wheels")
        build = self.get_finalized_command("build")
        for directory in (Path(build.build_lib), Path(self.bdist_dir)):
            if directory.is_symlink() or (
                directory.exists() and (
                    not directory.is_dir() or any(directory.iterdir())
                )
            ):
                raise RuntimeError(
                    f"Setuptools staging directory is not empty: {directory}\n"
                    "Remove only the obsolete setuptools output or use a clean checkout."
                )
        super().run()


setup(
    version=get_version(),
    distclass=BinaryDistribution,
    cmdclass={"bdist_wheel": CheckedWheel},
)
