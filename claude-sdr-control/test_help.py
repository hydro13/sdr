#!/usr/bin/env python3
"""Get all available commands from PortaPack H2."""

import asyncio
import websockets
import json


async def get_help():
    uri = "ws://localhost:5052/portapack"

    async with websockets.connect(uri) as ws:
        # Send help command
        print("Requesting all available commands...")
        await ws.send(json.dumps({"action": "raw_command", "command": "help"}))
        result = json.loads(await ws.recv())

        print("\n=== PortaPack H2 Available Commands ===\n")
        print(result['response'])


if __name__ == "__main__":
    asyncio.run(get_help())
