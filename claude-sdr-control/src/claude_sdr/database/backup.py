"""
Backup and restore system for Claude SDR Control database.

Provides:
- Automated database backups (SQL dump + config files)
- Configurable backup location
- Scheduled backups (daily)
- Restore from backup
- Backup cleanup (retention policy)
"""

import os
import gzip
import shutil
import json
from pathlib import Path
from datetime import datetime, timedelta
from typing import Optional, List
import subprocess

from sqlalchemy.orm import Session
from .models import BackupConfig, ActivityLog
from .connection import DATABASE_FILE, SessionLocal
from .init_db import log_activity


def get_backup_config(db: Session) -> Optional[BackupConfig]:
    """
    Get current backup configuration.

    Args:
        db: Database session

    Returns:
        BackupConfig object or None if not found
    """
    return db.query(BackupConfig).first()


def update_backup_config(
    backup_location: str = None,
    schedule_enabled: bool = None,
    schedule_time: str = None,
    retention_days: int = None,
    db: Session = None
) -> BackupConfig:
    """
    Update backup configuration.

    Args:
        backup_location: Backup directory path
        schedule_enabled: Enable/disable automatic backups
        schedule_time: Time to run backups (HH:MM format)
        retention_days: Number of days to keep backups
        db: Database session

    Returns:
        Updated BackupConfig object
    """
    should_close = db is None
    if db is None:
        db = SessionLocal()

    try:
        config = get_backup_config(db)

        if not config:
            # Create default config if it doesn't exist
            config = BackupConfig()
            db.add(config)

        # Update fields if provided
        if backup_location is not None:
            config.backup_location = backup_location
        if schedule_enabled is not None:
            config.schedule_enabled = schedule_enabled
        if schedule_time is not None:
            config.schedule_time = schedule_time
        if retention_days is not None:
            config.retention_days = retention_days

        db.commit()
        db.refresh(config)

        # Log configuration change
        log_activity(
            action="backup_config_updated",
            details=json.dumps({
                "backup_location": config.backup_location,
                "schedule_enabled": config.schedule_enabled,
                "schedule_time": config.schedule_time,
                "retention_days": config.retention_days
            }),
            db=db
        )

        return config

    finally:
        if should_close:
            db.close()


def create_backup(db: Session = None) -> dict:
    """
    Create a backup of the database and configuration files.

    Backup includes:
    - SQLite database dump (SQL format, gzipped)
    - app-registry.json
    - Metadata file with backup info

    Args:
        db: Database session (optional)

    Returns:
        Dict with backup status and file path
    """
    should_close = db is None
    if db is None:
        db = SessionLocal()

    try:
        # Get backup configuration
        config = get_backup_config(db)
        if not config:
            raise Exception("Backup configuration not found")

        # Ensure backup directory exists
        backup_dir = Path(config.backup_location)
        backup_dir.mkdir(parents=True, exist_ok=True)

        # Generate backup filename with timestamp
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_name = f"sdr_backup_{timestamp}"
        backup_subdir = backup_dir / backup_name
        backup_subdir.mkdir(parents=True, exist_ok=True)

        # 1. Dump SQLite database to SQL file
        sql_dump_file = backup_subdir / "database.sql"
        sql_dump_gz = backup_subdir / "database.sql.gz"

        try:
            # Use sqlite3 command line tool to dump database
            # Windows: sqlite3.exe, Linux/Mac: sqlite3
            sqlite_cmd = "sqlite3" if os.name != "nt" else "sqlite3.exe"

            dump_command = f'"{sqlite_cmd}" "{DATABASE_FILE}" .dump'
            result = subprocess.run(
                dump_command,
                shell=True,
                capture_output=True,
                text=True,
                check=True
            )

            # Write SQL dump to file
            with open(sql_dump_file, 'w', encoding='utf-8') as f:
                f.write(result.stdout)

            # Compress SQL dump with gzip
            with open(sql_dump_file, 'rb') as f_in:
                with gzip.open(sql_dump_gz, 'wb') as f_out:
                    shutil.copyfileobj(f_in, f_out)

            # Remove uncompressed SQL file
            sql_dump_file.unlink()

        except Exception as e:
            raise Exception(f"Database dump failed: {e}")

        # 2. Copy configuration files
        project_root = DATABASE_FILE.parent.parent / "claude-sdr-control"
        config_files = [
            project_root / "static" / "app-registry.json",
        ]

        for config_file in config_files:
            if config_file.exists():
                shutil.copy(config_file, backup_subdir / config_file.name)

        # 3. Create backup metadata file
        metadata = {
            "backup_timestamp": timestamp,
            "backup_datetime": datetime.now().isoformat(),
            "database_file": str(DATABASE_FILE),
            "database_size_bytes": DATABASE_FILE.stat().st_size,
            "files_included": [
                "database.sql.gz",
                "app-registry.json"
            ]
        }

        metadata_file = backup_subdir / "backup_metadata.json"
        with open(metadata_file, 'w', encoding='utf-8') as f:
            json.dump(metadata, f, indent=2)

        # 4. Update backup config with last backup info
        config.last_backup = datetime.now()
        config.last_backup_status = "success"
        db.commit()

        # 5. Cleanup old backups (retention policy)
        cleanup_old_backups(backup_dir, config.retention_days)

        # 6. Log backup creation
        log_activity(
            action="backup_created",
            details=json.dumps({
                "backup_name": backup_name,
                "backup_location": str(backup_subdir),
                "database_size_bytes": DATABASE_FILE.stat().st_size,
                "files_count": len(list(backup_subdir.iterdir()))
            }),
            db=db
        )

        return {
            "status": "success",
            "backup_name": backup_name,
            "backup_path": str(backup_subdir),
            "files_count": len(list(backup_subdir.iterdir())),
            "database_size_mb": round(DATABASE_FILE.stat().st_size / (1024 * 1024), 2),
            "timestamp": timestamp
        }

    except Exception as e:
        # Update backup config with failure status
        if config:
            config.last_backup = datetime.now()
            config.last_backup_status = f"failed: {str(e)}"
            db.commit()

        # Log backup failure
        log_activity(
            action="backup_failed",
            details=json.dumps({"error": str(e)}),
            db=db
        )

        return {
            "status": "error",
            "message": str(e),
            "timestamp": datetime.now().isoformat()
        }

    finally:
        if should_close:
            db.close()


def cleanup_old_backups(backup_dir: Path, retention_days: int):
    """
    Remove backups older than retention_days.

    Args:
        backup_dir: Directory containing backups
        retention_days: Number of days to keep backups
    """
    if not backup_dir.exists():
        return

    cutoff_date = datetime.now() - timedelta(days=retention_days)

    # Find all backup subdirectories
    for backup_subdir in backup_dir.iterdir():
        if not backup_subdir.is_dir():
            continue

        # Check if directory name matches backup pattern (sdr_backup_YYYYMMDD_HHMMSS)
        if not backup_subdir.name.startswith("sdr_backup_"):
            continue

        # Check backup age
        try:
            # Extract timestamp from directory name
            timestamp_str = backup_subdir.name.replace("sdr_backup_", "")
            backup_datetime = datetime.strptime(timestamp_str, "%Y%m%d_%H%M%S")

            # Remove if older than retention period
            if backup_datetime < cutoff_date:
                shutil.rmtree(backup_subdir)
                print(f"   Removed old backup: {backup_subdir.name}")

        except (ValueError, OSError) as e:
            print(f"   Warning: Could not process backup directory {backup_subdir.name}: {e}")


def list_backups(backup_dir: Path = None, db: Session = None) -> List[dict]:
    """
    List all available backups.

    Args:
        backup_dir: Backup directory (if None, use config)
        db: Database session

    Returns:
        List of backup info dictionaries
    """
    should_close = db is None
    if db is None:
        db = SessionLocal()

    try:
        # Get backup directory from config if not provided
        if backup_dir is None:
            config = get_backup_config(db)
            if not config:
                return []
            backup_dir = Path(config.backup_location)

        if not backup_dir.exists():
            return []

        backups = []

        # Find all backup subdirectories
        for backup_subdir in backup_dir.iterdir():
            if not backup_subdir.is_dir():
                continue

            if not backup_subdir.name.startswith("sdr_backup_"):
                continue

            # Read metadata file
            metadata_file = backup_subdir / "backup_metadata.json"
            if metadata_file.exists():
                with open(metadata_file, 'r', encoding='utf-8') as f:
                    metadata = json.load(f)
            else:
                # Create basic metadata if file doesn't exist
                metadata = {"backup_timestamp": backup_subdir.name.replace("sdr_backup_", "")}

            # Get backup size
            backup_size = sum(f.stat().st_size for f in backup_subdir.rglob('*') if f.is_file())

            backup_info = {
                "name": backup_subdir.name,
                "path": str(backup_subdir),
                "timestamp": metadata.get("backup_timestamp"),
                "datetime": metadata.get("backup_datetime"),
                "size_bytes": backup_size,
                "size_mb": round(backup_size / (1024 * 1024), 2),
                "files_count": len(list(backup_subdir.iterdir()))
            }

            backups.append(backup_info)

        # Sort by timestamp descending (newest first)
        backups.sort(key=lambda x: x["timestamp"], reverse=True)

        return backups

    finally:
        if should_close:
            db.close()


def restore_backup(backup_name: str, db: Session = None) -> dict:
    """
    Restore database and configuration from a backup.

    WARNING: This will OVERWRITE the current database!

    Args:
        backup_name: Name of backup directory (e.g., "sdr_backup_20251122_150000")
        db: Database session

    Returns:
        Dict with restore status
    """
    should_close = db is None
    if db is None:
        db = SessionLocal()

    try:
        # Get backup configuration
        config = get_backup_config(db)
        if not config:
            raise Exception("Backup configuration not found")

        backup_dir = Path(config.backup_location)
        backup_subdir = backup_dir / backup_name

        if not backup_subdir.exists():
            raise Exception(f"Backup not found: {backup_name}")

        # 1. Close database connection (required for restore)
        db.close()

        # 2. Restore database from SQL dump
        sql_dump_gz = backup_subdir / "database.sql.gz"
        if not sql_dump_gz.exists():
            raise Exception("Database backup file not found")

        # Decompress SQL dump
        sql_dump_file = backup_subdir / "database.sql"
        with gzip.open(sql_dump_gz, 'rb') as f_in:
            with open(sql_dump_file, 'wb') as f_out:
                shutil.copyfileobj(f_in, f_out)

        # Backup current database (just in case)
        current_db_backup = DATABASE_FILE.parent / f"sdr_pre_restore_{datetime.now().strftime('%Y%m%d_%H%M%S')}.db"
        shutil.copy(DATABASE_FILE, current_db_backup)

        # Restore database from SQL dump
        try:
            sqlite_cmd = "sqlite3" if os.name != "nt" else "sqlite3.exe"
            restore_command = f'"{sqlite_cmd}" "{DATABASE_FILE}" < "{sql_dump_file}"'

            # Delete current database
            DATABASE_FILE.unlink(missing_ok=True)

            # Restore from SQL dump
            result = subprocess.run(
                restore_command,
                shell=True,
                capture_output=True,
                text=True,
                check=True
            )

        except Exception as e:
            # Restore failed, restore from pre-restore backup
            shutil.copy(current_db_backup, DATABASE_FILE)
            raise Exception(f"Database restore failed: {e}")

        finally:
            # Remove temporary SQL file
            sql_dump_file.unlink(missing_ok=True)
            # Remove pre-restore backup (restore succeeded)
            current_db_backup.unlink(missing_ok=True)

        # 3. Restore configuration files
        project_root = DATABASE_FILE.parent.parent / "claude-sdr-control"
        config_files = {
            "app-registry.json": project_root / "static" / "app-registry.json",
        }

        for filename, dest_path in config_files.items():
            backup_file = backup_subdir / filename
            if backup_file.exists():
                shutil.copy(backup_file, dest_path)

        # 4. Reconnect to database and log restore
        db = SessionLocal()
        log_activity(
            action="backup_restored",
            details=json.dumps({
                "backup_name": backup_name,
                "backup_path": str(backup_subdir)
            }),
            db=db
        )

        return {
            "status": "success",
            "backup_name": backup_name,
            "restored_files": list(config_files.keys()) + ["database.sql.gz"],
            "message": "Database and configuration restored successfully"
        }

    except Exception as e:
        return {
            "status": "error",
            "message": str(e),
            "timestamp": datetime.now().isoformat()
        }

    finally:
        if should_close and db:
            db.close()
