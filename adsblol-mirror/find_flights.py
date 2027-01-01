"""
Work out the flights in the Parquet files of convert_parquet.py.

    python find_flights.py E:/adsblol

Writes parquet/flights/2026-12-30.parquet: the flights that started that day
(UTC), also when they ended the next day. A day follows once the days before
and after it are there.

A flight starts and ends where the aircraft was last seen on the ground, or low
near an airport. Where nobody received it, the airport is null: it is not made
up. Airports: OurAirports (https://ourairports.com/data/), public domain.
"""

import argparse
import csv
import io
import sys
import time
import urllib.request
from datetime import date, timedelta
from pathlib import Path
from typing import List, Optional

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

from convert_parquet import go_second
from mirror_adsblol import HEADERS, log

AIRPORTS_URL = 'https://davidmegginson.github.io/ourairports-data/airports.csv'
GAP = 600                   # s without positions after which a flight may have ended
LONGEST_GAP = 14 * 3600     # s, over an ocean or a desert
CRUISE = 8000               # ft; above this on both sides of a gap it was still flying
SPEEDS = (150, 700)         # kt between both sides of such a gap
FAST = 180                  # kt; "on the ground" at this speed is a wrong message
TOO_HIGH = 15000            # ft; and so it is just before or after this altitude
SHORTEST = 180              # s; shorter is a hop, a test or a mistake
LOW = 5000                  # ft above an airport
NEAR = 20                   # km from an airport
SMALL_FARTHER = 3           # a small airfield must be this much closer than a large airport
HIGH = 20000                # ft; what flies this high rarely uses a small airfield
KM = 111.195

PIECES = pa.schema([
    ('icao', pa.string()), ('callsign', pa.string()),
    ('start', pa.timestamp('ms', 'UTC')), ('end', pa.timestamp('ms', 'UTC')),
    ('start_lat', pa.float32()), ('start_lon', pa.float32()), ('start_altitude', pa.int32()), ('start_ground', pa.bool_()),
    ('end_lat', pa.float32()), ('end_lon', pa.float32()), ('end_altitude', pa.int32()), ('end_ground', pa.bool_()),
    ('max_altitude', pa.int32()), ('positions', pa.int32()), ('longest_gap', pa.int32()),
])
FLIGHTS = pa.schema([
    ('icao', pa.string()), ('callsign', pa.string()),
    ('departure', pa.string()), ('departure_km', pa.float32()), ('departure_ground', pa.bool_()),
    ('arrival', pa.string()), ('arrival_km', pa.float32()), ('arrival_ground', pa.bool_()),
    *list(PIECES)[2:7], *list(PIECES)[8:11], *list(PIECES)[12:],
])


def column(table: pa.Table, name: str, missing=None) -> np.ndarray:
    values = table[name].combine_chunks()
    return (values if missing is None else values.fill_null(missing)).to_numpy(zero_copy_only=False)


def distance_km(lat1, lon1, lat2, lon2):
    """Great circle distance, for arrays too."""
    lat1, lon1, lat2, lon2 = (np.radians(np.asarray(each, dtype=float)) for each in (lat1, lon1, lat2, lon2))
    half = np.sin((lat2 - lat1) / 2) ** 2 + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2
    return 2 * 6371 * np.arcsin(np.minimum(1, np.sqrt(half)))


def still_flying(seconds, km, altitude_before, altitude_after):
    """Whether both sides of a gap belong to the same flight."""
    with np.errstate(divide='ignore', invalid='ignore'):
        knots = km / 1.852 / (seconds / 3600)
    return ((seconds <= LONGEST_GAP) & (knots >= SPEEDS[0]) & (knots <= SPEEDS[1])
            & (altitude_before >= CRUISE) & (altitude_after >= CRUISE))


def find_pieces(table: pa.Table) -> pa.Table:
    """Flights within one day, of whole aircraft sorted by time."""
    icao = table['icao'].combine_chunks().dictionary_encode()
    number = icao.indices.to_numpy()
    moment = table['time'].combine_chunks().cast(pa.int64()).to_numpy() / 1000
    lat, lon = column(table, 'lat').astype(float), column(table, 'lon').astype(float)
    barometric, geometric = column(table, 'altitude', -99999), column(table, 'altitude_geom', -99999)
    altitude = np.where(barometric > -99999, barometric, geometric)
    ground = column(table, 'on_ground', False) & (column(table, 'speed', 0) < FAST)

    same = number[1:] == number[:-1]
    seconds = np.where(same, moment[1:] - moment[:-1], 0)
    change = np.flatnonzero(same & (seconds <= GAP) & (ground[1:] != ground[:-1]))
    wrong = change[np.where(ground[change], altitude[change + 1], altitude[change]) > TOO_HIGH]
    if len(wrong):
        # The whole stretch on the ground that touches such a change
        edges = np.flatnonzero(~same | (ground[1:] != ground[:-1])) + 1
        runs = np.searchsorted(edges, np.where(ground[wrong], wrong, wrong + 1), side='right')
        bounds = np.concatenate([[0], edges, [len(number)]])
        ground = ground.copy()
        for run in np.unique(runs):
            ground[bounds[run]:bounds[run + 1]] = False

    gap = np.flatnonzero(same & (seconds > GAP))
    flying = still_flying(seconds[gap], distance_km(lat[gap], lon[gap], lat[gap + 1], lon[gap + 1]),
                          altitude[gap], altitude[gap + 1])
    split = ~same
    split[gap[~flying]] = True

    # Runs of positions in the air
    changes = np.flatnonzero(split | (ground[1:] != ground[:-1])) + 1
    first = np.concatenate([[0], changes])
    last = np.concatenate([changes, [len(number)]]) - 1
    keep = ~ground[first] & (moment[last] - moment[first] >= SHORTEST)
    runs = np.flatnonzero(keep)
    first, last = first[runs], last[runs]
    if not len(first):
        return PIECES.empty_table()

    # The ground just before and after, when it was received
    before, after = np.maximum(first - 1, 0), np.minimum(last + 1, len(number) - 1)
    from_ground = (number[before] == number[first]) & ground[before] & (moment[first] - moment[before] <= GAP)
    to_ground = (number[after] == number[last]) & ground[after] & (moment[after] - moment[last] <= GAP)
    begin, finish = np.where(from_ground, before, first), np.where(to_ground, after, last)

    gaps = np.concatenate([[0], np.where(same, seconds, 0)])
    callsigns = table['callsign'].combine_chunks()
    middle = callsigns.take(pa.array((first + last) // 2))
    final = callsigns.take(pa.array(last))

    def known(values, at):
        return pa.array(values[at], pa.int32(), mask=values[at] == -99999)

    highest = np.maximum.reduceat(altitude, np.column_stack([first, last + 1]).ravel()[:-1])[::2]
    # A gap counts for the run in which it ends, so leave out the first position
    longest = np.maximum.reduceat(gaps, np.column_stack([np.minimum(first + 1, last), last + 1]).ravel()[:-1])[::2]
    stamp = pa.timestamp('ms', 'UTC')
    return pa.table([
        icao.dictionary.take(pa.array(number[first])),
        pa.array([a or b for a, b in zip(middle.to_pylist(), final.to_pylist())], pa.string()),
        pa.array((moment[begin] * 1000).astype(np.int64)).cast(stamp),
        pa.array((moment[finish] * 1000).astype(np.int64)).cast(stamp),
        pa.array(lat[begin].astype(np.float32)), pa.array(lon[begin].astype(np.float32)),
        known(altitude, first), pa.array(from_ground),
        pa.array(lat[finish].astype(np.float32)), pa.array(lon[finish].astype(np.float32)),
        known(altitude, last), pa.array(to_ground),
        pa.array(highest, pa.int32(), mask=highest == -99999), pa.array(last - first + 1, pa.int32()),
        pa.array(longest.astype(np.int32)),
    ], schema=PIECES)


def pieces_of_day(path: Path) -> pa.Table:
    """Reads some row groups at a time, but never half an aircraft."""
    wanted = ['icao', 'time', 'lat', 'lon', 'altitude', 'altitude_geom', 'on_ground', 'speed', 'callsign']
    found, rest = [], None
    with pq.ParquetFile(path) as file:
        groups = range(file.num_row_groups)
        for start in range(0, len(groups), 15):
            table = file.read_row_groups(list(groups[start:start + 15]), columns=wanted).select(wanted)
            if rest is not None:
                table = pa.concat_tables([rest, table])
            icao = table['icao']
            final = icao[len(icao) - 1].as_py()
            cut = len(icao)
            if start + 15 < len(groups):
                number = icao.combine_chunks().dictionary_encode().indices.to_numpy()
                cut = int(np.flatnonzero(number != number[-1])[-1]) + 1 if (number != number[-1]).any() else 0
            rest = table.slice(cut) if cut < len(icao) else None
            if cut:
                found.append(find_pieces(table.slice(0, cut)))
            del table, final
    return pa.concat_tables(found) if found else PIECES.empty_table()


class Airports:
    def __init__(self, text: str):
        rows = [row for row in csv.DictReader(io.StringIO(text))
                if row['type'] in ('large_airport', 'medium_airport', 'small_airport', 'seaplane_base')]
        self.codes = [row['icao_code'] or row['gps_code'] or row['ident'] for row in rows]
        self.lat = np.array([float(row['latitude_deg']) for row in rows])
        self.lon = np.array([float(row['longitude_deg']) for row in rows])
        self.elevation = np.array([float(row['elevation_ft'] or 0) for row in rows])
        self.weight = np.array([1 if row['type'][:5] in ('large', 'mediu') else SMALL_FARTHER for row in rows])
        self.cells = {}
        for i, (lat, lon) in enumerate(zip(self.lat, self.lon)):
            self.cells.setdefault((int(lat // 1), int(lon // 1)), []).append(i)

    def near(self, lat: float, lon: float, altitude: Optional[int], ground: bool, max_altitude: Optional[int] = None):
        """
        (code, km) of the airport where a flight started or ended, or (None, None).
        max_altitude is that of the whole flight.
        """
        if not ground and altitude is None:
            return None, None
        row, place = int(lat // 1), int(lon // 1)
        # A degree of longitude is short near the poles
        reach = min(int(NEAR / (KM * max(np.cos(np.radians(lat)), 0.02))) + 1, 12)
        candidates = [i for r in (row - 1, row, row + 1) for c in range(place - reach, place + reach + 1)
                      for i in self.cells.get((r, (c + 180) % 360 - 180), ())]
        if not candidates:
            return None, None
        candidates = np.array(candidates)
        km = distance_km(lat, lon, self.lat[candidates], self.lon[candidates])
        reach = NEAR if not ground else 8
        weight = self.weight[candidates]
        if (max_altitude or 0) >= HIGH and (not ground or (km[weight == 1] <= reach).any()):
            weight = np.where(weight == 1, 1, 1e6)
        best = int(np.argmin(km * weight))
        airport = candidates[best]
        if km[best] > reach or weight[best] == 1e6 and not ground or (not ground and altitude - self.elevation[airport] > LOW):
            return None, None
        return self.codes[airport], float(km[best])


def join_days(pieces: dict, day: date) -> List[dict]:
    """Flights that started on a day; pieces has lists of the day before, the day and the days after, per date."""
    def continues(a: dict, b: dict) -> bool:
        if a['end_ground'] or b['start_ground']:
            return False
        seconds = (b['start'] - a['end']).total_seconds()
        if seconds <= GAP:
            return True
        km = distance_km(a['end_lat'], a['end_lon'], b['start_lat'], b['start_lon'])
        return bool(still_flying(np.float64(seconds), km, a['end_altitude'] or 0, b['start_altitude'] or 0))

    def edge(rows: List[dict], final: bool) -> dict:
        """The first or last flight of each aircraft."""
        result = {}
        for row in rows:
            if final or row['icao'] not in result:
                result[row['icao']] = row
        return result

    before = edge(pieces.get(day - timedelta(days=1), []), True)
    opening = edge(pieces[day], False)
    flights = [row for row in pieces[day]
               if not (row is opening[row['icao']] and row['icao'] in before and continues(before[row['icao']], row))]
    closing = edge(pieces[day], True)
    following = [edge(pieces.get(day + timedelta(days=n), []), False) for n in (1, 2)]
    result = []
    for row in flights:
        flight = dict(row)
        if row is closing[row['icao']]:
            for next_pieces in following:
                more = next_pieces.get(row['icao'])
                if more is None or not continues(flight, more):
                    break
                pause = int((more['start'] - flight['end']).total_seconds())
                flight.update({name: more[name] for name in more if name.startswith('end')})
                flight['callsign'] = flight['callsign'] or more['callsign']
                flight['positions'] += more['positions']
                flight['longest_gap'] = max(flight['longest_gap'], more['longest_gap'], pause)
                heights = [each for each in (flight['max_altitude'], more['max_altitude']) if each is not None]
                flight['max_altitude'] = max(heights, default=None)
        result.append(flight)
    return result


def write(table: pa.Table, path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_suffix('.part')
    pq.write_table(table, part, compression='zstd')
    part.replace(path)


def load_airports(path: Path) -> Airports:
    if not path.exists():
        with urllib.request.urlopen(urllib.request.Request(AIRPORTS_URL, headers=HEADERS), timeout=60) as response:
            path.write_bytes(response.read())
    return Airports(path.read_text(encoding='utf-8'))


def main():
    parser = argparse.ArgumentParser(description='Work out the flights in the Parquet files.')
    parser.add_argument('source', type=Path, help='folder of mirror_adsblol.py')
    parser.add_argument('--log', help='write to the end of this file instead of the screen')
    options = parser.parse_args()
    if options.log:
        sys.stdout = sys.stderr = open(options.log, 'a', encoding='utf-8')
    folder = options.source / 'parquet'
    if not folder.is_dir():
        sys.exit(f'{folder} does not exist. Is the disk connected?')
    go_second()
    airports = load_airports(folder / 'airports.csv')

    def days(kind: str) -> set:
        return {date.fromisoformat(path.stem) for path in (folder / kind).glob('*.parquet')}

    for day in sorted(days('positions') - days('pieces'), reverse=True):
        began = time.monotonic()
        pieces = pieces_of_day(folder / 'positions' / f'{day}.parquet')
        write(pieces, folder / 'pieces' / f'{day}.parquet')
        log(f'{day}: {pieces.num_rows} pieces of flights in {time.monotonic() - began:.0f} s')

    ready, one = days('pieces'), timedelta(days=1)
    for day in sorted(ready - days('flights'), reverse=True):
        if not {day - one, day + one} <= ready:
            continue
        pieces = {each: pq.read_table(folder / 'pieces' / f'{each}.parquet').to_pylist()
                  for each in (day - one, day, day + one, day + 2 * one) if each in ready}
        flights = join_days(pieces, day)
        for flight in flights:
            for name, side in (('departure', 'start'), ('arrival', 'end')):
                flight[name], flight[f'{name}_km'] = airports.near(
                    flight[f'{side}_lat'], flight[f'{side}_lon'], flight[f'{side}_altitude'], flight[f'{side}_ground'],
                    flight['max_altitude'])
                flight[f'{name}_ground'] = flight[f'{side}_ground']
        write(pa.Table.from_pylist(flights, schema=FLIGHTS), folder / 'flights' / f'{day}.parquet')
        complete = sum(1 for flight in flights if flight['departure'] and flight['arrival'])
        log(f'{day}: {len(flights)} flights, {complete} from airport to airport')


if __name__ == '__main__':
    main()
