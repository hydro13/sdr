"""
Test database logger for SDR Gateway.

Tests all logging functions with synthetic events.
Verifies database connectivity and event logging.
"""

import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent / "src"))

from database_logger import DatabaseLogger

def test_database_logger():
    """Test all database logging functions."""

    print("=" * 60)
    print("SDR Gateway Database Logger Test")
    print("=" * 60)
    print()

    # Create logger instance
    logger = DatabaseLogger(user_id="test-gateway")
    print("[TEST] Created DatabaseLogger instance")
    print()

    # Test 1: Gateway started
    print("[TEST 1] Testing log_started()...")
    success = logger.log_started(
        hackrf_serial="718063dc2a54c7a7",
        version="4.0.0",
        port=5053
    )
    print(f"[RESULT] log_started: {'SUCCESS' if success else 'FAILED'}")
    print()

    # Test 2: Client connected
    print("[TEST 2] Testing log_client_connected()...")
    success = logger.log_client_connected(
        client_id="test-client-1",
        app_id="adsb",
        frequency=1090000000,
        sample_rate=2000000,
        ip_address="127.0.0.1"
    )
    print(f"[RESULT] log_client_connected: {'SUCCESS' if success else 'FAILED'}")
    print()

    # Test 3: Frequency tuned
    print("[TEST 3] Testing log_frequency_tuned()...")
    success = logger.log_frequency_tuned(
        frequency=1090000000,
        client_id="test-client-1",
        sample_rate=2000000,
        lna_gain=32,
        vga_gain=40
    )
    print(f"[RESULT] log_frequency_tuned: {'SUCCESS' if success else 'FAILED'}")
    print()

    # Test 4: Samples sent
    print("[TEST 4] Testing log_samples_sent()...")
    success = logger.log_samples_sent(
        client_id="test-client-1",
        sample_count=1000000,
        bytes_sent=2000000
    )
    print(f"[RESULT] log_samples_sent: {'SUCCESS' if success else 'FAILED'}")
    print()

    # Test 5: Wideband grouped
    print("[TEST 5] Testing log_wideband_grouped()...")
    success = logger.log_wideband_grouped(
        frequencies=[1090000000, 1091000000],
        client_ids=["test-client-1", "test-client-2"],
        bandwidth=20000000,
        center_frequency=1090500000
    )
    print(f"[RESULT] log_wideband_grouped: {'SUCCESS' if success else 'FAILED'}")
    print()

    # Test 6: App enabled
    print("[TEST 6] Testing log_app_enabled()...")
    success = logger.log_app_enabled(app_id="adsb")
    print(f"[RESULT] log_app_enabled: {'SUCCESS' if success else 'FAILED'}")
    print()

    # Test 7: App disabled
    print("[TEST 7] Testing log_app_disabled()...")
    success = logger.log_app_disabled(
        app_id="rds",
        reason="User disabled via Side Panel"
    )
    print(f"[RESULT] log_app_disabled: {'SUCCESS' if success else 'FAILED'}")
    print()

    # Test 8: Client disconnected
    print("[TEST 8] Testing log_client_disconnected()...")
    success = logger.log_client_disconnected(
        client_id="test-client-1",
        app_id="adsb",
        duration_seconds=120.5,
        bytes_sent=240000000
    )
    print(f"[RESULT] log_client_disconnected: {'SUCCESS' if success else 'FAILED'}")
    print()

    # Test 9: Error
    print("[TEST 9] Testing log_error()...")
    success = logger.log_error(
        error_type="HackRFError",
        message="Failed to tune to frequency",
        traceback="Traceback: ...",
        context={"frequency": 1090000000, "client_id": "test-client-1"}
    )
    print(f"[RESULT] log_error: {'SUCCESS' if success else 'FAILED'}")
    print()

    # Test 10: Gateway stopped
    print("[TEST 10] Testing log_stopped()...")
    success = logger.log_stopped(uptime_seconds=3600.0)
    print(f"[RESULT] log_stopped: {'SUCCESS' if success else 'FAILED'}")
    print()

    print("=" * 60)
    print("Test Complete!")
    print("=" * 60)
    print()
    print("Check database for logged events:")
    print("  SELECT * FROM activity_logs WHERE action LIKE 'sdr_gateway_%' ORDER BY timestamp DESC LIMIT 10;")
    print()

if __name__ == "__main__":
    test_database_logger()
