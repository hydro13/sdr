#!/usr/bin/env python3
"""
ADS-B Log Parser for PortaPack Mayhem

Parses LOGS/ADSB.TXT format:
20251121232500 8D76CEF3EA3CA85D073C08B291C3 ICAO:76CEF3 Alt:31000 Lat:50.9544982 Lon:4.3914794
"""

import re
import time
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass, field
from datetime import datetime, timedelta


@dataclass
class Aircraft:
    """Represents a detected aircraft with all known data."""
    icao: str  # 24-bit ICAO address (hex)
    callsign: Optional[str] = None
    altitude: Optional[int] = None  # feet
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    heading: Optional[int] = None  # degrees
    speed: Optional[int] = None  # knots
    vertical_rate: Optional[int] = None  # ft/min
    squawk: Optional[str] = None  # transponder code
    emergency: int = 0  # ADS-B emergency state, 0 = none
    category: Optional[str] = None  # emitter category, e.g. A7 = rotorcraft
    on_ground: bool = False
    last_seen: Optional[datetime] = None
    position_time: Optional[float] = None  # time.monotonic() when the position was parsed
    frames_received: int = 0
    raw_frames: List[str] = field(default_factory=list)  # Last 10 frames

    # Position history for track replay (timestamp, lat, lon, alt, speed, heading)
    position_history: List[Tuple[datetime, float, float, Optional[int], Optional[int], Optional[int]]] = field(default_factory=list)

    def update_from_line(self, timestamp: str, hex_data: str, fields: Dict[str, str]):
        """Update aircraft data from a parsed log line."""
        # Update timestamp
        try:
            self.last_seen = datetime.strptime(timestamp, "%Y%m%d%H%M%S")
        except ValueError:
            pass

        # Track if position changed (for history recording)
        position_changed = False
        old_lat, old_lon = self.latitude, self.longitude

        # Update fields if present
        if 'Alt' in fields:
            try:
                self.altitude = int(fields['Alt'])
                self.on_ground = False
            except ValueError:
                pass

        if 'Lat' in fields:
            try:
                new_lat = float(fields['Lat'])
                if new_lat != self.latitude:
                    position_changed = True
                self.latitude = new_lat
            except ValueError:
                pass

        if 'Lon' in fields:
            try:
                new_lon = float(fields['Lon'])
                if new_lon != self.longitude:
                    position_changed = True
                self.longitude = new_lon
            except ValueError:
                pass

        if 'Lat' in fields and 'Lon' in fields:
            self.position_time = time.monotonic()

        if 'Hdg' in fields:
            try:
                self.heading = int(fields['Hdg'])
            except ValueError:
                pass

        if 'Spd' in fields:
            try:
                self.speed = int(fields['Spd'])
            except ValueError:
                pass

        if 'Vrate' in fields:
            try:
                self.vertical_rate = int(fields['Vrate'])
            except ValueError:
                pass

        if 'Squawk' in fields:
            self.squawk = fields['Squawk']

        if 'Emerg' in fields:
            try:
                self.emergency = int(fields['Emerg'])
            except ValueError:
                pass

        if 'Cat' in fields:
            self.category = fields['Cat']

        if fields.get('Gnd') == '1':
            self.on_ground = True

        # Callsign is special - it's just text without a key
        # Example: "8D4D22B2234994B5CC52E08A5537 ICAO:4D22B2 RYR53EK"
        if 'callsign' in fields:
            self.callsign = fields['callsign']

        # Record position history if position changed and we have valid coordinates
        if position_changed and self.latitude is not None and self.longitude is not None and self.last_seen:
            self.position_history.append((
                self.last_seen,
                self.latitude,
                self.longitude,
                self.altitude,
                self.speed,
                self.heading
            ))

        # Keep last 10 raw frames
        self.raw_frames.append(hex_data)
        if len(self.raw_frames) > 10:
            self.raw_frames = self.raw_frames[-10:]

        self.frames_received += 1

    def get_track(self) -> List[Dict]:
        """
        Get complete flight track as list of waypoints.

        Returns:
            List of dicts with keys: timestamp, lat, lon, altitude, speed, heading
        """
        return [
            {
                'timestamp': ts.isoformat(),
                'lat': lat,
                'lon': lon,
                'altitude': alt,
                'speed': spd,
                'heading': hdg
            }
            for ts, lat, lon, alt, spd, hdg in self.position_history
        ]

    def __str__(self):
        parts = [f"ICAO:{self.icao}"]

        if self.callsign:
            parts.append(f"Call:{self.callsign}")

        if self.altitude is not None:
            parts.append(f"Alt:{self.altitude}ft")

        if self.latitude is not None and self.longitude is not None:
            parts.append(f"Pos:({self.latitude:.4f},{self.longitude:.4f})")

        if self.speed is not None:
            parts.append(f"Spd:{self.speed}kt")

        if self.heading is not None:
            parts.append(f"Hdg:{self.heading}°")

        if self.vertical_rate is not None:
            vs_sign = "UP" if self.vertical_rate > 0 else "DN" if self.vertical_rate < 0 else "LV"
            parts.append(f"VS:{vs_sign}{abs(self.vertical_rate)}fpm")

        if self.squawk:
            parts.append(f"Sqwk:{self.squawk}")

        if self.last_seen:
            parts.append(f"Seen:{self.last_seen.strftime('%H:%M:%S')}")

        parts.append(f"Frames:{self.frames_received}")

        return " ".join(parts)


class ADSBParser:
    """Parser for PortaPack Mayhem ADS-B logs."""

    def __init__(self):
        self.aircraft: Dict[str, Aircraft] = {}
        # Regex for line format
        self.line_pattern = re.compile(
            r'^(\d{14})\s+([0-9A-F]+)\s+ICAO:([0-9A-F]{6})\s*(.*)$'
        )

    def parse_line(self, line: str) -> Optional[str]:
        """
        Parse a single log line and update aircraft database.
        Returns ICAO code if successful, None otherwise.
        """
        line = line.strip()
        if not line:
            return None

        match = self.line_pattern.match(line)
        if not match:
            return None

        timestamp, hex_data, icao, rest = match.groups()

        # Parse remaining fields
        fields = {}

        # Look for key:value pairs
        for field_match in re.finditer(r'(\w+):([^\s]+)', rest):
            key, value = field_match.groups()
            fields[key] = value

        # Check for callsign (alphanumeric string without key)
        # It's usually 7-8 characters, all caps
        callsign_match = re.search(r'(?:^|\s)([A-Z0-9]{3,8})(?:\s|$)', rest)
        if callsign_match:
            potential_callsign = callsign_match.group(1)
            # Make sure it's not a field name we already parsed
            if potential_callsign not in ['ICAO', 'Alt', 'Lat', 'Lon', 'Type', 'Hdg', 'Spd', 'Vrate', 'Squawk']:
                fields['callsign'] = potential_callsign

        # Get or create aircraft
        if icao not in self.aircraft:
            self.aircraft[icao] = Aircraft(icao=icao)

        # Update aircraft data
        self.aircraft[icao].update_from_line(timestamp, hex_data, fields)

        return icao

    def parse_file(self, file_path: str, tail_lines: Optional[int] = None):
        """
        Parse ADS-B log file.

        Args:
            file_path: Path to ADSB.TXT file
            tail_lines: If specified, only parse last N lines (for recent aircraft)
        """
        try:
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                if tail_lines:
                    # Read only last N lines (more efficient for large files)
                    lines = self._tail_file(f, tail_lines)
                else:
                    lines = f.readlines()

            for line in lines:
                self.parse_line(line)

        except Exception as e:
            raise IOError(f"Failed to parse {file_path}: {e}")

    def _tail_file(self, file, n: int) -> List[str]:
        """Read last N lines of file efficiently."""
        # Simple implementation - for large files, use more efficient method
        lines = file.readlines()
        return lines[-n:] if len(lines) > n else lines

    def get_aircraft_list(self,
                         recent_seconds: Optional[int] = None,
                         sort_by: str = 'last_seen') -> List[Aircraft]:
        """
        Get list of aircraft, optionally filtered by recency.

        Args:
            recent_seconds: Only return aircraft seen in last N seconds
            sort_by: Sort key ('last_seen', 'altitude', 'frames', 'icao')

        Returns:
            List of Aircraft objects
        """
        aircraft_list = list(self.aircraft.values())

        # Filter by recency
        if recent_seconds:
            cutoff = datetime.now() - timedelta(seconds=recent_seconds)
            aircraft_list = [
                ac for ac in aircraft_list
                if ac.last_seen and ac.last_seen >= cutoff
            ]

        # Sort
        if sort_by == 'last_seen':
            aircraft_list.sort(key=lambda ac: ac.last_seen or datetime.min, reverse=True)
        elif sort_by == 'altitude':
            aircraft_list.sort(key=lambda ac: ac.altitude or -1, reverse=True)
        elif sort_by == 'frames':
            aircraft_list.sort(key=lambda ac: ac.frames_received, reverse=True)
        elif sort_by == 'icao':
            aircraft_list.sort(key=lambda ac: ac.icao)

        return aircraft_list

    def get_aircraft_by_icao(self, icao: str) -> Optional[Aircraft]:
        """Get specific aircraft by ICAO code."""
        return self.aircraft.get(icao.upper())

    def forget_older_than(self, seconds: float):
        """Drop aircraft not heard for this long, so memory use stays bounded."""
        cutoff = datetime.now() - timedelta(seconds=seconds)
        self.aircraft = {icao: ac for icao, ac in self.aircraft.items()
                         if ac.last_seen and ac.last_seen >= cutoff}

    def clear(self):
        """Clear all aircraft data."""
        self.aircraft.clear()
