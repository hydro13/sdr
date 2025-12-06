"""
Database initialization and migration utilities.

Provides functions to:
- Create database tables
- Initialize default configuration
- Migrate localStorage settings to database
- Check database health
"""

import json
from pathlib import Path
from sqlalchemy.orm import Session
from datetime import datetime

from .models import Base, Setting, BackupConfig, ActivityLog
from .connection import engine, SessionLocal


def create_tables():
    """
    Create all database tables.

    This uses SQLAlchemy's metadata to create tables based on the models.
    Safe to call multiple times (won't recreate existing tables).
    """
    Base.metadata.create_all(bind=engine)
    print("[OK] Database tables created successfully")


def init_default_config(db: Session):
    """
    Initialize default configuration.

    Creates default backup configuration if it doesn't exist.

    Args:
        db: Database session
    """
    # Check if backup config already exists
    backup_config = db.query(BackupConfig).first()

    if not backup_config:
        # Create default backup config
        default_backup = BackupConfig(
            backup_location=r"D:\AI-DEV\TotalRecallV4\TotalRecallv4-repo\dev\SDR\backups",
            schedule_enabled=True,
            schedule_time="03:00",
            retention_days=30,
            last_backup=None,
            last_backup_status=None,
        )
        db.add(default_backup)
        db.commit()
        print("[OK] Default backup configuration created")
    else:
        print("[INFO] Backup configuration already exists")


def migrate_localstorage_settings(settings_json: dict, db: Session, user_id: str = "default"):
    """
    Migrate settings from localStorage JSON to database.

    Args:
        settings_json: Dictionary with settings from localStorage
        db: Database session
        user_id: User identifier (default: "default")

    Returns:
        Number of settings migrated
    """
    migrated_count = 0

    # Settings to migrate (key -> JSON-encoded value)
    for key, value in settings_json.items():
        # Check if setting already exists
        existing = db.query(Setting).filter(
            Setting.user_id == user_id,
            Setting.key == key
        ).first()

        if existing:
            # Update existing setting
            existing.value = json.dumps(value)
            existing.updated_at = datetime.utcnow()
            print(f"   Updated setting: {key}")
        else:
            # Create new setting
            new_setting = Setting(
                user_id=user_id,
                key=key,
                value=json.dumps(value),
            )
            db.add(new_setting)
            print(f"   Created setting: {key}")

        migrated_count += 1

    db.commit()
    return migrated_count


def get_default_settings() -> dict:
    """
    Get default settings (fallback if localStorage is empty).

    Returns:
        Dictionary with default settings
    """
    return {
        "theme": "dark",
        "defaultApp": "home",
        "updateInterval": 2000,
        "keyboardShortcuts": "enabled",
        "fontSize": "medium",
        "layout": "hidden",
        "mapProvider": "osm",
        "customColors": {
            "accent": "#007acc",
            "keyword": "#569cd6",
            "turquoise": "#4ec9b0"
        }
    }


def log_activity(action: str, details: str = None, user_id: str = "default",
                 ip_address: str = None, user_agent: str = None, db: Session = None):
    """
    Log user activity to database.

    Args:
        action: Action type (e.g., 'database_initialized', 'settings_migrated')
        details: Optional JSON-encoded details
        user_id: User identifier
        ip_address: Client IP address
        user_agent: Client user agent string
        db: Database session (if None, creates new session)
    """
    if db is None:
        db = SessionLocal()
        should_close = True
    else:
        should_close = False

    try:
        log_entry = ActivityLog(
            user_id=user_id,
            action=action,
            details=details,
            ip_address=ip_address,
            user_agent=user_agent,
        )
        db.add(log_entry)
        db.commit()
    finally:
        if should_close:
            db.close()


def init_database(force_recreate: bool = False):
    """
    Initialize database (create tables + default config).

    Args:
        force_recreate: If True, drop all tables and recreate (USE WITH CAUTION!)

    Returns:
        True if successful, False otherwise
    """
    try:
        print("[DB] Initializing database...")

        # Recreate tables if requested (DANGEROUS!)
        if force_recreate:
            print("[WARNING] Dropping all tables and recreating...")
            Base.metadata.drop_all(bind=engine)

        # Create tables
        create_tables()

        # Initialize default config
        db = SessionLocal()
        try:
            init_default_config(db)

            # Log database initialization
            log_activity(
                action="database_initialized",
                details=json.dumps({"force_recreate": force_recreate}),
                db=db
            )

            print("[OK] Database initialization complete!")
            return True

        finally:
            db.close()

    except Exception as e:
        print(f"[ERROR] Database initialization failed: {e}")
        return False


def check_database_health() -> dict:
    """
    Check database health and return status.

    Returns:
        Dict with health status, table counts, and any issues
    """
    try:
        db = SessionLocal()
        try:
            # Count records in each table
            settings_count = db.query(Setting).count()
            logs_count = db.query(ActivityLog).count()
            backup_config_count = db.query(BackupConfig).count()

            return {
                "status": "healthy",
                "tables": {
                    "settings": settings_count,
                    "activity_logs": logs_count,
                    "backup_config": backup_config_count,
                },
                "issues": []
            }
        finally:
            db.close()

    except Exception as e:
        return {
            "status": "unhealthy",
            "tables": {},
            "issues": [str(e)]
        }


if __name__ == "__main__":
    # Allow running this script directly for database initialization
    print("=" * 60)
    print("Claude SDR Control - Database Initialization")
    print("=" * 60)

    init_database(force_recreate=False)

    # Show health check
    print("\n" + "=" * 60)
    print("Database Health Check:")
    print("=" * 60)
    health = check_database_health()
    print(json.dumps(health, indent=2))
