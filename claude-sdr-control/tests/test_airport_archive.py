"""Other airports: the lists, working out a day, and doing that in the background."""

import json
import time
import zlib
from datetime import date, datetime, timedelta, timezone

import duckdb
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.claude_sdr.airport import SOURCE, AirportList
from src.claude_sdr.airport_archive import AirportArchive, days_between, parquet_of, store, work_out
from src.claude_sdr.airport_routes import create_routes_router
from test_airport_routes import factory  # noqa: F401 (fixture)

DAY = date(2026, 12, 30)
MIDNIGHT = datetime(2026, 12, 30, tzinfo=timezone.utc).timestamp()
LISTS = {
    SOURCE + 'airports.csv': b'''ident,type,name,latitude_deg,longitude_deg,elevation_ft,iso_country,municipality,icao_code,iata_code
EHAM,large_airport,Amsterdam Airport Schiphol,52.308601,4.76389,-11,NL,Amsterdam,EHAM,AMS
KDEN,large_airport,Denver International Airport,39.861698,-104.672997,5431,US,Denver,KDEN,DEN
XAMS,small_airport,Amsterdam Field,40,-74,100,US,New Amsterdam,,
NONE,small_airport,Without Runway,40,-74,100,US,Amsterdam,,
''',
    SOURCE + 'runways.csv': b'''airport_ident,closed,le_ident,le_latitude_deg,le_longitude_deg,he_ident,he_latitude_deg,he_longitude_deg
EHAM,0,18R,52.3627,4.71193,36L,52.3286,4.70884
EHAM,1,01,52.3,4.7,19,52.4,4.7
EHAM,0,H1,,,,,
KDEN,0,16R,39.8958,-104.6963,34L,39.8518,-104.6965
XAMS,0,09,40,-74.01,27,40,-73.99
'''}


@pytest.fixture
def airports(tmp_path):
    return AirportList(tmp_path / 'airports', LISTS.__getitem__)


def landing(airport, name, icao, start):
    """Points of an approach until on the runway."""
    runway = next(each for each in airport.runways if each.name == name)
    rows = []
    for i, along in enumerate([each / 2 for each in range(-60, 2)]):
        x, y = runway.x + along * runway.east, runway.y + along * runway.north
        rows.append((icao, start + i * 7, airport.lat + y / 111.195, airport.lon + x / airport.to_km(0, airport.lon + 1)[0],
                     None if along >= 0 else round(airport.elevation + 50 - along * 320), along >= 0, 150 if along >= 0 else 170,
                     round(runway.heading), 'KLM1', 1002.4))
    return rows


def write_day(folder, day, rows):
    path = parquet_of(folder, day)
    path.parent.mkdir(parents=True, exist_ok=True)
    db = duckdb.connect()
    db.execute('CREATE TABLE p (icao VARCHAR, t DOUBLE, lat FLOAT, lon FLOAT, altitude INT, on_ground BOOL, speed SMALLINT, '
               'track SMALLINT, callsign VARCHAR, qnh FLOAT)')
    db.executemany('INSERT INTO p VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)', rows)
    db.execute(f"COPY (SELECT * EXCLUDE t, to_timestamp(t) AS time FROM p ORDER BY icao, t) TO '{path.as_posix()}'")


def test_airport_list(airports):
    assert [each.code for each in airports.search('amsterdam')] == ['EHAM', 'XAMS']
    assert airports.search('ams')[0].code == airports.search('Schiphol')[0].code == 'EHAM'
    assert airports.search('eham')[0].describe()['runways'] == [
        {'names': ['18R', '36L'], 'ends': [(52.3627, 4.71193), (52.3286, 4.70884)]}]
    assert airports.search('EBBR')[0].code == 'EBBR' and not airports.search('zzz') and not airports.search('')
    assert airports.get('NONE') is None


@pytest.mark.parametrize('code, runway', [('EHAM', '18R'), ('EHAM', '36L'), ('KDEN', '16R')])
def test_work_out_a_day(airports, tmp_path, code, runway):
    airport = airports.get(code)
    rows = landing(airport, runway, '4840d6', MIDNIGHT + 3600)
    # Another one that only flies over
    rows += [('4ca001', MIDNIGHT + i * 10, airport.lat, airport.lon - 1 + i / 50, 36000, False, 450, 90, 'RYR1', 1013.2)
             for i in range(100)]
    write_day(tmp_path, DAY, rows)
    count, content = work_out(parquet_of(tmp_path, DAY), airport)
    data = json.loads(zlib.decompress(content))
    assert count == 1
    flight, = data['flights']
    assert (flight['icao'], flight['callsign'], flight['kind'], flight['runway']) == ('4840D6', 'KLM1', 'arrival', runway)
    assert data['pressure'] and data['pressure'][0][1] == 1002.4


def test_days_come_in_the_background(airports, tmp_path, factory):  # noqa: F811
    days = [DAY - timedelta(days=i) for i in range(5)]
    for day in days[:4]:
        parquet_of(tmp_path, day).parent.mkdir(parents=True, exist_ok=True)
        parquet_of(tmp_path, day).touch()
    runs = []

    def run(folder, code, chunk):
        runs.append(chunk)
        for day in chunk:
            if day == days[3]:
                raise RuntimeError('broken')
            store(factory, airports.get(code), day, 1, zlib.compress(json.dumps({'pressure': [], 'flights': [
                {'points': [[MIDNIGHT, 0, 0, 0, 1]]}] if day == DAY else []}).encode()))

    archive = AirportArchive(factory, airports, tmp_path, run)
    app = FastAPI()
    app.include_router(create_routes_router(factory, airports, archive))
    client = TestClient(app)
    period = {'airport': 'EHAM', 'since': MIDNIGHT - 4 * 86400, 'until': MIDNIGHT + 86400}
    first = client.get('/api/adsb/routes', params=period).json()
    assert first['pending'] == 4 and first['missing'] == ['2026-12-26'] and not first['flights']
    for _ in range(100):
        answer = client.get('/api/adsb/routes', params=period).json()
        if not answer['pending']:
            break
        time.sleep(0.02)
    assert runs == [days[:3], days[3:4]]                 # newest first, and a broken day only once
    assert len(answer['flights']) == 1 and answer['missing'] == ['2026-12-26', '2026-12-27']
    assert answer['airport']['code'] == 'EHAM'
    assert client.get('/api/adsb/airports', params={'search': 'den'}).json() == {'newest': '2026-12-30', 'airports': [
        {'code': 'KDEN', 'iata': 'DEN', 'name': 'Denver International Airport', 'city': 'Denver', 'country': 'US'}]}
    assert client.get('/api/adsb/routes', params={**period, 'airport': 'NONE'}).status_code == 404


def test_days_between():
    assert days_between(MIDNIGHT - 3600, MIDNIGHT + 1) == [date(2026, 12, 29), DAY]
    assert days_between(MIDNIGHT, MIDNIGHT + 86400) == [DAY]
