"""
Keeps an unattended aircraft receiver running.

Starts the web server and, if wanted, beast-feeder, and restarts them when they
stop. Starts the HackRF gateway and the ADS-B decoder through the server, and
again when no samples arrive any more. Made to be started by the system, see
"Run unattended" in README.md. Log: logs/station.log.

Settings in .env:
    SDR_HOSTS       addresses the web page listens on, default 127.0.0.1
    SDR_SHARE_WITH  networks beast-feeder sends to, such as adsb.fi,adsb.lol

Whoever picks another source or radio app on the web page is left alone:
only aircraft reception that got stuck is restarted.
"""

import json
import logging
import logging.handlers
import os
import socket
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path
from typing import Callable, List, Optional

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
PORT = 5051
INSTANCE_PORT = 50513            # held open so that a second copy stops at once

CHECK_EVERY = 5.0
SERVER_START = 120.0             # s the server may take to answer after its start
SERVER_SILENT = 60.0             # s without an answer before it is restarted
NO_SAMPLES = 20.0                # s without samples before reception is restarted
GATEWAY_START = 8.0              # s the gateway needs before a decoder can connect
RETRY = (5.0, 60.0)              # s between attempts, first and longest

PORTAPACK_USB = (0x1D50, 0x6018)  # a PortaPack showing its own menu; HackRF mode is 6089

logger = logging.getLogger('station')


def hosts() -> List[str]:
    return _list('SDR_HOSTS') or ['127.0.0.1']


def _list(name: str) -> List[str]:
    return [part.strip() for part in os.getenv(name, '').split(',') if part.strip()]


class Retry:
    """Waiting time that doubles with every failure in a row."""

    def __init__(self, clock: Callable[[], float]):
        self._clock = clock
        self._wait, self._next = RETRY[0], 0.0

    def due(self) -> bool:
        return self._clock() >= self._next

    def failed(self):
        self._next = self._clock() + self._wait
        self._wait = min(self._wait * 2, RETRY[1])

    def succeeded(self):
        self._wait = RETRY[0]


class Program:
    """A program that is started again whenever it stops."""

    STABLE = 60.0

    def __init__(self, name: str, command: List[str], before_start: Callable[[], None] = lambda: None):
        self.name, self.command, self.before_start = name, command, before_start
        self.process: Optional[subprocess.Popen] = None
        self.started_at = 0.0
        self._retry = Retry(time.monotonic)

    def keep_running(self) -> bool:
        """Returns whether the program was started just now."""
        if self.process:
            if self.process.poll() is None:
                if time.monotonic() - self.started_at > self.STABLE:
                    self._retry.succeeded()
                return False
            logger.warning('%s stopped with code %s', self.name, self.process.returncode)
            self.process = None
            self._retry.failed()
        if not self._retry.due():
            return False
        self.before_start()
        # IO encoding: the log lines hold symbols that Windows code pages lack
        self.process = subprocess.Popen(
            self.command, cwd=HERE, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            env={**os.environ, 'PYTHONIOENCODING': 'utf-8', 'PYTHONUNBUFFERED': '1'},
            creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == 'win32' else 0)
        self.started_at = time.monotonic()
        threading.Thread(target=self._log_output, args=(self.process.stdout,), daemon=True).start()
        logger.info('%s started', self.name)
        return True

    def _log_output(self, output):
        for line in output:
            logger.info('[%s] %s', self.name, line.decode('utf-8', 'replace').rstrip())

    def stop(self):
        """Stop it; keep_running() then starts a new one."""
        if self.process and self.process.poll() is None:
            self.process.kill()
            self.process.wait(10)


class Api:
    """The web server on this computer."""

    def __init__(self):
        # Without this, a system-wide proxy setting would be used
        self._opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def __call__(self, path: str, post: bool = False, timeout: float = 10) -> dict:
        request = urllib.request.Request(f'http://127.0.0.1:{PORT}{path}', method='POST' if post else 'GET')
        with self._opener.open(request, timeout=timeout) as response:
            return json.load(response)


class Reception:
    """Starts aircraft reception, and starts it again when it gets stuck."""

    def __init__(self, api: Callable, clock: Callable[[], float] = time.monotonic,
                 sleep: Callable[[float], None] = time.sleep):
        self._api, self._clock, self._sleep = api, clock, sleep
        self._retry = Retry(clock)
        self.server_started()

    def server_started(self):
        self._begun = False
        self._answered_at = self._clock() + SERVER_START - SERVER_SILENT
        self._samples, self._samples_at = None, 0.0

    @property
    def server_silent(self) -> bool:
        return self._clock() - self._answered_at > SERVER_SILENT

    def check(self):
        try:
            mode = self._api('/api/mode')
        except (OSError, ValueError):
            return                              # starting, stopped or stuck
        self._answered_at = self._clock()
        if not self._begun:
            self._begun = True
            self._start()
            return
        if mode['data_source_mode'] != 'gateway' or mode['active_decoder'] != 'adsb':
            self._samples = None                # someone chose something else
            return
        samples = (mode['decoder_status'] or {}).get('total_samples', 0)
        if samples != self._samples:
            if self._samples is not None and samples > self._samples:
                self._retry.succeeded()
            self._samples, self._samples_at = samples, self._clock()
        elif self._clock() - self._samples_at > NO_SAMPLES and self._retry.due():
            logger.warning('No samples from the HackRF, starting reception again. If this keeps coming back: '
                           'is it plugged in, and is the PortaPack in HackRF mode?')
            self._start()

    def _start(self):
        try:
            self._api('/api/decoder/stop', post=True, timeout=30)
            self._api('/api/v1/gateway/stop', post=True, timeout=30)
            self._api('/api/v1/gateway/start', post=True, timeout=30)
            self._sleep(GATEWAY_START)
            self._api('/api/decoder/start/adsb', post=True, timeout=30)
            logger.info('Reception started')
        except (OSError, ValueError) as e:
            logger.warning('Reception could not be started: %s', e)
        self._retry.failed()                    # until samples arrive
        self._samples, self._samples_at = None, self._clock()
        self._answered_at = self._clock()


def portapack_port() -> Optional[str]:
    """Serial port of a PortaPack that is not in HackRF mode."""
    from serial.tools import list_ports
    return next((port.device for port in list_ports.comports() if (port.vid, port.pid) == PORTAPACK_USB), None)


def switch_to_hackrf_mode():
    """After losing power a PortaPack starts in its own menu; choose HackRF mode there."""
    port = portapack_port()
    if not port:
        return
    import serial
    logger.info('The PortaPack shows its own menu, switching it to HackRF mode')
    try:
        with serial.Serial(port, 115200, timeout=1, write_timeout=5) as connection:
            connection.write(b'\r\nhackrf\r\n')
            connection.flush()
            time.sleep(1)
    except (OSError, serial.SerialException) as e:
        logger.debug('Serial port closed: %s', e)     # normal: the port disappears
    for _ in range(15):
        time.sleep(1)
        if not portapack_port():
            time.sleep(2)                             # Windows recognises the HackRF
            return
    logger.warning('The PortaPack did not switch to HackRF mode. Choose it on the device.')


def address_exists(host: str) -> bool:
    """Whether this computer has the address now; Wi-Fi may still be connecting."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        try:
            probe.bind((host, 0))
            return True
        except OSError:
            return False


def reachable(host: str) -> bool:
    try:
        socket.create_connection((host, PORT), 3).close()
        return True
    except OSError:
        return False


def serve():
    """Run the web server on the addresses in SDR_HOSTS that exist now."""
    import uvicorn
    sockets = []
    for host in hosts():
        if host != '0.0.0.0' and not address_exists(host):
            print(f'{host} does not exist yet')
            continue
        listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        if sys.platform != 'win32':         # there it would allow a second server
            listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        listener.bind((host, PORT))
        sockets.append(listener)
    os.chdir(HERE)
    config = uvicorn.Config('sdr_web_server:app', log_level='info', access_log=False)
    uvicorn.Server(config).run(sockets=sockets)


def end_children_with_me():
    """
    Windows: let all programs started from here end when this one ends, however
    that happens. Otherwise a forgotten server would keep the port and the HackRF.
    """
    import ctypes
    from ctypes import wintypes

    class Limits(ctypes.Structure):          # JOBOBJECT_EXTENDED_LIMIT_INFORMATION
        _fields_ = [('times', ctypes.c_int64 * 2), ('flags', wintypes.DWORD),
                    ('working_set', ctypes.c_size_t * 2), ('processes', wintypes.DWORD),
                    ('affinity', ctypes.c_size_t), ('classes', wintypes.DWORD * 2),
                    ('io', ctypes.c_uint64 * 6), ('memory', ctypes.c_size_t * 4)]

    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.CreateJobObjectW.restype = wintypes.HANDLE
    kernel.CreateJobObjectW.argtypes = [wintypes.LPVOID, wintypes.LPCWSTR]
    kernel.SetInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, wintypes.LPVOID, wintypes.DWORD]
    kernel.GetCurrentProcess.restype = wintypes.HANDLE
    kernel.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
    job = kernel.CreateJobObjectW(None, None)
    limits = Limits(flags=0x2000)            # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
    if not (kernel.SetInformationJobObject(job, 9, ctypes.byref(limits), ctypes.sizeof(limits))
            and kernel.AssignProcessToJobObject(job, kernel.GetCurrentProcess())):
        logger.warning('Programs may keep running after this one: error %d', ctypes.get_last_error())
    # The handle stays open on purpose: Windows closes it when this process ends


def stay_awake():
    """Windows: no automatic sleep. Closing the lid or an empty battery still does it."""
    import ctypes
    ctypes.windll.kernel32.SetThreadExecutionState(0x80000001)     # CONTINUOUS | SYSTEM_REQUIRED


def start_logging():
    folder = HERE / 'logs'
    folder.mkdir(exist_ok=True)
    handlers = [logging.handlers.RotatingFileHandler(
        folder / 'station.log', maxBytes=5_000_000, backupCount=3, encoding='utf-8')]
    if sys.stderr:                           # absent under pythonw
        handlers.append(logging.StreamHandler())
    logging.basicConfig(level=logging.INFO, format='%(asctime)s %(message)s', handlers=handlers)


def main():
    start_logging()
    instance = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        instance.bind(('127.0.0.1', INSTANCE_PORT))
    except OSError:
        logger.info('Already running')
        return
    if sys.platform == 'win32':
        end_children_with_me()
        stay_awake()

    # Console Python also when started with pythonw: the output goes to the log
    python = Path(sys.executable)
    if python.name.lower() == 'pythonw.exe':
        python = python.with_name('python.exe')
    server = Program('server', [str(python), str(Path(__file__).resolve()), '--serve'], switch_to_hackrf_mode)
    programs = [server]
    share_with = _list('SDR_SHARE_WITH')
    if share_with:
        programs.append(Program('feeder', [
            str(python), str(ROOT / 'beast-feeder' / 'beast_feeder.py'),
            *(part for network in share_with for part in ('--to', network))]))
    reception = Reception(Api())
    unreachable = 0
    logger.info('Station started, page on %s, sharing with %s', ', '.join(hosts()), ', '.join(share_with) or 'nobody')

    while True:
        try:
            for program in programs:
                if program.keep_running() and program is server:
                    reception.server_started()
                    unreachable = 0
            reception.check()
            # An address can arrive after the server started, or its listener can
            # fail while the network is away. The server cannot repair that itself.
            answering = reachable('127.0.0.1') or '127.0.0.1' not in hosts()
            lost = [host for host in hosts() if answering and host != '0.0.0.0'
                    and address_exists(host) and not reachable(host)]
            unreachable = unreachable + 1 if lost else 0
            if reception.server_silent:
                logger.warning('The server does not answer, restarting it')
                server.stop()
            elif unreachable >= 3:
                logger.info('Restarting the server to listen on %s', ', '.join(lost))
                server.stop()
            elif portapack_port() and server.process and time.monotonic() - server.started_at > SERVER_START:
                # The server may hold the serial port; switching happens before its start
                mode = Api()('/api/mode')
                if mode['data_source_mode'] == 'gateway':
                    logger.info('The PortaPack left HackRF mode')
                    server.stop()
        except Exception:
            logger.exception('Check failed')
        time.sleep(CHECK_EVERY)


if __name__ == '__main__':
    from dotenv import load_dotenv
    load_dotenv(ROOT / '.env')
    if sys.argv[1:] == ['--serve']:
        serve()
    else:
        main()
