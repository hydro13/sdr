#!/usr/bin/env python3
"""
APRS Log Parser for PortaPack Mayhem

Parses LOGS/APRS/APRS.TXT format:
APRS packets from amateur radio operators (position reports, weather, messages)

Example APRS packet formats:
- Position without timestamp: N0CALL>APRS,WIDE1-1:!4903.50N/07201.75W-Comment
- Position with timestamp: N0CALL>APRS,WIDE1-1:@092345z4903.50N/07201.75W>Comment
- Weather station: N0CALL>APRS:@092345z4903.50N/07201.75W_000/000g000t077r000
"""

import re
import csv
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class APRSStation:
    """Represents a detected APRS station with all known data."""
    callsign: str  # Amateur radio callsign (e.g., N0CALL)
    latitude: Optional[float] = None  # Decimal degrees
    longitude: Optional[float] = None  # Decimal degrees
    altitude: Optional[int] = None  # Meters (if available)
    symbol_table: Optional[str] = None  # '/' (primary) or '\' (alternate)
    symbol_code: Optional[str] = None  # Single character icon code
    comment: Optional[str] = None  # Free text comment
    speed: Optional[int] = None  # km/h (if available)
    heading: Optional[int] = None  # Degrees (if available)
    last_seen: Optional[datetime] = None
    packets_received: int = 0
    raw_packets: List[str] = field(default_factory=list)  # Last 10 packets

    # Weather data (if station is weather station)
    temperature: Optional[float] = None  # Celsius
    wind_speed: Optional[int] = None  # km/h
    wind_direction: Optional[int] = None  # Degrees

    # Position history for track replay (timestamp, lat, lon, alt, speed, heading)
    position_history: List[Tuple[datetime, float, float, Optional[int], Optional[int], Optional[int]]] = field(default_factory=list)

    def update_from_packet(self, packet: str, timestamp: Optional[datetime] = None):
        """Update station data from a parsed APRS packet."""
        # Update timestamp
        if timestamp:
            self.last_seen = timestamp
        else:
            self.last_seen = datetime.now()

        # Track if position changed (for history recording)
        position_changed = False
        old_lat, old_lon = self.latitude, self.longitude

        # Parse packet will be done by parser, this receives parsed data
        # This method is called AFTER parsing in parse_packet()

        # Keep last 10 raw packets
        self.raw_packets.append(packet)
        if len(self.raw_packets) > 10:
            self.raw_packets = self.raw_packets[-10:]

        self.packets_received += 1

    def update_position(self, lat: float, lon: float, alt: Optional[int] = None):
        """Update position and record in history if changed."""
        position_changed = (lat != self.latitude or lon != self.longitude)

        self.latitude = lat
        self.longitude = lon
        if alt is not None:
            self.altitude = alt

        # Record position history if position changed
        if position_changed and self.last_seen:
            self.position_history.append((
                self.last_seen,
                self.latitude,
                self.longitude,
                self.altitude,
                self.speed,
                self.heading
            ))

    def get_track(self) -> List[Dict]:
        """
        Get complete station track as list of waypoints.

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
        parts = [f"Call:{self.callsign}"]

        if self.latitude is not None and self.longitude is not None:
            parts.append(f"Pos:({self.latitude:.4f},{self.longitude:.4f})")

        if self.altitude is not None:
            parts.append(f"Alt:{self.altitude}m")

        if self.symbol_table and self.symbol_code:
            parts.append(f"Symbol:{self.symbol_table}{self.symbol_code}")

        if self.speed is not None:
            parts.append(f"Spd:{self.speed}km/h")

        if self.heading is not None:
            parts.append(f"Hdg:{self.heading}°")

        if self.comment:
            parts.append(f"Comment:{self.comment[:30]}")

        if self.last_seen:
            parts.append(f"Seen:{self.last_seen.strftime('%H:%M:%S')}")

        parts.append(f"Packets:{self.packets_received}")

        return " ".join(parts)


class APRSParser:
    """Parser for PortaPack Mayhem APRS logs."""

    def __init__(self, log_positions: bool = True, log_dir: Optional[Path] = None):
        self.stations: Dict[str, APRSStation] = {}
        self.log_positions = log_positions

        # Setup position logging
        if log_positions:
            if log_dir is None:
                # Default to logs/APRS directory
                log_dir = Path(__file__).parent.parent.parent.parent / "logs" / "APRS"
            log_dir.mkdir(parents=True, exist_ok=True)

            # Create position log file with timestamp
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            self.position_log_file = log_dir / f"position_log_{timestamp}.csv"

            # Write CSV header
            with open(self.position_log_file, 'w', newline='', encoding='utf-8') as f:
                writer = csv.writer(f)
                writer.writerow([
                    'timestamp', 'callsign', 'latitude', 'longitude', 'altitude',
                    'speed', 'heading', 'symbol_table', 'symbol_code', 'comment'
                ])
        else:
            self.position_log_file = None

        # Regex patterns for APRS packet parsing
        # Basic packet format: CALLSIGN>DESTINATION,PATH:DATA
        self.packet_pattern = re.compile(
            r'^([A-Z0-9\-]+)>([A-Z0-9\-]+)(?:,([^:]+))?:(.+)$'
        )

        # Position without timestamp: !DDMM.mmN/DDDMM.mmWS
        # or with timestamp: @DHM/DDMM.mmN/DDDMM.mmWS
        # Symbol table: / or \
        # Symbol code: single char
        self.position_pattern = re.compile(
            r'[@!=]'  # Data type identifier
            r'(?:\d{6}[zh/])?'  # Optional timestamp (DHM, HMS, or zulu)
            r'(\d{2})(\d{2}\.\d{2})([NS])'  # Latitude DDMM.mmN/S
            r'([/\\])'  # Symbol table (/ or \ - backslash escaped!)
            r'(\d{3})(\d{2}\.\d{2})([EW])'  # Longitude DDDMM.mmE/W
            r'(.)'  # Symbol code
            r'(.*)$'  # Comment/course/speed/altitude
        )

    def parse_packet(self, packet: str, timestamp: Optional[datetime] = None) -> Optional[str]:
        """
        Parse a single APRS packet and update station database.
        Returns callsign if successful, None otherwise.

        Args:
            packet: Raw APRS packet string
            timestamp: Optional timestamp (if not provided, uses current time)

        Returns:
            Callsign if successful, None otherwise
        """
        packet = packet.strip()
        if not packet:
            return None

        # Parse basic packet structure
        match = self.packet_pattern.match(packet)
        if not match:
            return None

        callsign, destination, path, data = match.groups()

        # Get or create station
        if callsign not in self.stations:
            self.stations[callsign] = APRSStation(callsign=callsign)

        station = self.stations[callsign]

        # Parse position data if present
        pos_match = self.position_pattern.match(data)
        if pos_match:
            lat_deg, lat_min, lat_dir, sym_table, lon_deg, lon_min, lon_dir, sym_code, comment = pos_match.groups()

            # Convert DDMM.mm to decimal degrees
            latitude = self._convert_to_decimal(int(lat_deg), float(lat_min), lat_dir)
            longitude = self._convert_to_decimal(int(lon_deg), float(lon_min), lon_dir)

            # Update station position
            station.update_position(latitude, longitude)
            station.symbol_table = sym_table
            station.symbol_code = sym_code
            station.comment = comment.strip() if comment else None

            # Log position to CSV file
            if self.log_positions and self.position_log_file:
                self._log_position(station)

            # Try to extract course/speed from comment
            # Format: 123/456 (course/speed in knots, optionally /A=000123 for altitude)
            course_speed_match = re.search(r'(\d{3})/(\d{3})', comment)
            if course_speed_match:
                heading = int(course_speed_match.group(1))
                speed_knots = int(course_speed_match.group(2))
                station.heading = heading if heading != 0 else None
                station.speed = int(speed_knots * 1.852) if speed_knots != 0 else None  # Convert knots to km/h

            # Try to extract altitude
            alt_match = re.search(r'/A=(\d{6})', comment)
            if alt_match:
                altitude_feet = int(alt_match.group(1))
                station.altitude = int(altitude_feet * 0.3048)  # Convert feet to meters

        # Update station metadata
        station.update_from_packet(packet, timestamp)

        return callsign

    def _convert_to_decimal(self, degrees: int, minutes: float, direction: str) -> float:
        """
        Convert APRS lat/lon format (DDMM.mm) to decimal degrees.

        Args:
            degrees: Degrees (DD or DDD)
            minutes: Minutes with decimal (MM.mm)
            direction: N/S/E/W

        Returns:
            Decimal degrees (negative for S/W)
        """
        decimal = degrees + (minutes / 60.0)

        # Make negative for South/West
        if direction in ('S', 'W'):
            decimal = -decimal

        return decimal

    def parse_file(self, file_path: str, tail_lines: Optional[int] = None):
        """
        Parse APRS log file.

        Args:
            file_path: Path to APRS.TXT file
            tail_lines: If specified, only parse last N lines (for recent stations)
        """
        try:
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                if tail_lines:
                    # Read only last N lines (more efficient for large files)
                    lines = self._tail_file(f, tail_lines)
                else:
                    lines = f.readlines()

            for line in lines:
                self.parse_packet(line)

        except Exception as e:
            raise IOError(f"Failed to parse {file_path}: {e}")

    def _tail_file(self, file, n: int) -> List[str]:
        """Read last N lines of file efficiently."""
        lines = file.readlines()
        return lines[-n:] if len(lines) > n else lines

    def get_stations_list(self,
                         recent_seconds: Optional[int] = None,
                         sort_by: str = 'last_seen') -> List[APRSStation]:
        """
        Get list of stations, optionally filtered by recency.

        Args:
            recent_seconds: Only return stations seen in last N seconds
            sort_by: Sort key ('last_seen', 'callsign', 'packets')

        Returns:
            List of APRSStation objects
        """
        stations_list = list(self.stations.values())

        # Filter by recency
        if recent_seconds:
            from datetime import timedelta
            cutoff = datetime.now() - timedelta(seconds=recent_seconds)
            stations_list = [
                st for st in stations_list
                if st.last_seen and st.last_seen >= cutoff
            ]

        # Sort
        if sort_by == 'last_seen':
            stations_list.sort(key=lambda st: st.last_seen or datetime.min, reverse=True)
        elif sort_by == 'callsign':
            stations_list.sort(key=lambda st: st.callsign)
        elif sort_by == 'packets':
            stations_list.sort(key=lambda st: st.packets_received, reverse=True)

        return stations_list

    def get_station_by_callsign(self, callsign: str) -> Optional[APRSStation]:
        """Get specific station by callsign."""
        return self.stations.get(callsign.upper())

    def _log_position(self, station: APRSStation):
        """Log station position to CSV file."""
        try:
            with open(self.position_log_file, 'a', newline='', encoding='utf-8') as f:
                writer = csv.writer(f)
                writer.writerow([
                    station.last_seen.isoformat() if station.last_seen else '',
                    station.callsign,
                    station.latitude,
                    station.longitude,
                    station.altitude if station.altitude else '',
                    station.speed if station.speed else '',
                    station.heading if station.heading else '',
                    station.symbol_table if station.symbol_table else '',
                    station.symbol_code if station.symbol_code else '',
                    station.comment if station.comment else ''
                ])
        except Exception as e:
            # Don't crash if logging fails
            print(f"[WARNING] Failed to log position: {e}")

    def clear(self):
        """Clear all station data."""
        self.stations.clear()
