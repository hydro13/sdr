"""
Aircraft position tracking from ADS-B messages.

A single ADS-B position message only holds a position within a grid cell
(Compact Position Reporting). An absolute position needs either a recent
even/odd message pair, or an earlier position of the same aircraft.
Aircraft on the ground use smaller cells, so their pair decoding also needs a
rough reference: the aircraft's own earlier position or the receiver location.
"""

import math
from dataclasses import dataclass, field
from typing import Dict, Optional, Tuple

import pyModeS as pms

Position = Tuple[float, float]


def distance_km(a: Position, b: Position) -> float:
    """Great-circle distance between two (lat, lon) points."""
    lat1, lon1, lat2, lon2 = map(math.radians, (*a, *b))
    h = (math.sin((lat2 - lat1) / 2) ** 2
         + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2)
    return 2 * 6371.0 * math.asin(min(1.0, math.sqrt(h)))


@dataclass
class _Track:
    on_ground: bool = False
    frames: Dict[int, Tuple[str, float]] = field(default_factory=dict)  # odd flag -> (msg, time)
    position: Optional[Position] = None
    position_time: float = 0.0
    last_seen: float = 0.0


class PositionTracker:
    """Turns position messages into latitude/longitude, per aircraft."""

    PAIR_WINDOW_AIR = 10.0        # s between even and odd message
    PAIR_WINDOW_GROUND = 25.0
    REFERENCE_MAX_AGE = 60.0      # s an earlier position is used for single messages
    FORGET_AFTER = 600.0          # s without position messages
    MAX_RANGE_KM = 600.0          # beyond radio horizon of any aircraft
    MAX_SPEED_KM_S = 0.4          # ~1440 km/h
    JUMP_MARGIN_KM = 2.0

    def __init__(self, receiver: Optional[Position] = None):
        self.receiver = receiver
        self._tracks: Dict[str, _Track] = {}

    def update(self, icao: str, msg: str, now: float) -> Optional[Position]:
        """
        Process one position message (type code 5-18 or 20-22).

        now is a time in seconds that increases between messages.
        Returns (lat, lon), or None when the position is not known yet.
        """
        track = self._tracks.get(icao)
        if track is None:
            self._forget_old(now)
            track = self._tracks[icao] = _Track()
        track.last_seen = now

        on_ground = 5 <= pms.typecode(msg) <= 8
        if on_ground != track.on_ground:
            # Air and ground messages use different grids and cannot be paired
            track.frames.clear()
            track.on_ground = on_ground
        track.frames[pms.adsb.oe_flag(msg)] = (msg, now)

        position = self._from_pair(track)
        if position is None and track.position and now - track.position_time <= self.REFERENCE_MAX_AGE:
            position = pms.adsb.position_with_ref(msg, *track.position)
        if position is None:
            return None

        if not self._plausible(track, position, now):
            # Either this message or the earlier position is wrong: start over
            track.position = None
            track.frames.clear()
            return None

        track.position = position
        track.position_time = now
        return position

    def _from_pair(self, track: _Track) -> Optional[Position]:
        if len(track.frames) < 2:
            return None
        (even, t_even), (odd, t_odd) = track.frames[0], track.frames[1]
        window = self.PAIR_WINDOW_GROUND if track.on_ground else self.PAIR_WINDOW_AIR
        if abs(t_even - t_odd) > window:
            return None
        if not track.on_ground:
            return pms.adsb.airborne_position(even, odd, t_even, t_odd)
        reference = track.position or self.receiver
        if reference is None:
            return None
        return pms.adsb.surface_position(even, odd, t_even, t_odd, *reference)

    def _plausible(self, track: _Track, position: Position, now: float) -> bool:
        if not (-90 <= position[0] <= 90 and -180 <= position[1] <= 180):
            return False
        if self.receiver and distance_km(self.receiver, position) > self.MAX_RANGE_KM:
            return False
        if track.position:
            allowed = self.JUMP_MARGIN_KM + self.MAX_SPEED_KM_S * (now - track.position_time)
            return distance_km(track.position, position) <= allowed
        return True

    def _forget_old(self, now: float):
        self._tracks = {icao: t for icao, t in self._tracks.items()
                        if now - t.last_seen <= self.FORGET_AFTER}
