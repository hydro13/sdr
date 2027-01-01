import asyncio
import uuid

import pytest

import beast_feeder as bf

LONG = bytes.fromhex('8D4840D6202CC371C32CE0576098')
SHORT = bytes.fromhex('02E197B00A1A4F')              # contains the escape byte
ID = '01234567-89ab-4cde-8f01-23456789abcd'


def beast(message, time=bytes(6), signal=b'\x50'):
    return bf.frame(ord('3' if len(message) == 14 else '2'), time + signal + message)


def test_frames_survive_any_split():
    stream = beast(LONG) + beast(SHORT, time=b'\x1a' * 6, signal=b'\x1a') + beast(LONG)
    for size in range(1, len(stream) + 1):
        reader = bf.FrameReader()
        found = [each for start in range(0, len(stream), size) for each in reader.feed(stream[start:start + size])]
        assert b''.join(found) == stream and len(found) == 3


def test_only_mode_s_is_passed_on():
    private = b'\x1a\xe4' + ID.encode() + b'\x1a\xe3' + b'RECEIVER' + b'\x1a4' + b'51.0000,4.0000 \x1a\x1a2 x'
    reader = bf.FrameReader()
    assert reader.feed(private + bf.HEARTBEAT + beast(LONG) + private + beast(SHORT)) == [beast(LONG), beast(SHORT)]


def test_broken_frames_are_skipped():
    reader = bf.FrameReader()
    assert reader.feed(b'noise\x1a3\x00\x01\x02' + beast(LONG)) == [beast(LONG)]


def test_hello_matches_readsb():
    # 0x1a 0xe4 and 36 characters, see sendUUID() in readsb
    assert bf.hello(ID) == b'\x1a\xe4' + ID.encode() + b'\x1a1' + bytes(9)


def test_identity_is_kept_and_differs_per_network(tmp_path):
    first = bf.load_identity(tmp_path / 'new', 'adsb.fi')
    assert str(uuid.UUID(first)) == first == bf.load_identity(tmp_path / 'new', 'adsb.fi')
    assert first != bf.load_identity(tmp_path / 'new', 'adsb.lol')
    assert len(bf.load_identity(tmp_path / 'new', 'localhost:30004')) == 36


def test_address():
    assert bf.address('localhost:1234') == ('localhost', 1234)
    assert bf.address('192.168.1.5', 30005) == ('192.168.1.5', 30005)
    for wrong in ('adsb.fi', 'host:', 'host:abc', 'host:70000'):
        with pytest.raises(bf.argparse.ArgumentTypeError):
            bf.address(wrong)


class Network:
    """Accepts connections and keeps what each of them sent."""

    def __init__(self):
        self.connections = []

    async def start(self):
        self.server = await asyncio.start_server(self.serve, '127.0.0.1', 0)
        return self.server.sockets[0].getsockname()[1]

    async def serve(self, reader, writer):
        received = bytearray()
        self.connections.append((received, writer))
        while data := await reader.read(1024):
            received += data


async def until(condition):
    for _ in range(300):
        if condition():
            return
        await asyncio.sleep(0.01)
    raise AssertionError('Took too long')


def test_feeds_and_reconnects(monkeypatch):
    monkeypatch.setattr(bf, 'RETRY', (0.05, 0.1))
    monkeypatch.setattr(bf, 'HEARTBEAT_AFTER', 0.2)

    async def scenario():
        receiver, network = Network(), Network()
        source = await receiver.start()
        target = bf.Target('test', '127.0.0.1', await network.start(), ID)
        # A network that is down must not hold up the other one
        down = bf.Target('down', '127.0.0.1', 9, ID)
        task = asyncio.create_task(bf.feed(('127.0.0.1', source), [down, target]))
        await until(lambda: receiver.connections and target.connected)

        receiver.connections[0][1].write(b'\x1a\xe4' + ID[::-1].encode() + beast(LONG) + beast(SHORT))
        received = network.connections[0][0]
        await until(lambda: target.sent == 2 and len(received) > len(bf.hello(ID)) + 50)
        assert received.startswith(bf.hello(ID) + beast(LONG) + beast(SHORT))
        await until(lambda: received.endswith(beast(SHORT) + bf.HEARTBEAT))

        network.connections[0][1].close()
        await until(lambda: len(network.connections) == 2 and target.connected)
        receiver.connections[0][1].write(beast(LONG))
        await until(lambda: network.connections[1][0].endswith(beast(LONG)))
        assert network.connections[1][0].startswith(bf.hello(ID))

        receiver.connections[0][1].close()
        await until(lambda: len(receiver.connections) == 2)
        task.cancel()
    asyncio.run(scenario())
