"""Kind, runway and holding patterns of flights, and recording what others receive."""

import json
import math

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.claude_sdr.adsb_history import to_datetime
from src.claude_sdr.airport import BRUSSELS, KM_PER_DEGREE
from src.claude_sdr.airport_routes import (
    AirportRoutes, NetworkRecorder, classify, create_routes_router,
    find_holds, merge, simplify)
from src.claude_sdr.database import (
    ADSBNetworkTrack, ADSBPressure, ADSBTrack, Base, create_session_factory)

START = 1_800_000_000.0
AIRPORT = (BRUSSELS.lat, BRUSSELS.lon)
EAST = KM_PER_DEGREE * math.cos(math.radians(BRUSSELS.lat))
RUNWAYS = BRUSSELS.runways


def point(time, x, y, altitude, heading, speed=180):
    return [time, AIRPORT[0] + y / KM_PER_DEGREE, AIRPORT[1] + x / EAST, altitude, speed, heading % 360]


def fly(x, y, heading, altitude, legs, start=START, step=5, kmps=0.1):
    """Legs are (seconds, degrees per second, feet per second)."""
    points, time = [], start
    for seconds, turn, climb in legs:
        for _ in range(0, seconds, step):
            points.append(point(time, x, y, round(altitude), heading))
            x += math.sin(math.radians(heading)) * kmps * step
            y += math.cos(math.radians(heading)) * kmps * step
            heading, altitude, time = heading + turn * step, altitude + climb * step, time + step
    return points


def approach(name, start=START, until_km=3):
    runway = next(each for each in RUNWAYS if each.name == name)
    points = []
    for i, along in enumerate(range(-20, -until_km + 1)):
        points.append(point(start + i * 12, runway.x + along * runway.east, runway.y + along * runway.north,
                            300 - along * 170, runway.heading))
    return points


@pytest.fixture
def factory(tmp_path):
    factory = create_session_factory(f"sqlite:///{tmp_path / 'test.db'}")
    Base.metadata.create_all(factory.kw['bind'])
    yield factory
    factory.kw['bind'].dispose()


@pytest.mark.parametrize('name', ['01', '19', '07L', '07R', '25L', '25R'])
def test_landing_runway(name):
    assert classify(approach(name)) == ('arrival', name)


def test_arrival_that_disappears_before_the_runway_is_known():
    assert classify(fly(-30, 5, 90, 7000, [(150, 0, -12)])) == ('arrival', None)


def test_departures():
    runway = next(each for each in RUNWAYS if each.name == '25R')
    low = fly(runway.x + 3 * runway.east, runway.y + 3 * runway.north, runway.heading, 800, [(120, 0, 30)])
    assert classify(low) == ('departure', '25R')
    # Heard for the first time when it already flies somewhere else
    assert classify(fly(4, -8, 145, 5500, [(60, 0, 30)])) == ('departure', None)


def test_other_traffic_is_left_out():
    assert classify(fly(-60, 2, 90, 36000, [(900, 0, 0)])) == (None, None)
    slow = [[*each[:4], 90, each[5]] for each in approach('25R')]
    assert classify(slow) == (None, None)


def test_holding_pattern():
    lap = [(60, 0, 0), (60, 3, 0), (60, 0, 0), (60, 3, 0)]
    holds = find_holds(fly(-40, -40, 50, 9000, lap * 3 + [(60, 0, 0)]))
    assert len(holds) == 1 and holds[0][2] == 3
    # Turning to the runway is no circle, and neither is a circle in a steep descent
    assert not find_holds(fly(-40, 0, 50, 9000, [(60, 0, 0), (80, 3, 0), (60, 0, 0), (30, -3, 0)]))
    assert not find_holds(fly(-40, 0, 50, 15000, [(150, 3, -30)]))
    # Nor is a light aircraft that flies circles for fun
    assert not find_holds([[*each[:4], 70, each[5]] for each in fly(-40, -40, 50, 9000, lap)])
    # Nor is anything that was not received
    track = fly(-40, -40, 50, 9000, lap)
    assert not find_holds(track[:20] + track[32:])


def test_merge_only_fills_gaps():
    own = [point(START + t, 0, 0, 1000, 0) for t in (0, 10, 20, 200, 210)]
    other = [point(START + t, 1, 0, 1000, 0) for t in range(-5, 300, 5)]
    times = [each[0] - START for each in merge(own, other) if each not in own]
    assert -5 in times and 25 in times and 195 in times and 295 in times
    assert not [t for t in times if 0 <= t <= 20 or 200 <= t <= 210]


def test_simplify_keeps_turns_and_hides_no_gap():
    track = fly(-40, -40, 50, 9000, [(200, 0, 0), (60, 3, 0), (100, 0, 0)], step=2)
    short = simplify(track)
    assert short[0] == track[0] and short[-1] == track[-1] and len(short) < len(track) / 3
    assert max(b[0] - a[0] for a, b in zip(short, short[1:])) <= 32
    assert len(find_holds(simplify(fly(-40, -40, 50, 9000, [(60, 0, 0), (60, 3, 0)] * 4, step=2)))) == 1
    gap = simplify(track[:20] + track[60:])
    assert track[19] in gap and track[60] in gap


def add_own(factory, points):
    with factory() as db:
        db.add(ADSBTrack(icao='4840D6', callsign='KLM1', start_time=to_datetime(points[0][0]),
                         end_time=to_datetime(points[-1][0]), duration_minutes=1,
                         waypoint_count=len(points), waypoints=json.dumps(points)))
        db.commit()


class Network:
    def __init__(self, factory):
        self.now = START
        self.recorder = NetworkRecorder(None, factory, lambda: self.now)

    def show(self, track, qnh=990.0):
        for time, lat, lon, altitude, speed, heading in track:
            self.now = time + 1
            self.recorder.observe([{
                'icao': '4840D6', 'callsign': 'KLM1', 'latitude': lat, 'longitude': lon, 'position_age': 1.0,
                'altitude': altitude, 'speed': speed, 'heading': heading, 'on_ground': altitude is None,
                'qnh': qnh}])


def test_others_complete_own_reception(factory):
    track = approach('19', until_km=1)
    add_own(factory, track[5:12])
    network = Network(factory)
    network.show(track + [[track[-1][0] + 12, *AIRPORT, None, 20, 194]])
    network.recorder.flush()
    assert not network.recorder.active            # it is on the ground

    airport = AirportRoutes(factory)
    answer = json.loads(airport.routes(START - 10, START + 1000))
    flight, = answer['flights']
    assert (flight['kind'], flight['runway'], flight['id']) == ('arrival', '19', 1)
    assert {each[4] for each in flight['points']} == {0, 1} and flight['points'][-1][4] == 1
    assert answer['pressure'][0][1] == 990.0

    own, = json.loads(airport.routes(START - 10, START + 1000, own_only=True))['flights']
    assert len(own['points']) == 7 and not any(each[4] for each in own['points'])
    assert not json.loads(airport.routes(START + 5000, START + 6000))['flights']


def test_recording_continues_after_a_restart(factory):
    track = approach('25L')
    first = Network(factory)
    first.show(track[:-3])
    first.recorder.flush()
    second = Network(factory)
    second.now = first.now
    second.recorder = NetworkRecorder(None, factory, lambda: second.now)
    second.show(track[-3:])
    second.recorder.flush()
    with factory() as db:
        row, = db.query(ADSBNetworkTrack).all()
        assert row.end_time == track[-1][0] and row.source == 'adsb.fi'
        assert db.query(ADSBTrack).count() == 0   # own history stays clean
        assert db.query(ADSBPressure).count() >= 1


def test_passing_flights_are_not_stored(factory):
    network = Network(factory)
    network.show(fly(-60, 2, 90, 36000, [(900, 0, 0)]))
    network.recorder.flush()
    with factory() as db:
        assert db.query(ADSBNetworkTrack).count() == 0


def test_api(factory):
    app = FastAPI()
    app.include_router(create_routes_router(factory))
    client = TestClient(app)
    answer = client.get('/api/adsb/routes', params={'since': START, 'until': START + 86400})
    assert answer.status_code == 200 and answer.json()['flights'] == []
    assert client.get('/api/adsb/routes', params={'since': 0, 'until': START}).status_code == 422
    assert client.get('/api/adsb/routes', params={'since': START, 'until': START + 1},
                      headers={'origin': 'http://evil.example'}).status_code == 403
