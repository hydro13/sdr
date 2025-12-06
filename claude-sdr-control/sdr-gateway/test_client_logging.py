"""
Test client event logging to database.

Verifies that client_manager.py logs events correctly:
- Client connected
- Frequency tuned
- Client disconnected
"""

import sys
from pathlib import Path
from time import sleep

# Add src to path
sys.path.insert(0, str(Path(__file__).parent / "src"))

from client_manager import ClientManager


class MockWebSocket:
    """Mock WebSocket connection for testing."""
    def __init__(self, client_id: str):
        self.client_id = client_id


def test_client_logging():
    """Test client event database logging."""

    print("=" * 60)
    print("SDR Gateway Client Logging Test")
    print("=" * 60)
    print()

    # Create client manager
    manager = ClientManager()
    print("[TEST] Created ClientManager")
    print()

    # Test 1: Register client
    print("[TEST 1] Registering client...")
    mock_ws = MockWebSocket("test-client")
    client_id = manager.register_client(
        websocket=mock_ws,
        app_name="adsb"
    )
    print(f"[RESULT] Client registered: {client_id}")
    print("[DATABASE] Should log: sdr_gateway_client_connected")
    print()

    # Test 2: Update client config (frequency tuning)
    print("[TEST 2] Updating client config...")
    manager.update_client_config(
        client_id=client_id,
        frequency=1090000000,  # 1090 MHz (ADS-B)
        sample_rate=2000000,   # 2 MSPS
        lna_gain=32,
        vga_gain=40
    )
    print("[RESULT] Config updated: 1090 MHz @ 2 MSPS")
    print("[DATABASE] Should log: sdr_gateway_frequency_tuned")
    print()

    # Test 3: Update client stats
    print("[TEST 3] Updating client stats...")
    manager.update_client_stats(
        client_id=client_id,
        samples_count=1000000,
        bytes_count=2000000
    )
    print("[RESULT] Stats updated: 1M samples, 2 MB")
    print("[DATABASE] Note: samples_sent NOT logged (see note in code)")
    print()

    # Wait a moment to ensure session duration > 0
    sleep(1)

    # Test 4: Unregister client
    print("[TEST 4] Unregistering client...")
    success = manager.unregister_client(client_id)
    print(f"[RESULT] Client unregistered: {success}")
    print("[DATABASE] Should log: sdr_gateway_client_disconnected")
    print()

    print("=" * 60)
    print("Test Complete!")
    print("=" * 60)
    print()
    print("Verify database events:")
    print("  SELECT * FROM activity_logs WHERE action LIKE 'sdr_gateway_client_%' ORDER BY timestamp DESC LIMIT 5;")
    print()
    print("Expected events:")
    print("  1. sdr_gateway_client_disconnected (with duration ~1 second, 2000000 bytes)")
    print("  2. sdr_gateway_frequency_tuned (1090 MHz, LNA 32, VGA 40)")
    print("  3. sdr_gateway_client_connected (app_id: adsb)")
    print()


if __name__ == "__main__":
    test_client_logging()
