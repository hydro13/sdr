"""
Flown routes around Brussels Airport, taken from the recorded flights.

Own reception comes first. Where it has gaps, and for flights it missed, tracks
received by others are used; those are stored in a table of their own.

Kind, runway and holding patterns are worked out from the received positions.
They are estimates, not official procedures or airport data, and a runway is
only named when the aircraft was seen in line with it.

The functions work for every airport; altitudes are compared with its elevation.
"""

import asyncio
import bisect
import json
import logging
import math
import statistics
import threading
import time
from dataclasses import dataclass
from typing import Callable, Dict, List, Optional, Tuple

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import func

from .adsb_api import same_origin
from .airport import BRUSSELS, Airport
from .adsb_history import FLIGHT_GAP, KEEP_FLIGHTS_DAYS, Flight, to_datetime, to_timestamp
from .database import ADSBNetworkTrack, ADSBPressure, ADSBTrack

logger = logging.getLogger(__name__)

RADIUS_KM = 100
MAX_GAP = 45                  # s; straight flight is recorded every 30 s, so longer was not received
MAX_DAYS = 32
AIRLINER_SPEED = 160          # kt; slower aircraft mostly use the small airfields nearby
CACHE_SIZE = 50000
PRIORITY = ['adsb.lol', 'adsb.fi']     # after own reception; the archive has more points

PRESSURE_INTERVAL = 600       # s
PRESSURE_MAX_ALTITUDE = 3500  # ft; higher up crews switch to standard pressure

HOLD_TURN = 330               # degrees that count as a full circle
HOLD_MIN_ALTITUDE = 4000      # ft; lower circles are mostly training, police and sightseeing
HOLD_MIN_SPEED = 140          # kt, middle value in a circle; light aircraft circle higher up too
HOLD_MAX_SPREAD = 1200        # ft within one circle
HOLD_MAX_SECONDS = 480        # per circle
HOLD_MAX_KM = 12              # between start and end of one circle

# Points are [time, lat, lon, altitude, speed, heading], as in adsb_tracks
TIME, LAT, LON, ALTITUDE, SPEED, HEADING = range(6)

FOOT = 0.0003048              # km
SIMPLIFY_KM = 0.04
SIMPLIFY_HEIGHT_KM = 0.015


def difference(a: float, b: float) -> float:
    """Degrees from heading b to heading a, -180 to 180."""
    return (a - b + 180) % 360 - 180


def find_landing(points: List[list], airport: Airport = BRUSSELS) -> Optional[str]:
    """Runway of the last approach: in line with it, close, and descending."""
    best = None
    for runway in airport.runways:
        aligned = []
        for point in points:
            if point[ALTITUDE] - airport.elevation > 5800 or point[HEADING] is None:
                continue
            along, beside = runway.place(*airport.to_km(point[LAT], point[LON]))
            if (-20 <= along <= 0.5 and beside <= 0.35 - 0.02 * min(along, 0)
                    and abs(difference(point[HEADING], runway.heading)) <= 12):
                aligned.append((point, along))
        if len(aligned) < 3 or aligned[-1][1] < -12:
            continue
        if aligned[0][0][ALTITUDE] - aligned[-1][0][ALTITUDE] < 300:
            continue
        if best is None or aligned[-1][0][TIME] > best[0]:
            best = (aligned[-1][0][TIME], runway.name)
    return best and best[1]


def find_takeoff(points: List[list], airport: Airport = BRUSSELS) -> Optional[str]:
    """Runway the aircraft climbed away from, when it was heard early enough."""
    for runway in airport.runways:
        aligned = []
        for point in points:
            if point[ALTITUDE] - airport.elevation > 3800 or point[HEADING] is None:
                continue
            along, beside = runway.place(*airport.to_km(point[LAT], point[LON]))
            if (0 <= along <= runway.length + 6 and beside <= 0.5
                    and abs(difference(point[HEADING], runway.heading)) <= 12):
                aligned.append(point)
        if len(aligned) >= 2 and aligned[-1][ALTITUDE] - aligned[0][ALTITUDE] >= 200:
            return runway.name
    return None


def classify(points: List[list], airport: Airport = BRUSSELS, near_km: float = 20) -> Tuple[Optional[str], Optional[str]]:
    """
    ('arrival', 'departure' or None, runway or None) of a track.
    Without a runway it must begin or end within near_km of the airport.
    """
    points = [point for point in points if point[ALTITUDE] is not None]
    if len(points) < 2 or max(point[SPEED] or 0 for point in points) < AIRLINER_SPEED:
        return None, None
    runway = find_landing(points, airport)
    if runway:
        return 'arrival', runway

    distances = [math.hypot(*airport.to_km(point[LAT], point[LON])) for point in points]
    altitudes = [point[ALTITUDE] - airport.elevation for point in points]
    if (distances[0] <= near_km and altitudes[0] <= min(8800, 1300 + 600 * distances[0])
            and max(altitudes) - altitudes[0] >= 300 and distances[-1] - distances[0] >= 1.5):
        return 'departure', find_takeoff(points, airport)
    if (distances[-1] <= near_km and altitudes[-1] <= 5800
            and max(altitudes) - altitudes[-1] >= 1000 and distances[0] - distances[-1] >= 5):
        return 'arrival', None
    return None, None


def find_holds(points: List[list], airport: Airport = BRUSSELS) -> List[list]:
    """Full circles at nearly the same altitude: [start time, end time, circles]."""
    holds: List[list] = []
    lowest = airport.elevation + HOLD_MIN_ALTITUDE - 200
    run: List[list] = []        # received without gaps since the last circle
    turned: List[float] = []    # total turn at each of them
    for point in points:
        if point[HEADING] is None:
            continue
        if (point[ALTITUDE] or 0) < lowest or (run and point[TIME] - run[-1][TIME] > MAX_GAP):
            run, turned = [], []
            if (point[ALTITUDE] or 0) < lowest:
                continue
        turned.append(turned[-1] + difference(point[HEADING], run[-1][HEADING]) if run else 0.0)
        run.append(point)
        # The shortest piece up to here that makes a full circle
        start = next((i for i in range(len(run) - 2, -1, -1)
                      if run[-1][TIME] - run[i][TIME] > HOLD_MAX_SECONDS
                      or abs(turned[-1] - turned[i]) >= HOLD_TURN), None)
        if start is None or abs(turned[-1] - turned[start]) < HOLD_TURN:
            continue
        circle = run[start:]
        altitudes = [each[ALTITUDE] for each in circle]
        (x1, y1), (x2, y2) = (airport.to_km(each[LAT], each[LON]) for each in (circle[0], circle[-1]))
        if (statistics.median(each[SPEED] or 0 for each in circle) < HOLD_MIN_SPEED
                or max(altitudes) - min(altitudes) > HOLD_MAX_SPREAD or math.hypot(x2 - x1, y2 - y1) > HOLD_MAX_KM):
            continue
        if holds and circle[0][TIME] - holds[-1][1] < 120:
            holds[-1][1] = circle[-1][TIME]
            holds[-1][2] += 1
        else:
            holds.append([circle[0][TIME], circle[-1][TIME], 1])
        run, turned = [point], [0.0]
    return holds


def merge(own: List[list], other: List[list]) -> List[list]:
    """Own points, completed with other ones where nothing was received for a while."""
    result, times = list(own), [point[TIME] for point in own]
    for point in other:
        i = bisect.bisect(times, point[TIME])
        before = point[TIME] - times[i - 1] if i else math.inf
        after = times[i] - point[TIME] if i < len(times) else math.inf
        # Near the own points the clocks differ too much to mix them
        if before + after > MAX_GAP and min(before, after) >= 3:
            result.append(point)
    return sorted(result, key=lambda point: point[TIME])


def describe(tracks: List[Tuple[object, List[list]]], airport: Airport = BRUSSELS) -> Optional[str]:
    """
    JSON of one flight, or None when it has nothing to do with the airport.
    tracks are (row, points) of the same flight, the most trusted first.
    """
    points: List[list] = []
    for row, track in tracks:
        other = 0 if isinstance(row.key[0], int) else 1
        near = [[*point[:6], other] for point in track
                if math.hypot(*airport.to_km(point[LAT], point[LON])) <= RADIUS_KM]
        points = merge(points, near) if points else near
    kind, runway = classify(points, airport)
    holds = find_holds(points, airport)
    if not kind and not holds:
        return None
    return flight_json(
        next((row.key[0] for row, _ in tracks if isinstance(row.key[0], int)), None), tracks[0][0].icao,
        next((row.callsign for row, _ in tracks if row.callsign), None), kind, runway, holds, points)


def flight_json(key: Optional[int], icao: str, callsign: Optional[str], kind: Optional[str],
                runway: Optional[str], holds: List[list], points: List[list]) -> str:
    return json.dumps({
        'id': key, 'icao': icao, 'callsign': callsign,
        'kind': kind, 'runway': runway, 'holds': holds,
        # The last value is 1 when others received the point
        'points': [[round(point[TIME]), round(point[LAT], 4), round(point[LON], 4), point[ALTITUDE], point[6]]
                   for point in points],
    }, separators=(',', ':'))


@dataclass(frozen=True)
class Row:
    """A stored track without its points."""
    key: tuple                # (id,) of an own track, (source, id) of another
    version: tuple            # changes when points are added
    icao: str
    callsign: Optional[str]
    start: float
    end: float


def group(rows: List[Row]) -> List[List[Row]]:
    """Rows of the same aircraft at the same time, own reception first."""
    groups, latest = [], {}
    for row in sorted(rows, key=lambda row: row.start):
        known = latest.get(row.icao)
        if known and row.start <= max(each.end for each in known):
            known.append(row)
        else:
            latest[row.icao] = [row]
            groups.append(latest[row.icao])
    for each in groups:
        each.sort(key=lambda row: (PRIORITY.index(row.key[0]) if row.key[0] in PRIORITY else -1, row.start))
    return groups


class AirportRoutes:
    """Routes in a period. Finished flights are worked out only once."""

    def __init__(self, session_factory):
        self.session_factory = session_factory
        self._lock = threading.Lock()
        self._known: Dict[tuple, Optional[str]] = {}      # rows of a flight -> JSON or None

    def routes(self, since: float, until: float, own_only: bool = False) -> str:
        with self._lock, self.session_factory() as db:
            groups = group(self._rows(db, since, until, own_only))
            missing = [rows for rows in groups if tuple(rows) not in self._known]
            for start in range(0, len(missing), 100):
                part = missing[start:start + 100]
                points = self._points(db, [row.key for rows in part for row in rows])
                for rows in part:
                    self._known[tuple(rows)] = describe([(row, points[row.key]) for row in rows
                                                         if points.get(row.key)] or [(rows[0], [])])
            flights = [text for text in (self._known[tuple(rows)] for rows in groups) if text]
            while len(self._known) > CACHE_SIZE:
                del self._known[next(iter(self._known))]
            pressure = [[row.time, row.qnh] for row in db.query(ADSBPressure).filter(
                ADSBPressure.time > since - 4 * 3600, ADSBPressure.time < until + 4 * 3600)
                .order_by(ADSBPressure.time)]
            firsts = [db.query(func.min(ADSBNetworkTrack.start_time)).scalar()] if not own_only else []
            own = db.query(func.min(ADSBTrack.start_time)).scalar()
            firsts.append(own and to_timestamp(own))
        head = json.dumps({
            'airport': BRUSSELS.describe(),
            'max_gap': MAX_GAP,
            'pressure': pressure,
            'recorded_since': min((first for first in firsts if first), default=None),
        })
        return f'{head[:-1]}, "flights": [{",".join(flights)}]}}'

    @staticmethod
    def _rows(db, since: float, until: float, own_only: bool) -> List[Row]:
        rows = [Row((row.id,), (row.end_time, row.waypoint_count), row.icao, row.callsign,
                    to_timestamp(row.start_time), to_timestamp(row.end_time))
                for row in db.query(ADSBTrack.id, ADSBTrack.icao, ADSBTrack.callsign, ADSBTrack.start_time,
                                    ADSBTrack.end_time, ADSBTrack.waypoint_count)
                .filter(ADSBTrack.end_time >= to_datetime(since), ADSBTrack.start_time < to_datetime(until))]
        if not own_only:
            table = ADSBNetworkTrack
            rows += [Row((row.source, row.id), (row.end_time, row.waypoint_count), row.icao, row.callsign,
                         row.start_time, row.end_time)
                     for row in db.query(table.source, table.id, table.icao, table.callsign, table.start_time,
                                         table.end_time, table.waypoint_count)
                     .filter(table.end_time >= since, table.start_time < until)]
        return rows

    @staticmethod
    def _points(db, keys: List[tuple]) -> Dict[tuple, List[list]]:
        own = [key[0] for key in keys if len(key) == 1]
        others = [key[1] for key in keys if len(key) == 2]
        points = {(row.id,): json.loads(row.waypoints) for row in
                  db.query(ADSBTrack.id, ADSBTrack.waypoints).filter(ADSBTrack.id.in_(own))}
        points.update({(row.source, row.id): json.loads(row.waypoints) for row in
                       db.query(ADSBNetworkTrack.source, ADSBNetworkTrack.id, ADSBNetworkTrack.waypoints)
                       .filter(ADSBNetworkTrack.id.in_(others))})
        return points


def relevant(points: List[list], airport: Airport = BRUSSELS) -> bool:
    """Worth keeping: flew to or from the airport, or circled near it."""
    return classify(points, airport)[0] is not None or bool(find_holds(points, airport))


def simplify(points: List[list], airport: Airport = BRUSSELS) -> List[list]:
    """Leave out points that are on the line between their neighbours, and keep one every 30 s."""
    if len(points) < 3:
        return points
    places = [(*airport.to_km(point[LAT], point[LON]), (point[ALTITUDE] or 0) * FOOT) for point in points]

    def straight(first: int, last: int) -> bool:
        duration = points[last][TIME] - points[first][TIME]
        for i in range(first + 1, last):
            part = (points[i][TIME] - points[first][TIME]) / duration
            x, y, z = (a + (b - a) * part for a, b in zip(places[first], places[last]))
            if (math.hypot(places[i][0] - x, places[i][1] - y) > SIMPLIFY_KM
                    or abs(places[i][2] - z) > SIMPLIFY_HEIGHT_KM):
                return False
        return True

    kept = [0]
    for i in range(2, len(points)):
        if points[i][TIME] - points[kept[-1]][TIME] > 30 or not straight(kept[-1], i):
            kept.append(i - 1)
    return [points[i] for i in (*kept, len(points) - 1)]


def network_row(source: str, icao: str, callsign: Optional[str], points: List[list]) -> ADSBNetworkTrack:
    points = simplify(points)
    return ADSBNetworkTrack(source=source, icao=icao[:7], callsign=callsign and callsign[:8],
                            start_time=points[0][TIME], end_time=points[-1][TIME],
                            waypoint_count=len(points), waypoints=json.dumps(points, separators=(',', ':')))


class Pressure:
    """Middle value of the pressure settings of low aircraft, per ten minutes."""

    def __init__(self):
        self._settings: Dict[int, List[float]] = {}

    def add(self, moment: float, altitude: Optional[int], qnh: Optional[float]):
        if altitude is not None and altitude <= PRESSURE_MAX_ALTITUDE and qnh and 940 <= qnh <= 1060:
            self._settings.setdefault(int(moment // PRESSURE_INTERVAL * PRESSURE_INTERVAL), []).append(qnh)

    def values(self) -> List[list]:
        return [[start, round(statistics.median(settings), 1)] for start, settings in sorted(self._settings.items())]

    def save(self, db):
        for start, qnh in self.values():
            db.merge(ADSBPressure(time=start, qnh=qnh))

    def forget_before(self, moment: float):
        self._settings = {start: each for start, each in self._settings.items()
                          if start + PRESSURE_INTERVAL > moment}


class NetworkRecorder:
    """
    Keeps the flights to and from the airport that adsb.fi shows, and the
    air pressure.

    Uses the same answers as the map, so there is still one request per
    INTERVAL. The result is for personal use, like all data of adsb.fi.
    """

    def __init__(self, network, session_factory, clock: Callable[[], float] = time.time):
        self.network = network
        self.session_factory = session_factory
        self.clock = clock
        self.task = None
        self.active: Dict[str, Flight] = {}
        self._finished: List[Flight] = []
        self._next_cleanup = 0.0
        self.pressure = Pressure()
        with session_factory() as db:
            # Continue flights that were near the airport when the server stopped
            for row in db.query(ADSBNetworkTrack).filter(
                    ADSBNetworkTrack.source == 'adsb.fi', ADSBNetworkTrack.end_time > clock() - FLIGHT_GAP):
                points = json.loads(row.waypoints)
                self.active[row.icao] = Flight(row.icao, row.start_time, row.end_time, row.callsign,
                                               points=points, latest=points[-1], row_id=row.id, dirty=False)

    def observe(self, aircraft: List[dict]):
        now = self.clock()
        for ac in aircraft:
            moment = round(now - ac['position_age'], 1)
            distance = BRUSSELS.distance(ac['latitude'], ac['longitude'])
            flight = self.active.get(ac['icao'])
            if ac['on_ground'] or distance > RADIUS_KM or now - moment > MAX_GAP:
                # The next time it takes off is another flight
                if flight and ac['on_ground']:
                    self._finished.append(self.active.pop(ac['icao']))
                continue
            if distance <= 50:
                self.pressure.add(moment, ac['altitude'], ac['qnh'])
            if flight is None:
                flight = self.active[ac['icao']] = Flight(ac['icao'], moment, moment)
            flight.callsign = ac['callsign'] or flight.callsign
            if flight.latest and moment < flight.latest[TIME] + 1:
                continue
            point = [moment, round(ac['latitude'], 5), round(ac['longitude'], 5),
                     ac['altitude'], ac['speed'], ac['heading']]
            flight.end = moment
            flight.dirty = True
            if distance <= 20:
                flight.latest = point
                flight.points.append(point)     # every one, for the last part before the runway
            else:
                flight.add_position(point)
        for icao, flight in list(self.active.items()):
            if now - flight.end > FLIGHT_GAP:
                self._finished.append(self.active.pop(icao))

    def flush(self):
        """Write the relevant flights to the database."""
        flights = self._finished + list(self.active.values())
        saved = []
        now = self.clock()
        with self.session_factory() as db:
            for flight in flights:
                points = flight.track()
                if not flight.dirty or not points or (flight.row_id is None and not relevant(points)):
                    continue
                row = network_row('adsb.fi', flight.icao, flight.callsign, points)
                row.id = flight.row_id
                row = db.merge(row)
                db.flush()
                saved.append((flight, row.id))
            self.pressure.save(db)
            cleanup = now >= self._next_cleanup
            if cleanup:
                # Days from the archive stay until the user removes them
                db.query(ADSBNetworkTrack).filter(
                    ADSBNetworkTrack.source == 'adsb.fi', ADSBNetworkTrack.end_time < now - KEEP_FLIGHTS_DAYS * 86400).delete()
            db.commit()
        if cleanup:
            self._next_cleanup = now + 86400
        self.pressure.forget_before(now - MAX_GAP)
        for flight, row_id in saved:
            flight.row_id = row_id
            flight.dirty = False
        self._finished = []

    async def run(self):
        last_saved = time.monotonic()
        while True:
            await asyncio.sleep(5)
            try:
                self.observe(await self.network.current())
                if time.monotonic() - last_saved >= 30:
                    last_saved = time.monotonic()
                    # Nothing else touches the flights while this task waits
                    await asyncio.to_thread(self.flush)
            except Exception as e:
                logger.error(f"[adsb.fi] Recording failed: {e}")

    async def stop(self):
        if self.task:
            self.task.cancel()
            await asyncio.gather(self.task, return_exceptions=True)
        await asyncio.to_thread(self.flush)


def create_routes_router(session_factory, airports=None, archive=None) -> APIRouter:
    """airports is an AirportList and archive an AirportArchive, for other airports than Brussels."""
    router = APIRouter(prefix='/api/adsb', dependencies=[Depends(same_origin)])
    brussels = AirportRoutes(session_factory)

    @router.get('/routes')
    def get_routes(since: float = Query(ge=0, le=1e11), until: float = Query(ge=0, le=1e11),
                   own: bool = False, airport: str = Query(BRUSSELS.code, max_length=10)):
        """Arrivals, departures and holding patterns in a period; own leaves out what others received."""
        if not 0 < until - since <= MAX_DAYS * 86400:
            raise HTTPException(422, f'Choose a period of at most {MAX_DAYS} days')
        if airport == BRUSSELS.code:
            answer = brussels.routes(since, until, own)
        else:
            found = airports and airports.get(airport)
            if not found:
                raise HTTPException(404, 'Unknown airport')
            answer = archive.routes(found, since, until)
        return Response(answer, media_type='application/json')

    @router.get('/airports')
    def search_airports(search: str = Query('', max_length=50)):
        """Airports to choose from; newest is the last day in the archive, if there is one."""
        if not archive or not archive.folder:
            return {'newest': None, 'airports': []}
        keys = ('code', 'iata', 'name', 'city', 'country')
        return {'newest': archive.newest(), 'airports': [
            {key: airport.describe()[key] for key in keys} for airport in airports.search(search)]}

    return router
