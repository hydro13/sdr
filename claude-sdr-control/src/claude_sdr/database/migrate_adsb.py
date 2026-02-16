"""
ADS-B Data Migration to Database

Migrates existing ADSB.TXT log files to the database.

This script implements the migration strategy documented in
infrastructure/APP-DATA-MIGRATION.md
"""

import json
import sys
from pathlib import Path
from datetime import datetime, timezone
from typing import Optional
from sqlalchemy.orm import Session

# Add project root to path for imports
PROJECT_ROOT = Path(__file__).parent.parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from src.claude_sdr.database import SessionLocal, AppFile, AppDataRecord
from src.claude_sdr.parsers.adsb import ADSBParser


def import_adsb_log_to_database(
    log_file_path: str,
    user_id: str = "default",
    db: Optional[Session] = None
) -> dict:
    """
    Import existing ADSB.TXT to database.

    Creates:
    - AppFile record (raw log file)
    - AppDataRecord per aircraft (historical tracking)
    - AppDataRecord for tracks (flight tracks)

    Args:
        log_file_path: Path to ADSB.TXT file
        user_id: User identifier
        db: Database session (creates new if None)

    Returns:
        Dict with import statistics
    """
    # Create session if not provided
    should_close = False
    if db is None:
        db = SessionLocal()
        should_close = True

    try:
        log_path = Path(log_file_path)
        if not log_path.exists():
            raise FileNotFoundError(f"ADSB.TXT not found: {log_file_path}")

        print(f"[IMPORT] Starting ADS-B migration: {log_path.name}")
        print(f"[IMPORT] File size: {log_path.stat().st_size:,} bytes")

        # 1. Store raw log file
        print("[IMPORT] Step 1/3: Storing raw log file...")
        with open(log_path, "rb") as f:
            log_content = f.read()

        # Check if file already imported
        existing_file = db.query(AppFile).filter(
            AppFile.app_id == "adsb",
            AppFile.filename == log_path.name
        ).first()

        if existing_file:
            print(f"[INFO] File already imported (ID: {existing_file.id}), updating...")
            existing_file.file_size_bytes = len(log_content)
            existing_file.updated_at = datetime.now(timezone.utc)
            log_file = existing_file
        else:
            # Store file content or path based on size
            if len(log_content) < 1_000_000:  # < 1MB: store in DB
                log_file = AppFile(
                    app_id="adsb",
                    user_id=user_id,
                    file_type="raw_log",
                    filename=log_path.name,
                    file_size_bytes=len(log_content),
                    mime_type="text/plain",
                    content=log_content,
                    description=f"Imported from {log_path.parent.name}/{log_path.name}"
                )
            else:  # >= 1MB: store path reference
                log_file = AppFile(
                    app_id="adsb",
                    user_id=user_id,
                    file_type="raw_log",
                    filename=log_path.name,
                    file_size_bytes=len(log_content),
                    mime_type="text/plain",
                    file_path=str(log_path),
                    description=f"Reference to {log_path.parent.name}/{log_path.name} (large file)"
                )
            db.add(log_file)

        db.commit()
        print(f"[OK] Raw log file stored (ID: {log_file.id})")

        # 2. Parse and store aircraft data
        print("[IMPORT] Step 2/3: Parsing log file...")
        parser = ADSBParser()
        parser.parse_file(str(log_path))

        aircraft_count = len(parser.aircraft)
        print(f"[OK] Parsed {aircraft_count} unique aircraft")

        # 3. Store aircraft records
        print("[IMPORT] Step 3/3: Storing aircraft data...")

        aircraft_imported = 0
        tracks_imported = 0

        for icao, aircraft in parser.aircraft.items():
            # Store aircraft as generic record
            aircraft_data = {
                "icao": aircraft.icao,
                "callsign": aircraft.callsign,
                "altitude": aircraft.altitude,
                "latitude": aircraft.latitude,
                "longitude": aircraft.longitude,
                "speed": aircraft.speed,
                "heading": aircraft.heading,
                "vertical_rate": aircraft.vertical_rate,
                "squawk": aircraft.squawk,
                "frames_received": aircraft.frames_received,
                "last_seen": aircraft.last_seen.isoformat() if aircraft.last_seen else None
            }

            # Check if aircraft record exists
            existing_aircraft = db.query(AppDataRecord).filter(
                AppDataRecord.app_id == "adsb",
                AppDataRecord.record_type == "aircraft",
                AppDataRecord.record_id == icao
            ).first()

            if existing_aircraft:
                # Update existing
                existing_aircraft.data = json.dumps(aircraft_data)
                existing_aircraft.updated_at = datetime.now(timezone.utc)
            else:
                # Create new
                aircraft_record = AppDataRecord(
                    app_id="adsb",
                    user_id=user_id,
                    record_type="aircraft",
                    record_id=icao,
                    data=json.dumps(aircraft_data)
                )
                db.add(aircraft_record)
                aircraft_imported += 1

            # If aircraft has position history, store track
            if len(aircraft.position_history) > 1:
                waypoints = [
                    {
                        "timestamp": wp[0].isoformat(),
                        "lat": wp[1],
                        "lon": wp[2],
                        "alt": wp[3],
                        "speed": wp[4],
                        "heading": wp[5]
                    }
                    for wp in aircraft.position_history
                ]

                track_id = f"{icao}_{aircraft.last_seen.strftime('%Y%m%d_%H%M%S')}" if aircraft.last_seen else f"{icao}_unknown"

                track_data = {
                    "icao": icao,
                    "callsign": aircraft.callsign,
                    "waypoint_count": len(waypoints),
                    "waypoints": waypoints
                }

                # Check if track exists
                existing_track = db.query(AppDataRecord).filter(
                    AppDataRecord.app_id == "adsb",
                    AppDataRecord.record_type == "track",
                    AppDataRecord.record_id == track_id
                ).first()

                if existing_track:
                    # Update existing
                    existing_track.data = json.dumps(track_data)
                    existing_track.updated_at = datetime.now(timezone.utc)
                else:
                    # Create new
                    track_record = AppDataRecord(
                        app_id="adsb",
                        user_id=user_id,
                        record_type="track",
                        record_id=track_id,
                        data=json.dumps(track_data)
                    )
                    db.add(track_record)
                    tracks_imported += 1

        db.commit()

        stats = {
            "status": "success",
            "log_file": log_path.name,
            "file_size_bytes": len(log_content),
            "aircraft_total": aircraft_count,
            "aircraft_imported": aircraft_imported,
            "tracks_imported": tracks_imported,
            "timestamp": datetime.now(timezone.utc).isoformat()
        }

        print(f"[OK] Import complete!")
        print(f"     Aircraft: {aircraft_imported} new ({aircraft_count} total)")
        print(f"     Tracks: {tracks_imported} new")

        return stats

    except Exception as e:
        if should_close:
            db.rollback()
        print(f"[ERROR] Migration failed: {e}")
        raise

    finally:
        if should_close:
            db.close()


def verify_migration(db: Optional[Session] = None) -> dict:
    """
    Verify ADS-B migration worked correctly.

    Returns:
        Dict with verification results
    """
    should_close = False
    if db is None:
        db = SessionLocal()
        should_close = True

    try:
        # Count imported aircraft
        aircraft_count = db.query(AppDataRecord).filter(
            AppDataRecord.app_id == "adsb",
            AppDataRecord.record_type == "aircraft"
        ).count()

        # Count imported tracks
        track_count = db.query(AppDataRecord).filter(
            AppDataRecord.app_id == "adsb",
            AppDataRecord.record_type == "track"
        ).count()

        # Count log files
        file_count = db.query(AppFile).filter(
            AppFile.app_id == "adsb",
            AppFile.file_type == "raw_log"
        ).count()

        print(f"[VERIFY] Database contains:")
        print(f"         Aircraft records: {aircraft_count}")
        print(f"         Track records: {track_count}")
        print(f"         Log files: {file_count}")

        # Verify data integrity - sample one aircraft
        if aircraft_count > 0:
            sample = db.query(AppDataRecord).filter(
                AppDataRecord.app_id == "adsb",
                AppDataRecord.record_type == "aircraft"
            ).first()

            data = json.loads(sample.data)
            has_icao = "icao" in data
            has_position = "latitude" in data and "longitude" in data

            print(f"[VERIFY] Sample aircraft (ID: {sample.record_id}):")
            print(f"         Has ICAO: {has_icao}")
            print(f"         Has position: {has_position}")
            print(f"         Callsign: {data.get('callsign', 'N/A')}")

            if not has_icao:
                return {
                    "status": "failed",
                    "error": "Aircraft records missing ICAO field"
                }

        return {
            "status": "ok",
            "aircraft_count": aircraft_count,
            "track_count": track_count,
            "file_count": file_count
        }

    finally:
        if should_close:
            db.close()


if __name__ == "__main__":
    print("=" * 60)
    print("ADS-B Data Migration to Database")
    print("=" * 60)
    print()

    # Default log file location
    default_log = PROJECT_ROOT / "logs" / "ADSB.TXT"

    if len(sys.argv) > 1:
        log_file = sys.argv[1]
    else:
        log_file = str(default_log)

    print(f"Log file: {log_file}")
    print()

    # Run migration
    try:
        stats = import_adsb_log_to_database(log_file)
        print()
        print("=" * 60)
        print("Migration Statistics:")
        print("=" * 60)
        print(json.dumps(stats, indent=2))
        print()

        # Verify migration
        print("=" * 60)
        print("Verifying Migration:")
        print("=" * 60)
        verification = verify_migration()
        print()
        print("Verification result:")
        print(json.dumps(verification, indent=2))

    except Exception as e:
        print(f"\n[FATAL] Migration failed: {e}")
        sys.exit(1)
