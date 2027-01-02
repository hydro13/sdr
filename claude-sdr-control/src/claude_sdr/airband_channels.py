"""
Airband channels of airports all over the world, from OurAirports
(https://ourairports.com/data/), which is public domain.
"""

import threading
from datetime import date
from typing import Dict, List, Optional

from fastapi import APIRouter, HTTPException, Query

from .airport import AirportList

FILE = 'airport-frequencies.csv'
MAX_AGE_DAYS = 30           # channels change more often than runways
KINDS = {                   # in the order of the page
    'ATIS': 'ATIS', 'CLD': 'Delivery', 'DEL': 'Delivery', 'CLR': 'Delivery', 'CLNC DEL': 'Delivery',
    'GND': 'Ground', 'RMP': 'Apron', 'AC': 'Apron', 'TWR': 'Tower', 'AFIS': 'Information',
    'CTAF': 'Traffic', 'UNIC': 'Unicom', 'UNICOM': 'Unicom', 'DEP': 'Departure', 'APP': 'Approach',
    'A/D': 'Approach', 'ARR': 'Arrival', 'DIR': 'Director', 'RADAR': 'Radar', 'FIS': 'Information',
}
ORDER = {kind: i for i, kind in enumerate(dict.fromkeys(KINDS.values()))}


def channel_name(mhz: str) -> Optional[str]:
    """Channel as shown on a radio, or None when it is no airband voice channel."""
    try:
        khz = round(float(mhz) * 1000)
    except (ValueError, OverflowError):
        return None
    # 118.625 is also written as 118.62, and 118.025 as 118.024
    khz += {20: 5, 24: 1}.get(khz % 25, 0)
    if not 118000 <= khz < 137000 or khz % 25 not in (0, 5, 10, 15):
        return None
    return f'{khz / 1000:.3f}'


class AirbandChannels:
    """Which channels an airport uses. The list is downloaded again every month."""

    def __init__(self, airports: AirportList):
        self.airports = airports
        self._channels: Dict[str, List[dict]] = {}
        self._updated: Optional[date] = None    # day of the list itself
        self._checked: Optional[date] = None
        self._lock = threading.Lock()       # one download at a time

    def _load(self):
        with self._lock:
            if self._checked == date.today():
                return
            channels: Dict[str, Dict[str, dict]] = {}
            for row in self.airports.read(FILE, MAX_AGE_DAYS):
                channel = channel_name(row['frequency_mhz'])
                if not channel:
                    continue
                kind = KINDS.get(row['type'].strip().upper(), row['type'].strip())
                note = (row['description'] or '').strip()
                if note.lower() in (kind.lower(), row['type'].strip().lower()):
                    note = ''
                known = channels.setdefault(row['airport_ident'], {}).setdefault(
                    channel, {'channel': channel, 'kinds': [], 'notes': []})
                if kind and kind not in known['kinds']:
                    known['kinds'].append(kind)
                if note and note not in known['notes']:
                    known['notes'].append(note)
            self._channels = {ident: sorted(each.values(), key=lambda c: (
                min((ORDER.get(kind, len(ORDER)) for kind in c['kinds']), default=len(ORDER)), c['channel']))
                for ident, each in channels.items()}
            self.airports.all()
            self._updated = self.airports.updated(FILE)
            self._checked = date.today()

    def search(self, text: str) -> List[dict]:
        """Airports with known channels whose code, city or name has the text."""
        self._load()
        keys = ('code', 'iata', 'name', 'city', 'country')
        found = [airport for airport in self.airports.search(text, limit=50) if airport.ident in self._channels]
        return [{key: getattr(airport, key) for key in keys} for airport in found[:12]]

    def of(self, code: str) -> Optional[dict]:
        self._load()
        airport = self.airports.get(code)
        if not airport:
            return None
        return {'code': airport.code, 'name': airport.name, 'country': airport.country,
                'updated': self._updated.isoformat(), 'channels': self._channels.get(airport.ident, [])}


def create_airband_router(airports: AirportList) -> APIRouter:
    router = APIRouter(prefix='/api/airband/airports')
    channels = AirbandChannels(airports)

    def unavailable(error: OSError):
        return HTTPException(503, f'The list of airports could not be downloaded: {error}')

    @router.get('')
    def search_airports(search: str = Query('', max_length=50)):
        """Airports with airband channels, by code, city or name."""
        try:
            return channels.search(search)
        except OSError as e:
            raise unavailable(e)

    @router.get('/{code}')
    def airport_channels(code: str):
        """Airband channels of one airport."""
        try:
            found = channels.of(code.upper())
        except OSError as e:
            raise unavailable(e)
        if not found:
            raise HTTPException(404, 'Unknown airport')
        return found

    return router
