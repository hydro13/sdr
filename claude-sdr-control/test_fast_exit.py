#!/usr/bin/env python3
"""Test fast exit to menu with optimized serial timeout."""

import asyncio
import websockets
import json
import time


async def test_fast_exit():
    """Test exit to menu with fast button commands."""
    uri = "ws://localhost:5052/portapack"

    async with websockets.connect(uri) as ws:
        print("\n" + "="*60)
        print("FAST EXIT TO MENU - Testing 0.1s Serial Timeout")
        print("="*60)

        # First, start an app (must be in app to exit)
        print("\n[SETUP] Starting ADS-B app...")
        await ws.send(json.dumps({"action": "start_app", "app_name": "adsbrx"}))
        result = json.loads(await ws.recv())
        print(f"Status: {result['status']}")
        await asyncio.sleep(1.0)

        # Now test exit sequence
        print("\n[TEST] Exit sequence: UP -> LEFT -> ENTER -> ENTER")
        print("Expected time: ~0.6 seconds (was 42 seconds)")

        start_time = time.time()

        # UP button
        print("\n  [1/4] UP...")
        cmd_start = time.time()
        await ws.send(json.dumps({"action": "raw_command", "command": "button 4"}))
        result = json.loads(await ws.recv())
        print(f"        Response: {result['status']} ({time.time() - cmd_start:.2f}s)")
        await asyncio.sleep(0.2)

        # LEFT button
        print("  [2/4] LEFT...")
        cmd_start = time.time()
        await ws.send(json.dumps({"action": "raw_command", "command": "button 2"}))
        result = json.loads(await ws.recv())
        print(f"        Response: {result['status']} ({time.time() - cmd_start:.2f}s)")
        await asyncio.sleep(0.2)

        # ENTER button (1st time)
        print("  [3/4] ENTER...")
        cmd_start = time.time()
        await ws.send(json.dumps({"action": "raw_command", "command": "button 5"}))
        result = json.loads(await ws.recv())
        print(f"        Response: {result['status']} ({time.time() - cmd_start:.2f}s)")
        await asyncio.sleep(0.2)

        # ENTER button (2nd time)
        print("  [4/4] ENTER...")
        cmd_start = time.time()
        await ws.send(json.dumps({"action": "raw_command", "command": "button 5"}))
        result = json.loads(await ws.recv())
        print(f"        Response: {result['status']} ({time.time() - cmd_start:.2f}s)")

        total_time = time.time() - start_time

        print("\n" + "="*60)
        print(f"TOTAL TIME: {total_time:.2f} seconds")
        print(f"IMPROVEMENT: {42.0 - total_time:.1f} seconds faster!")
        print("="*60)
        print("\nCheck H2 screen - should be at main menu")


if __name__ == "__main__":
    try:
        asyncio.run(test_fast_exit())
    except KeyboardInterrupt:
        print("\n\nTest interrupted")
    except Exception as e:
        print(f"\n\nError: {e}")
        import traceback
        traceback.print_exc()
