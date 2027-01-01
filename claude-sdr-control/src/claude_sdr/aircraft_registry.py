"""
Aircraft registry: type, registration and airline for an ICAO address.

ADS-B messages do not contain these. They come from the tar1090-db lists,
which build on the Mictronics aircraft database (Open Data Commons Attribution
License). update() downloads them once into a local SQLite file, so that no
lookups of received aircraft leave this computer.
"""

import csv
import gzip
import io
import json
import logging
import re
import sqlite3
import threading
import time
import urllib.request
from contextlib import closing
from pathlib import Path
from typing import Callable, Dict, Optional

logger = logging.getLogger(__name__)

SOURCES = {
    'aircraft': 'https://github.com/wiedehopf/tar1090-db/raw/refs/heads/csv/aircraft.csv.gz',
    'types': 'https://raw.githubusercontent.com/wiedehopf/tar1090-db/master/db/icao_aircraft_types2.js',
    'operators': 'https://raw.githubusercontent.com/wiedehopf/tar1090-db/master/db/operators.js',
}
ATTRIBUTION = {
    'text': 'Contains information from the Mictronics aircraft database, '
            'made available under the ODC Attribution License, via tar1090-db.',
    'source': 'https://github.com/Mictronics/aircraft-database',
    'license': 'https://opendatacommons.org/licenses/by/1-0/',
}
MAX_DOWNLOAD = 64 * 1024 * 1024
MAX_UNPACKED = 256 * 1024 * 1024
MIN_AIRCRAFT = 1000             # fewer means the list is broken

SCHEMA = """
CREATE TABLE IF NOT EXISTS aircraft (
    icao TEXT PRIMARY KEY, registration TEXT, type TEXT, description TEXT,
    owner TEXT, military INTEGER) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS types (code TEXT PRIMARY KEY, name TEXT, shape TEXT) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS operators (code TEXT PRIMARY KEY, name TEXT) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS info (key TEXT PRIMARY KEY, value TEXT) WITHOUT ROWID;
"""
ICAO = re.compile(r'[0-9A-F]{6}')
AIRLINE_CALLSIGN = re.compile(r'([A-Z]{3})\d')
UNKNOWN = {'registration': None, 'type': None, 'type_name': None, 'shape': None,
           'owner': None, 'military': False}


def download(url: str) -> bytes:
    with urllib.request.urlopen(url, timeout=60) as response:
        data = response.read(MAX_DOWNLOAD + 1)
    if len(data) > MAX_DOWNLOAD:
        raise ValueError(f'{url} is larger than expected')
    return data


def unpack(data: bytes) -> str:
    """Text of a list; the .js lists are gzipped too, whatever their name says."""
    if data[:2] == b'\x1f\x8b':
        with gzip.open(io.BytesIO(data)) as file:
            data = file.read(MAX_UNPACKED + 1)
        if len(data) > MAX_UNPACKED:
            raise ValueError('List is larger than expected')
    return data.decode('utf-8', 'replace')


class AircraftRegistry:
    def __init__(self, path: Path, fetch: Callable[[str], bytes] = download):
        self.path = Path(path)
        self._fetch = fetch
        self._updating = threading.Lock()
        self._cache: Dict[str, dict] = {}
        self._operators: Dict[str, str] = {}
        self.path.parent.mkdir(parents=True, exist_ok=True)
        # WAL: lookups continue while an update is written
        with closing(self._connect()) as db:
            db.execute('PRAGMA journal_mode=WAL')
            db.executescript(SCHEMA)
        self._db = self._connect()
        self._reload()

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.path, check_same_thread=False)

    def _reload(self):
        self._operators = dict(self._db.execute('SELECT code, name FROM operators'))
        info = dict(self._db.execute('SELECT key, value FROM info'))
        self.count = int(info.get('count', 0))
        self.updated_at = float(info['updated_at']) if 'updated_at' in info else None
        self._cache = {}

    def lookup(self, icao: str) -> dict:
        """What is known about an aircraft; all keys are always present."""
        found = self._cache.get(icao)
        if found is None:
            row = self._db.execute(
                'SELECT a.registration, a.type, COALESCE(t.name, a.description), t.shape, a.owner, a.military '
                'FROM aircraft a LEFT JOIN types t ON t.code = a.type WHERE a.icao = ?', (icao,)).fetchone()
            found = dict(UNKNOWN)
            if row:
                found.update(zip(UNKNOWN, (value or None for value in row)))
                found['military'] = bool(row[5])
            if len(self._cache) > 20000:
                self._cache = {}
            self._cache[icao] = found
        return found

    def operator(self, callsign: Optional[str], icao: str) -> Optional[str]:
        """Airline from an airline callsign like KLM123, otherwise the owner."""
        match = AIRLINE_CALLSIGN.match(callsign or '')
        name = self._operators.get(match.group(1)) if match else None
        return name or self.lookup(icao)['owner']

    def status(self) -> dict:
        return {'aircraft': self.count, 'updated_at': self.updated_at,
                'updating': self._updating.locked(), 'attribution': ATTRIBUTION}

    def update(self):
        """Download the lists and replace the stored ones. Takes several seconds."""
        if not self._updating.acquire(blocking=False):
            raise RuntimeError('Already updating')
        try:
            aircraft = self._parse_aircraft(unpack(self._fetch(SOURCES['aircraft'])))
            types = [(code, str(entry[0]), str(entry[1]))
                     for code, entry in json.loads(unpack(self._fetch(SOURCES['types']))).items()]
            operators = [(code, str(entry['n']))
                         for code, entry in json.loads(unpack(self._fetch(SOURCES['operators']))).items()
                         if entry.get('n')]
            if len(aircraft) < MIN_AIRCRAFT:
                raise ValueError('The aircraft list is incomplete')
            with closing(self._connect()) as db, db:    # one transaction: all or nothing
                for table, rows in (('aircraft', aircraft), ('types', types), ('operators', operators)):
                    db.execute(f'DELETE FROM {table}')
                    marks = ','.join('?' * len(rows[0]))
                    db.executemany(f'INSERT OR REPLACE INTO {table} VALUES ({marks})', rows)
                db.executemany('INSERT OR REPLACE INTO info VALUES (?, ?)',
                               [('count', str(len(aircraft))), ('updated_at', str(time.time()))])
            self._reload()
            logger.info(f"[adsb] Aircraft registry updated: {len(aircraft)} aircraft")
        finally:
            self._updating.release()

    @staticmethod
    def _parse_aircraft(text: str) -> list:
        rows = []
        for row in csv.reader(io.StringIO(text), delimiter=';', quoting=csv.QUOTE_NONE):
            if len(row) < 7 or not ICAO.fullmatch(row[0]):
                continue
            icao, registration, kind, flags, description, _, owner = row[:7]
            if owner.startswith('Miscode'):
                owner = ''
            # First flag: military
            rows.append((icao, registration, kind, description, owner, int(flags[:1] == '1')))
        return rows
