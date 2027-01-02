"""Weather sensors: rtl_433 reading made-up signals, the list of sensors and the web server."""

import asyncio
import json
from datetime import datetime, timedelta, timezone

import numpy as np
import pytest
import websockets
from fastapi.testclient import TestClient

import sdr_web_server as server
from src.claude_sdr.decoders.rtl_433_decoder import rtl_433_path
from src.claude_sdr.decoders.weather_decoder import WeatherDecoder
from src.claude_sdr.weather_sensors import HISTORY, MAX_SENSORS, WeatherSensors, read_values

RATE = 2_400_000
NOW = datetime(2027, 1, 2, 12, tzinfo=timezone.utc)
needs_rtl_433 = pytest.mark.skipif(not rtl_433_path(), reason='rtl_433 is not installed')


def thermometer(temperature, humidity, ident=0xA7, channel=1):
    """On and off, at 1 MHz, of a Nexus thermometer: 36 bits, sent 12 times."""
    word = (ident << 28) | ((8 | (channel - 1)) << 24) | ((round(temperature * 10) & 0xfff) << 12) | (0xf << 8) | humidity
    parts = []
    for _ in range(12):
        for bit in range(35, -1, -1):
            parts += [np.ones(500), np.zeros(2000 if word >> bit & 1 else 1000)]
        parts += [np.ones(500), np.zeros(4000)]
    return np.concatenate(parts)


def on_air(pulses, seconds, start, offset, snr_db=20, strength=0.1, seed=1):
    """What the HackRF receives, with the sensor at `offset` Hz from its own frequency."""
    rng = np.random.default_rng(seed)
    count = int(seconds * RATE)
    envelope = np.zeros(count, np.float32)
    wave = pulses[(np.arange(int(len(pulses) * RATE / 1e6)) * 1e6 / RATE).astype(int)]
    first = int(start * RATE)
    envelope[first:first + len(wave)] = wave * strength
    # The noise is spread over the whole rate; snr_db is within the band that is decoded
    noise = strength * 10 ** (-snr_db / 20) * np.sqrt(RATE / 820_000 / 2)
    carrier = np.exp(2j * np.pi * ((offset / RATE * np.arange(count)) % 1))
    return (envelope * carrier + noise * (rng.standard_normal(count) + 1j * rng.standard_normal(count))).astype(np.complex64)


def as_bytes(iq):
    return (iq.view('f4') * 127).round().clip(-127, 127).astype('i1').tobytes()


async def gateway_of(raw, pace=0.0):
    """A stand-in gateway that sends samples and then closes."""
    async def handle(ws):
        await ws.send(json.dumps({'message': 'hello'}))
        command = json.loads(await ws.recv())
        await ws.send(json.dumps({'status': 'ok', 'frequency': command['frequency']}))
        for i in range(0, len(raw), 480_000):
            await ws.send(raw[i:i + 480_000])
            await asyncio.sleep(pace)
    listener = await websockets.serve(handle, 'localhost', 0)
    return listener, f'ws://localhost:{listener.sockets[0].getsockname()[1]}'


def receive(iq, band=433.92):
    messages = []

    async def scenario():
        listener, url = await gateway_of(as_bytes(iq))
        async with listener:
            decoder = WeatherDecoder(band, messages.append)
            await asyncio.wait_for(decoder.run(url), 20)
            assert decoder.error is None

    asyncio.run(scenario())
    return messages


@needs_rtl_433
@pytest.mark.parametrize('temperature, humidity, offset, snr_db', [
    (21.4, 55, 450_000, 25), (-3.2, 81, 330_000, 15), (7.0, 93, 620_000, 10),
])
def test_reads_a_thermometer(temperature, humidity, offset, snr_db):
    message, = receive(on_air(thermometer(temperature, humidity), 2.5, 1, offset, snr_db))
    assert message['model'] == 'Nexus-TH' and message['id'] == 0xA7
    assert message['temperature_C'] == temperature and message['humidity'] == humidity


@needs_rtl_433
def test_noise_gives_no_sensors():
    assert receive(on_air(np.zeros(10), 5, 1, 450_000, snr_db=3)) == []


def test_band():
    with pytest.raises(ValueError):
        WeatherDecoder(100.0, print)
    decoder = WeatherDecoder(868.3, print)
    assert decoder.frequency == 867_850_000


def test_short_burst_shows_in_the_waterfall():
    decoder = WeatherDecoder(433.92, print)
    levels = np.frombuffer(decoder._measure_spectrum(
        on_air(np.ones(10_000), 0.1, 0.05, 450_000, snr_db=15)), np.uint8)
    assert levels.max() > 25 + 5 * 15 and np.median(levels) < 40


def test_values():
    assert read_values({'temperature_C': 21.44, 'humidity': 55}) == {'temperature': 21.4, 'humidity': 55}
    assert read_values({'wind_avg_m_s': 10, 'wind_dir_deg': 90, 'rain_mm': 3.2}) == {
        'wind': 36, 'wind_direction': 90, 'rain': 3.2}
    assert read_values({'type': 'TPMS', 'temperature_C': 20, 'pressure_kPa': 220}) == {}
    assert read_values({'model': 'Remote', 'button': 1}) == {}


def test_list_of_sensors():
    sensors = WeatherSensors()
    message = {'model': 'A', 'id': 1, 'channel': 2, 'temperature_C': 5, 'battery_ok': 0}
    for seconds in (0, 1, 2, 60, 61):
        sensors.add({**message, 'temperature_C': seconds}, 433.92, NOW + timedelta(seconds=seconds))
    sensor, = sensors.to_list()
    assert sensor['times_heard'] == 2 and sensor['values'] == {'temperature': 61} and sensor['battery_ok'] is False
    assert [point['temperature'] for point in sensors.history(sensor['key'])] == [2, 61]
    # Wind in a message of its own does not wipe the temperature
    sensors.add({'model': 'A', 'id': 1, 'channel': 2, 'wind_avg_km_h': 9}, 433.92, NOW + timedelta(seconds=90))
    assert sensors.to_list()[0]['values'] == {'temperature': 61, 'wind': 9}
    sensors.add({'model': 'Remote', 'button': 3}, 433.92, NOW)
    assert sensors.others == 1 and len(sensors.to_list()) == 1
    sensors.add(message, 433.92, NOW + HISTORY + timedelta(minutes=30))
    assert len(sensors.history(sensor['key'])) == 1
    for number in range(MAX_SENSORS + 5):
        sensors.add({**message, 'model': 'B', 'id': number}, 433.92, NOW + timedelta(hours=30, seconds=number))
    assert len(sensors.to_list()) == MAX_SENSORS


@pytest.fixture
def fresh(monkeypatch):
    for name, value in {
        'weather_decoder': None, 'weather_listeners': {}, 'weather_sensors': WeatherSensors(),
        'active_decoder': None, 'active_decoder_task': None, 'data_source_mode': 'replay',
        'replay_mode': True, 'rate_limit_storage': {},
    }.items():
        monkeypatch.setattr(server, name, value)


def test_refusals(fresh, monkeypatch):
    client = TestClient(server.app)
    assert client.post('/api/weather/tune/100').status_code == 400
    assert client.get('/api/weather/history?key=x').status_code == 404
    monkeypatch.setattr(server, 'gateway_url', 'ws://localhost:1')
    monkeypatch.setattr(server, 'rtl_433_path', lambda: 'rtl_433')
    assert client.post('/api/weather/tune/433.92').status_code == 503
    monkeypatch.setattr(server, 'rtl_433_path', lambda: None)
    reply = client.post('/api/weather/tune/433.92')
    assert reply.status_code == 501 and 'not installed' in reply.json()['message']


@needs_rtl_433
def test_receive_and_stop(fresh, monkeypatch):
    raw = as_bytes(on_air(thermometer(18.6, 47), 6, 1, 450_000))

    async def scenario():
        monkeypatch.setattr(server, 'decoder_lock', asyncio.Lock())
        queue = server.weather_listeners['browser'] = asyncio.Queue(maxsize=100)
        listener, url = await gateway_of(raw, pace=0.05)
        async with listener:
            monkeypatch.setattr(server, 'gateway_url', url)
            await server.weather_tune(433.92)
            for _ in range(50):
                block, status = await asyncio.wait_for(queue.get(), 5)
            assert block == b'' and status['playing'] and status['spectrum']['center_hz'] == 433_470_000
            sensor, = status['sensors']
            assert sensor['values'] == {'temperature': 18.6, 'humidity': 47}
            await server.api_weather_stop()
            assert server.active_decoder is None and not server.weather_status()['playing']
            assert len((await server.api_weather_history(sensor['key']))['history']) == 1
            assert server.weather_decoder._process.returncode is not None

    asyncio.run(scenario())
