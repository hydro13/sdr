import ctypes
import sys
import types

import pytest

import hackrf_backend


def test_finds_dll_in_python_environment(tmp_path, monkeypatch):
    folder = tmp_path / 'Library' / 'bin'
    folder.mkdir(parents=True)
    (folder / 'hackrf-0.dll').touch()
    monkeypatch.setattr(sys, 'prefix', str(tmp_path))
    monkeypatch.setenv('PATH', '')
    assert hackrf_backend.find_windows_library() == folder / 'hackrf-0.dll'


def test_finds_dll_on_path(tmp_path, monkeypatch):
    (tmp_path / 'hackrf.dll').touch()
    monkeypatch.setattr(sys, 'prefix', str(tmp_path / 'empty'))
    monkeypatch.setenv('PATH', str(tmp_path))
    assert hackrf_backend.find_windows_library() == tmp_path / 'hackrf.dll'


def test_no_dll(tmp_path, monkeypatch):
    monkeypatch.setattr(sys, 'prefix', str(tmp_path))
    monkeypatch.setenv('PATH', '')
    assert hackrf_backend.find_windows_library() is None


@pytest.mark.skipif(sys.platform != 'win32', reason='Windows only')
def test_import_redirects_only_the_linux_name(tmp_path, monkeypatch):
    dll = tmp_path / 'hackrf-0.dll'
    loaded = []
    fake_cdll = lambda name, *args, **kwargs: loaded.append(name)

    class Finder:
        @staticmethod
        def find_spec(name, path=None, target=None):
            if name == 'pyhackrf2':
                from importlib.machinery import ModuleSpec
                return ModuleSpec(name, Finder)

        @staticmethod
        def create_module(spec):
            return types.ModuleType(spec.name)

        @staticmethod
        def exec_module(module):
            ctypes.CDLL('libhackrf.so.0')
            ctypes.CDLL('other.dll')
            module.HackRF = 'the class'

    monkeypatch.setattr(hackrf_backend, 'find_windows_library', lambda: dll)
    monkeypatch.setattr(ctypes, 'CDLL', fake_cdll)
    monkeypatch.setattr(sys, 'meta_path', [Finder] + sys.meta_path)
    monkeypatch.delitem(sys.modules, 'pyhackrf2', raising=False)

    assert hackrf_backend.import_hackrf() == 'the class'
    assert loaded == [str(dll), 'other.dll']
    assert ctypes.CDLL is fake_cdll
    monkeypatch.delitem(sys.modules, 'pyhackrf2', raising=False)
