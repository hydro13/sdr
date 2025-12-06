#!/usr/bin/env python3
import asyncio, websockets, json

async def run():
    uri = "ws://localhost:5052/portapack"
    async with websockets.connect(uri) as ws:
        # Start ADS-B
        print("Starting ADS-B...")
        await ws.send(json.dumps({"action": "start_app", "app_name": "adsbrx"}))
        print(json.loads(await ws.recv()))

        await asyncio.sleep(3)  # More time for app to fully load

        # Exit (UP LEFT ENTER ENTER)
        print("\nExiting (UP)...")
        await ws.send(json.dumps({"action": "raw_command", "command": "button 4"}))
        print(json.loads(await ws.recv()))

        await asyncio.sleep(0.5)  # More delay between buttons

        print("Exiting (LEFT)...")
        await ws.send(json.dumps({"action": "raw_command", "command": "button 2"}))
        print(json.loads(await ws.recv()))

        await asyncio.sleep(0.5)

        print("Exiting (ENTER)...")
        await ws.send(json.dumps({"action": "raw_command", "command": "button 5"}))
        print(json.loads(await ws.recv()))

        await asyncio.sleep(0.5)

        print("Exiting (ENTER)...")
        await ws.send(json.dumps({"action": "raw_command", "command": "button 5"}))
        print(json.loads(await ws.recv()))

        await asyncio.sleep(2)  # More time before starting next app

        # Start APRS
        print("\nStarting APRS...")
        await ws.send(json.dumps({"action": "start_app", "app_name": "aprsrx"}))
        print(json.loads(await ws.recv()))

        await asyncio.sleep(3)  # More time for app to fully load

        # Exit (UP LEFT ENTER ENTER)
        print("\nExiting (UP)...")
        await ws.send(json.dumps({"action": "raw_command", "command": "button 4"}))
        print(json.loads(await ws.recv()))

        await asyncio.sleep(0.5)

        print("Exiting (LEFT)...")
        await ws.send(json.dumps({"action": "raw_command", "command": "button 2"}))
        print(json.loads(await ws.recv()))

        await asyncio.sleep(0.5)

        print("Exiting (ENTER)...")
        await ws.send(json.dumps({"action": "raw_command", "command": "button 5"}))
        print(json.loads(await ws.recv()))

        await asyncio.sleep(0.5)

        print("Exiting (ENTER)...")
        await ws.send(json.dumps({"action": "raw_command", "command": "button 5"}))
        print(json.loads(await ws.recv()))

        print("\nDone!")

asyncio.run(run())
