# App Data Migration Guide

**Purpose**: Migration strategy for moving existing app data into database

**Created**: 2025-11-22
**Status**: Ready for Implementation

---

## 🎯 Migration Goals

1. **Preserve existing data** - No data loss during migration
2. **Backward compatibility** - Apps can still read old file formats
3. **Gradual migration** - Migrate incrementally, not all-at-once
4. **User control** - Users choose when/what to migrate

---

## 📋 Migration Strategy: Dual-Mode Operation

**Phase 1: File-First (Current)**
```
App → File (ADSB.TXT) → Parser → Memory → API/WebSocket
```

**Phase 2: Hybrid Mode (Transition)**
```
App → File (ADSB.TXT) → Parser → Memory → API/WebSocket
                              ↓
                         Database (optional backup)
```

**Phase 3: Database-First (Future)**
```
App → Database → API/WebSocket
      ↑
   File import (legacy support)
```

**Why Gradual?**
- ✅ No breaking changes
- ✅ User can test database performance
- ✅ Easy rollback if issues
- ✅ Time to migrate UI to use database APIs

---

## ✈️ ADS-B Migration Example (Production App)

### Current Data Flow

```python
# 1. PortaPack writes to file
PortaPack → LOGS/ADSB.TXT (7601+ lines)

# 2. Parser reads file
ADSBParser.parse_file("ADSB.TXT")
  → aircraft: Dict[str, Aircraft]  # In-memory

# 3. WebSocket broadcasts
WebSocket → {aircraft: [...]}  # From memory
```

### Migration Plan

**Step 1: Import historical logs to database**

```python
# One-time import of existing ADSB.TXT
from src.claude_sdr.database import SessionLocal, AppFile, AppDataRecord
import json

def import_adsb_log_to_database():
    """
    Import existing ADSB.TXT to database.

    Creates:
    - AppFile record (raw log file)
    - AppDataRecord per aircraft (historical tracking)
    - ADSBTrack records (flight tracks)
    """
    db = SessionLocal()

    # 1. Store raw log file
    with open("logs/ADSB.TXT", "rb") as f:
        log_content = f.read()

    log_file = AppFile(
        app_id="adsb",
        user_id="default",
        file_type="raw_log",
        filename="ADSB.TXT",
        file_size_bytes=len(log_content),
        mime_type="text/plain",
        content=log_content if len(log_content) < 1_000_000 else None,
        file_path="logs/ADSB.TXT" if len(log_content) >= 1_000_000 else None,
        description="Imported from PortaPack logs"
    )
    db.add(log_file)

    # 2. Parse and store aircraft data
    parser = ADSBParser()
    parser.parse_file("logs/ADSB.TXT")

    for icao, aircraft in parser.aircraft.items():
        # Store as generic record
        aircraft_record = AppDataRecord(
            app_id="adsb",
            user_id="default",
            record_type="aircraft",
            record_id=icao,
            data=json.dumps({
                "icao": aircraft.icao,
                "callsign": aircraft.callsign,
                "altitude": aircraft.altitude,
                "latitude": aircraft.latitude,
                "longitude": aircraft.longitude,
                "speed": aircraft.speed,
                "heading": aircraft.heading,
                "squawk": aircraft.squawk,
                "frames_received": aircraft.frames_received,
                "last_seen": aircraft.last_seen.isoformat() if aircraft.last_seen else None
            })
        )
        db.add(aircraft_record)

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

            track_record = AppDataRecord(
                app_id="adsb",
                user_id="default",
                record_type="track",
                record_id=f"{icao}_{aircraft.last_seen.strftime('%Y%m%d_%H%M%S')}",
                data=json.dumps({
                    "icao": icao,
                    "callsign": aircraft.callsign,
                    "waypoint_count": len(waypoints),
                    "waypoints": waypoints
                })
            )
            db.add(track_record)

    db.commit()
    db.close()

    print(f"✅ Imported {len(parser.aircraft)} aircraft and tracks to database")
```

**Step 2: Continuous logging to database**

```python
# Modify ADSBParser to optionally log to database
class ADSBParser:
    def __init__(self, enable_database_logging=False):
        self.aircraft: Dict[str, Aircraft] = {}
        self.enable_database_logging = enable_database_logging
        self.db = SessionLocal() if enable_database_logging else None

    def parse_line(self, line: str):
        # ... existing parsing logic ...

        # NEW: Log to database
        if self.enable_database_logging and aircraft_updated:
            self._log_to_database(aircraft)

    def _log_to_database(self, aircraft: Aircraft):
        """Log aircraft update to database (optional)"""
        # Update or create aircraft record
        record = self.db.query(AppDataRecord).filter(
            AppDataRecord.app_id == "adsb",
            AppDataRecord.record_type == "aircraft",
            AppDataRecord.record_id == aircraft.icao
        ).first()

        aircraft_data = json.dumps({
            "icao": aircraft.icao,
            "callsign": aircraft.callsign,
            # ... all aircraft fields ...
        })

        if record:
            record.data = aircraft_data
            record.updated_at = datetime.utcnow()
        else:
            record = AppDataRecord(
                app_id="adsb",
                record_type="aircraft",
                record_id=aircraft.icao,
                data=aircraft_data
            )
            self.db.add(record)

        self.db.commit()
```

**Step 3: Query from database**

```python
# NEW API endpoint: Get historical aircraft data
@app.get("/api/v1/adsb/aircraft/{icao}/history")
async def get_aircraft_history(icao: str, db: Session = Depends(get_db)):
    """Get all historical data for an aircraft"""

    # Get aircraft record
    aircraft_record = db.query(AppDataRecord).filter(
        AppDataRecord.app_id == "adsb",
        AppDataRecord.record_type == "aircraft",
        AppDataRecord.record_id == icao
    ).first()

    # Get all tracks for this aircraft
    tracks = db.query(AppDataRecord).filter(
        AppDataRecord.app_id == "adsb",
        AppDataRecord.record_type == "track",
        AppDataRecord.record_id.like(f"{icao}_%")
    ).all()

    return {
        "status": "ok",
        "aircraft": json.loads(aircraft_record.data) if aircraft_record else None,
        "tracks": [json.loads(track.data) for track in tracks],
        "track_count": len(tracks)
    }
```

---

## 🔄 Migration Workflow (User Perspective)

**1. Dashboard shows migration option**
```
┌────────────────────────────────────────┐
│ ADS-B App Settings                     │
├────────────────────────────────────────┤
│ ⚠️  Legacy Mode Active                 │
│                                        │
│ You have 7601 log lines in ADSB.TXT   │
│                                        │
│ [Import to Database]                   │
│                                        │
│ Benefits:                              │
│ ✅ Faster searches                     │
│ ✅ Historical tracking                 │
│ ✅ Cross-device sync ready             │
│ ✅ User notes per aircraft             │
└────────────────────────────────────────┘
```

**2. User clicks "Import to Database"**
```
Progress: Importing ADSB.TXT...
▓▓▓▓▓▓▓▓▓▓▓▓▓▓░░░░░░ 65% (4941/7601 lines)

Imported so far:
- 42 aircraft
- 15 complete tracks
- 1.2 MB data
```

**3. Import complete**
```
✅ Import Complete!

Imported:
- 42 aircraft
- 15 flight tracks
- 7601 ADS-B frames
- Total: 1.5 MB

Original file preserved at: logs/ADSB.TXT

Next steps:
- Browse historical tracks
- Add notes to favorite aircraft
- Enable database logging for new data
```

**4. User can now**:
- Browse historical aircraft database
- Search tracks by date/ICAO/callsign
- Add user notes per aircraft
- Mark favorite aircraft
- Export tracks to KML/GPX
- View statistics (most tracked aircraft, etc.)

---

## 📊 Migration for Other Apps

**Generic Migration Pattern**:

```python
def migrate_app_data_to_database(app_id: str, data_files: List[str]):
    """
    Generic migration for any app.

    Steps:
    1. Import raw files to app_files table
    2. Parse files and create app_data_records
    3. Allow user to add notes/favorites
    """
    db = SessionLocal()

    for file_path in data_files:
        # 1. Store raw file
        with open(file_path, "rb") as f:
            content = f.read()

        app_file = AppFile(
            app_id=app_id,
            file_type="raw_log",
            filename=os.path.basename(file_path),
            file_size_bytes=len(content),
            content=content if len(content) < 1_000_000 else None,
            file_path=file_path if len(content) >= 1_000_000 else None
        )
        db.add(app_file)

        # 2. Parse and create records (app-specific logic)
        # ... parsing logic here ...

    db.commit()
    db.close()
```

**Examples**:

- **APRS**: `logs/APRS.TXT` → `app_data_records` (record_type='station', 'message')
- **RDS**: `logs/RDS.TXT` → `app_data_records` (record_type='station')
- **Recon**: `logs/RECON_HITS.TXT` → `app_data_records` (record_type='frequency_hit')
- **Looking Glass**: `scans/*.png` → `app_files` (file_type='waterfall')

---

## ⚙️ Configuration

**App Setting**: `database_logging_enabled`

```json
{
  "app_id": "adsb",
  "key": "database_logging_enabled",
  "value": "false"  // Start disabled, user enables after import
}
```

**Migration Status Tracking**:

```json
{
  "app_id": "adsb",
  "key": "migration_status",
  "value": {
    "status": "completed",  // "not_started", "in_progress", "completed"
    "imported_files": ["ADSB.TXT"],
    "aircraft_count": 42,
    "track_count": 15,
    "import_date": "2025-11-22T20:00:00Z"
  }
}
```

---

## 🧪 Testing Migration

**Test Script**:

```python
# test_migration.py
from src.claude_sdr.database import SessionLocal, AppDataRecord

def test_adsb_migration():
    """Verify ADS-B migration worked correctly"""
    db = SessionLocal()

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

    print(f"✅ Aircraft: {aircraft_count}")
    print(f"✅ Tracks: {track_count}")

    # Verify data integrity
    sample_aircraft = db.query(AppDataRecord).filter(
        AppDataRecord.app_id == "adsb",
        AppDataRecord.record_type == "aircraft"
    ).first()

    data = json.loads(sample_aircraft.data)
    assert "icao" in data
    assert "latitude" in data or "longitude" in data  # Has position

    print("✅ Data integrity verified")

    db.close()
```

---

## 📈 Benefits of Database Migration

**For Users**:
- ✅ **Search**: Find aircraft by callsign, ICAO, date
- ✅ **History**: Browse all past flights
- ✅ **Notes**: Add personal notes per aircraft
- ✅ **Favorites**: Mark interesting aircraft
- ✅ **Export**: Export tracks to KML/GPX/JSON
- ✅ **Statistics**: Most tracked aircraft, flight patterns
- ✅ **Cross-device**: Settings + data sync (future multi-user)

**For Developers**:
- ✅ **Queryable**: SQL queries instead of parsing logs
- ✅ **Indexed**: Fast lookups by ICAO/callsign/date
- ✅ **Structured**: Type-safe data access
- ✅ **Scalable**: Database handles 100,000+ records easily
- ✅ **Backup**: Database backups include app data
- ✅ **API-friendly**: REST endpoints for all data

---

## 🚀 Next Steps

1. ✅ Database schema ready (app_data_records, app_files, user_notes)
2. ⏳ Implement migration script for ADS-B
3. ⏳ Add migration UI to dashboard
4. ⏳ Test with production data (7601 lines)
5. ⏳ Document migration for other apps
6. ⏳ Add API endpoints for historical data

---

**Maintained by**: Claude Code (Gen 11)
**Reviewed by**: Robin (RetryR)
**Last Updated**: 2025-11-22
