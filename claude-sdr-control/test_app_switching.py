#!/usr/bin/env python3
"""
Test app switching on PortaPack H2.
Tests direct switching from one app to another.
"""

import asyncio
import websockets
import json
import time


async def switch_app(app_name: str):
    """Switch to a different app."""
    uri = "ws://localhost:5052/portapack"

    async with websockets.connect(uri) as ws:
        print(f"\n{'='*60}")
        print(f"Switching to: {app_name.upper()}")
        print(f"{'='*60}")

        start_time = time.time()

        # Send app start command
        await ws.send(json.dumps({"action": "start_app", "app_name": app_name}))
        result = json.loads(await ws.recv())

        elapsed = time.time() - start_time

        print(f"Status: {result['status']}")
        print(f"Response: {result.get('response', 'N/A')}")
        print(f"Elapsed: {elapsed:.2f}s")

        # Wait a moment for app to fully load
        await asyncio.sleep(1.0)

        # Get UI state
        print("\nChecking UI state...")
        await ws.send(json.dumps({"action": "get_ui_state"}))
        ui_result = json.loads(await ws.recv())

        print(f"Elements found: {ui_result.get('element_count', 0)}")
        if ui_result.get('elements'):
            for elem in ui_result['elements'][:3]:
                print(f"  - {elem['name']}: {elem['value']}")

        return result['status'] == 'ok'


async def main():
    """Run app switching tests."""
    print("\n" + "="*60)
    print("PORTAPACK H2 - APP SWITCHING TEST")
    print("="*60)

    # Test 1: Switch from ADS-B to APRS
    print("\n[TEST 1] ADS-B -> APRS")
    success = await switch_app("aprsrx")
    if success:
        input("\nConfirm APRS app is running on H2, press ENTER to continue...")

    # Test 2: Switch from APRS back to ADS-B
    print("\n[TEST 2] APRS -> ADS-B")
    success = await switch_app("adsbrx")
    if success:
        input("\nConfirm ADS-B app is running on H2, press ENTER to continue...")

    # Test 3: Faster switching - APRS
    print("\n[TEST 3] Fast switch to APRS")
    success = await switch_app("aprsrx")

    # Test 4: Even faster - back to ADS-B (no delay)
    print("\n[TEST 4] Immediate switch back to ADS-B")
    await asyncio.sleep(0.5)  # Minimal delay
    success = await switch_app("adsbrx")

    print("\n" + "="*60)
    print("APP SWITCHING TESTS COMPLETE")
    print("="*60)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n\nTest interrupted by user")
    except Exception as e:
        print(f"\n\nError: {e}")
        import traceback
        traceback.print_exc()
