"""APRS: packets from sound, what they say, the list of stations and the web server."""

import asyncio

import numpy as np
import pytest
from fastapi.testclient import TestClient

import sdr_web_server as server
from aprs_signal import frame, on_air, tones
from src.claude_sdr.aprs import MAX_STATIONS, Stations, read_report
from src.claude_sdr.ax25 import Modem, read_frame
from src.claude_sdr.decoders.aprs_decoder import APRSDecoder
from test_weather import as_bytes, gateway_of

HOUSE = frame('N0CALL', 'APRS', ['WIDE1-1'], b'!5213.00N/00454.00E-Test station')
CAR = frame('N0CALL-9', 'APRS', ['N0RPT*', 'WIDE2-1'], b'@092345z5214.00N/00455.00E>088/036/A=000123 On the road')


def frames_in(sound, snr_db=30, block=4800, seed=1):
    noise = np.random.default_rng(seed).standard_normal(len(sound) + 9600) * np.sqrt(np.mean(sound ** 2)) * 10 ** (-snr_db / 20)
    noise[4800:4800 + len(sound)] += sound
    modem = Modem()
    return [found for i in range(0, len(noise), block) for found in modem.process(noise[i:i + block])]


@pytest.mark.parametrize('options', [
    {}, {'baud': 1212.0}, {'baud': 1188.0}, {'high': 0.45}, {'high': 2.0}, {'flags': 4}])
@pytest.mark.parametrize('block', [4800, 1777])
def test_modem(options, block):
    assert frames_in(tones(CAR, **options), block=block) == [CAR]


def test_modem_in_noise():
    found = sum(len(frames_in(tones(CAR), 6, seed=seed)) for seed in range(20))
    assert found >= 17
    noise = np.random.default_rng(4).standard_normal(48_000 * 20)
    assert [read_frame(each) for each in Modem().process(noise) if read_frame(each)] == []


def test_same_packet_again_later():
    assert frames_in(np.concatenate((tones(CAR), np.zeros(9600), tones(CAR)))) == [CAR, CAR]


def test_read_frame():
    packet = read_frame(CAR)
    assert packet['from'] == 'N0CALL-9' and packet['to'] == 'APRS' and packet['path'] == ['N0RPT*', 'WIDE2-1']
    for bad in (b'', CAR[:10], CAR[:28], b'\xff' * 40, CAR[:28] + b'\x3f\xf0abc'):
        assert read_frame(bad) is None


@pytest.mark.parametrize('to, info, expected', [
    # The expected values are those of Dire Wolf
    ('APRS', b'!4903.50N/07201.75W-Test', {'kind': 'position', 'lat': 49.05833, 'lon': -72.02917, 'symbol': '/-', 'comment': 'Test'}),
    ('APRS', b'@092345z4903.50N/07201.75W>088/036/A=001234 Car', {'course': 88, 'speed_km_h': 67, 'altitude_m': 376, 'comment': 'Car'}),
    ('APRS', b'/092345z/5L!!<*e7>7P[ x', {'lat': 49.5, 'lon': -72.75, 'symbol': '/>', 'course': 88, 'speed_km_h': 67}),
    ('APRS', b'!/5L!!<*e7OS]Sx', {'symbol': '/O', 'altitude_m': 3049}),
    ('APRS', b'!4903.50ND07201.75W&x', {'symbol': 'D&', 'lat': 49.05833}),
    ('APRS', b'!49  .  N/072  .  W-', {'lat': 49.5, 'lon': -72.5, 'rounded': True}),
    ('S32U6T', b'`(_fn"Oj/]"4V}=', {'lat': 33.42733, 'lon': -12.129, 'symbol': '/j', 'speed_km_h': 37, 'course': 251, 'altitude_m': 63}),
    ('APRS', b';LEADER   *092345z4903.50N/07201.75W>088/036', {'kind': 'object', 'object': 'LEADER', 'ended': False, 'course': 88}),
    ('APRS', b')AID #2!4903.50N/07201.75WA', {'kind': 'object', 'object': 'AID #2', 'symbol': '/A'}),
    ('APRS', b':WU2Z     :Testing{003', {'kind': 'message', 'for': 'WU2Z', 'message': 'Testing'}),
    ('APRS', b'>092345zNet Control', {'kind': 'status', 'status': 'Net Control'}),
    ('APRS', b'T#005,199,000,255,073,123,01101001', {'kind': 'telemetry'}),
    ('APRS', b'!9999.50N/07201.75W-', {'kind': 'other'}),
    ('APRS', b"`\x00", {'kind': 'other'}),
    ('APRS', b'', {'kind': 'other'}),
])
def test_reports(to, info, expected):
    report = read_report(to, info)
    assert {key: report.get(key) for key in expected} == expected


def test_weather():
    weather = read_report('APRS', b'=4903.50N/07201.75W_220/004g005t077r000p001P002h50b09900wRSW')['weather']
    assert weather['temperature_C'] == 25 and weather['humidity'] == 50 and weather['pressure_hPa'] == 990
    assert weather['wind_deg'] == 220 and weather['wind_km_h'] == 6 and weather['rain_day_mm'] == 0.3
    weather = read_report('APRS', b'_10090556c220s004g...t-07h00b.....')['weather']
    assert weather['temperature_C'] == -21.7 and weather['humidity'] == 100 and 'gust_km_h' not in weather


def test_random_bytes_do_no_harm():
    rng = np.random.default_rng(5)
    stations = Stations()
    for i in range(3000):
        info = bytes([b"!=/@`';)_>:T}"[i % 13]]) + rng.bytes(int(rng.integers(0, 40)))
        if i % 2:
            info = bytes(32 + byte % 95 for byte in info)
        stations.add({'from': 'N0CALL', 'to': 'S32U6T', 'path': [], 'info': info}, '2027-01-02T12:00:00')
    assert stations.packets == 3000


def test_stations():
    stations = Stations()
    stations.add(read_frame(CAR), 't1')
    stations.add(read_frame(HOUSE), 't2')
    stations.add({**read_frame(CAR), 'info': b'!5215.00N/00456.00E>090/010'}, 't3')
    car, house = stations.to_list()
    assert car['name'] == 'N0CALL-9' and car['packets'] == 2 and car['via'] == 'N0RPT' and house['via'] is None
    assert 'track' not in car and len(stations.details('N0CALL-9')['track']) == 2
    assert stations.details('N0CALL-9')['raw'][0]['time'] == 't3' and stations.details('X') is None
    stations.add({**read_frame(HOUSE), 'info': b'}PA0XYZ>APRS,TCPIP,N0CALL*:>Hello'}, 't4')
    assert stations.to_list()[0]['name'] == 'PA0XYZ' and stations.to_list()[0]['by'] == 'N0CALL'
    event = b';EVENT    *092345z5213.00N/00454.00E-'
    stations.add({**read_frame(HOUSE), 'info': event}, 't5')
    assert stations.to_list()[0]['name'] == 'EVENT' and stations.to_list()[0]['object']
    stations.add({**read_frame(HOUSE), 'info': event.replace(b'*', b'_')}, 't6')
    assert stations.details('EVENT') is None
    for number in range(MAX_STATIONS + 5):
        stations.add({**read_frame(HOUSE), 'from': f'T{number}'}, 't7')
    assert len(stations.to_list()) == MAX_STATIONS


@pytest.mark.parametrize('error_hz', [0, 2500, -2500])
def test_from_the_air(error_hz):
    """Through the gateway, with a receiver or transmitter that is a bit off."""
    heard = []

    async def scenario():
        raw = as_bytes(on_air([tones(HOUSE), tones(CAR)], offset=300_000 + error_hz, seconds=2.4))
        listener, url = await gateway_of(raw)
        async with listener:
            decoder = APRSDecoder(144.8, heard.append)
            await asyncio.wait_for(decoder.run(url), 20)
            assert decoder.error is None

    asyncio.run(scenario())
    assert [each['from'] for each in heard] == ['N0CALL', 'N0CALL-9']


@pytest.fixture
def fresh(monkeypatch):
    for name, value in {
        'aprs_decoder': None, 'aprs_listeners': {}, 'aprs_stations': Stations(),
        'active_decoder': None, 'active_decoder_task': None, 'data_source_mode': 'replay',
        'replay_mode': True, 'rate_limit_storage': {},
    }.items():
        monkeypatch.setattr(server, name, value)


def test_server(fresh, monkeypatch):
    client = TestClient(server.app)
    assert client.post('/api/aprs/tune/100').status_code == 400
    assert client.get('/api/aprs/station?name=X').status_code == 404
    raw = as_bytes(on_air([tones(HOUSE), tones(CAR)], seconds=4))

    async def scenario():
        monkeypatch.setattr(server, 'decoder_lock', asyncio.Lock())
        queue = server.aprs_listeners['browser'] = asyncio.Queue(maxsize=100)
        listener, url = await gateway_of(raw, pace=0.05)
        async with listener:
            monkeypatch.setattr(server, 'gateway_url', url)
            await server.aprs_tune(144.8)
            while (await asyncio.wait_for(queue.get(), 5))[1]['version'] < 2:
                pass
            assert server.aprs_status()['playing']
            await server.api_aprs_stop()
            assert server.active_decoder is None and not server.aprs_status()['playing']

    asyncio.run(scenario())
    assert [each['name'] for each in client.get('/api/aprs/stations').json()['stations']] == ['N0CALL-9', 'N0CALL']
    assert client.get('/api/aprs/station?name=N0CALL').json()['comment'] == 'Test station'
