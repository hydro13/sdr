"""
Aircraft received by other people, from the adsb.fi open data API.

They are only passed on to the aircraft page, never to the parser, the history
or the range measurement: those describe what this receiver hears.

Terms (https://github.com/adsbfi/opendata): personal, non-commercial use, at
most one request per second, and a visible link to adsb.fi. The server makes
one request for all browsers together, while a page asks for it or when flights
near the airport are recorded (airport_routes.py).
"""

import asyncio
import json
import logging
import math
import time
import urllib.error
import urllib.request
from typing import Callable, List, Optional

from fastapi import APIRouter, Depends

from .adsb_api import same_origin
from .adsb_history import EMERGENCIES, EMERGENCY_SQUAWKS, ADSBHistory
from .aircraft_registry import AircraftRegistry

logger = logging.getLogger(__name__)

# A public point, on purpose not the antenna position: that stays on this computer
CENTER = (50.9014, 4.4844)        # Brussels Airport
RADIUS_NM = 150                   # the API allows 250
URL = f'https://opendata.adsb.fi/api/v3/lat/{CENTER[0]}/lon/{CENTER[1]}/dist/{RADIUS_NM}'

INTERVAL = 5.0                    # s between requests
MAX_WAIT = 300.0                  # s between requests after repeated failures
KEEP = 30.0                       # s the last answer is used when new ones fail
MAX_DOWNLOAD = 8 * 1024 * 1024

EMERGENCY_NAMES = {'general': 1, 'lifeguard': 2, 'minfuel': 3, 'nordo': 4, 'unlawful': 5}


def download(url: str) -> bytes:
    request = urllib.request.Request(url, headers={'User-Agent': 'sdr-dashboard'})
    with urllib.request.urlopen(request, timeout=10) as response:
        data = response.read(MAX_DOWNLOAD + 1)
    if len(data) > MAX_DOWNLOAD:
        raise ValueError('Answer is larger than expected')
    return data


def _number(value) -> Optional[float]:
    valid = isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)
    return value if valid else None


def _whole(*values) -> Optional[int]:
    """The first value that is a number, rounded."""
    return next((round(value) for value in values if _number(value) is not None), None)


def _text(value) -> Optional[str]:
    return value.strip() or None if isinstance(value, str) else None


def parse(entry: dict) -> Optional[dict]:
    """One aircraft in the format of the live aircraft, or None without a position."""
    icao = _text(entry.get('hex'))
    lat, lon = _number(entry.get('lat')), _number(entry.get('lon'))
    if not icao or lat is None or lon is None:
        return None
    on_ground = entry.get('alt_baro') == 'ground'
    squawk = _text(entry.get('squawk'))
    return {
        'icao': icao.upper(),
        'callsign': _text(entry.get('flight')),
        'altitude': None if on_ground else _whole(entry.get('alt_baro'), entry.get('alt_geom')),
        'latitude': lat,
        'longitude': lon,
        'speed': _whole(entry.get('gs')),
        'heading': _whole(entry.get('track'), entry.get('true_heading')),
        'position_age': _number(entry.get('seen_pos')) or 0.0,
        'vertical_rate': _whole(entry.get('baro_rate'), entry.get('geom_rate')),
        'squawk': squawk,
        'emergency': EMERGENCIES.get(
            EMERGENCY_SQUAWKS.get(squawk, EMERGENCY_NAMES.get(_text(entry.get('emergency'))))),
        'category': _text(entry.get('category')),
        'on_ground': on_ground,
        'qnh': _number(entry.get('nav_qnh')),       # pressure the crew has set, hPa
        'registration': _text(entry.get('r')),
        'type': _text(entry.get('t')),
        'type_name': _text(entry.get('desc')),
    }


class NetworkAircraft:
    """The latest answer of adsb.fi, shared by all browsers."""

    def __init__(self, fetch: Callable[[str], bytes] = download,
                 clock: Callable[[], float] = time.monotonic):
        self._fetch = fetch
        self._clock = clock
        self._lock = asyncio.Lock()
        self._aircraft: List[dict] = []
        self._received_at = -math.inf
        self._next_request = -math.inf
        self._failures = 0

    @property
    def available(self) -> bool:
        return self._clock() - self._received_at <= KEEP

    async def current(self) -> List[dict]:
        """Aircraft with the present age of their position; asks adsb.fi when it is time."""
        async with self._lock:
            if self._clock() >= self._next_request:
                await self._request()
        if not self.available:
            return []
        elapsed = self._clock() - self._received_at
        return [{**ac, 'position_age': round(ac['position_age'] + elapsed, 3)} for ac in self._aircraft]

    async def _request(self):
        wait = INTERVAL
        try:
            answer = json.loads(await asyncio.to_thread(self._fetch, URL))
            self._aircraft = [ac for ac in map(parse, answer['ac']) if ac]
            self._received_at = self._clock()
            self._failures = 0
        except Exception as e:
            self._failures += 1
            wait = min(INTERVAL * 2 ** self._failures, MAX_WAIT)
            if isinstance(e, urllib.error.HTTPError):
                retry_after = e.headers.get('Retry-After', '') if e.headers else ''
                if retry_after.isdigit():
                    wait = max(wait, int(retry_after))
            logger.warning(f"[adsb.fi] Request failed, next one in {wait:.0f} s: {e}")
        self._next_request = self._clock() + wait


def create_network_router(network: NetworkAircraft, history: ADSBHistory,
                          registry: AircraftRegistry) -> APIRouter:
    router = APIRouter(prefix='/api/adsb', dependencies=[Depends(same_origin)])

    def describe(ac: dict) -> dict:
        known = registry.lookup(ac['icao'])
        return {
            **known, **ac,
            **{key: known[key] or ac[key] for key in ('registration', 'type', 'type_name')},
            'operator': registry.operator(ac['callsign'], ac['icao']),
            'favourite': ac['icao'] in history.favourites,
        }

    @router.get('/network')
    async def get_network():
        aircraft = await network.current()
        return {'available': network.available, 'interval': INTERVAL,
                'aircraft': [describe(ac) for ac in aircraft]}

    return router
