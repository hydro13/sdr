#!/usr/bin/env python3
"""
Single command tester for PortaPack Gateway Service.
Usage: python test_single_command.py <action> [params...]
"""

import asyncio
import websockets
import json
import sys


async def send_command(action: str, **params):
    """Send single command to gateway service and return response."""
    uri = "ws://localhost:5052/portapack"

    try:
        async with websockets.connect(uri) as websocket:
            # Build request
            request = {"action": action}
            request.update(params)

            print(f"Sending: {json.dumps(request, indent=2)}")

            # Send
            await websocket.send(json.dumps(request))

            # Receive
            response = await websocket.recv()
            result = json.loads(response)

            print(f"\nResponse: {json.dumps(result, indent=2)}")
            return result

    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()
        return None


async def main():
    """Run single command test."""
    if len(sys.argv) < 2:
        print("Usage: python test_single_command.py <action> [params...]")
        print("\nExamples:")
        print("  python test_single_command.py get_ui_state")
        print("  python test_single_command.py start_app adsbrx")
        print("  python test_single_command.py stop_app")
        print("  python test_single_command.py navigate RIGHT 3")
        return

    action = sys.argv[1]
    params = {}

    # Parse params based on action
    if action == "start_app" and len(sys.argv) > 2:
        params["app_name"] = sys.argv[2]
    elif action == "navigate" and len(sys.argv) > 2:
        params["direction"] = sys.argv[2]
        if len(sys.argv) > 3:
            params["count"] = int(sys.argv[3])
    elif action == "set_aprs_region" and len(sys.argv) > 2:
        params["region_id"] = int(sys.argv[2])
    elif action == "read_log" and len(sys.argv) > 2:
        params["file_path"] = sys.argv[2]
        if len(sys.argv) > 3:
            params["offset"] = int(sys.argv[3])
        if len(sys.argv) > 4:
            params["size"] = int(sys.argv[4])

    await send_command(action, **params)


if __name__ == "__main__":
    asyncio.run(main())
