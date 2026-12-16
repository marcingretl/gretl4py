import os
import sys
import shutil
import zipfile
import urllib.request
import argparse
import platform
import tempfile
from pathlib import Path
import site
from zipfile import BadZipFile

# Default and fallback locations for wheel downloads
DEFAULT_BASE_URL = "https://sourceforge.net/projects/gretl/files/gretl4py/"
FALLBACK_URL = "https://master.dl.sourceforge.net/project/gretl/gretl4py/snapshots/"
VER = "0.64"  # Keep in sync with version.cfg for standalone downloads.

def download_wheel(url: str, dest_folder: Path) -> Path:
    """
    Downloads a .whl file from the specified URL into dest_folder.
    Returns the path to the downloaded file.
    """
    dest_folder.mkdir(parents=True, exist_ok=True)

    # Extract filename smartly even if URL ends in /download
    if url.endswith("/download"):
        filename = url.split("/")[-2]
    else:
        filename = url.split("/")[-1]

    dest_path = dest_folder / filename

    if dest_path.exists():
        print(f"{filename} already downloaded.")
        return dest_path

    print(f"Downloading {filename} ...")
    try:
        urllib.request.urlretrieve(url, dest_path)
        if not zipfile.is_zipfile(dest_path):
            raise BadZipFile(f"Downloaded file is not a wheel: {dest_path}")
    except Exception as e:
        dest_path.unlink(missing_ok=True)
        raise SystemExit(f"Error downloading {filename} from {url}: {e}")

    print(f"Downloaded to {dest_path}")
    return dest_path


def extract_wheel(wheel_path: Path, extract_to: Path):
    """
    Extracts a wheel and restores Unix file permissions.
    """
    extract_to.mkdir(parents=True, exist_ok=True)
    print(f"Extracting {wheel_path.name} ...")

    try:
        with zipfile.ZipFile(wheel_path, "r") as zip_ref:
            # Reject paths outside the extraction directory before restoring modes.
            for info in zip_ref.infolist():
                path = Path(info.filename)
                if path.is_absolute() or ".." in path.parts or "\\" in info.filename:
                    raise BadZipFile(f"Unsafe wheel member: {info.filename}")
            zip_ref.extractall(extract_to)

            # Restore Unix permissions stored in the wheel.
            for info in zip_ref.infolist():
                if info.create_system == 3:
                    mode = (info.external_attr >> 16) & 0o777
                    if mode:
                        target = extract_to / info.filename
                        if target.exists() and not target.is_symlink():
                            os.chmod(target, mode)

        print(f"Extracted to {extract_to}")

    except BadZipFile:
        print(f"Error: {wheel_path.name} is not a valid zip file.")
        sys.exit(1)

def copy_packages(src_folder: Path, site_packages: Path, packages: list):
    """
    Copies specified packages from src_folder into the user site-packages directory.
    Replaces existing copies if found.
    """
    for pkg in packages:
        src = src_folder / pkg
        dest = site_packages / pkg

        if not src.exists():
            print(f"Warning: {pkg} not found in extracted wheel.")
            continue

        if dest.exists():
            print(f"Removing existing {dest} ...")
            if dest.is_dir():
                shutil.rmtree(dest)
            else:
                dest.unlink()

        print(f"Copying {pkg} to site-packages ...")
        if src.is_dir():
            shutil.copytree(src, dest)
        else:
            shutil.copy2(src, dest)
    print("Copy complete.")

def main():
    # Enforce Linux platform only
    if platform.system() != "Linux":
        print("This installer script works only on Linux.")
        sys.exit(1)

    if platform.machine().lower() not in ("x86_64", "amd64"):
        sys.exit("This installer requires Linux x86-64.")
    if platform.python_implementation() != "CPython" or sys.version_info[:2] not in ((3, 12), (3, 13), (3, 14)):
        sys.exit("This installer requires CPython 3.12, 3.13 or 3.14.")

    # Parse command-line arguments
    parser = argparse.ArgumentParser(description="Install gretl4py wheel into user site-packages without pip.")
    parser.add_argument("--version", default=VER, help=f"gretl4py version to install (default: {VER})")
    parser.add_argument("--base-url", default=DEFAULT_BASE_URL, help="Base URL for downloading wheels")
    args = parser.parse_args()

    version = args.version
    base_url = args.base_url.rstrip("/")

    # Construct Python version tag used in wheel filenames
    major, minor = sys.version_info.major, sys.version_info.minor
    py_tag = f"cp{major}{minor}"
    wheel_name = f"gretl4py-{version}-{py_tag}-{py_tag}-manylinux_2_28_x86_64.whl"

    # Try versioned URL first
    primary_url = f"{base_url}/v{version}/{wheel_name}/download"
    fallback_url = f"{FALLBACK_URL}{wheel_name}"

    # Private temporary storage avoids conflicts between simultaneous installs.
    with tempfile.TemporaryDirectory(prefix="gretl4py-wheel-") as temporary:
        tmp_dir = Path(temporary)
        extract_dir = tmp_dir / "extracted"
        try:
            wheel_path = download_wheel(primary_url, tmp_dir)
        except SystemExit:
            print("Falling back to snapshot URL...")
            wheel_path = download_wheel(fallback_url, tmp_dir)

        extract_wheel(wheel_path, extract_dir)
        dist_info = f"gretl4py-{version}.dist-info"
        if not (extract_dir / "gretl").is_dir() or not (extract_dir / dist_info).is_dir():
            sys.exit("The downloaded wheel does not contain the expected package and metadata.")

        user_site = Path(site.getusersitepackages())
        user_site.mkdir(parents=True, exist_ok=True)
        print(f"User site-packages directory: {user_site}")

        # Replace the package only after the download and extraction succeeded.
        packages_to_copy = ["gretl", "gretl4py.libs", dist_info]
        if not (extract_dir / "gretl4py.libs").is_dir():
            # Some wheels do not contain a separate repaired-library directory.
            old_libs = user_site / "gretl4py.libs"
            if old_libs.is_dir():
                shutil.rmtree(old_libs)
            packages_to_copy.remove("gretl4py.libs")
        copy_packages(extract_dir, user_site, packages_to_copy)

        # Remove metadata from earlier versions after the new copy is complete.
        for old in user_site.glob("gretl4py-*.dist-info"):
            if old.name != dist_info and old.is_dir():
                shutil.rmtree(old)

    print(f"gretl4py {version} installation complete. You can now 'import gretl'.")

if __name__ == "__main__":
    main()
