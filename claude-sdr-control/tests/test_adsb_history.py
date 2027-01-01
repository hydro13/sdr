"""Recording of flights, range, reception and alerts, and the API on top."""

import gzip
import json
import time

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

import adsb_signal as sig
from src.claude_sdr.adsb_api import create_adsb_router
from src.claude_sdr.adsb_history import ADSBHistory, distance_and_bearing
from src.claude_sdr.aircraft_registry import SOURCES, AircraftRegistry
from src.claude_sdr.database import Base, create_session_factory
from src.claude_sdr.decoders.adsb_decoder import ADSBDecoder
from src.claude_sdr.parsers.adsb import ADSBParser, Aircraft

AIRPORT = (50.9014, 4.4844)       # public reference point of Brussels Airport
START = 1_800_000_000.0


class Clock:
    now = START

    def __call__(self):
        return self.now


LISTS = {
    SOURCES['aircraft']: gzip.compress('\n'.join(
        ['4840D6;PH-BXA;B738;00;BOEING 737-800;;;', '4B8201;TC-1;F16;10;;;Miscode - X;', 'broken;line']
        + [f'{i:06X};R-{i};C172;00;CESSNA 172;;Club {i};' for i in range(1000)]).encode()),
    SOURCES['types']: gzip.compress(json.dumps({'B738': ['BOEING 737-800', 'L2J', 'M']}).encode()),
    SOURCES['operators']: json.dumps({'KLM': {'n': 'KLM Royal Dutch Airlines', 'c': '', 'r': ''}}).encode(),
}


@pytest.fixture
def registry(tmp_path):
    registry = AircraftRegistry(tmp_path / 'aircraft.db', fetch=LISTS.__getitem__)
    registry.update()
    return registry


@pytest.fixture
def make_history(tmp_path, registry):
    factory = create_session_factory(f"sqlite:///{tmp_path / 'test.db'}")
    Base.metadata.create_all(factory.kw['bind'])
    clock = Clock()

    def make(receiver=AIRPORT):
        history = ADSBHistory(factory, registry, receiver, clock)
        history.clock = clock
        return history
    yield make
    factory.kw['bind'].dispose()


def fly(history, aircraft, lat, lon, seconds=10, altitude=30000):
    """One more message from an aircraft, some time later."""
    history.clock.now += seconds
    aircraft.latitude, aircraft.longitude, aircraft.altitude = lat, lon, altitude
    aircraft.position_time = history.clock.now
    aircraft.frames_received += 1
    history.observe([aircraft], 0, 0, True)


def klm(**values):
    return Aircraft('4840D6', callsign='KLM123', speed=400, heading=90, **values)


# --- Flights -------------------------------------------------------------

def test_flight_is_stored_with_track_and_registry_data(make_history):
    history, aircraft = make_history(), klm()
    for i in range(10):
        fly(history, aircraft, 51, 4 + i / 10, seconds=30)
    history.flush()
    flight, = history.flights()
    assert (flight['callsign'], flight['registration'], flight['type']) == ('KLM123', 'PH-BXA', 'B738')
    assert flight['operator'] == 'KLM Royal Dutch Airlines'
    assert flight['end'] - flight['start'] == 270
    assert flight['distance_km'] == pytest.approx(63, abs=1)
    track = history.flight(flight['id'])['track']
    assert track[0][1:3] == [51, 4] and track[-1][1:3] == [51, 4.9]
    assert history.flight(999) is None


def test_gap_starts_a_new_flight_and_remembered_aircraft_do_not(make_history):
    history, aircraft = make_history(), klm()
    for _ in range(3):
        fly(history, aircraft, 51, 4)
    history.clock.now += 700
    history.observe([aircraft], 0, 0, True)          # parser still lists it
    history.observe([aircraft], 0, 0, True)
    assert history.active == {}
    history.flush()
    assert len(history.flights()) == 1
    for _ in range(3):
        fly(history, aircraft, 51, 4)
    history.flush()
    assert len(history.flights()) == 2
    assert history.flights()[0]['times_seen'] == 2


def test_flight_continues_after_a_restart(make_history):
    history, aircraft = make_history(), klm()
    for i in range(5):
        fly(history, aircraft, 51, 4 + i / 10, seconds=30)
    history.flush()
    history = make_history()
    assert len(history.trails()['4840D6']) == 5
    fly(history, klm(), 51, 4.5, seconds=30)
    history.flush()
    flight, = history.flights()
    assert flight['points'] == 6


def test_aircraft_without_position_after_a_restart(make_history):
    history, aircraft = make_history(), klm()
    for i in range(5):
        fly(history, aircraft, *AIRPORT, altitude=3000)
    history.flush()
    history = make_history()
    history.observe([klm(altitude=3000, frames_received=5)], 0, 0, True)
    assert history.active['4840D6'].messages > 5


def test_noise_is_not_stored(make_history):
    history = make_history()
    fly(history, klm(), 51, 4)
    history.flush()
    assert history.flights() == []


def test_failed_write_is_tried_again(make_history, monkeypatch):
    history, aircraft = make_history(), klm()
    for _ in range(3):
        fly(history, aircraft, 51, 4)
    with monkeypatch.context() as patch:
        patch.setattr(history, '_save_range', lambda *_: 1 / 0)
        with pytest.raises(ZeroDivisionError):
            history.flush()
    history.flush()
    assert len(history.flights()) == 1
    assert len(history.setups()[0]['sectors']) == 1


def test_search(make_history):
    history, aircraft = make_history(), klm()
    for _ in range(3):
        fly(history, aircraft, 51, 4)
    history.flush()
    for text in ('klm1', '4840', 'ph-b', '737', 'royal'):
        assert len(history.flights(text)) == 1, text
    assert history.flights('%') == [] and history.flights('BAW') == []


# --- Range and reception -------------------------------------------------

def test_range_per_setup(make_history):
    history, aircraft = make_history(), klm()
    fly(history, aircraft, 51.9014, 4.4844)          # north, 111 km
    fly(history, aircraft, 51.4014, 4.4844)          # closer: not the record
    history.flush()
    history.start_setup('Window open')
    fly(history, aircraft, 50.9014, 6.4844)          # east
    history.flush()
    new, old = history.setups()
    assert (new['name'], new['sectors'][0]['bearing']) == ('Window open', 85)
    assert old['sectors'][0]['bearing'] == 0
    assert old['max_km'] == pytest.approx(111.2, abs=0.2)


def test_moving_the_receiver_recalculates_the_range(make_history):
    history = make_history()
    fly(history, klm(), 51.9014, 4.4844)
    history.flush()
    history.set_receiver((52.9014, 4.4844))
    sector, = history.setups()[0]['sectors']
    assert (sector['bearing'], round(sector['distance_km'])) == (180, 111)


def test_no_range_without_receiver(make_history):
    history = make_history(receiver=None)
    fly(history, klm(), 51, 4)
    history.flush()
    assert history.setups()[0]['sectors'] == []


def test_reception_survives_a_decoder_restart(make_history):
    history = make_history()
    for messages in (100, 150, 20):                  # the first look is only a baseline
        history.observe([], messages, 0, True)
        history.clock.now += 1
    history.flush()
    setup, = history.setups()
    assert history.statistics(START, 3600)['messages'] == 70
    assert setup['messages_per_second'] == 35


def test_statistics(make_history):
    history, aircraft = make_history(), klm()
    for i in range(3):
        fly(history, aircraft, 51, 4 + i, seconds=300)
    history.flush()
    stats = history.statistics(START, 86400, 3600)
    assert (stats['aircraft'], stats['flights'], stats['total_aircraft']) == (1, 1, 1)
    assert stats['operators'] == [{'name': 'KLM Royal Dutch Airlines', 'aircraft': 1}]
    assert sum(bucket['aircraft'] for bucket in stats['buckets']) == 1
    assert (stats['buckets'][0]['start'] + 3600) % 86400 == 0
    assert stats['farthest']['icao'] == '4840D6'


def test_distance_and_bearing():
    distance, bearing = distance_and_bearing((0, 0), (0, -1))
    assert distance == pytest.approx(111.2, abs=0.1) and bearing == 270


# --- Alerts --------------------------------------------------------------

def kinds(history):
    return sorted(alert['kind'] for alert in history.alerts())


def test_alerts_are_given_once(make_history):
    history = make_history()
    history.set_favourite('4B8201', True)
    aircraft = Aircraft('4B8201', squawk='7700')
    for _ in range(5):
        fly(history, aircraft, *AIRPORT, altitude=1000)
    assert kinds(history) == ['emergency', 'favourite', 'military', 'nearby']
    history.flush()
    fly(make_history(), aircraft, *AIRPORT, altitude=1000)
    assert len(make_history().alerts()) == 4


def test_ordinary_traffic_gives_no_alerts(make_history):
    history = make_history()
    for altitude, aircraft in ((30000, klm()), (0, klm(on_ground=True))):
        for _ in range(4):
            fly(history, aircraft, *AIRPORT, altitude=altitude)
    assert kinds(history) == []


def test_alerts_can_be_switched_off(make_history):
    history = make_history()
    history.set_alert_settings({**history.alert_settings, 'military': False, 'nearby': False})
    history = make_history()
    for _ in range(4):
        fly(history, Aircraft('4B8201'), *AIRPORT, altitude=1000)
    assert kinds(history) == []


# --- Registry ------------------------------------------------------------

def test_registry(registry):
    assert registry.lookup('4840D6')['type_name'] == 'BOEING 737-800'
    assert registry.lookup('4840D6')['shape'] == 'L2J'
    assert registry.lookup('4B8201') == {'registration': 'TC-1', 'type': 'F16', 'type_name': None,
                                         'shape': None, 'owner': None, 'military': True}
    assert registry.lookup('FFFFFF')['registration'] is None
    assert registry.operator('KLM1', '4840D6') == 'KLM Royal Dutch Airlines'
    assert registry.operator('KLMAB', '000005') == 'Club 5'


def test_broken_download_keeps_the_old_registry(registry):
    registry._fetch = lambda url: gzip.compress(b'nothing')
    with pytest.raises(ValueError):
        registry.update()
    assert registry.lookup('4840D6')['registration'] == 'PH-BXA'
    assert not registry.status()['updating']


# --- API -----------------------------------------------------------------

@pytest.fixture
def client(make_history, registry, tmp_path, monkeypatch):
    for name in ('SDR_RECEIVER_LAT', 'SDR_RECEIVER_LON'):
        monkeypatch.setenv(name, '')                 # so that changes are undone
    app = FastAPI()
    decoder = ADSBDecoder()
    app.include_router(create_adsb_router(make_history(None), registry, lambda: decoder, tmp_path / '.env'))
    with TestClient(app) as client:
        client.decoder = decoder
        yield client


def test_receiver_position_is_stored_and_used(client, tmp_path):
    (tmp_path / '.env').write_text('SDR_WEB_PORT=5051\n')
    assert client.get('/api/adsb/config').json()['receiver'] is None
    assert client.post('/api/adsb/receiver', json={'lat': 50.9014, 'lon': 4.4844}).status_code == 200
    assert client.get('/api/adsb/config').json()['receiver'] == {'lat': 50.9014, 'lon': 4.4844}
    assert (tmp_path / '.env').read_text() == \
        'SDR_WEB_PORT=5051\nSDR_RECEIVER_LAT=50.9014\nSDR_RECEIVER_LON=4.4844\n'
    assert client.decoder.positions.receiver == AIRPORT
    assert client.post('/api/adsb/receiver', json={'lat': 91, 'lon': 0}).status_code == 422


def test_other_websites_are_refused(client):
    for path in ('config', 'setups', 'trails'):
        url = f'/api/adsb/{path}'
        assert client.get(url, headers={'Origin': 'http://evil.example'}).status_code == 403
        assert client.get(url, headers={'Origin': 'null'}).status_code == 403
        assert client.get(url, headers={'Origin': 'http://testserver'}).status_code == 200


def test_other_endpoints(client):
    assert client.post('/api/adsb/setups', json={'name': 'Attic'}).status_code == 200
    first = client.get('/api/adsb/setups').json()[0]
    assert first['name'] == 'Attic'
    assert client.post(f"/api/adsb/setups/{first['id']}", json={'name': 'Window'}).status_code == 200
    assert client.post('/api/adsb/setups/99', json={'name': 'x'}).status_code == 404
    assert client.post('/api/adsb/favourites/4840d6?on=true').status_code == 200
    assert client.post('/api/adsb/favourites/nonsense?on=true').status_code == 422
    assert client.get('/api/adsb/flights').json() == []
    assert client.get('/api/adsb/flights/1').status_code == 404
    assert client.get('/api/adsb/statistics', params={'since': START}).status_code == 200
    settings = client.get('/api/adsb/config').json()['alerts']
    assert client.post('/api/adsb/alerts/settings', json={**settings, 'nearby_km': 12}).status_code == 200
    assert client.get('/api/adsb/config').json()['alerts']['nearby_km'] == 12


# --- Decoder and parser --------------------------------------------------

def decode(message):
    return ADSBDecoder()._decode_message(message, 0.0)


def test_category_and_emergency():
    parser = ADSBParser()
    helicopter = f'{4:05b}{7:03b}' + sig_bits(sig.callsign('4840D6', 'KLM1023'))[8:]
    icao = parser.parse_line(decode(sig.frame('4840D6', helicopter)))
    assert (parser.aircraft[icao].callsign, parser.aircraft[icao].category) == ('KLM1023', 'A7')
    # Type 28, subtype 1, state 1: general emergency
    parser.parse_line(decode(sig.frame('4840D6', f'{28:05b}{1:03b}{1:03b}{squawk_bits("7700")}' + '0' * 32)))
    assert (parser.aircraft[icao].squawk, parser.aircraft[icao].emergency) == ('7700', 1)


def test_on_ground():
    parser = ADSBParser()
    icao = parser.parse_line(decode(sig.surface('4840D6', *AIRPORT, 0)))
    assert parser.aircraft[icao].on_ground
    parser.parse_line(decode(sig.airborne('4840D6', *AIRPORT, 1000, 0)))
    assert not parser.aircraft[icao].on_ground


def sig_bits(message):
    """The 56 data bits of a message."""
    return f'{int(message[8:22], 16):056b}'


def squawk_bits(code):
    a, b, c, d = ([int(digit) >> n & 1 for n in range(3)] for digit in code)
    return ''.join(map(str, (c[0], a[0], c[1], a[1], c[2], a[2], 0, b[0], d[0], b[1], d[1], b[2], d[2])))


def test_parser_forgets_old_aircraft():
    parser = ADSBParser()
    stamp = time.strftime('%Y%m%d%H%M%S')
    parser.parse_line(f'{stamp} 8D ICAO:4840D6 Alt:100')
    parser.parse_line('20200101000000 8D ICAO:4840D7 Alt:100')
    parser.forget_older_than(600)
    assert list(parser.aircraft) == ['4840D6']
