"""Beast output: read it back with the independent reader of pyModeS."""

import asyncio
import contextlib

from pyModeS.extra.tcpclient import TcpClient

import adsb_signal as sig
from src.claude_sdr import beast_output
from src.claude_sdr.beast_output import BeastOutput, encode

MESSAGES = [sig.callsign('1A1A1A', 'TEST123'), sig.airborne('4840D6', 51, 4, 30000, 0)]


def test_format():
    assert encode(bytes.fromhex('5D4840D61A1A1A')) == b'\x1a2' + bytes(7) + bytes.fromhex('5D4840D6') + b'\x1a' * 6
    reader = TcpClient.__new__(TcpClient)
    reader.buffer = list(b''.join(encode(bytes.fromhex(message)) for message in MESSAGES * 2))
    assert [message for message, _ in reader.read_beast_buffer()][:3] == (MESSAGES * 2)[:3]


def test_output_to_several_readers():
    async def scenario():
        output = BeastOutput()
        output.send(MESSAGES[0])                    # nobody listens: no error
        assert await output.start('127.0.0.1', 0)
        assert not await BeastOutput().start('127.0.0.1', output.port)      # in use: only a warning
        readers = [await asyncio.open_connection('127.0.0.1', output.port) for _ in range(2)]
        while len(output._clients) < 2:
            await asyncio.sleep(0.01)
        output.send(MESSAGES[0])
        expected = encode(bytes.fromhex(MESSAGES[0]))
        for reader, _ in readers:
            assert await asyncio.wait_for(reader.readexactly(len(expected)), 2) == expected
        readers[0][1].close()
        while len(output._clients) > 1:
            await asyncio.sleep(0.01)
        output.send(MESSAGES[1])
        expected = encode(bytes.fromhex(MESSAGES[1]))
        assert await asyncio.wait_for(readers[1][0].readexactly(len(expected)), 2) == expected
        await output.stop()
        with contextlib.suppress(ConnectionError):
            assert await asyncio.wait_for(readers[1][0].read(), 2) == b''
    asyncio.run(scenario())


def test_slow_reader_does_not_fill_the_memory(monkeypatch):
    monkeypatch.setattr(beast_output, 'MAX_BACKLOG', 1000)

    class Writer:
        size = 0
        transport = property(lambda self: self)

        def get_write_buffer_size(self):
            return self.size

        def write(self, data):
            self.size += len(data)

    output, writer = BeastOutput(), Writer()
    output._clients.add(writer)
    for _ in range(1000):
        output.send(MESSAGES[0])
    assert writer.size < 1100
