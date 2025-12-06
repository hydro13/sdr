#!/usr/bin/env python3
"""
Gradual testing script for PortaPack Gateway Service.
Tests one operation at a time with pauses for user confirmation.
"""

import asyncio
import websockets
import json
import sys


async def send_command(action: str, **params):
    """Send single command to gateway service and return response."""
    uri = "ws://localhost:5052/portapack"

    async with websockets.connect(uri) as websocket:
        # Build request
        request = {"action": action}
        request.update(params)

        # Send
        await websocket.send(json.dumps(request))

        # Receive
        response = await websocket.recv()
        return json.loads(response)


async def test_1_start_adsb():
    """Test 1: Start ADS-B app."""
    print("\n=== TEST 1: Start ADS-B App ===")
    print("Sending: start_app(adsbrx)")

    response = await send_command("start_app", app_name="adsbrx")

    print(f"Response: {json.dumps(response, indent=2)}")
    return response


async def test_2_get_ui_state():
    """Test 2: Get current UI state."""
    print("\n=== TEST 2: Get UI State ===")
    print("Sending: get_ui_state()")

    response = await send_command("get_ui_state")

    print(f"Response: {json.dumps(response, indent=2)}")
    return response


async def test_3_stop_app():
    """Test 3: Stop current app."""
    print("\n=== TEST 3: Stop App ===")
    print("Sending: stop_app()")

    response = await send_command("stop_app")

    print(f"Response: {json.dumps(response, indent=2)}")
    return response


async def main():
    """Run gradual tests."""
    print("PortaPack H2 Gateway Service - Gradual Testing")
    print("=" * 50)

    try:
        # Test 1: Start ADS-B
        await test_1_start_adsb()
        input("\nPress ENTER after confirming ADS-B app is running on H2 screen...")

        # Test 2: Get UI state
        await test_2_get_ui_state()
        input("\nPress ENTER to continue...")

        # Test 3: Stop app
        await test_3_stop_app()
        input("\nPress ENTER after confirming app stopped on H2 screen...")

        print("\n✅ Gradual tests complete!")

    except KeyboardInterrupt:
        print("\n⚠️  Tests interrupted by user")
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    asyncio.run(main())
