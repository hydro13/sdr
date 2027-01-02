"""Aviation voice in the web server: tuning, sound for the browsers, switching."""

import asyncio
import base64
import json

import pytest
import websockets
from fastapi.testclient import TestClient

import sdr_web_server as server
from test_airband_decoder import am_signal


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    monkeypatch.setattr(server, 'airband_decoder', None)
    monkeypatch.setattr(server, 'airband_listeners', {})
    monkeypatch.setattr(server, 'airband_squelch_db', 10.0)
    monkeypatch.setattr(server, 'active_decoder', None)
    monkeypatch.setattr(server, 'active_decoder_task', None)
    monkeypatch.setattr(server, 'data_source_mode', 'replay')
    monkeypatch.setattr(server, 'replay_mode', True)
    monkeypatch.setattr(server, 'rate_limit_storage', {})


def test_bad_channel_and_squelch_are_refused():
    client = TestClient(server.app)
    assert client.post('/api/airband/tune/99.9').status_code == 400
    assert client.post('/api/airband/squelch/99').status_code == 400
    assert client.post('/api/airband/squelch/nan').status_code == 400
    assert client.post('/api/airband/squelch/15').json()['squelch_db'] == 15
    assert client.get('/api/airband/status').json()['squelch_db'] == 15


def test_tuning_without_gateway_says_so(monkeypatch):
    monkeypatch.setattr(server, 'gateway_url', 'ws://localhost:1')
    assert TestClient(server.app).post('/api/airband/tune/118.1').status_code == 503


def test_slow_browser_loses_the_oldest_sound():
    async def scenario():
        queue = asyncio.Queue(maxsize=2)
        server.airband_listeners['browser'] = queue
        for pcm in (b'1', b'2', b'3'):
            server.airband_broadcast(pcm)
        assert [queue.get_nowait()[0] for _ in range(2)] == [b'2', b'3']
    asyncio.run(scenario())


def test_listen_retune_and_stop(monkeypatch):
    """Through a stand-in gateway that sends an AM transmission."""
    iq = am_signal(0.1)
    raw = (iq.view('f4') * 127).clip(-127, 127).astype('i1').tobytes()
    asked = []
    retuned = None

    async def gateway(ws):
        await ws.send(json.dumps({'message': 'hello'}))

        async def stream():
            while True:
                await ws.send(raw)
                await asyncio.sleep(0.01)

        task = None
        async for message in ws:
            command = json.loads(message)
            asked.append((command['action'], command.get('frequency')))
            if command['action'] == 'start_stream':
                await ws.send(json.dumps({'status': 'ok', 'frequency': command['frequency']}))
                task = asyncio.create_task(stream())
            elif command['action'] == 'change_frequency':
                await asyncio.sleep(0.2)        # samples of the old channel go on
                await retuned.wait()
                await ws.send(json.dumps({'type': 'frequency_changed',
                                          'frequency': command['frequency']}))
        if task:
            task.cancel()

    async def scenario():
        nonlocal retuned
        retuned = asyncio.Event()
        monkeypatch.setattr(server, 'decoder_lock', asyncio.Lock())
        queue = server.airband_listeners['browser'] = asyncio.Queue(maxsize=10)
        async with websockets.serve(gateway, 'localhost', 0) as listener:
            port = listener.sockets[0].getsockname()[1]
            monkeypatch.setattr(server, 'gateway_url', f'ws://localhost:{port}')
            await server.airband_tune(118.105)
            for _ in range(5):
                pcm, status = await asyncio.wait_for(queue.get(), 5)
            assert len(pcm) == 9600 and any(pcm)
            assert status['playing'] and status['squelch_open']
            assert status['channel_mhz'] == 118.105
            assert status['spectrum']['center_hz'] == 117_800_000
            assert len(base64.b64decode(status['spectrum']['levels'])) > 1000

            task = server.active_decoder_task
            await server.airband_tune(118.280)            # received already
            assert not server.airband_decoder._retuning
            await server.airband_tune(119.055)
            assert server.active_decoder_task is task     # no restart
            while not queue.empty():
                queue.get_nowait()
            with pytest.raises(asyncio.TimeoutError):   # not the old channel's sound
                await asyncio.wait_for(queue.get(), 0.3)
            retuned.set()
            pcm, status = await asyncio.wait_for(queue.get(), 5)
            assert pcm and status['channel_mhz'] == 119.055

            await server.api_airband_stop()
            assert server.active_decoder is None and task.done()
            assert not server.airband_status()['playing']

    asyncio.run(scenario())
    assert asked[:2] == [('start_stream', 117_800_000), ('change_frequency', 118_750_000)]
