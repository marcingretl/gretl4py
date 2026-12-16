#!/usr/bin/env python3
"""Install the staged MPI files, removing obsolete private runtime files."""

import argparse
import os
import shutil
from pathlib import Path


def install_mpi(source: Path, destination: Path, disable: bool = False) -> None:
    # Meson may install under DESTDIR when preparing a package.
    destdir = os.environ.get('DESTDIR', '')
    if destdir:
        destination = Path(destdir) / os.path.splitdrive(str(destination))[1].lstrip('/\\')
    destination.mkdir(parents=True, exist_ok=True)
    if source.resolve() == destination.resolve():
        raise ValueError('MPI installation must not overwrite the staging directory')

    name = 'gretlmpi.exe' if os.name == 'nt' else 'gretlmpi'
    if not disable and not (source / name).is_file():
        raise FileNotFoundError(f'Staged MPI executable not found: {source / name}')

    # Meson installs resource directories by merging them. Explicitly remove
    # the previous private runtime, including on a switch to NOMPI=true.
    mpi_dir = destination / 'mpi'
    if mpi_dir.is_symlink():
        mpi_dir.unlink()
    elif mpi_dir.exists():
        shutil.rmtree(mpi_dir)
    for executable in ('gretlmpi', 'gretlmpi.exe'):
        (destination / executable).unlink(missing_ok=True)
    # The private MS-MPI DLL is installed via the ordinary lib/ directory.
    # Keep the new DLL if it was staged; otherwise remove a leftover copy.
    if disable or not (source / 'lib' / 'msmpi.dll').is_file():
        (destination / 'lib' / 'msmpi.dll').unlink(missing_ok=True)
    if not disable:
        shutil.copy2(source / name, destination / name)
        if (source / 'mpi').is_dir():
            shutil.copytree(source / 'mpi', mpi_dir)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--destination', type=Path, required=True)
    parser.add_argument('--disable', action='store_true')
    args = parser.parse_args()
    install_mpi(args.source, args.destination, args.disable)


if __name__ == '__main__':
    main()
