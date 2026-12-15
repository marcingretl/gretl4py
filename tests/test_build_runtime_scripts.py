"""Exercise build/install scripts with isolated, synthetic runtime files."""

import importlib.util
import os
from pathlib import Path
import subprocess
import sys
import zipfile

import pytest


SCRIPTS = Path(__file__).resolve().parents[1] / 'scripts'
MPI_NAME = 'gretlmpi.exe' if os.name == 'nt' else 'gretlmpi'


def write(path, content=b'test'):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
    return path


def run_script(name, *args, env=None):
    subprocess.run([sys.executable, str(SCRIPTS / name), *map(str, args)],
                   check=True, env=env, capture_output=True, text=True)


def test_prepare_runtime_removes_obsolete_versioned_dll(tmp_path):
    plugins, runtime, dest = (tmp_path / name for name in ('plugins', 'runtime', 'dest'))
    write(plugins / 'plugin.dll', b'plugin')
    write(runtime / 'libgretl-1.0-57.dll', b'new')
    write(runtime / 'plugin.dll', b'runtime')
    write(dest / 'libgretl-1.0-1.dll')
    write(dest / 'unrelated.dll')
    stamp = tmp_path / 'stamp'
    run_script('prepare_runtime.py', '--plugins', plugins, '--runtime', runtime,
               '--destination', dest, '--extension', '.dll', '--stamp', stamp)
    assert not (dest / 'libgretl-1.0-1.dll').exists()
    assert (dest / 'libgretl-1.0-57.dll').read_bytes() == b'new'
    assert (dest / 'plugin.dll').read_bytes() == b'plugin'
    assert (dest / 'unrelated.dll').is_file()
    assert stamp.is_file()


def test_prepare_mpi_disable_clears_staging(tmp_path):
    dest = tmp_path / 'dest'
    for path in ('mpi/bin/mpiexec', 'gretlmpi', 'gretlmpi.exe', 'lib/msmpi.dll', 'lib/other.dll'):
        write(dest / path)
    stamp = tmp_path / 'stamp'
    run_script('prepare_mpi_runtime.py', '--disable', '--destination', dest, '--stamp', stamp)
    for path in ('mpi', 'gretlmpi', 'gretlmpi.exe', 'lib/msmpi.dll'):
        assert not (dest / path).exists()
    assert (dest / 'lib/other.dll').is_file()
    assert stamp.is_file()


@pytest.mark.parametrize('mode', ['private', 'system', 'disabled'])
def test_install_mpi_replaces_previous_runtime(tmp_path, mode):
    src, dest = tmp_path / 'source', tmp_path / 'installed'
    src.mkdir()
    for path in ('mpi/bin/obsolete', 'gretlmpi', 'gretlmpi.exe', 'lib/msmpi.dll', 'lib/other.dll'):
        write(dest / path)
    if mode != 'disabled':
        write(src / MPI_NAME, b'new')
    if mode == 'private':
        write(src / 'mpi/bin/mpiexec', b'new')
        write(src / 'lib/msmpi.dll', b'new')
        # Ordinary resource installation precedes the Meson install script.
        write(dest / 'lib/msmpi.dll', b'new')
    args = ['--source', src, '--destination', dest]
    if mode == 'disabled':
        args.append('--disable')
    env = os.environ.copy()
    env.pop('DESTDIR', None)
    run_script('install_mpi_runtime.py', *args, env=env)
    assert not (dest / 'mpi/bin/obsolete').exists()
    assert (dest / MPI_NAME).exists() == (mode != 'disabled')
    if mode != 'disabled':
        assert (dest / MPI_NAME).read_bytes() == b'new'
    assert (dest / 'mpi/bin/mpiexec').exists() == (mode == 'private')
    assert (dest / 'lib/msmpi.dll').exists() == (mode == 'private')
    assert (dest / 'lib/other.dll').is_file()


def load_webinstall():
    spec = importlib.util.spec_from_file_location('webinstall', SCRIPTS / 'webinstall.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_webinstall_discards_partial_download(tmp_path, monkeypatch):
    module = load_webinstall()
    def interrupted(url, destination):
        Path(destination).write_bytes(b'partial')
        raise OSError('interrupted')
    monkeypatch.setattr(module.urllib.request, 'urlretrieve', interrupted)
    with pytest.raises(SystemExit):
        module.download_wheel('https://example.invalid/test.whl', tmp_path)
    assert not (tmp_path / 'test.whl').exists()


def test_webinstall_discards_html_download(tmp_path, monkeypatch):
    module = load_webinstall()
    monkeypatch.setattr(module.urllib.request, 'urlretrieve',
                        lambda url, destination: Path(destination).write_bytes(b'<html>error</html>'))
    with pytest.raises(SystemExit):
        module.download_wheel('https://example.invalid/test.whl', tmp_path)
    assert not (tmp_path / 'test.whl').exists()


def test_webinstall_rejects_escaping_wheel_member(tmp_path):
    module = load_webinstall()
    wheel = tmp_path / 'test.whl'
    with zipfile.ZipFile(wheel, 'w') as archive:
        archive.writestr('../outside', 'bad')
    with pytest.raises(SystemExit):
        module.extract_wheel(wheel, tmp_path / 'extracted')
    assert not (tmp_path / 'outside').exists()


@pytest.mark.skipif(sys.platform != 'linux', reason='webinstall targets Linux x86-64')
def test_webinstall_replaces_old_version_after_fallback(tmp_path, monkeypatch):
    module = load_webinstall()
    user_site = tmp_path / 'site-packages'
    write(user_site / 'gretl4py-0.63.dist-info/METADATA')
    write(user_site / 'gretl/obsolete.py')
    write(user_site / 'gretl4py.libs/obsolete.so')
    write(user_site / 'other_package/__init__.py')
    calls = []
    def download(url, destination):
        calls.append(url)
        if len(calls) == 1:
            Path(destination).write_bytes(b'partial')
            raise OSError('interrupted')
        with zipfile.ZipFile(destination, 'w') as archive:
            archive.writestr('gretl/__init__.py', 'new')
            archive.writestr('gretl4py-0.64.dist-info/METADATA', 'new')
    monkeypatch.setattr(module.urllib.request, 'urlretrieve', download)
    monkeypatch.setattr(module.site, 'getusersitepackages', lambda: str(user_site))
    monkeypatch.setattr(module.platform, 'machine', lambda: 'x86_64')
    monkeypatch.setattr(sys, 'argv', ['webinstall.py', '--version', '0.64'])
    module.main()
    assert len(calls) == 2
    assert (user_site / 'gretl/__init__.py').read_text() == 'new'
    assert (user_site / 'gretl4py-0.64.dist-info/METADATA').is_file()
    assert not (user_site / 'gretl4py-0.63.dist-info').exists()
    assert not (user_site / 'gretl/obsolete.py').exists()
    assert not (user_site / 'gretl4py.libs').exists()
    assert (user_site / 'other_package/__init__.py').is_file()
