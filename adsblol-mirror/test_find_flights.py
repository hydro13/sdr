"""Flights in positions: on the ground, over an ocean, across midnight, and what is not known."""

from datetime import date, datetime, timedelta, timezone

import pyarrow as pa
import pyarrow.parquet as pq
import pytest

import find_flights as find
from convert_parquet import POSITIONS

DAY = date(2026, 12, 30)
AIRPORTS = find.Airports('ident,type,name,latitude_deg,longitude_deg,elevation_ft,icao_code,gps_code\n'
                         'EDDP,large_airport,Leipzig,51.4239,12.2364,470,EDDP,EDDP\n'
                         'XS01,small_airport,Field,51.45,12.30,400,,XS01\n'
                         'EBBR,large_airport,Brussels,50.9014,4.4844,184,EBBR,EBBR\n')


def point(icao, hours, lat, lon, altitude, callsign='BCS1', ground=False, speed=400):
    moment = datetime(2026, 12, 30, tzinfo=timezone.utc) + timedelta(hours=hours)
    return {'icao': icao, 'time': moment, 'lat': lat, 'lon': lon, 'altitude': None if ground else altitude,
            'on_ground': ground, 'speed': 10 if ground else speed, 'callsign': callsign}


def line(icao, start, hours, a, b, heights, steps=40):
    """A flight from a to b; heights are at the start, halfway and at the end."""
    points = []
    for i in range(steps + 1):
        part = i / steps
        height = (heights[0] + (heights[1] - heights[0]) * part * 2 if part < 0.5
                  else heights[1] + (heights[2] - heights[1]) * (part * 2 - 1))
        points.append(point(icao, start + hours * part, a[0] + (b[0] - a[0]) * part, a[1] + (b[1] - a[1]) * part, round(height)))
    return points


LEJ, BRU = (51.4239, 12.2364), (50.9014, 4.4844)


def table(points):
    return pa.Table.from_pylist(sorted(points, key=lambda each: (each['icao'], each['time'])), schema=POSITIONS)


def near(row, side):
    return AIRPORTS.near(row[f'{side}_lat'], row[f'{side}_lon'], row[f'{side}_altitude'], row[f'{side}_ground'])[0]


def test_ground_ends_a_flight():
    points = ([point('3c0001', 1, *LEJ, 0, ground=True)] + line('3c0001', 1.05, 1, LEJ, BRU, (800, 30000, 400))
              + [point('3c0001', 2.1, *BRU, 0, ground=True), point('3c0001', 4, *BRU, 0, ground=True)]
              + line('3c0001', 4.05, 1, BRU, LEJ, (700, 30000, 2500)))
    points += [point('3c0002', 1 + i / 100, 50, 5, 3000) for i in range(3)]        # too short
    rows = find.find_pieces(table(points)).to_pylist()
    assert [(near(row, 'start'), near(row, 'end')) for row in rows] == [('EDDP', 'EBBR'), ('EBBR', 'EDDP')]
    assert [(row['start_ground'], row['end_ground']) for row in rows] == [(True, True), (True, False)]
    assert rows[0]['max_altitude'] == 30000 and rows[0]['callsign'] == 'BCS1' and rows[0]['positions'] == 41


def test_ground_message_high_in_the_air():
    flight = line('3c0001', 1, 1, LEJ, BRU, (800, 38000, 400))
    flight.insert(20, point('3c0001', 1.49, 51.2, 8.3, 0, ground=True))
    row, = find.find_pieces(table(flight)).to_pylist()
    assert (near(row, 'start'), near(row, 'end')) == ('EDDP', 'EBBR') and not row['start_ground']


def test_gaps():
    ocean = line('a00001', 1, 1, (50, -10), (50, -20), (35000, 35000, 35000)) \
        + line('a00001', 6, 1, (45, -58), (42, -70), (35000, 35000, 35000))
    row, = find.find_pieces(table(ocean)).to_pylist()
    assert 3.9 * 3600 < row['longest_gap'] < 4.1 * 3600 and near(row, 'start') is None
    # It landed somewhere during this gap: too slow for a flight without a stop, and low before it
    stop = line('a00001', 1, 1, (50, -10), (50, -12), (35000, 20000, 6000)) \
        + line('a00001', 6, 1, (50, -14), (50, -20), (6000, 20000, 35000))
    assert find.find_pieces(table(stop)).num_rows == 2


def test_airport_is_not_made_up():
    assert AIRPORTS.near(51.43, 12.25, 1000, False)[0] == 'EDDP'       # not the small field close by
    assert AIRPORTS.near(51.449, 12.299, None, True)[0] == 'XS01'
    assert AIRPORTS.near(51.449, 12.299, 2000, False, 9000)[0] == 'XS01'
    assert AIRPORTS.near(51.449, 12.299, 2000, False, 35000)[0] == 'EDDP'
    only_small = find.Airports('ident,type,latitude_deg,longitude_deg,elevation_ft,icao_code,gps_code\n'
                               'XS01,small_airport,51.45,12.30,400,,XS01\n')
    assert only_small.near(51.449, 12.299, 2000, False, 35000)[0] is None
    assert only_small.near(51.449, 12.299, None, True, 35000)[0] == 'XS01'
    assert AIRPORTS.near(51.43, 12.25, 9000, False)[0] is None
    assert AIRPORTS.near(51.43, 12.25, None, False)[0] is None
    assert AIRPORTS.near(0, 179.99, 100, False)[0] is None


def test_across_midnight(tmp_path, monkeypatch):
    positions = tmp_path / 'parquet' / 'positions'
    positions.mkdir(parents=True)
    flight = line('3c0001', 23.5, 1.2, LEJ, BRU, (800, 30000, 400))
    for offset in (-1, 0, 1, 2):
        day = DAY + timedelta(days=offset)
        points = [each for each in flight if each['time'].date() == day]
        # Another one every day, so no file is empty
        points += line('3c0009', 24 * offset + 5, 1, LEJ, BRU, (800, 30000, 400))
        pq.write_table(table(points), positions / f'{day}.parquet', row_group_size=30)
    (tmp_path / 'parquet' / 'airports.csv').write_text('')
    monkeypatch.setattr(find, 'load_airports', lambda path: AIRPORTS)
    monkeypatch.setattr('sys.argv', ['find_flights.py', str(tmp_path)])
    find.main()

    def flights(offset):
        path = tmp_path / 'parquet' / 'flights' / f'{DAY + timedelta(days=offset)}.parquet'
        return [(row['icao'], row['departure'], row['arrival'], row['positions']) for row in pq.read_table(path).to_pylist()]
    assert flights(0) == [('3c0001', 'EDDP', 'EBBR', 41), ('3c0009', 'EDDP', 'EBBR', 41)]
    assert flights(1) == [('3c0009', 'EDDP', 'EBBR', 41)]
    with pytest.raises(FileNotFoundError):
        flights(2)                                  # the day after it is not there yet
