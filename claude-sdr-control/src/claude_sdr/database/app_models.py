"""
App-specific database models for Claude SDR Control.

These models support app-generated data, allowing each PortaPack app to:
- Store app-specific settings
- Save runtime data (tracks, captures, etc.)
- Create user notes
- Manage data files

Design Philosophy:
- Generic tables work for ALL apps
- App-specific data stored as JSON (flexible)
- Ready for migration of existing app data
- Supports future multi-user features
"""

from datetime import datetime
from typing import Optional
from sqlalchemy import String, Integer, Float, Boolean, DateTime, Text, ForeignKey, LargeBinary, Index
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .models import Base


# ============================================================================
# APP-SPECIFIC SETTINGS
# ============================================================================

class AppSetting(Base):
    """
    App-specific settings (separate from global user settings).

    Examples:
    - ADS-B: map_zoom_level, auto_follow_aircraft, replay_speed
    - APRS: frequency, call_sign, ssid
    - RDS: favorite_stations, scan_interval
    """
    __tablename__ = "app_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    app_id: Mapped[str] = mapped_column(String(50), nullable=False)  # 'adsb', 'aprs-rx', etc.
    user_id: Mapped[str] = mapped_column(String(50), default="default", nullable=False)
    key: Mapped[str] = mapped_column(String(100), nullable=False)
    value: Mapped[str] = mapped_column(Text, nullable=False)  # JSON-encoded
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=datetime.utcnow,
        onupdate=datetime.utcnow,
        nullable=False
    )

    __table_args__ = (
        Index('idx_app_settings_lookup', 'app_id', 'user_id', 'key'),
    )

    def __repr__(self) -> str:
        return f"<AppSetting(app={self.app_id}, key={self.key})>"


# ============================================================================
# APP DATA RECORDS
# ============================================================================

class AppDataRecord(Base):
    """
    Generic app data storage (flexible JSON-based records).

    Examples for ADS-B:
    - record_type='aircraft', data={'icao': '4405AB', 'callsign': 'RYR53EK', ...}
    - record_type='track', data={'icao': '4405AB', 'waypoints': [...], 'duration_minutes': 45}
    - record_type='session', data={'start_time': '...', 'aircraft_count': 25, 'frames': 7601}

    Examples for APRS:
    - record_type='station', data={'callsign': 'N0CALL', 'lat': ..., 'lon': ...}
    - record_type='message', data={'from': '...', 'to': '...', 'message': '...'}

    Examples for RDS:
    - record_type='station', data={'frequency': 95.5, 'pi_code': '...', 'name': 'BBC R1'}
    """
    __tablename__ = "app_data_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    app_id: Mapped[str] = mapped_column(String(50), nullable=False)
    user_id: Mapped[str] = mapped_column(String(50), default="default", nullable=False)
    record_type: Mapped[str] = mapped_column(String(50), nullable=False)  # 'aircraft', 'track', 'station', etc.
    record_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)  # e.g., ICAO code, callsign
    data: Mapped[str] = mapped_column(Text, nullable=False)  # JSON-encoded record data
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=datetime.utcnow,
        onupdate=datetime.utcnow,
        nullable=False
    )

    __table_args__ = (
        Index('idx_app_data_lookup', 'app_id', 'record_type', 'record_id'),
        Index('idx_app_data_user', 'user_id', 'app_id'),
    )

    def __repr__(self) -> str:
        return f"<AppDataRecord(app={self.app_id}, type={self.record_type}, id={self.record_id})>"


# ============================================================================
# APP FILES (Binary Data Storage)
# ============================================================================

class AppFile(Base):
    """
    App-generated files and binary data.

    Examples for ADS-B:
    - file_type='raw_log', filename='ADSB.TXT', content=<binary>
    - file_type='export', filename='flight_track_4405AB.kml', content=<binary>
    - file_type='screenshot', filename='map_20251122.png', content=<binary>

    Examples for APRS:
    - file_type='raw_log', filename='APRS.TXT', content=<binary>

    Note: For large files (>1MB), consider storing file_path instead of content.
    """
    __tablename__ = "app_files"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    app_id: Mapped[str] = mapped_column(String(50), nullable=False)
    user_id: Mapped[str] = mapped_column(String(50), default="default", nullable=False)
    file_type: Mapped[str] = mapped_column(String(50), nullable=False)  # 'raw_log', 'export', 'screenshot', etc.
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    mime_type: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)  # 'text/plain', 'application/json', etc.

    # Binary storage (for small files <1MB)
    content: Mapped[Optional[bytes]] = mapped_column(LargeBinary, nullable=True)

    # File path (for large files >1MB)
    file_path: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # Relative to app data directory

    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)

    __table_args__ = (
        Index('idx_app_files_lookup', 'app_id', 'file_type'),
    )

    def __repr__(self) -> str:
        return f"<AppFile(app={self.app_id}, type={self.file_type}, file={self.filename})>"


# ============================================================================
# USER NOTES (Per-App or Per-Record)
# ============================================================================

class UserNote(Base):
    """
    User-created notes attached to apps or specific records.

    Examples:
    - App-level note: "ADS-B reception improved after antenna adjustment"
    - Record-level note for aircraft: "This aircraft always flies at 31000ft Brussels-London route"
    - Record-level note for APRS station: "This is my home station, QTH: JO20KF"
    """
    __tablename__ = "user_notes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    app_id: Mapped[str] = mapped_column(String(50), nullable=False)
    user_id: Mapped[str] = mapped_column(String(50), default="default", nullable=False)

    # Optional: Link to specific record (NULL = app-level note)
    record_type: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    record_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)

    # Note content
    title: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    content: Mapped[str] = mapped_column(Text, nullable=False)

    # Metadata
    is_favorite: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    tags: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # JSON array of tags

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=datetime.utcnow,
        onupdate=datetime.utcnow,
        nullable=False
    )

    __table_args__ = (
        Index('idx_user_notes_lookup', 'app_id', 'record_type', 'record_id'),
        Index('idx_user_notes_favorites', 'user_id', 'is_favorite'),
    )

    def __repr__(self) -> str:
        return f"<UserNote(app={self.app_id}, record={self.record_id}, title={self.title})>"


# ============================================================================
# ADS-B SPECIFIC MODELS (Examples of App-Specific Tables)
# ============================================================================

class ADSBAircraft(Base):
    """
    ADS-B aircraft database (optional dedicated table for better performance).

    This is an EXAMPLE of how apps can create dedicated tables for
    structured data that's frequently queried. Apps can choose between:
    1. Generic AppDataRecord (flexible, JSON-based)
    2. Dedicated table (structured, better performance, type-safe)

    For ADS-B, we provide both options:
    - Quick prototyping: Use AppDataRecord with record_type='aircraft'
    - Production/performance: Use this dedicated ADSBAircraft table
    """
    __tablename__ = "adsb_aircraft"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    icao: Mapped[str] = mapped_column(String(6), unique=True, nullable=False)  # 24-bit hex code

    # Aircraft identification
    registration: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    callsign: Mapped[Optional[str]] = mapped_column(String(8), nullable=True)
    aircraft_type: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)  # e.g., "Boeing 737-800"
    operator: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)  # Airline/operator name

    # Tracking metadata
    first_seen: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    last_seen: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    total_frames: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_tracks: Mapped[int] = mapped_column(Integer, default=0, nullable=False)  # How many times tracked

    # User data
    is_favorite: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    user_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    __table_args__ = (
        Index('idx_aircraft_icao', 'icao'),
        Index('idx_aircraft_favorites', 'is_favorite'),
    )

    def __repr__(self) -> str:
        return f"<ADSBAircraft(icao={self.icao}, callsign={self.callsign}, type={self.aircraft_type})>"


class SpectrumPreset(Base):
    """
    Gateway Spectrum Analyzer frequency presets.

    User-managed list of frequencies for antenna testing and signal monitoring.
    Examples: FM Radio, APRS, ADS-B, LoRa, ISM bands, custom frequencies.
    """
    __tablename__ = "spectrum_presets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    frequency_mhz: Mapped[float] = mapped_column(Float, nullable=False)  # Frequency in MHz
    label: Mapped[str] = mapped_column(String(100), nullable=False)  # Display name
    description: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)  # Optional description
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)  # Can be disabled
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)  # Display order
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)

    __table_args__ = (
        Index('idx_spectrum_presets_active', 'is_active', 'sort_order'),
    )

    def __repr__(self) -> str:
        return f"<SpectrumPreset(freq={self.frequency_mhz} MHz, label={self.label})>"


class ADSBTrack(Base):
    """
    ADS-B flight tracks (historical position data).

    Stores complete flight tracks for replay and analysis.
    Each track is a sequence of waypoints (timestamp, lat, lon, alt, speed, heading).
    """
    __tablename__ = "adsb_tracks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    icao: Mapped[str] = mapped_column(String(6), nullable=False)
    callsign: Mapped[Optional[str]] = mapped_column(String(8), nullable=True)

    # Track metadata
    start_time: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    end_time: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    duration_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    waypoint_count: Mapped[int] = mapped_column(Integer, nullable=False)

    # Track data (JSON array of waypoints, compact because there are many)
    # Format: [[unix time, lat, lon, altitude ft, speed kt, heading], ...]
    waypoints: Mapped[str] = mapped_column(Text, nullable=False)  # JSON-encoded

    # Statistics
    max_altitude: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    max_speed: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    distance_km: Mapped[Optional[float]] = mapped_column(Integer, nullable=True)

    # User metadata
    is_favorite: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)

    __table_args__ = (
        Index('idx_tracks_icao', 'icao'),
        Index('idx_tracks_time', 'start_time', 'end_time'),
        Index('idx_tracks_favorites', 'is_favorite'),
    )

    def __repr__(self) -> str:
        return f"<ADSBTrack(icao={self.icao}, start={self.start_time}, waypoints={self.waypoint_count})>"


class ADSBNetworkTrack(Base):
    """
    Flights around Brussels Airport as received by other people.

    Kept apart from adsb_tracks, which only holds what this receiver heard.
    """
    __tablename__ = "adsb_network_tracks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    source: Mapped[str] = mapped_column(String(20), nullable=False)  # adsb.fi or adsb.lol
    icao: Mapped[str] = mapped_column(String(7), nullable=False)
    callsign: Mapped[Optional[str]] = mapped_column(String(8), nullable=True)
    start_time: Mapped[float] = mapped_column(Float, nullable=False)  # unix time
    end_time: Mapped[float] = mapped_column(Float, nullable=False)
    waypoint_count: Mapped[int] = mapped_column(Integer, nullable=False)
    waypoints: Mapped[str] = mapped_column(Text, nullable=False)  # as in adsb_tracks

    __table_args__ = (
        Index('idx_network_tracks_time', 'start_time', 'end_time'),
    )


class ADSBAirportDay(Base):
    """Flights to and from an airport on one day, worked out from the worldwide archive."""
    __tablename__ = "adsb_airport_days"

    airport: Mapped[str] = mapped_column(String(10), primary_key=True)  # ICAO code
    day: Mapped[str] = mapped_column(String(10), primary_key=True)  # UTC, as 2026-12-30
    flights: Mapped[int] = mapped_column(Integer, nullable=False)
    content: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)  # JSON, compressed with zlib


class ADSBPressure(Base):
    """
    Air pressure at sea level (QNH) near Brussels Airport, per ten minutes.

    Aircraft send their altitude for a standard pressure of 1013.25 hPa. This
    is what turns it into a height that can be compared between days.
    """
    __tablename__ = "adsb_pressure"

    time: Mapped[int] = mapped_column(Integer, primary_key=True)  # unix time, start of the ten minutes
    qnh: Mapped[float] = mapped_column(Float, nullable=False)     # hPa


class ADSBSetup(Base):
    """
    A period with one antenna setup, e.g. "window open".

    Range and reception are stored per setup so setups can be compared.
    The newest one is in use.
    """
    __tablename__ = "adsb_setups"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    started_at: Mapped[int] = mapped_column(Integer, nullable=False)  # unix time


class ADSBReception(Base):
    """ADS-B reception totals per setup and hour."""
    __tablename__ = "adsb_reception"

    setup_id: Mapped[int] = mapped_column(ForeignKey("adsb_setups.id"), primary_key=True)
    hour: Mapped[int] = mapped_column(Integer, primary_key=True)  # unix time // 3600
    seconds: Mapped[int] = mapped_column(Integer, default=0, nullable=False)  # time spent receiving
    messages: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    positions: Mapped[int] = mapped_column(Integer, default=0, nullable=False)


class ADSBRange(Base):
    """Farthest position received per setup, hour and compass sector."""
    __tablename__ = "adsb_range"

    setup_id: Mapped[int] = mapped_column(ForeignKey("adsb_setups.id"), primary_key=True)
    hour: Mapped[int] = mapped_column(Integer, primary_key=True)
    sector: Mapped[int] = mapped_column(Integer, primary_key=True)  # bearing // 5 degrees
    distance_km: Mapped[float] = mapped_column(Float, nullable=False)
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    altitude: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    icao: Mapped[str] = mapped_column(String(6), nullable=False)


class ADSBAlert(Base):
    """Something worth telling the user about an aircraft."""
    __tablename__ = "adsb_alerts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    time: Mapped[float] = mapped_column(Float, nullable=False, index=True)  # unix time
    kind: Mapped[str] = mapped_column(String(20), nullable=False)  # emergency, favourite, nearby, military
    icao: Mapped[str] = mapped_column(String(6), nullable=False)
    callsign: Mapped[Optional[str]] = mapped_column(String(8), nullable=True)
    detail: Mapped[str] = mapped_column(String(200), nullable=False)
