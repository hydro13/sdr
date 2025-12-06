"""
Test script for database and backup functionality.

Tests:
1. Database connectivity
2. Settings CRUD operations
3. Activity logging
4. Backup creation
5. Backup listing
"""

import json
from src.claude_sdr.database import (
    SessionLocal,
    Setting,
    ActivityLog,
    BackupConfig,
    get_database_info,
)
from src.claude_sdr.database.backup import (
    create_backup,
    list_backups,
    get_backup_config,
)

def test_database_connectivity():
    """Test database connectivity"""
    print("\n" + "=" * 60)
    print("TEST 1: Database Connectivity")
    print("=" * 60)

    try:
        db = SessionLocal()
        # Simple query to test connection
        count = db.query(Setting).count()
        print(f"[OK] Database connected! Settings count: {count}")
        db.close()
        return True
    except Exception as e:
        print(f"[ERROR] Database connection failed: {e}")
        return False


def test_settings_crud():
    """Test settings CRUD operations"""
    print("\n" + "=" * 60)
    print("TEST 2: Settings CRUD Operations")
    print("=" * 60)

    db = SessionLocal()
    try:
        # CREATE
        test_setting = Setting(
            user_id="default",
            key="test_theme",
            value=json.dumps("dark")
        )
        db.add(test_setting)
        db.commit()
        print("[OK] CREATE: Setting created")

        # READ
        setting = db.query(Setting).filter(
            Setting.user_id == "default",
            Setting.key == "test_theme"
        ).first()
        assert setting is not None
        print(f"[OK] READ: Setting retrieved: {setting.key} = {setting.value}")

        # UPDATE
        setting.value = json.dumps("light")
        db.commit()
        print("[OK] UPDATE: Setting updated to 'light'")

        # DELETE
        db.delete(setting)
        db.commit()
        print("[OK] DELETE: Setting deleted")

        return True

    except Exception as e:
        print(f"[ERROR] Settings CRUD test failed: {e}")
        db.rollback()
        return False
    finally:
        db.close()


def test_activity_logging():
    """Test activity logging"""
    print("\n" + "=" * 60)
    print("TEST 3: Activity Logging")
    print("=" * 60)

    db = SessionLocal()
    try:
        # Create activity log
        log_entry = ActivityLog(
            user_id="default",
            action="test_action",
            details=json.dumps({"test": "data"}),
            ip_address="127.0.0.1",
            user_agent="Test Script"
        )
        db.add(log_entry)
        db.commit()
        print("[OK] Activity log created")

        # Read activity logs
        logs = db.query(ActivityLog).filter(
            ActivityLog.action == "test_action"
        ).all()
        print(f"[OK] Activity logs retrieved: {len(logs)} entries")

        # Cleanup
        for log in logs:
            db.delete(log)
        db.commit()
        print("[OK] Test logs cleaned up")

        return True

    except Exception as e:
        print(f"[ERROR] Activity logging test failed: {e}")
        db.rollback()
        return False
    finally:
        db.close()


def test_backup_config():
    """Test backup configuration"""
    print("\n" + "=" * 60)
    print("TEST 4: Backup Configuration")
    print("=" * 60)

    db = SessionLocal()
    try:
        config = get_backup_config(db)
        assert config is not None
        print(f"[OK] Backup config loaded:")
        print(f"     Location: {config.backup_location}")
        print(f"     Schedule enabled: {config.schedule_enabled}")
        print(f"     Schedule time: {config.schedule_time}")
        print(f"     Retention days: {config.retention_days}")

        return True

    except Exception as e:
        print(f"[ERROR] Backup config test failed: {e}")
        return False
    finally:
        db.close()


def test_backup_creation():
    """Test backup creation"""
    print("\n" + "=" * 60)
    print("TEST 5: Backup Creation")
    print("=" * 60)

    db = SessionLocal()
    try:
        # Create backup
        print("[BACKUP] Creating backup...")
        result = create_backup(db=db)

        if result["status"] == "success":
            print(f"[OK] Backup created successfully!")
            print(f"     Name: {result['backup_name']}")
            print(f"     Path: {result['backup_path']}")
            print(f"     Files: {result['files_count']}")
            print(f"     Size: {result['database_size_mb']} MB")
            return True
        else:
            print(f"[ERROR] Backup creation failed: {result.get('message')}")
            return False

    except Exception as e:
        print(f"[ERROR] Backup creation test failed: {e}")
        return False
    finally:
        db.close()


def test_backup_listing():
    """Test backup listing"""
    print("\n" + "=" * 60)
    print("TEST 6: Backup Listing")
    print("=" * 60)

    db = SessionLocal()
    try:
        backups = list_backups(db=db)
        print(f"[OK] Found {len(backups)} backups:")

        for backup in backups:
            print(f"     - {backup['name']} ({backup['size_mb']} MB)")

        return True

    except Exception as e:
        print(f"[ERROR] Backup listing test failed: {e}")
        return False
    finally:
        db.close()


def test_database_info():
    """Test database info retrieval"""
    print("\n" + "=" * 60)
    print("TEST 7: Database Info")
    print("=" * 60)

    try:
        info = get_database_info()
        print(f"[OK] Database info retrieved:")
        print(f"     Path: {info['database_url']}")
        print(f"     Size: {info['database_size_mb']} MB")
        print(f"     Exists: {info['database_exists']}")
        print(f"     Pool: {info['pool_class']}")

        return True

    except Exception as e:
        print(f"[ERROR] Database info test failed: {e}")
        return False


def main():
    """Run all tests"""
    print("\n" + "=" * 60)
    print("DATABASE & BACKUP SYSTEM - TEST SUITE")
    print("=" * 60)

    tests = [
        test_database_connectivity,
        test_settings_crud,
        test_activity_logging,
        test_backup_config,
        test_backup_creation,
        test_backup_listing,
        test_database_info,
    ]

    results = []
    for test in tests:
        try:
            result = test()
            results.append(result)
        except Exception as e:
            print(f"[ERROR] Test crashed: {e}")
            results.append(False)

    # Summary
    print("\n" + "=" * 60)
    print("TEST SUMMARY")
    print("=" * 60)
    passed = sum(results)
    total = len(results)
    print(f"Passed: {passed}/{total}")

    if passed == total:
        print("[OK] All tests passed!")
    else:
        print(f"[WARN] {total - passed} test(s) failed")

    return passed == total


if __name__ == "__main__":
    success = main()
    exit(0 if success else 1)
