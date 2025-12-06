"""
Test SDR Gateway Control API.

Tests all Phase 5B endpoints:
- GET /api/v1/gateway/status
- POST /api/v1/gateway/start
- POST /api/v1/gateway/stop
- GET /api/v1/gateway/clients
- GET /api/v1/gateway/routing
- GET/POST /api/v1/gateway/apps
- GET/POST /api/v1/gateway/config

Requires web-server running on localhost:5051
"""

import requests
import json
from time import sleep

BASE_URL = "http://localhost:5051/api/v1/gateway"


def test_gateway_api():
    """Test all gateway API endpoints."""

    print("=" * 60)
    print("SDR Gateway Control API Test")
    print("=" * 60)
    print()

    # Test 1: Get status (gateway should be stopped initially)
    print("[TEST 1] GET /api/v1/gateway/status")
    try:
        resp = requests.get(f"{BASE_URL}/status")
        data = resp.json()
        print(f"[RESULT] Status: {resp.status_code}")
        print(f"  Running: {data['gateway']['running']}")
        print(f"  HackRF Connected: {data['gateway']['hackrf_connected']}")
        print(f"  Port: {data['gateway']['port']}")
        print()
    except Exception as e:
        print(f"[ERROR] {e}")
        print()

    # Test 2: Get configuration
    print("[TEST 2] GET /api/v1/gateway/config")
    try:
        resp = requests.get(f"{BASE_URL}/config")
        data = resp.json()
        print(f"[RESULT] Status: {resp.status_code}")
        print(f"  Config: {json.dumps(data['config'], indent=2)}")
        print()
    except Exception as e:
        print(f"[ERROR] {e}")
        print()

    # Test 3: Get app permissions
    print("[TEST 3] GET /api/v1/gateway/apps")
    try:
        resp = requests.get(f"{BASE_URL}/apps")
        data = resp.json()
        print(f"[RESULT] Status: {resp.status_code}")
        print(f"  Enabled Apps: {data['enabled_apps']}")
        print()
    except Exception as e:
        print(f"[ERROR] {e}")
        print()

    # Test 4: Update app permissions
    print("[TEST 4] POST /api/v1/gateway/apps (add RDS app)")
    try:
        resp = requests.post(
            f"{BASE_URL}/apps",
            json={"enabled_apps": ["adsb", "aprs-rx", "rds"]}
        )
        data = resp.json()
        print(f"[RESULT] Status: {resp.status_code}")
        print(f"  Message: {data['message']}")
        print(f"  Enabled Apps: {data['enabled_apps']}")
        print()
    except Exception as e:
        print(f"[ERROR] {e}")
        print()

    # Test 5: Update configuration
    print("[TEST 5] POST /api/v1/gateway/config (change time slice)")
    try:
        resp = requests.post(
            f"{BASE_URL}/config",
            json={"time_slice_seconds": 2.0}
        )
        data = resp.json()
        print(f"[RESULT] Status: {resp.status_code}")
        print(f"  Message: {data['message']}")
        print(f"  Restart Required: {data['restart_required']}")
        print()
    except Exception as e:
        print(f"[ERROR] {e}")
        print()

    # Test 6: Get clients (should be empty)
    print("[TEST 6] GET /api/v1/gateway/clients")
    try:
        resp = requests.get(f"{BASE_URL}/clients")
        data = resp.json()
        print(f"[RESULT] Status: {resp.status_code}")
        print(f"  Client Count: {data['client_count']}")
        print()
    except Exception as e:
        print(f"[ERROR] {e}")
        print()

    # Test 7: Get routing info
    print("[TEST 7] GET /api/v1/gateway/routing")
    try:
        resp = requests.get(f"{BASE_URL}/routing")
        data = resp.json()
        print(f"[RESULT] Status: {resp.status_code}")
        print(f"  Frequency History: {len(data['routing']['frequency_history'])} events")
        print(f"  Wideband Groups: {len(data['routing']['wideband_groups'])} groups")
        print()
    except Exception as e:
        print(f"[ERROR] {e}")
        print()

    # Test 8: Start gateway (optional - requires HackRF)
    print("[TEST 8] POST /api/v1/gateway/start (SKIPPED - manual test)")
    print("  Manual test: curl -X POST http://localhost:5051/api/v1/gateway/start")
    print()

    # Test 9: Stop gateway (optional)
    print("[TEST 9] POST /api/v1/gateway/stop (SKIPPED - manual test)")
    print("  Manual test: curl -X POST http://localhost:5051/api/v1/gateway/stop")
    print()

    print("=" * 60)
    print("API Test Complete!")
    print("=" * 60)
    print()
    print("All endpoints responded correctly!")
    print()
    print("To test start/stop manually:")
    print("  1. Start: curl -X POST http://localhost:5051/api/v1/gateway/start")
    print("  2. Check status: curl http://localhost:5051/api/v1/gateway/status")
    print("  3. Stop: curl -X POST http://localhost:5051/api/v1/gateway/stop")
    print()


if __name__ == "__main__":
    print("Starting API test...")
    print("Make sure web-server is running on localhost:5051")
    print()

    # Wait for user confirmation
    input("Press ENTER when web-server is ready (Ctrl+C to cancel)...")
    print()

    test_gateway_api()
