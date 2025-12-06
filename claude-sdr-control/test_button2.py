#!/usr/bin/env python3
"""Test button 2 (LEFT) to exit app."""

import asyncio
import websockets
import json


async def test_button2():
    uri = "ws://localhost:5052/portapack"

    async with websockets.connect(uri) as ws:
        # Send LEFT button (button 2)
        print("Sending button 2 (LEFT physical button)...")
        await ws.send(json.dumps({"action": "raw_command", "command": "button 2"}))
        result = json.loads(await ws.recv())

        print(f"Response: {json.dumps(result, indent=2)}")

        # Wait a moment
        await asyncio.sleep(1.0)

        # Check UI state
        print("\nChecking UI state...")
        await ws.send(json.dumps({"action": "get_ui_state"}))
        result = json.loads(await ws.recv())

        print(f"UI State: {json.dumps(result, indent=2)}")


if __name__ == "__main__":
    asyncio.run(test_button2())
