#!/usr/bin/env python3
"""
Share received aircraft messages with community networks such as adsb.fi.

Reads Mode S messages in Beast format from a receiver program (port 30005) and
passes them on. Runs on Windows, Linux and macOS and needs only Python 3.9+.

Nothing is sent until you name a network:

    python beast_feeder.py --preview            show what would be sent
    python beast_feeder.py --to adsb.fi         send it

See README.md for what the networks learn about you.
"""

import argparse
import asyncio
import contextlib
import logging
import os
import sys
import uuid
from pathlib import Path
from typing import List, Optional, Tuple

logger = logging.getLogger('beast-feeder')

NETWORKS = {
    'adsb.fi': ('feed.adsb.fi', 30004),
    'adsb.lol': ('feed.adsb.lol', 30004),
}

ESC = 0x1A
MODE_S = {ord('2'): 14, ord('3'): 21}        # type -> length: time 6, signal 1, message 7 or 14
MODE_AC = {ord('1'): 9}
UUID_TYPE = 0xE4
HEARTBEAT = bytes([ESC, ord('1')]) + bytes(9)

HEARTBEAT_AFTER = 30.0                       # s without messages
SEND_TIMEOUT = 15.0                          # s before a stalled connection is dropped
QUEUE = 2000                                 # messages that may wait for a slow connection
RETRY = (5.0, 300.0)                         # s, first and longest wait between attempts
STABLE = 60.0                                # s connected after which waits start short again
REPORT_EVERY = 300.0


class FrameReader:
    """
    Finds the Mode S messages in a Beast stream.

    Everything else is left out on purpose: receivers can also put their
    identity, settings or GPS position in the stream.
    """

    def __init__(self):
        self._data = bytearray()

    def feed(self, data: bytes) -> List[bytes]:
        """Add received bytes; returns the complete Mode S frames, ready to send."""
        self._data += data
        frames = []
        position = 0
        while True:
            start = self._data.find(ESC, position)
            if start < 0 or start + 1 >= len(self._data):
                position = len(self._data) if start < 0 else start
                break
            kind = self._data[start + 1]
            length = MODE_S.get(kind) or MODE_AC.get(kind)
            if length is None:               # unknown, or an escaped byte of something unknown
                position = start + 2
                continue
            body, end = self._body(start + 2, length)
            if end is None:
                position = start
                break
            if body is not None and kind in MODE_S:
                frames.append(frame(kind, body))
            position = end
        del self._data[:position]
        return frames

    def _body(self, position: int, length: int) -> Tuple[Optional[bytes], Optional[int]]:
        """(body, end); no end when more data is needed, no body when it is broken."""
        body = bytearray()
        while len(body) < length:
            if position >= len(self._data):
                return None, None
            byte = self._data[position]
            if byte == ESC:
                if position + 1 >= len(self._data):
                    return None, None
                if self._data[position + 1] != ESC:
                    return None, position    # the next frame starts here already
                position += 1
            body.append(byte)
            position += 1
        return bytes(body), position


def frame(kind: int, body: bytes) -> bytes:
    return bytes([ESC, kind]) + body.replace(b'\x1a', b'\x1a\x1a')


def hello(identity: str) -> bytes:
    """Start of a connection: the id that lets a network recognise this feeder."""
    return bytes([ESC, UUID_TYPE]) + identity.encode('ascii') + HEARTBEAT


def state_directory() -> Path:
    if sys.platform == 'win32':
        base = os.environ.get('LOCALAPPDATA') or Path.home() / 'AppData' / 'Local'
    else:
        base = os.environ.get('XDG_STATE_HOME') or Path.home() / '.local' / 'state'
    return Path(base) / 'beast-feeder'


def load_identity(directory: Path, name: str) -> str:
    """
    The id for one network: random, made on first use, then kept.

    Each network gets its own, so that they cannot be matched to each other.
    """
    path = directory / f"{name.replace(':', '_')}.uuid"
    if path.exists():
        return str(uuid.UUID(path.read_text().strip()))
    identity = str(uuid.uuid4())
    directory.mkdir(parents=True, exist_ok=True)
    path.write_text(identity + '\n')
    path.chmod(0o600)
    return identity


class Waits:
    """Time between connection attempts: doubles, until a connection lasts."""

    def __init__(self):
        self._wait = RETRY[0]

    async def pause(self, connected_for: float):
        if connected_for >= STABLE:
            self._wait = RETRY[0]
        await asyncio.sleep(self._wait)
        self._wait = min(self._wait * 2, RETRY[1])


class Target:
    """A connection to one network, restored whenever it is lost."""

    def __init__(self, name: str, host: str, port: int, identity: str):
        self.name, self.host, self.port, self.identity = name, host, port, identity
        self.connected = False
        self.sent = self.dropped = 0
        self._queue: asyncio.Queue = asyncio.Queue(QUEUE)

    def send(self, data: bytes):
        # Messages are about now; keeping them for later would show aircraft in the wrong place
        if not self.connected:
            return
        try:
            self._queue.put_nowait(data)
        except asyncio.QueueFull:
            self.dropped += 1

    async def run(self):
        waits, clock = Waits(), asyncio.get_running_loop().time
        while True:
            started = clock()
            try:
                await self._connection()
            except (OSError, asyncio.TimeoutError, EOFError) as e:
                logger.warning('%s: %s', self.name, str(e) or 'no response')
            await waits.pause(clock() - started)

    async def _connection(self):
        reader, writer = await asyncio.wait_for(
            asyncio.open_connection(self.host, self.port), SEND_TIMEOUT)
        # drain() then waits until the system has taken everything over
        writer.transport.set_write_buffer_limits(0)
        closed = asyncio.create_task(self._until_closed(reader))
        try:
            while not self._queue.empty():
                self._queue.get_nowait()
            writer.write(hello(self.identity))
            self.connected = True
            logger.info('%s: connected to %s:%d', self.name, self.host, self.port)
            while not closed.done():
                waiting = asyncio.create_task(self._queue.get())
                await asyncio.wait({waiting, closed}, timeout=HEARTBEAT_AFTER,
                                   return_when=asyncio.FIRST_COMPLETED)
                if waiting.done():
                    writer.write(waiting.result())
                    self.sent += 1
                else:
                    waiting.cancel()
                    writer.write(HEARTBEAT)
                await asyncio.wait_for(writer.drain(), SEND_TIMEOUT)
            raise EOFError('the network closed the connection')
        finally:
            self.connected = False
            closed.cancel()
            writer.transport.abort()

    @staticmethod
    async def _until_closed(reader: asyncio.StreamReader):
        with contextlib.suppress(OSError):
            while await reader.read(1024):   # answers are not used
                pass


class Source:
    """The receiver program."""

    def __init__(self, host: str, port: int, on_frame):
        self.host, self.port, self.on_frame = host, port, on_frame
        self.received = 0

    async def run(self):
        waits, clock = Waits(), asyncio.get_running_loop().time
        while True:
            started = clock()
            try:
                await self._connection()
            except (OSError, asyncio.TimeoutError, EOFError) as e:
                logger.warning('Receiver: %s', str(e) or 'no response')
            await waits.pause(clock() - started)

    async def _connection(self):
        reader, writer = await asyncio.wait_for(
            asyncio.open_connection(self.host, self.port), SEND_TIMEOUT)
        logger.info('Receiver: connected to %s:%d', self.host, self.port)
        frames = FrameReader()
        try:
            while True:
                data = await reader.read(65536)
                if not data:
                    raise EOFError('the receiver program closed the connection')
                for each in frames.feed(data):
                    self.received += 1
                    self.on_frame(each)
        finally:
            writer.transport.abort()


async def report(source: Source, targets: List[Target]):
    while True:
        await asyncio.sleep(REPORT_EVERY)
        logger.info('%d messages received; %s', source.received, ', '.join(
            f"{target.name} {'connected' if target.connected else 'not connected'}, "
            f"{target.sent} sent, {target.dropped} dropped" for target in targets))


async def feed(source_address: Tuple[str, int], targets: List[Target]):
    def on_frame(data: bytes):
        for target in targets:
            target.send(data)
    source = Source(*source_address, on_frame)
    await asyncio.gather(source.run(), report(source, targets), *(target.run() for target in targets))


async def preview(source_address: Tuple[str, int]):
    print('Nothing is sent. A network would receive a random id, and then these messages:')
    await Source(*source_address, lambda data: print(data.hex(' '), flush=True)).run()


def address(text: str, default_port: Optional[int] = None) -> Tuple[str, int]:
    host, _, port = text.rpartition(':')
    if not host and default_port:
        host, port = text, default_port
    if not host or not str(port).isdigit() or not 0 < int(port) < 65536:
        raise argparse.ArgumentTypeError(f'{text!r} is not host:port')
    return host, int(port)


def main():
    parser = argparse.ArgumentParser(description='Share received aircraft messages with community networks.')
    parser.add_argument('--from', dest='source', metavar='HOST:PORT', default=('127.0.0.1', 30005),
                        type=lambda text: address(text, 30005),
                        help='Beast output of the receiver program (default 127.0.0.1:30005)')
    parser.add_argument('--to', dest='targets', metavar='NETWORK', action='append', default=[],
                        help=f"{', '.join(NETWORKS)} or host:port; can be given more than once")
    parser.add_argument('--preview', action='store_true', help='print what would be sent, send nothing')
    options = parser.parse_args()
    if options.preview == bool(options.targets):
        parser.error('choose either --preview or at least one --to')

    logging.basicConfig(level=logging.INFO, format='%(asctime)s %(message)s')
    try:
        if options.preview:
            asyncio.run(preview(options.source))
        else:
            targets = [Target(name, *(NETWORKS.get(name) or address(name)),
                              load_identity(state_directory(), name))
                       for name in dict.fromkeys(options.targets)]
            asyncio.run(feed(options.source, targets))
    except argparse.ArgumentTypeError as e:
        parser.error(str(e))
    except KeyboardInterrupt:
        pass


if __name__ == '__main__':
    main()
