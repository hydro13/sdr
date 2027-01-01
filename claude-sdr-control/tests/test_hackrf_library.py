import asyncio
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


def test_device_is_closed_only_once():
    closed = []

    class Device:                     # closes like pyhackrf2 1.0.3
        _device_opened = True

        def close(self):
            if self._device_opened:
                closed.append(True)
                self.device_opened = False

    backend = hackrf_backend.HackRFBackend()
    device = backend.device = Device()
    backend.connected = True
    asyncio.run(backend.disconnect())
    device.close()                    # pyhackrf2 does this on destruction
    assert closed == [True]


class StreamingDevice:
    def start_rx(self, pipe_function):
        self.send = pipe_function

    def stop_rx(self):
        self.send = None


def streaming_backend():
    backend = hackrf_backend.HackRFBackend()
    backend.device = StreamingDevice()
    backend.connected = True
    backend.current_frequency = 1090e6
    backend.current_sample_rate = 1000        # buffer limit: 2000 bytes
    return backend


def test_stream_is_passed_on_without_gaps():
    async def scenario():
        backend = streaming_backend()
        await backend.start_stream()
        sent = bytes(range(250)) * 4
        for i in range(0, 1000, 100):
            assert not backend.device.send(bytearray(sent[i:i + 100]))
        received = b''.join([await backend.read_stream(125) for _ in range(4)])
        await backend.stop_stream()
        assert received == sent
        assert backend.stream_bytes_dropped == 0
        assert backend.device.send is None
    asyncio.run(scenario())


def test_slow_reader_loses_the_oldest_samples():
    async def scenario():
        backend = streaming_backend()
        await backend.start_stream()
        for i in range(30):
            backend.device.send(bytearray([i]) * 100)
        assert backend.stream_bytes_dropped == 1000
        assert (await backend.read_stream(50))[0] == 10
        await backend.stop_stream()
    asyncio.run(scenario())


def test_silent_device_is_reported(monkeypatch):
    monkeypatch.setattr(hackrf_backend.HackRFBackend, 'STREAM_TIMEOUT', 0.05)
    monkeypatch.setattr(hackrf_backend.HackRFBackend, 'FIRST_SAMPLES_TIMEOUT', 0.05)

    async def scenario():
        backend = streaming_backend()
        await backend.start_stream()
        with pytest.raises(hackrf_backend.HackRFError):
            await backend.read_stream(50)
        await backend.stop_stream()
    asyncio.run(scenario())


def test_silent_start_is_tried_again(monkeypatch):
    """After a program was ended during reception, the HackRF may need a second start."""
    monkeypatch.setattr(hackrf_backend.HackRFBackend, 'FIRST_SAMPLES_TIMEOUT', 0.05)
    calls = []

    class SilentAtFirst(StreamingDevice):
        def start_rx(self, pipe_function):
            calls.append('start')
            if calls.count('start') == 2:
                pipe_function(bytearray(100))

        def stop_rx(self):
            calls.append('stop')

    async def scenario():
        backend = streaming_backend()
        backend.device = SilentAtFirst()
        await backend.start_stream()
        assert len(await backend.read_stream(50)) == 100
        assert calls == ['start', 'stop', 'start']
    asyncio.run(scenario())
