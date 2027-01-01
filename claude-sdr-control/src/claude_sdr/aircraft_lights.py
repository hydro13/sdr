"""
Outside lights of every type of aircraft, for the night photos.

There is no list of these, so a profile is put together from what is known:
the size of the type, how its family flashes, and otherwise what is usual for
its class. Every type therefore gets a profile, also one that is new, and each
profile says what it is based on.

Sources
- Flash patterns: https://www.lufthansa.com/de/en/articles/explore-flying/aircraft-lights-explained
  (Airbus mostly a double flash, Boeing mostly a single one). Spotters add that
  only the lamps of Airbus that shine forward flash twice.
- A320 family: UTC Aerospace Systems, LED Anti-Collision Lighting System for Airbus
  A320 Family, March 2016. Wing tips: on 50 ms, off 60 ms, on 50 ms, 60 times a minute;
  the tail flashes once with them, and the red beacon half a second later.
- LED lamps: the same (standard on the A320neo); https://sheffieldaerospace.com/led-lighting-expanding-exterior-applications/
  (737 MAX and 787).
- 40 to 100 flashes a minute: 14 CFR 25.1401.
- Sizes: FAA Aircraft Characteristics Database.

Makes an overview of all types with: python -m src.claude_sdr.aircraft_lights [FOLDER WITH THE ARCHIVE]
"""

import asyncio
import csv
import json
import logging
import re
import sqlite3
import sys
import time
from contextlib import closing
from pathlib import Path
from typing import Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from .adsb_api import same_origin

logger = logging.getLogger(__name__)

SIZES: Dict[str, list] = json.loads((Path(__file__).parent / 'aircraft_sizes.json').read_text(encoding='utf-8'))['sizes']
REFRESH = 7 * 86400             # s between updates of the lists of aircraft

AIRBUS = re.compile(r'A(19|20|21)N|A3[0-9]{2}|A30B|A35K|A3ST')
BOEING = re.compile(r'B(7[0-9]{2}|7[0-9][A-Z]|3[7-9]M|3XM|77[LW]|78X|74[DFRS]|LCF)')
A320_FAMILY = re.compile(r'A(19|20|21)N|A3(18|19|20|21)')
LED = re.compile(r'A(19|20|21)N|B3[7-9]M|B3XM|B78[89X]')
GLIDERS = re.compile(r'SCHEMPP|SCHLEICHER|ROLLADEN|GLASER|STEMME|GLIDER|TAURUS', re.I)

# span, length, height (m); flashes a minute; power of the landing and steady lamps; strobes, beacon and lamp at the tail
CLASSES = {
    'heavy jet': ([60, 65, 17], 50, 1.5, 1.2, 1, 1, 1),
    'jet': ([35, 37, 12], 50, 1.0, 1.0, 1, 1, 1),
    'business jet': ([18, 18, 6], 50, 0.7, 0.8, 1, 1, 1),
    'fighter': ([10, 15, 4.5], 50, 0.5, 0.6, 1, 0, 1),
    'large propeller': ([30, 27, 9], 50, 0.8, 0.9, 1, 1, 1),
    'twin propeller': ([14, 11, 4], 50, 0.35, 0.5, 1, 1, 1),
    'light': ([10.5, 8, 2.7], 50, 0.22, 0.4, 1, 1, 1),
    'helicopter': ([11, 13, 4], 50, 0.4, 0.5, 0, 1, 1),
    'glider': ([17, 7, 1.5], 50, 0.0, 0.0, 0.3, 0, 0),
    'balloon or drone': ([1, 1, 1], 50, 0.0, 0.3, 0.3, 0, 0),
    'vehicle': ([2, 5, 2], 60, 0.05, 0.05, 0, 0.4, 0),
    'no aircraft': ([1, 1, 1], 60, 0.0, 0.0, 0, 0, 0),
    'unknown': ([30, 30, 10], 50, 0.8, 0.8, 1, 1, 1),
}


def class_of(name: str, shape: str, size: Optional[list]) -> str:
    """shape is as the ICAO writes it: L2J is a land plane with two jet engines."""
    kind, engines, engine = (shape + '   ')[:3]
    span = size[0] if size else None
    if GLIDERS.search(name or '') or shape == 'L0-':
        return 'glider'
    if kind in 'BD':
        return 'balloon or drone'
    if kind == 'V':
        return 'vehicle'
    if kind == 'T' and engine == '-':
        return 'no aircraft'
    if kind in 'HGR' and (kind != 'R' or engine == 'T'):
        return 'helicopter'
    if engine == 'J':
        if span is not None:
            if span < 14 and engines == '1' or span < 12:
                return 'fighter'
            return 'heavy jet' if span > 45 else 'jet' if span > 24 else 'business jet'
        return {'1': 'fighter', '2': 'business jet', '3': 'business jet'}.get(engines, 'heavy jet')
    if engine == 'T' and (span or 0) > 20 or engines in '468' and engine in 'TP':
        return 'large propeller'
    if engines == '2':
        return 'twin propeller'
    return 'light' if engine in 'PTER' and engine != ' ' else 'unknown'


def profile(code: Optional[str], name: Optional[str] = None, shape: Optional[str] = None) -> dict:
    """
    Lights of a type. Lengths are in metres, period is the time between flashes in
    seconds, and powers are compared to those of an A320.
    """
    code, name, shape = code or '', name or '', shape or ''
    size = SIZES.get(code)
    group = class_of(name, shape, size)
    usual, rate, landing, steady, strobe, beacon, tail = CLASSES[group]
    airbus = bool(AIRBUS.fullmatch(code)) and group in ('jet', 'heavy jet')
    boeing = bool(BOEING.fullmatch(code)) and group in ('jet', 'heavy jet')
    span, length, height = size or usual
    return {
        'type': code or None, 'name': name or None, 'class': group,
        'span': span, 'length': length, 'height': height,
        # Airbus flashes about once a second, twice in quick succession
        'flashes': 2 if airbus else 1, 'period': round(60 / (60 if airbus else rate), 2),
        'together': airbus,             # the beacon follows halfway between the strobes
        'strobe': strobe, 'beacon': beacon, 'tail': tail, 'landing': landing, 'steady': steady,
        'led': bool(LED.fullmatch(code)), 'rotor': group == 'helicopter',
        'pattern_from': 'type' if A320_FAMILY.fullmatch(code) else 'family' if airbus or boeing else 'class' if group != 'unknown' else 'nothing',
        'size_from': 'type' if size else 'class' if group != 'unknown' else 'nothing',
    }


class LightProfiles:
    """Profiles of aircraft in the registry. Nothing is stored: new types and rules count at once."""

    def __init__(self, registry):
        self.registry = registry

    def of(self, icaos: List[str]) -> dict:
        types, profiles = {}, {}
        for icao in icaos:
            known = self.registry.lookup(icao)
            code = known['type'] or ''
            types[icao] = code
            if code not in profiles:
                profiles[code] = profile(code, known['type_name'], known['shape'])
        return {'types': types, 'profiles': profiles}


def all_types(registry_file: Path, archive: Optional[Path] = None) -> List[dict]:
    """Profiles of all types, those that fly most first; the archive tells how often."""
    with closing(sqlite3.connect(f'{Path(registry_file).resolve().as_uri()}?mode=ro', uri=True)) as db:
        known = {code: (name, shape) for code, name, shape in db.execute('SELECT code, name, shape FROM types')}
        registered = dict(db.execute("SELECT type, COUNT(*) FROM aircraft WHERE type != '' GROUP BY type"))
    flown: Dict[str, tuple] = {}
    files = sorted((Path(archive) / 'parquet' / 'aircraft').glob('*.parquet')) if archive else []
    if files:
        import duckdb
        with closing(duckdb.connect()) as db:
            db.execute('SET threads = 2')
            for code, name, days, aircraft in db.execute(
                    'SELECT type, max(type_name), count(*), count(DISTINCT icao) FROM read_parquet(?) '
                    "WHERE type IS NOT NULL AND type != '' GROUP BY type", [[str(path) for path in files]]).fetchall():
                flown[code] = (name, days, aircraft)
    rows = []
    for code in {*known, *registered, *flown}:
        name, shape = known.get(code, (None, None))
        listed, days, aircraft = flown.get(code, (None, 0, 0))
        rows.append({**profile(code, name or listed, shape), 'registered': registered.get(code, 0),
                     'flown_aircraft': aircraft, 'flown_days': days})
    return sorted(rows, key=lambda row: (-row['flown_days'], -row['registered'], row['type']))


def write_overview(path: Path, rows: List[dict]):
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_suffix('.part')
    with part.open('w', newline='', encoding='utf-8') as file:
        writer = csv.DictWriter(file, rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    part.replace(path)


async def keep_up_to_date(registry, overview: Path, archive: Optional[Path], wait: float = 3600):
    """
    Once a week the lists of aircraft are downloaded again, and the overview is made anew.
    Only when they were downloaded before: that first time is a choice of the user.
    """
    while True:
        await asyncio.sleep(wait)
        try:
            if registry.updated_at and time.time() - registry.updated_at > REFRESH and not registry.status()['updating']:
                await asyncio.to_thread(registry.update)
            if registry.updated_at and (not overview.exists() or time.time() - overview.stat().st_mtime > REFRESH):
                rows = await asyncio.to_thread(all_types, registry.path, archive)
                await asyncio.to_thread(write_overview, overview, rows)
                logger.info(f'[adsb] Light profiles of {len(rows)} types written')
        except Exception as error:
            logger.warning(f'[adsb] Light profiles not updated: {error}')


class Aircraft(BaseModel):
    icao: List[str] = Field(max_length=100000)


def create_lights_router(registry) -> APIRouter:
    router = APIRouter(prefix='/api/adsb', dependencies=[Depends(same_origin)])
    profiles = LightProfiles(registry)

    @router.post('/lights')
    def get_lights(aircraft: Aircraft):
        """Type of each aircraft, and the lights of each type."""
        if any(not re.fullmatch('~?[0-9A-F]{6}', icao) for icao in aircraft.icao):
            raise HTTPException(422, 'Not an ICAO address')
        return profiles.of(aircraft.icao)

    return router


if __name__ == '__main__':
    data = Path(__file__).parents[2] / 'data'
    table = all_types(data / 'aircraft.db', Path(sys.argv[1]) if len(sys.argv) > 1 else None)
    write_overview(data / 'aircraft-lights.csv', table)
    total = sum(row['flown_days'] for row in table) or 1
    print(f'{len(table)} types, {sum(row["flown_days"] > 0 for row in table)} of them flew')
    for what in ('pattern_from', 'size_from'):
        parts = {}
        for row in table:
            count, days = parts.get(row[what], (0, 0))
            parts[row[what]] = (count + 1, days + row['flown_days'])
        print(what, {key: f'{count} types, {days / total:.0%} of what flew' for key, (count, days) in parts.items()})
