"""Unattended running: starting, recovering, and leaving other choices alone."""

import sys
import time

import station
from station import NO_SAMPLES, SERVER_SILENT, SERVER_START, Program, Reception


class Server:
    """The web server, a HackRF and a clock."""

    def __init__(self):
        self.now = 1000.0
        self.samples, self.receiving, self.hackrf = 0, False, True
        self.source, self.decoder = 'replay', None
        self.answers = True
        self.starts = 0

    def sleep(self, seconds):
        self.now += seconds
        if self.receiving:
            self.samples += seconds * 4_000_000

    def __call__(self, path, post=False, timeout=10):
        if not self.answers:
            raise OSError('timed out')
        if path == '/api/decoder/stop':
            self.receiving, self.decoder = False, None
        elif path == '/api/decoder/start/adsb':
            self.starts += 1
            self.samples, self.receiving = 0, self.hackrf
            self.source, self.decoder = 'gateway', 'adsb'
        return {'data_source_mode': self.source, 'active_decoder': self.decoder,
                'decoder_status': {'total_samples': self.samples}}

    def run(self, reception, seconds):
        end = self.now + seconds
        while self.now < end:
            reception.check()
            self.sleep(5)


def station_with(server):
    return Reception(server, lambda: server.now, server.sleep)


def test_starts_once_and_recovers():
    server = Server()
    reception = station_with(server)
    server.run(reception, 600)
    assert server.receiving and server.starts == 1

    server.receiving = False                            # a USB hiccup
    server.run(reception, NO_SAMPLES + 30)
    assert server.receiving and server.starts == 2


def test_unplugged_hackrf_is_retried_calmly():
    server = Server()
    reception = station_with(server)
    server.run(reception, 60)
    server.hackrf = server.receiving = False
    server.run(reception, 3600)
    assert 30 <= server.starts <= 80
    server.hackrf = True
    server.run(reception, 120)
    assert server.receiving


def test_other_choices_are_left_alone():
    server = Server()
    reception = station_with(server)
    server.run(reception, 60)
    for source, decoder in (('replay', None), ('gateway', 'fm_audio'), ('gateway', None)):
        server.source, server.decoder, server.receiving = source, decoder, False
        server.run(reception, 600)
        assert server.starts == 1


def test_silent_server_is_noticed_and_new_one_is_started():
    server = Server()
    server.answers = False
    reception = station_with(server)
    server.run(reception, SERVER_START - 10)
    assert not reception.server_silent                  # it may still be starting
    server.run(reception, 20)
    assert reception.server_silent

    server.answers = True
    reception.server_started()
    server.run(reception, 60)
    assert server.receiving and not reception.server_silent
    server.answers = False
    server.run(reception, SERVER_SILENT + 10)
    assert reception.server_silent


def test_program_is_restarted(monkeypatch):
    monkeypatch.setattr(station, 'RETRY', (0.05, 0.1))
    prepared = []
    program = Program('test', [sys.executable, '-c', 'import time; time.sleep(60)'], lambda: prepared.append(1))
    assert program.keep_running() and not program.keep_running()
    first = program.process
    program.stop()
    assert first.poll() is not None
    assert not program.keep_running()                   # waits a moment first
    time.sleep(0.1)
    assert program.keep_running() and program.process is not first and len(prepared) == 2
    program.stop()


def test_hosts(monkeypatch):
    monkeypatch.delenv('SDR_HOSTS', raising=False)
    assert station.hosts() == ['127.0.0.1']
    monkeypatch.setenv('SDR_HOSTS', '127.0.0.1, 192.0.2.1')
    assert station.hosts() == ['127.0.0.1', '192.0.2.1']
    assert station.address_exists('127.0.0.1') and not station.address_exists('192.0.2.1')
