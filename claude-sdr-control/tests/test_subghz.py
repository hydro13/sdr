"""SubGHz: finding transmissions, reading simple remotes, naming devices and the web server."""

import asyncio

import numpy as np
import pytest
from fastapi.testclient import TestClient

import sdr_web_server as server
from src.claude_sdr.bursts import Bursts
from src.claude_sdr.decoders.subghz_decoder import SubGHzDecoder
from src.claude_sdr.transmissions import MAX_TRANSMISSIONS, Transmissions
from test_weather import as_bytes, gateway_of, needs_rtl_433, on_air, thermometer

RATE = 1_200_000


def simple_remote(code, short=350, repeats=12, bits=24):
    """On and off, at 1 MHz, of a cheap remote (EV1527 and the like)."""
    parts = []
    for _ in range(repeats):
        for bit in range(bits - 1, -1, -1):
            long_pulse = code >> bit & 1
            parts += [np.ones(short * (3 if long_pulse else 1)), np.zeros(short * (1 if long_pulse else 3))]
        parts += [np.ones(short), np.zeros(31 * short)]
    return np.concatenate(parts)


def kaku(ident, unit, on, short=260, repeats=6):
    """On and off, at 1 MHz, of a KlikAanKlikUit switch."""
    word = ident << 6 | on << 4 | unit
    parts = []
    for _ in range(repeats):
        parts += [np.ones(short), np.zeros(10 * short)]
        for bit in range(31, -1, -1):
            first, second = (5, 1) if word >> bit & 1 else (1, 5)
            parts += [np.ones(short), np.zeros(first * short), np.ones(short), np.zeros(second * short)]
        parts += [np.ones(short), np.zeros(40 * short)]
    return np.concatenate(parts)


def in_band(signal, seconds=1.5, start=0.3, snr_db=15, hz=30_000, strength=0.1, seed=1):
    """Samples of the band, with a signal (at 1.2 MS/s) in noise."""
    rng = np.random.default_rng(seed)
    x = np.zeros(int(seconds * RATE), complex)
    first = int(start * RATE)
    x[first:first + len(signal)] = signal * strength * np.exp(2j * np.pi * hz / RATE * np.arange(len(signal)))
    noise = strength * 10 ** (-snr_db / 20) / np.sqrt(2)
    return (x + noise * (rng.standard_normal(len(x)) + 1j * rng.standard_normal(len(x)))).astype(np.complex64)


def stretch(pulses):
    return pulses[(np.arange(int(len(pulses) * 1.2)) / 1.2).astype(int)]


def find(samples, block=120_000):
    bursts = Bursts(RATE)
    return [burst for i in range(0, len(samples), block) for burst in bursts.process(samples[i:i + block])]


@pytest.mark.parametrize('code, short, snr_db, block', [
    (0xA5C3F2, 350, 25, 120_000), (0x0F1E2D, 180, 9, 120_000), (0x5A3C96, 500, 12, 77_777), (0x000001, 300, 15, 10_000),
])
def test_simple_remote(code, short, snr_db, block):
    burst, = find(in_band(stretch(simple_remote(code, short, 8)), snr_db=snr_db), block)
    assert burst['code']['hex'] == f'{code:06X}' and burst['code']['bits'] == 24
    assert burst['code']['bit_us'] == pytest.approx(4 * short, rel=0.03)
    assert burst['start'] == pytest.approx(0.3, abs=0.002)
    assert burst['hz'] == pytest.approx(30_000, abs=1500)
    assert burst['strength_db'] == pytest.approx(snr_db + 13.8, abs=2)      # in 50 kHz instead of 1.2 MHz
    assert burst['kind'] == 'pulses' and burst['pulses_us'][0] == pytest.approx(short * (3 if code >> 23 else 1), abs=25)


@pytest.mark.parametrize('snr_db', [0, -5])
def test_weak_signals(snr_db):
    """Visible in the waterfall, but weaker than the noise of the whole band."""
    remote, = find(in_band(stretch(simple_remote(0xA5C3F2)), snr_db=snr_db))
    assert remote['hz'] == pytest.approx(30_000, abs=2000)
    assert snr_db < 0 or remote['code']['hex'] == 'A5C3F2'
    tones = np.random.default_rng(3).integers(0, 2, 240).repeat(300) * 2 - 1
    key, = find(in_band(np.exp(2j * np.pi * np.cumsum(tones * 20_000 / RATE)), snr_db=snr_db, hz=-200_000))
    assert key['hz'] == pytest.approx(-200_000, abs=6000)
    assert key['end'] - key['start'] == pytest.approx(0.06, abs=0.004)


def test_two_presses_are_two_bursts():
    press = stretch(simple_remote(0xA5C3F2, repeats=4))
    signal = np.concatenate((press, np.zeros(int(0.3 * RATE)), press))
    first, second = find(in_band(signal, 2))
    assert first['code'] == second['code'] and second['start'] > first['end'] + 0.28


def test_other_kinds():
    steady, = find(in_band(np.ones(60_000)))
    assert steady['kind'] == 'carrier' and steady['code'] is None
    tones = np.random.default_rng(2).integers(0, 2, 400).repeat(120) * 2 - 1
    fsk, = find(in_band(np.exp(2j * np.pi * np.cumsum(tones * 40_000 / RATE))))
    assert fsk['kind'] == 'FSK' and fsk['code'] is None


def test_noise_and_random_pulses():
    assert find(in_band(np.zeros(1), 8)) == []
    for seed in range(8):
        rng = np.random.default_rng(seed)
        pulses = rng.integers(0, 2, 900).repeat(rng.integers(200, 500)).astype(float)[:RATE]
        assert all(burst['code'] is None for burst in find(in_band(pulses, seed=seed)))


def test_interference():
    """Lone short pulses are left out, and do not lengthen a transmission between them."""
    rng = np.random.default_rng(6)
    pulses = np.zeros(6 * RATE)
    for start in np.cumsum(rng.integers(1, 30, 150)) * 4056:        # multiples of 3.38 ms
        pulses[start:start + 240] = 1
    noisy = in_band(pulses[:5 * RATE], 6, start=0, snr_db=10, hz=190_000)
    assert find(noisy) == []
    remote = in_band(stretch(simple_remote(0xA5C3F2, repeats=4)), 6, start=3, snr_db=40, strength=0.3)
    burst, = find(noisy + remote)
    assert burst['start'] == pytest.approx(3, abs=0.03) and burst['end'] - burst['start'] < 0.25
    assert burst['code']['hex'] == 'A5C3F2'


def test_long_carrier_ends():
    """What never stops becomes part of the noise, instead of one endless transmission."""
    found = find(in_band(np.ones(int(8 * RATE)), 9, snr_db=20))
    assert len(found) == 1 and found[0]['end'] < 8.5


def receive(pulses, **options):
    log = Transmissions()

    async def scenario():
        listener, url = await gateway_of(as_bytes(on_air(pulses, 2.5, 0.5, 450_000, **options)))
        async with listener:
            decoder = SubGHzDecoder(433.92, log.add)
            await asyncio.wait_for(decoder.run(url), 20)
            assert decoder.error is None

    asyncio.run(scenario())
    return log.to_list()


@needs_rtl_433
def test_names_a_switch():
    heard, = receive(kaku(0x12ABCD, 2, 1))
    assert heard['name'] == 'KlikAanKlikUit-Switch' and heard['facts']['command'] == 'On'
    assert heard['key'] == f'KlikAanKlikUit-Switch/{0x12ABCD}/2'
    assert heard['mhz'] == pytest.approx(433.92, abs=0.003)


@needs_rtl_433
def test_remote_and_sensor():
    remote, = receive(simple_remote(0xA5C3F2))
    assert remote['name'] == 'Simple remote' and remote['key'] == 'code/24/A5C3F2'
    sensor, = receive(thermometer(21.4, 55))
    assert sensor['name'] == 'Nexus-TH' and sensor['facts']['temperature_C'] == 21.4


def test_message_without_burst_is_left_out():
    log = Transmissions()
    decoder = SubGHzDecoder(433.92, log.add)
    decoder._on_message({'time': '@0.400s', 'model': 'Ghost'})
    decoder.on_band(in_band(np.zeros(1), 1))
    assert log.to_list() == [] and decoder._messages
    decoder.on_band(in_band(np.zeros(1), 11))
    assert log.to_list() == [] and not decoder._messages


def transmission(number, **changes):
    return {'time': f'2027-01-02T12:00:{number:06.3f}', 'duration_ms': 100, 'band_mhz': 433.92, 'mhz': 433.9,
            'strength_db': 20, 'kind': 'pulses', 'pulses_us': [1], 'code': None, 'device': None, **changes}


def test_log():
    log = Transmissions()
    log.add(transmission(1))
    log.add(transmission(2))
    log.add(transmission(1, device={'model': 'Bell', 'id': 7, 'button': 1, 'mic': 'CRC'}))
    newest, oldest = log.to_list()
    assert newest['name'] == 'Unknown pulses' and oldest['key'] == 'Bell/7/1' and oldest['facts'] == {'id': 7, 'button': 1}
    assert log.version == 3 and oldest['id'] == 1
    log.add(transmission(3, device={'model': 'Car', 'type': 'TPMS', 'id': 'abc'}))
    assert 'abc' not in str(log.to_list()[0])
    for number in range(MAX_TRANSMISSIONS):
        log.add(transmission(10 + number))
    assert len(log.to_list()) == MAX_TRANSMISSIONS


@pytest.fixture
def fresh(monkeypatch):
    for name, value in {
        'subghz_decoder': None, 'subghz_listeners': {}, 'subghz_transmissions': Transmissions(),
        'active_decoder': None, 'active_decoder_task': None, 'data_source_mode': 'replay',
        'replay_mode': True, 'rate_limit_storage': {},
    }.items():
        monkeypatch.setattr(server, name, value)


def test_refusals(fresh, monkeypatch):
    client = TestClient(server.app)
    assert client.post('/api/subghz/tune/100').status_code == 400
    monkeypatch.setattr(server, 'rtl_433_path', lambda: None)
    assert client.post('/api/subghz/tune/315').status_code == 501


@needs_rtl_433
def test_receive_switch_band_and_stop(fresh, monkeypatch):
    raw = as_bytes(on_air(simple_remote(0xA5C3F2), 5, 0.5, 450_000))

    async def scenario():
        monkeypatch.setattr(server, 'decoder_lock', asyncio.Lock())
        queue = server.subghz_listeners['browser'] = asyncio.Queue(maxsize=100)
        listener, url = await gateway_of(raw, pace=0.05)
        async with listener:
            monkeypatch.setattr(server, 'gateway_url', url)
            for band in (433.92, 868.3):
                await server.subghz_tune(band)
                while True:
                    _, status = await asyncio.wait_for(queue.get(), 5)
                    if status['band_mhz'] == band and status['version'] == (1 if band == 433.92 else 2):
                        break
                assert status['playing']
            newest, oldest = (await server.api_subghz_transmissions())['transmissions']
            assert newest['band_mhz'] == 868.3 and oldest['key'] == newest['key'] == 'code/24/A5C3F2'
            await server.api_subghz_stop()
            assert server.active_decoder is None and not server.subghz_status()['playing']

    asyncio.run(scenario())


def test_more_gain_is_no_transmission():
    """The gateway raises the gain in steps of 2 dB after a strong signal."""
    rng = np.random.default_rng(1)
    bursts = Bursts(1_000_000)
    for second in range(8):
        noise = rng.standard_normal(1_000_000) + 1j * rng.standard_normal(1_000_000)
        assert bursts.process((10 ** (second / 10) * noise).astype(np.complex64)) == []
