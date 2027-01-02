"""FM radio in the web server: tuning, sound and RDS for the browsers, the list of stations."""

import asyncio
import json

import pytest
import websockets
from fastapi.testclient import TestClient

import sdr_web_server as server
from test_fm_decoder import fm_signal, groups_of


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    for name, value in {
        'fm_decoder': None, 'fm_listeners': {}, 'fm_scan_task': None, 'fm_stations': {},
        'active_decoder': None, 'active_decoder_task': None, 'data_source_mode': 'replay',
        'replay_mode': True, 'rate_limit_storage': {},
    }.items():
        monkeypatch.setattr(server, name, value)


def test_refusals(monkeypatch):
    client = TestClient(server.app)
    assert client.post('/api/fm/tune/50').status_code == 400
    assert client.post('/api/fm/tune/nan').status_code == 400
    assert client.post('/api/fm/scan').status_code == 409
    monkeypatch.setattr(server, 'gateway_url', 'ws://localhost:1')
    assert client.post('/api/fm/tune/95.8').status_code == 503


def test_short_address():
    reply = TestClient(server.app).get('/radio', follow_redirects=False)
    assert reply.headers['location'] == '/dashboard/fm'


def test_listen_and_stop(monkeypatch):
    """Through a stand-in gateway that sends a station with RDS."""
    iq = fm_signal(3.5, groups=groups_of(count=20))
    raw = (iq.view('f4') * 127).clip(-127, 127).astype('i1').tobytes()

    async def gateway(ws):
        await ws.send(json.dumps({'message': 'hello'}))
        async for message in ws:
            command = json.loads(message)
            if command['action'] == 'start_stream':
                await ws.send(json.dumps({'status': 'ok', 'frequency': command['frequency']}))
                for i in range(0, len(raw), 480_000):
                    await ws.send(raw[i:i + 480_000])

    async def scenario():
        monkeypatch.setattr(server, 'decoder_lock', asyncio.Lock())
        queue = server.fm_listeners['browser'] = asyncio.Queue(maxsize=100)
        async with websockets.serve(gateway, 'localhost', 0) as listener:
            port = listener.sockets[0].getsockname()[1]
            monkeypatch.setattr(server, 'gateway_url', f'ws://localhost:{port}')
            await server.fm_tune(95.8)
            for _ in range(35):
                pcm, status = await asyncio.wait_for(queue.get(), 5)
            assert len(pcm) == 9600 and any(pcm)
            assert status['playing'] and status['station_mhz'] == 95.8
            assert status['rds']['name'] == 'TEST FM'
            assert status['spectrum']['center_hz'] == 95_500_000
            await server.api_fm_stop()
            assert server.active_decoder is None and not server.fm_status()['playing']
            station, = server.fm_status()['stations']
            assert station['mhz'] == 95.8 and station['name'] == 'TEST FM'
            assert station['program_type'] == 'Pop music'

    asyncio.run(scenario())
