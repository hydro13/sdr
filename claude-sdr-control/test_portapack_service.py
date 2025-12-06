"""
Test client for PortaPack Service (High-Level API)

Tests WebSocket connection and all high-level API methods.
"""

import asyncio
import json
import websockets
import sys


async def test_basic_connection():
    """Test 1: Basic connection and raw command (backward compatibility)."""
    uri = "ws://localhost:5052/portapack"
    print("=" * 60)
    print("[TEST 1] Basic Connection & Raw Command")
    print("=" * 60)

    async with websockets.connect(uri) as ws:
        # Test raw command (backward compatibility)
        await ws.send(json.dumps({"action": "raw_command", "command": "version"}))
        result = json.loads(await ws.recv())

        print(f"Status: {result['status']}")
        print(f"Response: {result['response'][:100]}...")

        assert result['status'] == "ok", "Version command failed"
        print("[PASS] Basic connection and raw command\n")


async def test_app_control():
    """Test 2: App start/stop."""
    uri = "ws://localhost:5052/portapack"
    print("=" * 60)
    print("[TEST 2] App Control (start/stop)")
    print("=" * 60)

    async with websockets.connect(uri) as ws:
        # Start APRS app
        print("Starting APRS app...")
        await ws.send(json.dumps({"action": "start_app", "app_name": "aprsrx"}))
        result = json.loads(await ws.recv())

        print(f"Status: {result['status']}")
        print(f"App: {result['app']}")

        assert result['status'] == "ok", "App start failed"
        assert result['app'] == "aprsrx", "Wrong app started"

        await asyncio.sleep(2.0)  # Wait for app to fully load

        # Stop app
        print("\nStopping app...")
        await ws.send(json.dumps({"action": "stop_app"}))
        result = json.loads(await ws.recv())

        print(f"Status: {result['status']}")
        print(f"Previous app: {result['previous_app']}")

        assert result['status'] == "ok", "App stop failed"
        print("[PASS] App control\n")


async def test_screen_reading():
    """Test 3: Screen text and UI state."""
    uri = "ws://localhost:5052/portapack"
    print("=" * 60)
    print("[TEST 3] Screen Reading")
    print("=" * 60)

    async with websockets.connect(uri) as ws:
        # Start APRS app first
        await ws.send(json.dumps({"action": "start_app", "app_name": "aprsrx"}))
        await ws.recv()
        await asyncio.sleep(2.0)

        # Get screen text
        print("Reading screen text...")
        await ws.send(json.dumps({"action": "get_screen"}))
        result = json.loads(await ws.recv())

        print(f"Status: {result['status']}")
        print(f"Line count: {result['line_count']}")
        print(f"Screen preview:\n{result['screen'][:200]}...")

        assert result['status'] == "ok", "Screen read failed"
        print("[PASS] Screen text\n")

        # Get UI state
        print("Reading UI state...")
        await ws.send(json.dumps({"action": "get_ui_state"}))
        result = json.loads(await ws.recv())

        print(f"Status: {result['status']}")
        print(f"Focused element: {result.get('focused_element')}")
        print(f"Elements: {result['element_count']}")

        for elem in result.get('elements', [])[:3]:
            print(f"  - {elem['name']}: {elem['value']} {'[FOCUSED]' if elem['focused'] else ''}")

        assert result['status'] == "ok", "UI state read failed"
        print("[OK] PASS: UI state\n")


async def test_navigation():
    """Test 4: UI navigation."""
    uri = "ws://localhost:5052/portapack"
    print("=" * 60)
    print("[TEST 4] UI Navigation")
    print("=" * 60)

    async with websockets.connect(uri) as ws:
        # Start APRS app
        await ws.send(json.dumps({"action": "start_app", "app_name": "aprsrx"}))
        await ws.recv()
        await asyncio.sleep(2.0)

        # Navigate DOWN twice
        print("Navigating DOWN x2...")
        await ws.send(json.dumps({"action": "navigate", "direction": "DOWN", "count": 2}))
        result = json.loads(await ws.recv())

        print(f"Status: {result['status']}")
        print(f"Direction: {result['direction']}")
        print(f"Count: {result['count']}")

        assert result['status'] == "ok", "Navigation failed"
        print("[OK] PASS: Navigation\n")


async def test_aprs_region():
    """Test 5: APRS region change (smart navigation)."""
    uri = "ws://localhost:5052/portapack"
    print("=" * 60)
    print("[TEST 5] APRS Region Change (Smart Navigation)")
    print("=" * 60)

    async with websockets.connect(uri) as ws:
        # Change to ISS region (145.825 MHz)
        print("Setting region to ISS (9)...")
        await ws.send(json.dumps({"action": "set_aprs_region", "region_id": 9}))
        result = json.loads(await ws.recv())

        print(f"Status: {result['status']}")
        print(f"Region ID: {result['region_id']}")
        print(f"Region Name: {result['region_name']}")
        print(f"Frequency: {result['frequency']} Hz ({result['frequency'] / 1e6:.3f} MHz)")
        print(f"Previous Region: {result.get('previous_region_id')}")

        assert result['status'] == "ok", "Region change failed"
        assert result['region_id'] == 9, "Wrong region"
        assert result['frequency'] == 145825000, "Wrong frequency"
        print("[OK] PASS: APRS region change\n")

        # Change to Europe (5)
        print("Setting region to EUR (5)...")
        await ws.send(json.dumps({"action": "set_aprs_region", "region_id": 5}))
        result = json.loads(await ws.recv())

        print(f"Status: {result['status']}")
        print(f"Region ID: {result['region_id']}")
        print(f"Region Name: {result['region_name']}")
        print(f"Frequency: {result['frequency']} Hz ({result['frequency'] / 1e6:.3f} MHz)")

        assert result['status'] == "ok", "Region change failed"
        assert result['region_id'] == 5, "Wrong region"
        print("[OK] PASS: Multiple region changes\n")


async def test_log_reading():
    """Test 6: Log file reading."""
    uri = "ws://localhost:5052/portapack"
    print("=" * 60)
    print("[TEST 6] Log File Reading")
    print("=" * 60)

    async with websockets.connect(uri) as ws:
        # Start ADS-B app first to generate log data
        print("Starting ADS-B app...")
        await ws.send(json.dumps({"action": "start_app", "app_name": "adsbrx"}))
        await ws.recv()
        await asyncio.sleep(3.0)  # Wait for some data

        # Read ADSB log
        print("\nReading LOGS/ADSB.TXT...")
        await ws.send(json.dumps({
            "action": "read_log",
            "path": "LOGS/ADSB.TXT",
            "offset": 0,
            "size": 5000
        }))
        result = json.loads(await ws.recv())

        print(f"Status: {result['status']}")
        print(f"Path: {result.get('path')}")
        print(f"Bytes read: {result.get('bytes_read')}")
        print(f"Content preview:\n{result.get('content', '')[:200]}...")

        assert result['status'] == "ok" or "not found" in result.get('message', '').lower(), \
            "Log read failed unexpectedly"

        if result['status'] == "ok":
            print("[OK] PASS: Log file reading\n")
        else:
            print("[WARN]  SKIP: Log file not found (might be empty or app just started)\n")


async def test_error_handling():
    """Test 7: Error handling."""
    uri = "ws://localhost:5052/portapack"
    print("=" * 60)
    print("[TEST 7] Error Handling")
    print("=" * 60)

    async with websockets.connect(uri) as ws:
        # Test invalid action
        print("Sending invalid action...")
        await ws.send(json.dumps({"action": "invalid_action_xyz"}))
        result = json.loads(await ws.recv())

        print(f"Status: {result['status']}")
        print(f"Message: {result.get('message')}")
        print(f"Available actions: {len(result.get('available_actions', []))}")

        assert result['status'] == "error", "Should return error for invalid action"
        assert 'available_actions' in result, "Should list available actions"
        print("[OK] PASS: Invalid action handled\n")

        # Test invalid region
        print("Setting invalid region (99)...")
        await ws.send(json.dumps({"action": "set_aprs_region", "region_id": 99}))
        result = json.loads(await ws.recv())

        print(f"Status: {result['status']}")
        print(f"Message: {result.get('message')}")

        assert result['status'] == "error", "Should return error for invalid region"
        print("[OK] PASS: Invalid parameter handled\n")


async def run_all_tests():
    """Run all tests sequentially."""
    print("\n" + "=" * 60)
    print("PORTAPACK SERVICE TEST SUITE")
    print("High-Level API Tests")
    print("=" * 60 + "\n")

    tests = [
        ("Basic Connection", test_basic_connection),
        ("App Control", test_app_control),
        ("Screen Reading", test_screen_reading),
        ("Navigation", test_navigation),
        ("APRS Region", test_aprs_region),
        ("Log Reading", test_log_reading),
        ("Error Handling", test_error_handling),
    ]

    passed = 0
    failed = 0

    for name, test_func in tests:
        try:
            await test_func()
            passed += 1
        except Exception as e:
            print(f"[FAIL] FAIL: {name}")
            print(f"Error: {e}\n")
            failed += 1

        # Delay between tests to prevent H2 buffer overflow
        await asyncio.sleep(2.0)

    print("=" * 60)
    print(f"RESULTS: {passed} passed, {failed} failed")
    print("=" * 60)

    return failed == 0


if __name__ == "__main__":
    success = asyncio.run(run_all_tests())
    sys.exit(0 if success else 1)
