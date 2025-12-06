"""
SQLAlchemy database models for Claude SDR Control.

Models:
- Setting: User preferences (theme, fontSize, layout, etc.)
- ActivityLog: User action tracking (who did what, when)
- BackupConfig: Backup system configuration
- SharedData: Cross-app shared data (frequencies, locations, etc.)
"""

from datetime import datetime
from typing import Optional
from sqlalchemy import String, Integer, Boolean, DateTime, Text, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    """Base class for all database models."""
    pass


class Setting(Base):
    """
    User preferences and settings.

    Stores all user-configurable settings that were previously in localStorage.
    Each setting is a key-value pair with JSON-encoded values.

    Current settings:
    - theme: 'dark' | 'light' | 'high-contrast'
    - defaultApp: 'home' | 'adsb' | 'aprs-rx' | etc.
    - updateInterval: 1000 | 2000 | 5000 | 10000 (milliseconds)
    - keyboardShortcuts: 'enabled' | 'disabled'
    - fontSize: 'small' | 'medium' | 'large' | 'xlarge'
    - layout: 'hidden' | 'left' | 'right'
    - mapProvider: 'osm' | 'mapbox' | 'google'
    - customColors: JSON object with {accent, keyword, turquoise}
    """
    __tablename__ = "settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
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
        UniqueConstraint('user_id', 'key', name='uix_user_setting'),
    )

    def __repr__(self) -> str:
        return f"<Setting(user_id={self.user_id}, key={self.key}, value={self.value[:50]})>"


class ActivityLog(Base):
    """
    User activity tracking.

    Logs all significant user actions for debugging, analytics, and audit trails.

    Common action types:
    - app_switched: User switched to different app
    - settings_changed: User modified settings
    - backup_created: Automatic or manual backup created
    - backup_restored: Database restored from backup
    - theme_changed: User changed theme
    - websocket_connected: Client connected to WebSocket
    - websocket_disconnected: Client disconnected
    - api_error: API endpoint returned error
    """
    __tablename__ = "activity_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    user_id: Mapped[str] = mapped_column(String(50), default="default", nullable=False)
    action: Mapped[str] = mapped_column(String(100), nullable=False)
    details: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # JSON-encoded details
    ip_address: Mapped[Optional[str]] = mapped_column(String(45), nullable=True)  # IPv6 max length
    user_agent: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    def __repr__(self) -> str:
        return f"<ActivityLog(timestamp={self.timestamp}, action={self.action}, user_id={self.user_id})>"


class BackupConfig(Base):
    """
    Backup system configuration.

    Stores user-configurable backup settings:
    - Backup location (directory path, user-selectable)
    - Schedule settings (enabled, time of day)
    - Retention policy (how many days to keep backups)
    - Last backup status
    """
    __tablename__ = "backup_config"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    backup_location: Mapped[str] = mapped_column(
        Text,
        default=r"D:\AI-DEV\TotalRecallV4\TotalRecallv4-repo\dev\SDR\backups",
        nullable=False
    )
    schedule_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    schedule_time: Mapped[str] = mapped_column(String(5), default="03:00", nullable=False)  # HH:MM format
    retention_days: Mapped[int] = mapped_column(Integer, default=30, nullable=False)
    last_backup: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    last_backup_status: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # 'success', 'failed', or error message

    def __repr__(self) -> str:
        return f"<BackupConfig(location={self.backup_location}, enabled={self.schedule_enabled})>"


class SharedData(Base):
    """
    Cross-app shared data.

    Stores data that can be used by multiple apps:
    - Frequency lists (favorite frequencies, channel lists)
    - Saved locations (lat/lon points of interest)
    - Custom tags/labels
    - Any other cross-app configuration

    Data types:
    - frequency: Radio frequency list
    - location: Geographic location
    - tag: Custom label/tag
    - custom: Application-specific shared data
    """
    __tablename__ = "shared_data"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    data_type: Mapped[str] = mapped_column(String(50), nullable=False)  # 'frequency', 'location', 'tag', etc.
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    value: Mapped[str] = mapped_column(Text, nullable=False)  # JSON-encoded value
    app_id: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)  # NULL = shared across all apps
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=datetime.utcnow,
        onupdate=datetime.utcnow,
        nullable=False
    )

    __table_args__ = (
        UniqueConstraint('data_type', 'name', name='uix_data_type_name'),
    )

    def __repr__(self) -> str:
        return f"<SharedData(type={self.data_type}, name={self.name}, app={self.app_id})>"
