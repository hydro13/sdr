"""
Airports and their runways, from OurAirports (https://ourairports.com/data/),
which is public domain.
"""

import csv
import io
import logging
import math
import time
import urllib.request
from datetime import date
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

logger = logging.getLogger(__name__)

KM_PER_DEGREE = 111.195
SOURCE = 'https://davidmegginson.github.io/ourairports-data/'
TYPES = {'large_airport': 0, 'medium_airport': 1, 'small_airport': 2}     # as they are sorted

Place = Tuple[float, float]


class Runway:
    """A runway in one direction, for example 25R."""

    def __init__(self, name: str, start: Tuple[float, float], end: Tuple[float, float]):
        self.name = name                # start and end in kilometres east and north of the airport
        self.x, self.y = start
        end_x, end_y = end
        self.length = math.hypot(end_x - self.x, end_y - self.y)
        self.east, self.north = (end_x - self.x) / self.length, (end_y - self.y) / self.length
        self.heading = math.degrees(math.atan2(self.east, self.north)) % 360

    def place(self, x: float, y: float) -> Tuple[float, float]:
        """Kilometres past the start of the runway, and beside its center line."""
        dx, dy = x - self.x, y - self.y
        return dx * self.east + dy * self.north, abs(dx * self.north - dy * self.east)


class Airport:
    def __init__(self, code: str, name: str, lat: float, lon: float, elevation: int,
                 pairs: Sequence[Tuple[Tuple[str, Place], Tuple[str, Place]]], kind: str = 'large_airport',
                 iata: str = '', city: str = '', country: str = '', ident: str = ''):
        """pairs has both ends of each runway: ((name, (lat, lon)), (name, (lat, lon)))."""
        self.code, self.name, self.lat, self.lon, self.elevation = code, name, lat, lon, elevation
        self.pairs, self.kind, self.iata, self.city, self.country = list(pairs), kind, iata, city, country
        self.ident = ident or code       # its name in the files of OurAirports
        self._east = KM_PER_DEGREE * math.cos(math.radians(lat))
        self.runways = [Runway(start[0], self.to_km(*start[1]), self.to_km(*end[1]))
                        for pair in self.pairs for start, end in (pair, pair[::-1])]

    def to_km(self, lat: float, lon: float) -> Tuple[float, float]:
        """Kilometres east and north of the airport; precise enough this close."""
        return ((lon - self.lon + 180) % 360 - 180) * self._east, (lat - self.lat) * KM_PER_DEGREE

    def distance(self, lat: float, lon: float) -> float:
        return math.hypot(*self.to_km(lat, lon))

    def describe(self) -> dict:
        return {
            'code': self.code, 'name': self.name, 'iata': self.iata, 'city': self.city, 'country': self.country,
            'place': [self.lat, self.lon], 'elevation': self.elevation,
            'runways': [{'names': [end[0] for end in pair], 'ends': [end[1] for end in pair]} for pair in self.pairs],
        }


BRUSSELS = Airport('EBBR', 'Brussels Airport', 50.9014, 4.4844, 184, [
    (('01', (50.88690, 4.49142)), ('19', (50.91290, 4.50202))),
    (('07L', (50.89890, 4.45566)), ('25R', (50.91260, 4.50263))),
    (('07R', (50.88900, 4.48042)), ('25L', (50.89890, 4.52330))),
], iata='BRU', city='Brussels', country='BE')


def download(url: str) -> bytes:
    request = urllib.request.Request(url, headers={'User-Agent': 'sdr-dashboard'})
    with urllib.request.urlopen(request, timeout=60) as response:
        return response.read()


class AirportList:
    """All airports that have a runway with known ends. Downloaded once, about 16 MB."""

    def __init__(self, folder: Path, fetch=download):
        self.folder = Path(folder)
        self._fetch = fetch
        self._airports: Optional[Dict[str, Airport]] = None

    def updated(self, name: str) -> date:
        """Day on which a file was downloaded."""
        return date.fromtimestamp((self.folder / name).stat().st_mtime)

    def read(self, name: str, max_age_days: Optional[float] = None) -> csv.DictReader:
        """Rows of a file; downloads it when it is missing or too old."""
        path = self.folder / name
        data = None
        if not path.exists():
            data = self._fetch(SOURCE + name)
        elif max_age_days is not None and time.time() - path.stat().st_mtime > max_age_days * 86400:
            try:
                data = self._fetch(SOURCE + name)
            except OSError as e:
                logger.warning(f'Keeping the old {name}: {e}')
        if data is not None:
            self.folder.mkdir(parents=True, exist_ok=True)
            part = path.with_suffix('.part')
            part.write_bytes(data)
            part.replace(path)
        return csv.DictReader(io.StringIO(path.read_text(encoding='utf-8')))

    def all(self) -> Dict[str, Airport]:
        if self._airports is not None:
            return self._airports
        pairs: Dict[str, list] = {}
        for row in self.read('runways.csv'):
            try:
                ends = [(row[f'{end}_ident'].strip(), (round(float(row[f'{end}_latitude_deg']), 5),
                                                       round(float(row[f'{end}_longitude_deg']), 5))) for end in ('le', 'he')]
            except ValueError:
                continue
            if row['closed'] != '1' and ends[0][0] and ends[1][0] and ends[0][1] != ends[1][1]:
                pairs.setdefault(row['airport_ident'], []).append(tuple(ends))
        airports = {}
        for row in self.read('airports.csv'):
            if row['type'] in TYPES and row['ident'] in pairs:
                code = row['icao_code'] or row['ident']
                airports[code] = Airport(
                    code, row['name'], round(float(row['latitude_deg']), 5), round(float(row['longitude_deg']), 5),
                    round(float(row['elevation_ft'] or 0)), pairs[row['ident']], row['type'],
                    row['iata_code'], row['municipality'], row['iso_country'], row['ident'])
        airports[BRUSSELS.code] = BRUSSELS
        self._airports = airports
        return airports

    def get(self, code: str) -> Optional[Airport]:
        return BRUSSELS if code == BRUSSELS.code else self.all().get(code)

    def search(self, text: str, limit: int = 12) -> List[Airport]:
        """Airports whose code, city or name has the text, the best known first."""
        text = text.strip().lower()

        def rank(airport: Airport) -> Optional[tuple]:
            codes = (airport.code.lower(), airport.iata.lower())
            words = f' {airport.city} {airport.name}'.lower()
            place = 0 if text in codes else 1 if f' {text}' in words else 2 if text in words else None
            if place is None and not codes[0].startswith(text):
                return None
            return 1 if place is None else place, TYPES[airport.kind], airport.name

        found = [(rank(airport), airport) for airport in self.all().values()] if text else []
        return [airport for _, airport in sorted((each for each in found if each[0]), key=lambda each: each[0])[:limit]]
