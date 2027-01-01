"""
What the ADS-B receiver has heard: flights, range per direction, reception
per hour, and alerts.

observe() is called about once per second with the current aircraft and only
touches memory. flush() writes to the database and may run in another thread.
Hold the lock for both, and for every method that changes something.
"""

import asyncio
import json
import logging
import math
import time
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Callable, Dict, Iterable, List, Optional, Set, Tuple

from sqlalchemy import func, or_

from .database import (
    ADSBAircraft, ADSBAlert, ADSBRange, ADSBReception, ADSBSetup, ADSBTrack, AppSetting,
)

logger = logging.getLogger(__name__)

Position = Tuple[float, float]

FLIGHT_GAP = 600               # s without messages that ends a flight
MIN_MESSAGES = 3               # fewer may be noise that passed the CRC by chance
SECTOR_DEGREES = 5
KEEP_FLIGHTS_DAYS = 365
POINT_INTERVAL = 4             # s between track points in a turn or climb
POINT_INTERVAL_STRAIGHT = 30

DEFAULT_ALERTS = {
    'emergency': True, 'favourite': True, 'military': True,
    'nearby': True, 'nearby_km': 5.0, 'nearby_ft': 5000,
}
EMERGENCIES = {1: 'General emergency', 2: 'Medical emergency', 3: 'Minimum fuel',
               4: 'Radio failure', 5: 'Unlawful interference'}
EMERGENCY_SQUAWKS = {'7700': 1, '7600': 4, '7500': 5}


def distance_and_bearing(a: Position, b: Position) -> Tuple[float, float]:
    """Kilometres and degrees from a to b."""
    lat1, lon1, lat2, lon2 = map(math.radians, (*a, *b))
    h = (math.sin((lat2 - lat1) / 2) ** 2
         + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2)
    bearing = math.atan2(
        math.sin(lon2 - lon1) * math.cos(lat2),
        math.cos(lat1) * math.sin(lat2) - math.sin(lat1) * math.cos(lat2) * math.cos(lon2 - lon1))
    return 2 * 6371.0 * math.asin(min(1.0, math.sqrt(h))), math.degrees(bearing) % 360


def emergency_text(aircraft) -> Optional[str]:
    return EMERGENCIES.get(EMERGENCY_SQUAWKS.get(aircraft.squawk, aircraft.emergency))


def to_datetime(timestamp: float) -> datetime:
    """Naive UTC, as the other tables use."""
    return datetime.fromtimestamp(timestamp, timezone.utc).replace(tzinfo=None)


def to_timestamp(value: datetime) -> float:
    return value.replace(tzinfo=timezone.utc).timestamp()


def sector_of(bearing: float) -> int:
    return int(bearing // SECTOR_DEGREES) % (360 // SECTOR_DEGREES)


@dataclass
class Flight:
    icao: str
    start: float
    end: float
    callsign: Optional[str] = None
    messages: int = 0
    points: List[list] = field(default_factory=list)   # [time, lat, lon, alt, speed, heading]
    latest: Optional[list] = None                      # newest position, maybe not in points
    max_altitude: Optional[int] = None
    max_speed: Optional[int] = None
    position_time: Optional[float] = None
    alerted: Set[str] = field(default_factory=set)
    row_id: Optional[int] = None
    saved_messages: int = 0
    dirty: bool = True

    def track(self) -> List[list]:
        """All points including the newest position."""
        if self.latest and (not self.points or self.points[-1] is not self.latest):
            return self.points + [self.latest]
        return list(self.points)

    def add_position(self, point: list):
        self.latest = point
        if self.points:
            last = self.points[-1]
            elapsed = point[0] - last[0]
            if elapsed < POINT_INTERVAL:
                return
            turned = abs(((point[5] or 0) - (last[5] or 0) + 180) % 360 - 180)
            climbed = abs((point[3] or 0) - (last[3] or 0))
            if elapsed < POINT_INTERVAL_STRAIGHT and turned < 2 and climbed < 200:
                return
        self.points.append(point)


class ADSBHistory:
    def __init__(self, session_factory, registry, receiver: Optional[Position] = None,
                 clock: Callable[[], float] = time.time):
        self.session_factory = session_factory
        self.registry = registry
        self.receiver = receiver
        self.clock = clock
        self.lock = asyncio.Lock()
        self.active: Dict[str, Flight] = {}
        self._finished: List[Flight] = []
        self._range: Dict[Tuple[int, int, int], tuple] = {}       # (setup, hour, sector) -> best
        self._reception: Dict[Tuple[int, int], List[int]] = {}    # (setup, hour) -> s, messages, positions
        self._new_alerts: List[dict] = []
        self._frames: Dict[str, int] = {}     # per aircraft, parser's count at the previous look
        self._counters: Optional[Tuple[int, int]] = None
        self._last_observed: Optional[float] = None
        self._seconds = 0.0
        self._rate: deque = deque()                               # (time, messages)
        self._next_cleanup = 0.0
        self.last_alert = 0.0
        with session_factory() as db:
            self._load(db)
            db.commit()

    def _load(self, db):
        now = self.clock()
        setup = db.query(ADSBSetup).order_by(ADSBSetup.id.desc()).first()
        if setup is None:
            setup = ADSBSetup(name='First setup', started_at=int(now))
            db.add(setup)
            db.flush()
        self.setup_id = setup.id
        self.favourites = {icao for icao, in db.query(ADSBAircraft.icao).filter(ADSBAircraft.is_favorite)}
        self.alert_settings = dict(DEFAULT_ALERTS)
        stored = self._alert_setting(db)
        if stored:
            self.alert_settings.update(json.loads(stored.value))
        self.last_alert = db.query(func.max(ADSBAlert.time)).scalar() or 0.0

        # Continue flights that were being received when the server stopped
        for row in db.query(ADSBTrack).filter(ADSBTrack.end_time > to_datetime(now - FLIGHT_GAP)):
            start, end = to_timestamp(row.start_time), to_timestamp(row.end_time)
            points = json.loads(row.waypoints)
            kinds = db.query(ADSBAlert.kind).filter(ADSBAlert.icao == row.icao, ADSBAlert.time >= start)
            self.active[row.icao] = Flight(
                row.icao, start, end, row.callsign, MIN_MESSAGES, points, points[-1] if points else None,
                row.max_altitude, row.max_speed, alerted={kind for kind, in kinds},
                row_id=row.id, saved_messages=MIN_MESSAGES, dirty=False)

    @staticmethod
    def _alert_setting(db):
        return db.query(AppSetting).filter_by(app_id='adsb', user_id='default', key='alerts').first()

    # --- Recording --------------------------------------------------------

    def observe(self, aircraft: Iterable, messages: int, positions: int, receiving: bool):
        """Take in the current aircraft and the decoder's message counters."""
        now = self.clock()
        self._count_reception(now, messages, positions, receiving)
        frames = {}
        for ac in aircraft:
            frames[ac.icao] = ac.frames_received
            known = self._frames.get(ac.icao, 0)
            new = ac.frames_received - known if ac.frames_received >= known else ac.frames_received
            if new:
                self._observe_aircraft(ac, new, now)
        self._frames = frames
        for icao, flight in list(self.active.items()):
            if now - flight.end > FLIGHT_GAP:
                del self.active[icao]
                self._finished.append(flight)

    def _count_reception(self, now, messages, positions, receiving):
        # The counters start again at zero when the decoder restarts
        old = self._counters or (messages, positions)
        new_messages = messages - old[0] if messages >= old[0] else messages
        new_positions = positions - old[1] if positions >= old[1] else positions
        self._counters = (messages, positions)

        if receiving and self._last_observed is not None:
            self._seconds += min(max(now - self._last_observed, 0), 5)
        self._last_observed = now
        seconds = int(self._seconds)
        self._seconds -= seconds
        if seconds or new_messages:
            total = self._reception.setdefault((self.setup_id, int(now // 3600)), [0, 0, 0])
            total[0] += seconds
            total[1] += new_messages
            total[2] += new_positions

        self._rate.append((now, new_messages))
        while self._rate[0][0] < now - 10:
            self._rate.popleft()

    def messages_per_second(self) -> float:
        return round(sum(count for _, count in self._rate) / 10, 1)

    def _observe_aircraft(self, ac, new_messages: int, now: float):
        flight = self.active.get(ac.icao)
        if flight is None:
            flight = self.active[ac.icao] = Flight(ac.icao, now, now)
        flight.messages += new_messages
        flight.end = now
        flight.dirty = True
        flight.callsign = ac.callsign or flight.callsign
        if ac.altitude is not None:
            flight.max_altitude = max(ac.altitude, flight.max_altitude or ac.altitude)
        if ac.speed is not None:
            flight.max_speed = max(ac.speed, flight.max_speed or ac.speed)

        if ac.position_time is not None and ac.position_time != flight.position_time:
            flight.position_time = ac.position_time
            flight.add_position([round(now, 1), round(ac.latitude, 5), round(ac.longitude, 5),
                                 0 if ac.on_ground else ac.altitude, ac.speed, ac.heading])
            self._measure_range(ac, now)
        if flight.messages >= MIN_MESSAGES:
            self._check_alerts(ac, flight, now)

    def _measure_range(self, ac, now: float):
        if not self.receiver:
            return
        distance, bearing = distance_and_bearing(self.receiver, (ac.latitude, ac.longitude))
        key = (self.setup_id, int(now // 3600), sector_of(bearing))
        if key not in self._range or distance > self._range[key][0]:
            self._range[key] = (distance, ac.latitude, ac.longitude, ac.altitude, ac.icao)

    def _check_alerts(self, ac, flight: Flight, now: float):
        settings = self.alert_settings
        found = []
        emergency = emergency_text(ac)
        if settings['emergency'] and emergency:
            found.append(('emergency', f"{emergency}, squawk {ac.squawk or 'unknown'}"))
        if settings['favourite'] and ac.icao in self.favourites:
            found.append(('favourite', 'Starred aircraft is in range'))
        if settings['military'] and self.registry.lookup(ac.icao)['military']:
            found.append(('military', 'Military aircraft is in range'))
        # After a restart the flight has a stored position before the aircraft has a new one
        if (settings['nearby'] and self.receiver and flight.latest and not ac.on_ground
                and ac.latitude is not None and ac.altitude is not None and ac.altitude <= settings['nearby_ft']):
            distance, _ = distance_and_bearing(self.receiver, (ac.latitude, ac.longitude))
            if now - flight.latest[0] < 30 and distance <= settings['nearby_km']:
                found.append(('nearby', f'{distance:.1f} km away at {ac.altitude} ft'))
        for kind, detail in found:
            if kind not in flight.alerted:
                flight.alerted.add(kind)
                self.last_alert = now
                self._new_alerts.append({'time': now, 'kind': kind, 'icao': ac.icao,
                                         'callsign': flight.callsign, 'detail': detail})

    # --- Saving -----------------------------------------------------------

    def flush(self):
        """Write everything new to the database."""
        with self.session_factory() as db:
            saved = []
            for flight in self._finished + list(self.active.values()):
                if flight.dirty and flight.messages >= MIN_MESSAGES:
                    saved.append((flight, self._save_flight(db, flight)))
            for (setup_id, hour), (seconds, messages, positions) in self._reception.items():
                row = db.get(ADSBReception, (setup_id, hour))
                if row is None:
                    row = ADSBReception(setup_id=setup_id, hour=hour, seconds=0, messages=0, positions=0)
                    db.add(row)
                row.seconds += seconds
                row.messages += messages
                row.positions += positions
            self._save_range(db, self._range)
            db.add_all(ADSBAlert(**alert) for alert in self._new_alerts)
            now = self.clock()
            cleanup = now >= self._next_cleanup
            if cleanup:
                db.query(ADSBTrack).filter(
                    ADSBTrack.end_time < to_datetime(now) - timedelta(days=KEEP_FLIGHTS_DAYS),
                    ADSBTrack.is_favorite.is_(False)).delete()
            db.commit()

        # Only after the commit, so a failed write is tried again
        if cleanup:
            self._next_cleanup = now + 86400
        for flight, row_id in saved:
            flight.row_id = row_id
            flight.saved_messages = flight.messages
            flight.dirty = False
        self._finished = []
        self._reception = {}
        self._range = {}
        self._new_alerts = []

    def _save_flight(self, db, flight: Flight) -> int:
        info = self.registry.lookup(flight.icao)
        start, end = to_datetime(flight.start), to_datetime(flight.end)
        aircraft = db.query(ADSBAircraft).filter_by(icao=flight.icao).first()
        if aircraft is None:
            aircraft = ADSBAircraft(icao=flight.icao, first_seen=start, total_frames=0, total_tracks=0)
            db.add(aircraft)
        aircraft.last_seen = end
        aircraft.callsign = flight.callsign or aircraft.callsign
        aircraft.registration = info['registration']
        aircraft.aircraft_type = (info['type_name'] or info['type'] or '')[:50] or None
        aircraft.operator = (self.registry.operator(flight.callsign, flight.icao) or '')[:100] or None
        aircraft.total_frames += flight.messages - flight.saved_messages

        row = db.get(ADSBTrack, flight.row_id) if flight.row_id else None
        if row is None:
            row = ADSBTrack(icao=flight.icao, start_time=start)
            db.add(row)
            aircraft.total_tracks += 1
        points = flight.track()
        row.callsign = flight.callsign
        row.end_time = end
        row.duration_minutes = round((flight.end - flight.start) / 60)
        row.waypoint_count = len(points)
        row.waypoints = json.dumps(points, separators=(',', ':'))
        row.max_altitude = flight.max_altitude
        row.max_speed = flight.max_speed
        row.distance_km = round(sum(distance_and_bearing(a[1:3], b[1:3])[0] for a, b in zip(points, points[1:])))
        db.flush()
        return row.id

    @staticmethod
    def _save_range(db, best: Dict[Tuple[int, int, int], tuple]):
        for key, (distance, lat, lon, altitude, icao) in best.items():
            row = db.get(ADSBRange, key)
            if row is None:
                row = ADSBRange(setup_id=key[0], hour=key[1], sector=key[2], distance_km=-1)
                db.add(row)
            if distance > row.distance_km:
                row.distance_km, row.latitude, row.longitude = distance, lat, lon
                row.altitude, row.icao = altitude, icao

    # --- Changes by the user ----------------------------------------------

    def set_receiver(self, receiver: Position):
        """Use another antenna position, also for the ranges measured so far."""
        self.receiver = receiver
        best = {}
        with self.session_factory() as db:
            measured = [((row.setup_id, row.hour),
                         (row.latitude, row.longitude, row.altitude, row.icao)) for row in db.query(ADSBRange)]
            measured += [(key[:2], value[1:]) for key, value in self._range.items()]
            for period, point in measured:
                distance, bearing = distance_and_bearing(receiver, point[:2])
                key = (*period, sector_of(bearing))
                if key not in best or distance > best[key][0]:
                    best[key] = (distance, *point)
            db.query(ADSBRange).delete()
            db.expire_all()
            self._save_range(db, best)
            db.commit()
        self._range = {}

    def start_setup(self, name: str) -> int:
        """Measure range and reception separately from now on."""
        with self.session_factory() as db:
            setup = ADSBSetup(name=name, started_at=int(self.clock()))
            db.add(setup)
            db.commit()
            self.setup_id = setup.id
        return self.setup_id

    def rename_setup(self, setup_id: int, name: str) -> bool:
        with self.session_factory() as db:
            setup = db.get(ADSBSetup, setup_id)
            if setup:
                setup.name = name
                db.commit()
            return setup is not None

    def set_favourite(self, icao: str, favourite: bool):
        with self.session_factory() as db:
            row = db.query(ADSBAircraft).filter_by(icao=icao).first()
            if row is None:
                row = ADSBAircraft(icao=icao, total_frames=0, total_tracks=0)
                db.add(row)
            row.is_favorite = favourite
            db.commit()
        (self.favourites.add if favourite else self.favourites.discard)(icao)
        if favourite and icao in self.active:
            self.active[icao].alerted.add('favourite')     # the user is looking at it

    def set_alert_settings(self, settings: dict):
        with self.session_factory() as db:
            row = self._alert_setting(db)
            if row is None:
                row = AppSetting(app_id='adsb', key='alerts')
                db.add(row)
            row.value = json.dumps(settings)
            db.commit()
        self.alert_settings = settings

    # --- Reading ----------------------------------------------------------

    def trails(self) -> Dict[str, List[list]]:
        """Track so far of every aircraft in the air now."""
        return {icao: flight.track() for icao, flight in list(self.active.items())}

    def flights(self, search: str = '', before: Optional[int] = None, limit: int = 50) -> List[dict]:
        """Newest flights first; before is the id of the last one already shown."""
        with self.session_factory() as db:
            query = (db.query(ADSBTrack, ADSBAircraft)
                     .outerjoin(ADSBAircraft, ADSBAircraft.icao == ADSBTrack.icao))
            if search:
                query = query.filter(or_(*(column.contains(search, autoescape=True) for column in (
                    ADSBTrack.icao, ADSBTrack.callsign, ADSBAircraft.registration,
                    ADSBAircraft.aircraft_type, ADSBAircraft.operator))))
            if before:
                query = query.filter(ADSBTrack.id < before)
            return [self._flight_info(track, aircraft)
                    for track, aircraft in query.order_by(ADSBTrack.id.desc()).limit(limit)]

    def flight(self, flight_id: int) -> Optional[dict]:
        with self.session_factory() as db:
            track = db.get(ADSBTrack, flight_id)
            if track is None:
                return None
            aircraft = db.query(ADSBAircraft).filter_by(icao=track.icao).first()
            return {**self._flight_info(track, aircraft), 'track': json.loads(track.waypoints)}

    def _flight_info(self, track, aircraft) -> dict:
        info = self.registry.lookup(track.icao)
        return {
            'id': track.id, 'icao': track.icao, 'callsign': track.callsign,
            'registration': info['registration'], 'type': info['type'], 'type_name': info['type_name'],
            'operator': self.registry.operator(track.callsign, track.icao),
            'start': to_timestamp(track.start_time), 'end': to_timestamp(track.end_time),
            'points': track.waypoint_count, 'max_altitude': track.max_altitude,
            'max_speed': track.max_speed, 'distance_km': track.distance_km,
            'times_seen': aircraft.total_tracks if aircraft else 1,
        }

    def alerts(self, limit: int = 50) -> List[dict]:
        with self.session_factory() as db:
            stored = [{'time': row.time, 'kind': row.kind, 'icao': row.icao,
                       'callsign': row.callsign, 'detail': row.detail}
                      for row in db.query(ADSBAlert).order_by(ADSBAlert.time.desc()).limit(limit)]
        known = {(alert['time'], alert['icao'], alert['kind']) for alert in stored}
        fresh = [alert for alert in list(self._new_alerts)
                 if (alert['time'], alert['icao'], alert['kind']) not in known]
        return (fresh[::-1] + stored)[:limit]

    def setups(self) -> List[dict]:
        """Antenna setups, newest first, with what each of them received."""
        with self.session_factory() as db:
            reception = {row[0]: row[1:] for row in db.query(
                ADSBReception.setup_id, func.sum(ADSBReception.seconds), func.sum(ADSBReception.messages))
                .group_by(ADSBReception.setup_id)}
            sectors: Dict[int, List[dict]] = {}
            # SQLite returns the other columns of the row that holds the maximum
            for row in db.query(ADSBRange.setup_id, ADSBRange.sector, func.max(ADSBRange.distance_km),
                                ADSBRange.latitude, ADSBRange.longitude, ADSBRange.altitude,
                                ADSBRange.icao).group_by(ADSBRange.setup_id, ADSBRange.sector):
                sectors.setdefault(row[0], []).append({
                    'bearing': row[1] * SECTOR_DEGREES, 'distance_km': round(row[2], 1),
                    'lat': row[3], 'lon': row[4], 'altitude': row[5], 'icao': row[6]})
            result = []
            for setup in db.query(ADSBSetup).order_by(ADSBSetup.id.desc()):
                seconds, messages = reception.get(setup.id, (0, 0))
                found = sectors.get(setup.id, [])
                distances = sorted(sector['distance_km'] for sector in found)
                result.append({
                    'id': setup.id, 'name': setup.name, 'started_at': setup.started_at,
                    'hours': round(seconds / 3600, 1),
                    'messages_per_second': round(messages / seconds, 1) if seconds else None,
                    'max_km': distances[-1] if distances else None,
                    'median_km': distances[len(distances) // 2] if distances else None,
                    'sectors': found})
            return result

    def statistics(self, since: float, bucket: int, offset: int = 0) -> dict:
        """
        Totals since a moment, and per bucket of so many seconds.
        offset is the time zone in seconds, so days start at local midnight.
        """
        def bucket_of(moment):
            return int((moment + offset) // bucket * bucket - offset)

        buckets: Dict[int, dict] = {}
        for start in range(bucket_of(since), int(self.clock()) + 1, bucket):
            buckets[start] = {'start': start, 'messages': 0, 'aircraft': set(), 'max_km': None}
        first = min(buckets, default=int(since))

        with self.session_factory() as db:
            for row in db.query(ADSBReception).filter(ADSBReception.hour >= first // 3600):
                entry = buckets.get(bucket_of(row.hour * 3600))
                if entry:
                    entry['messages'] += row.messages
            farthest = None
            for row in db.query(ADSBRange).filter(ADSBRange.hour >= first // 3600):
                entry = buckets.get(bucket_of(row.hour * 3600))
                if entry and row.distance_km > (entry['max_km'] or 0):
                    entry['max_km'] = round(row.distance_km, 1)
                if farthest is None or row.distance_km > farthest.distance_km:
                    farthest = row
            flights = db.query(ADSBTrack.icao, ADSBTrack.callsign, ADSBTrack.start_time, ADSBTrack.end_time)\
                .filter(ADSBTrack.end_time >= to_datetime(first)).all()
            total_aircraft = db.query(ADSBAircraft).filter(ADSBAircraft.total_tracks > 0).count()

        operators: Dict[str, set] = {}
        types: Dict[str, set] = {}
        for icao, callsign, start, end in flights:
            moment = max(bucket_of(to_timestamp(start)), first)
            while moment <= to_timestamp(end):
                if moment in buckets:
                    buckets[moment]['aircraft'].add(icao)
                moment += bucket
            operator, kind = self.registry.operator(callsign, icao), self.registry.lookup(icao)['type_name']
            if operator:
                operators.setdefault(operator, set()).add(icao)
            if kind:
                types.setdefault(kind, set()).add(icao)

        def top(groups):
            ranked = sorted(groups.items(), key=lambda item: (-len(item[1]), item[0]))
            return [{'name': name, 'aircraft': len(icaos)} for name, icaos in ranked[:8]]

        return {
            'aircraft': len({icao for icao, *_ in flights}),
            'flights': len(flights),
            'messages': sum(entry['messages'] for entry in buckets.values()),
            'farthest': farthest and {
                'km': round(farthest.distance_km, 1), 'icao': farthest.icao, 'altitude': farthest.altitude,
                'bearing': farthest.sector * SECTOR_DEGREES, 'hour': farthest.hour * 3600},
            'total_aircraft': total_aircraft,
            'buckets': [{**entry, 'aircraft': len(entry['aircraft'])} for entry in buckets.values()],
            'operators': top(operators), 'types': top(types),
        }
