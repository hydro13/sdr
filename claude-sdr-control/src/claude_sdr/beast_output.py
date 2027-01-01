"""
Received Mode S messages in Beast format on a TCP port, for other programs.

This is what readsb, tar1090 and feed clients read, by convention from port
30005. It carries only the messages as the aircraft sent them: no antenna
position, and no aircraft from adsb.fi.
"""

import asyncio
import logging
from typing import Set

logger = logging.getLogger(__name__)

ESCAPE = b'\x1a'
MESSAGE_TYPES = {7: b'2', 14: b'3'}      # short and long Mode S, by length
NO_TIMESTAMP = bytes(6)                  # zero: not suited for multilateration
NO_SIGNAL_LEVEL = b'\x00'
MAX_BACKLOG = 64 * 1024                  # bytes a slow reader may lag behind


def encode(message: bytes) -> bytes:
    body = NO_TIMESTAMP + NO_SIGNAL_LEVEL + message
    return ESCAPE + MESSAGE_TYPES[len(message)] + body.replace(ESCAPE, ESCAPE * 2)


class BeastOutput:
    def __init__(self):
        self._server = None
        self._clients: Set[asyncio.StreamWriter] = set()

    async def start(self, host: str, port: int) -> bool:
        try:
            self._server = await asyncio.start_server(self._serve, host, port)
        except OSError as e:
            logger.warning(f"[beast] No output on {host}:{port}: {e}")
            return False
        logger.info(f"[beast] Output on {host}:{port}")
        return True

    @property
    def port(self) -> int:
        return self._server.sockets[0].getsockname()[1]

    async def _serve(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter):
        self._clients.add(writer)
        try:
            while await reader.read(1024):   # settings from readers are ignored
                pass
        except OSError:
            pass
        finally:
            self._clients.discard(writer)
            writer.close()

    def send(self, message_hex: str):
        """Pass a message on to all readers; one that lags behind misses it."""
        if not self._clients:
            return
        frame = encode(bytes.fromhex(message_hex))
        for writer in self._clients:
            if writer.transport.get_write_buffer_size() < MAX_BACKLOG:
                writer.write(frame)

    async def stop(self):
        if self._server:
            self._server.close()
        for writer in list(self._clients):
            writer.close()
