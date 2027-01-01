"""
Database layer for Claude SDR Control.

Provides SQLAlchemy models, connection management, and database operations
for settings, activity logs, backup configuration, shared data, and app-specific data.
"""

from .models import Base, Setting, ActivityLog, BackupConfig, SharedData
from .app_models import (
    AppSetting,
    AppDataRecord,
    AppFile,
    UserNote,
    ADSBAircraft,
    ADSBTrack,
    ADSBNetworkTrack,
    ADSBPressure,
    ADSBAirportDay,
    ADSBSetup,
    ADSBReception,
    ADSBRange,
    ADSBAlert,
    SpectrumPreset,
)
from .connection import engine, SessionLocal, create_session_factory, get_db, get_database_info
from .init_db import (
    init_database,
    log_activity,
    migrate_localstorage_settings,
    get_default_settings,
)

__all__ = [
    # Core models
    "Base",
    "Setting",
    "ActivityLog",
    "BackupConfig",
    "SharedData",
    # App-specific models
    "AppSetting",
    "AppDataRecord",
    "AppFile",
    "UserNote",
    "ADSBAircraft",
    "ADSBTrack",
    "ADSBNetworkTrack",
    "ADSBPressure",
    "ADSBAirportDay",
    "ADSBSetup",
    "ADSBReception",
    "ADSBRange",
    "ADSBAlert",
    "SpectrumPreset",
    # Connection
    "engine",
    "SessionLocal",
    "create_session_factory",
    "get_db",
    "get_database_info",
    # Initialization
    "init_database",
    "log_activity",
    "migrate_localstorage_settings",
    "get_default_settings",
]
