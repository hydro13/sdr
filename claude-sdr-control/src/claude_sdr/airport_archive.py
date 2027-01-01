"""
Routes around any airport, from an own copy of the worldwide adsb.lol archive
that adsblol-mirror/convert_parquet.py made searchable.

A day of an airport is worked out the first time somebody looks at it, and then
kept in the database. That happens in a program of its own at low priority,
because the web server also receives:

    python -m src.claude_sdr.airport_archive FOLDER EHAM 2026-12-29 2026-12-30
"""

import json
import logging
import os
import subprocess
import sys
import threading
import zlib
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Dict, Iterator, List, Optional, Tuple

from .adsb_history import FLIGHT_GAP
from .airport import Airport, AirportList
from .airport_routes import MAX_GAP, RADIUS_KM, Pressure, classify, find_holds, flight_json, simplify
from .database import ADSBAirportDay

logger = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parent.parent.parent
CHUNK = 3                    # days per run of the program, so results come in steadily
NEAR_KM = 8                  # others also receive near the ground, so a flight must really end here
BOX_MARGIN = 1.02


def day_start(day: date) -> float:
    return datetime(day.year, day.month, day.day, tzinfo=timezone.utc).timestamp()


def days_between(since: float, until: float) -> List[date]:
    """Days (UTC) that have a part of the period."""
    first = datetime.fromtimestamp(since, timezone.utc).date()
    last = datetime.fromtimestamp(until - 1, timezone.utc).date()
    return [first + timedelta(days=i) for i in range((last - first).days + 1)]


def parquet_of(folder: Path, day: date) -> Path:
    return folder / 'parquet' / 'positions' / f'{day}.parquet'


# --- The program that works out days -----------------------------------------

def read_tracks(path: Path, airport: Airport, pressure: Pressure) -> Iterator[Tuple[str, Optional[str], List[list]]]:
    """ICAO address, callsign and points of each flight within RADIUS_KM."""
    import duckdb
    lat_margin = RADIUS_KM * BOX_MARGIN / 111.195
    lon_margin = lat_margin / max(0.05, abs(airport.to_km(airport.lat, airport.lon + 1)[0]) / 111.195)
    db = duckdb.connect()
    db.execute('SET threads = 2')
    # Only aircraft that were low near the airport; the others fly over
    rows = db.execute("""
        WITH box AS (
            SELECT icao, epoch_ms(time) / 1000.0 AS t, lat::DOUBLE AS lat, lon::DOUBLE AS lon, altitude, speed, track,
                   on_ground AND coalesce(speed, 0) < 180 AS ground, callsign, qnh
            FROM read_parquet($file)
            WHERE lat BETWEEN $south AND $north
              AND ((lon + 540 - $lon) % 360) - 180 BETWEEN -$margin AND $margin)
        SELECT * FROM box WHERE icao IN (
            SELECT icao FROM box WHERE (ground OR altitude < $low)
              AND abs(lat - $lat) < 0.25 AND abs(((lon + 540 - $lon) % 360) - 180) < $near)
        ORDER BY icao, t""", {
        'file': str(path), 'south': airport.lat - lat_margin, 'north': airport.lat + lat_margin,
        'lat': airport.lat, 'lon': airport.lon, 'margin': lon_margin, 'near': 0.25 * lon_margin / lat_margin,
        'low': airport.elevation + 7000})
    current, callsign, points = None, None, []
    while batch := rows.fetchmany(50000):
        for icao, moment, lat, lon, altitude, speed, track, ground, name, qnh in batch:
            if points and (icao != current or ground or moment - points[-1][0] > FLIGHT_GAP):
                yield current, callsign, points
                callsign, points = None, []
            current = icao
            distance = airport.distance(lat, lon)
            if ground or distance > RADIUS_KM:
                continue
            callsign = name or callsign
            if distance <= 50 and altitude is not None:
                pressure.add(moment, altitude - airport.elevation, qnh)
            points.append([round(moment, 1), round(lat, 5), round(lon, 5), altitude, speed, track])
    if points:
        yield current, callsign, points


def work_out(path: Path, airport: Airport) -> Tuple[int, bytes]:
    """Number of flights, and what the page needs of them, packed."""
    pressure, flights = Pressure(), []
    for icao, callsign, points in read_tracks(path, airport, pressure):
        kind, runway = classify(points, airport, NEAR_KM)
        if kind:
            holds = find_holds(points, airport)
            flights.append(flight_json(None, icao.upper(), callsign, kind, runway, holds,
                                       [[*point, 1] for point in simplify(points, airport)]))
    content = f'{{"pressure":{json.dumps(pressure.values())},"flights":[{",".join(flights)}]}}'
    return len(flights), zlib.compress(content.encode())


def store(session_factory, airport: Airport, day: date, count: int, content: bytes):
    with session_factory() as db:
        db.merge(ADSBAirportDay(airport=airport.code, day=day.isoformat(), flights=count, content=content))
        db.commit()


def main():
    from .database import create_session_factory
    folder, code, *days = sys.argv[1:]
    airport = AirportList(ROOT / 'data' / 'airports').get(code)
    session_factory = create_session_factory()
    for day in map(date.fromisoformat, days):
        count, content = work_out(parquet_of(Path(folder), day), airport)
        store(session_factory, airport, day, count, content)
        print(f'{code} {day}: {count} flights, {len(content) // 1000} kB', flush=True)


# --- The side of the web server ----------------------------------------------

def run_program(folder: Path, code: str, days: List[date]):
    command = [sys.executable, '-m', 'src.claude_sdr.airport_archive', str(folder), code, *map(str, days)]
    flags = (subprocess.CREATE_NO_WINDOW | subprocess.BELOW_NORMAL_PRIORITY_CLASS) if os.name == 'nt' else 0
    result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=900, creationflags=flags)
    if result.returncode:
        raise RuntimeError(result.stderr[-500:])


class AirportArchive:
    """Routes of airports per day; days that are not there yet are worked out in the background."""

    def __init__(self, session_factory, airports: AirportList, folder: Optional[Path], run=run_program):
        self.session_factory = session_factory
        self.airports = airports
        self.folder = folder
        self._run = run
        self._lock = threading.Lock()
        self._wanted: List[Tuple[str, date]] = []
        self._failed: Dict[Tuple[str, date], str] = {}
        self._thread: Optional[threading.Thread] = None

    def newest(self) -> Optional[str]:
        """The last day in the archive."""
        files = (self.folder / 'parquet' / 'positions').glob('*.parquet') if self.folder else ()
        return max((path.stem for path in files), default=None)

    def routes(self, airport: Airport, since: float, until: float) -> str:
        days = days_between(since, until)
        names = [day.isoformat() for day in days]
        with self.session_factory() as db:
            stored = {row.day: row.content for row in db.query(ADSBAirportDay).filter(
                ADSBAirportDay.airport == airport.code, ADSBAirportDay.day.in_(names))}
        missing = [day for day in days if day.isoformat() not in stored]
        available = [day for day in missing if self.folder and parquet_of(self.folder, day).exists()
                     and (airport.code, day) not in self._failed]
        self._want(airport.code, available)
        parts = [json.loads(zlib.decompress(stored[name])) for name in names if name in stored]
        today = datetime.now(timezone.utc).date()
        return json.dumps({
            'airport': airport.describe(), 'max_gap': MAX_GAP,
            'pressure': [value for part in parts for value in part['pressure']],
            'pending': len(available),
            'missing': [str(day) for day in missing if day not in available and day <= today],
            'flights': [flight for part in parts for flight in part['flights']
                        if flight['points'][-1][0] >= since and flight['points'][0][0] < until],
        }, separators=(',', ':'))

    def _want(self, code: str, days: List[date]):
        """What was asked last goes first, newest day first."""
        with self._lock:
            wanted = [(code, day) for day in sorted(days, reverse=True)]
            # Somebody who looks at another airport now is no longer waiting for the previous one
            self._wanted = wanted or [each for each in self._wanted if each[0] != code]
            if self._wanted and not (self._thread and self._thread.is_alive()):
                self._thread = threading.Thread(target=self._work, name='airport archive', daemon=True)
                self._thread.start()

    def _work(self):
        while True:
            with self._lock:
                if not self._wanted:
                    self._thread = None
                    return
                code = self._wanted[0][0]
                days = [day for each, day in self._wanted if each == code][:CHUNK]
            try:
                self._run(self.folder, code, days)
            except Exception as e:
                logger.error(f'[airport archive] {code} {days}: {e}')
                with self._lock:
                    self._failed.update({(code, day): str(e) for day in days})
            with self._lock:
                self._wanted = [each for each in self._wanted if each[0] != code or each[1] not in days]


if __name__ == '__main__':
    main()
