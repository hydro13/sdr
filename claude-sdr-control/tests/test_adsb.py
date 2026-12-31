"""ADS-B reception, from synthetic radio signal to aircraft with a position."""

import asyncio
import time

import numpy as np
import pytest

import adsb_signal as sig
from src.claude_sdr.decoders.adsb_decoder import ADSBDecoder, receiver_position_from_env
from src.claude_sdr.decoders.position_tracker import PositionTracker, distance_km
from src.claude_sdr.parsers.adsb import ADSBParser

AIRPORT = (50.9014, 4.4844)       # public reference point of Brussels Airport


@pytest.fixture(autouse=True)
def no_receiver_setting(monkeypatch):
    monkeypatch.delenv('SDR_RECEIVER_LAT', raising=False)
    monkeypatch.delenv('SDR_RECEIVER_LON', raising=False)


def positions(count):
    return [sig.airborne('4840D6', 50 + i * 0.01, 4 + i * 0.01, 10000, i % 2)
            for i in range(count)]


def detect(iq, sample_rate=4e6):
    decoder = ADSBDecoder()
    decoder.sample_rate = sample_rate
    return [msg for _, msg in decoder._detect_messages(iq)]


# --- Detection -----------------------------------------------------------

@pytest.mark.parametrize('sample_rate, filter_hz', [(4_000_000, 2.5e6), (8_000_000, 5e6)])
def test_all_messages_found_at_any_timing(sample_rate, filter_hz):
    sent = positions(40)
    offsets = [5 + 200 * i + i / 40 for i in range(40)]   # every sub-sample phase
    iq = sig.modulate(sent, offsets, 8200, sample_rate, filter_hz)
    assert detect(iq, sample_rate) == sent                # in order, no duplicates


def test_weak_messages():
    sent = positions(40)
    offsets = [5 + 200 * i + i / 40 for i in range(40)]
    assert len(detect(sig.modulate(sent, offsets, 8200, snr_db=14))) >= 38


def test_message_at_the_edges_of_a_block():
    sent = positions(2)
    assert detect(sig.modulate(sent, [0, 180], 300)) == sent
    assert detect(sig.modulate(sent[:1], [180], 300)[:4 * 300]) == sent[:1]


def test_noise_and_corrupt_messages_give_nothing():
    rng = np.random.default_rng(3)
    noise = (rng.standard_normal(1_000_000) + 1j * rng.standard_normal(1_000_000)) * 0.1
    assert detect(noise.astype(np.complex64)) == []
    good = positions(1)[0]
    damaged = good[:10] + f"{int(good[10], 16) ^ 1:X}" + good[11:]
    assert detect(sig.modulate([damaged], [20], 300)) == []


@pytest.mark.parametrize('length', [0, 10, 959])
def test_short_blocks(length):
    assert detect(np.zeros(length, dtype=np.complex64)) == []


def test_fast_enough_for_live_reception():
    rng = np.random.default_rng(4)
    second = (rng.standard_normal(4_000_000) + 1j * rng.standard_normal(4_000_000)).astype(np.complex64)
    start = time.perf_counter()
    detect(second)
    assert time.perf_counter() - start < 1.0


# --- Positions -----------------------------------------------------------

@pytest.mark.parametrize('place', [
    (50.95, 4.39), (0.5, -0.5), (-33.9, 151.2), (64.1, -21.9), (40.6, -73.8)])
def test_airborne_pair(place):
    tracker = PositionTracker()
    assert tracker.update('ABC123', sig.airborne('ABC123', *place, 5000, 0), 0.0) is None
    result = tracker.update('ABC123', sig.airborne('ABC123', *place, 5000, 1), 0.5)
    assert distance_km(result, place) < 0.02


def test_known_position_makes_single_messages_enough():
    tracker = PositionTracker()
    tracker.update('ABC123', sig.airborne('ABC123', 50.0, 4.0, 5000, 0), 0.0)
    tracker.update('ABC123', sig.airborne('ABC123', 50.0, 4.0, 5000, 1), 0.5)
    result = tracker.update('ABC123', sig.airborne('ABC123', 50.03, 4.0, 5000, 1), 20.0)
    assert distance_km(result, (50.03, 4.0)) < 0.02


def test_old_pair_and_other_aircraft_are_not_combined():
    tracker = PositionTracker()
    tracker.update('ABC123', sig.airborne('ABC123', 50.0, 4.0, 5000, 0), 0.0)
    assert tracker.update('DEF456', sig.airborne('DEF456', 50.0, 4.0, 5000, 1), 0.5) is None
    assert tracker.update('ABC123', sig.airborne('ABC123', 50.0, 4.0, 5000, 1), 11.0) is None


def test_impossible_jump_is_dropped_and_tracking_recovers():
    tracker = PositionTracker()
    for t, odd in ((0.0, 0), (0.5, 1)):
        tracker.update('ABC123', sig.airborne('ABC123', 50.0, 4.0, 5000, odd), t)
    far = [sig.airborne('ABC123', 51.0, 5.0, 5000, odd) for odd in (0, 1)]
    assert tracker.update('ABC123', far[0], 1.0) is None
    assert tracker.update('ABC123', far[0], 1.5) is None
    assert distance_km(tracker.update('ABC123', far[1], 2.0), (51.0, 5.0)) < 0.02


def test_positions_out_of_range_of_the_receiver_are_dropped():
    tracker = PositionTracker(receiver=AIRPORT)
    tracker.update('ABC123', sig.airborne('ABC123', 40.6, -73.8, 5000, 0), 0.0)
    assert tracker.update('ABC123', sig.airborne('ABC123', 40.6, -73.8, 5000, 1), 0.5) is None


def test_ground_position_needs_a_reference():
    messages = [sig.surface('ABC123', *AIRPORT, odd) for odd in (0, 1)]
    without, with_receiver = PositionTracker(), PositionTracker(receiver=(50.8, 4.6))
    for t, msg in enumerate(messages):
        unknown = without.update('ABC123', msg, t)
        known = with_receiver.update('ABC123', msg, t)
    assert unknown is None
    assert distance_km(known, AIRPORT) < 0.02


def test_landing_aircraft_stays_on_the_map_without_receiver_setting():
    tracker = PositionTracker()
    for t, odd in ((0.0, 0), (0.5, 1)):
        tracker.update('ABC123', sig.airborne('ABC123', *AIRPORT, 200, odd), t)
    result = tracker.update('ABC123', sig.surface('ABC123', *AIRPORT, 0), 3.0)
    assert distance_km(result, AIRPORT) < 0.02


@pytest.mark.parametrize('lat, lon, expected', [
    ('50.9', '4.5', (50.9, 4.5)), ('', '', None), ('50.9', '', None),
    ('north', '4.5', None), ('95', '4.5', None)])
def test_receiver_setting(monkeypatch, lat, lon, expected):
    monkeypatch.setenv('SDR_RECEIVER_LAT', lat)
    monkeypatch.setenv('SDR_RECEIVER_LON', lon)
    assert receiver_position_from_env() == expected


# --- Whole chain ---------------------------------------------------------

def flight():
    """Messages of one airborne and one taxiing aircraft, with their timing."""
    messages = [
        sig.callsign('4840D6', 'KLM1023'),
        sig.velocity('4840D6', east=300, north=-300, vrate=-640),
        sig.airborne('4840D6', 50.95, 4.39, 12000, 0),
        sig.airborne('4840D6', 50.95, 4.39, 12000, 1),
        sig.surface('44CDC1', *AIRPORT, 0),
        sig.surface('44CDC1', *AIRPORT, 1),
    ]
    return messages, [10 + 171.3 * i for i in range(len(messages))]


def check_flight(parser):
    flying = parser.get_aircraft_by_icao('4840D6')
    assert flying.callsign == 'KLM1023'
    assert flying.altitude == 12000
    assert (flying.speed, flying.heading, flying.vertical_rate) == (424, 135, -640)
    assert distance_km((flying.latitude, flying.longitude), (50.95, 4.39)) < 0.02
    taxiing = parser.get_aircraft_by_icao('44CDC1')
    assert (taxiing.speed, taxiing.heading) == (15, 90)
    assert distance_km((taxiing.latitude, taxiing.longitude), AIRPORT) < 0.02
    assert set(parser.aircraft) == {'4840D6', '44CDC1'}


def test_signal_to_aircraft(monkeypatch):
    monkeypatch.setenv('SDR_RECEIVER_LAT', '50.8')
    monkeypatch.setenv('SDR_RECEIVER_LON', '4.6')
    decoder, parser = ADSBDecoder(), ADSBParser()
    iq = decoder.iq_from_bytes(sig.to_int8(sig.modulate(*flight(), 1200)))
    for line in asyncio.run(decoder.decode_iq(iq)):
        assert parser.parse_line(line)
    check_flight(parser)


class FakeHackRF:
    """Behaves like pyhackrf2.HackRF: returns floats, keeps int8 in buffer."""

    def __init__(self, data: bytes):
        self.data = data
        self.sample_rate = None

    def read_samples(self, num_samples):
        time.sleep(0.02)
        self.buffer = bytearray(self.data.ljust(2 * num_samples, b'\0')[:2 * num_samples])
        values = np.frombuffer(self.buffer, dtype=np.int8).astype(np.float64)
        return values.view(np.complex128) / 127.5 - (1 + 1j)


def test_through_the_gateway(monkeypatch):
    """HackRF -> gateway -> WebSocket -> decoder -> parser."""
    websockets = pytest.importorskip('websockets')
    import gateway_service
    from gateway_service import SDRGateway

    # Keep test events out of the activity log in data/sdr.db
    monkeypatch.setattr(gateway_service.db_logger, '_log_event', lambda *a, **k: False)
    monkeypatch.setenv('SDR_RECEIVER_LAT', '50.8')
    monkeypatch.setenv('SDR_RECEIVER_LON', '4.6')

    async def scenario():
        gateway = SDRGateway()
        device = FakeHackRF(sig.to_int8(sig.modulate(*flight(), 1200)))
        gateway.hackrf_backend.device = device
        gateway.hackrf_backend.connected = True
        decoder, parser = ADSBDecoder(), ADSBParser()

        async def on_decoded(lines):
            for line in lines:
                parser.parse_line(line)
            decoder.active = False

        async with websockets.serve(gateway.handler, '127.0.0.1', 0, max_size=None) as server:
            port = server.sockets[0].getsockname()[1]
            await asyncio.wait_for(decoder.run(f'ws://127.0.0.1:{port}', on_decoded), 20)
            gateway.streaming_active = False
            if gateway.streaming_task:
                await gateway.streaming_task
        assert device.sample_rate == 4_000_000
        return parser

    check_flight(asyncio.run(scenario()))
