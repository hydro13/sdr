#!/usr/bin/env python3
import asyncio, websockets, json, time

async def run():
    uri = "ws://localhost:5052/portapack"
    async with websockets.connect(uri) as ws:
        # Start APRS
        print("Starting APRS...")
        await ws.send(json.dumps({"action": "start_app", "app_name": "aprsrx"}))
        print(json.loads(await ws.recv()))

        await asyncio.sleep(3)

        # Exit APRS: 6x UP, LEFT, ENTER, ENTER
        print("\nExiting APRS...")

        for i in range(6):
            print(f"[{i+1}/6] UP...")
            await ws.send(json.dumps({"action": "raw_command", "command": "button 4"}))
            print(json.loads(await ws.recv()))
            await asyncio.sleep(0.3)

        print("LEFT...")
        await ws.send(json.dumps({"action": "raw_command", "command": "button 2"}))
        print(json.loads(await ws.recv()))
        await asyncio.sleep(0.3)

        print("ENTER...")
        await ws.send(json.dumps({"action": "raw_command", "command": "button 5"}))
        print(json.loads(await ws.recv()))
        await asyncio.sleep(0.3)

        print("ENTER...")
        await ws.send(json.dumps({"action": "raw_command", "command": "button 5"}))
        print(json.loads(await ws.recv()))

        print("\nDone! Check H2 - should be at main menu")

asyncio.run(run())
