#!/usr/bin/env python3
"""Test ESC key to exit app."""

import asyncio
import websockets
import json


async def test_esc():
    uri = "ws://localhost:5052/portapack"

    async with websockets.connect(uri) as ws:
        # Send ESC key as HEX (ASCII 27 = 0x1B)
        print("Sending ESC key (0x1B)...")
        await ws.send(json.dumps({"action": "raw_command", "command": "keyboard 1B"}))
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
    asyncio.run(test_esc())
