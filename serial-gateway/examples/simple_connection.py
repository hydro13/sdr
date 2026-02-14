#!/usr/bin/env python3
"""Minimal example: Connect to gateway and start an app."""

import asyncio
import websockets
import json


async def main():
    # Connect to gateway
    uri = "ws://localhost:5052/portapack"

    async with websockets.connect(uri) as ws:
        print("Connected to gateway!")

        # Start ADS-B app
        print("\nStarting ADS-B app...")
        await ws.send(json.dumps({
            "action": "start_app",
            "app_name": "adsbrx"
        }))

        response = json.loads(await ws.recv())

        if response["status"] == "ok":
            print(f"✅ Success! App started: {response['app']}")
        else:
            print(f"❌ Error: {response.get('error', 'Unknown error')}")


if __name__ == "__main__":
    asyncio.run(main())
