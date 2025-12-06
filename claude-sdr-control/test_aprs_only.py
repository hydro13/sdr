#!/usr/bin/env python3
import asyncio, websockets, json, time

async def run():
    uri = "ws://localhost:5052/portapack"
    async with websockets.connect(uri) as ws:
        # Start APRS
        print("Starting APRS...")
        start = time.time()
        await ws.send(json.dumps({"action": "start_app", "app_name": "aprsrx"}))
        print(json.loads(await ws.recv()))
        print(f"App started in {time.time() - start:.2f}s")

        print("\nWaiting 5 seconds for app to fully load...")
        await asyncio.sleep(5)

        # Exit (UP LEFT ENTER ENTER) with 1 second delays
        print("\n[1/4] UP...")
        await ws.send(json.dumps({"action": "raw_command", "command": "button 4"}))
        print(json.loads(await ws.recv()))
        await asyncio.sleep(1.0)

        print("[2/4] LEFT...")
        await ws.send(json.dumps({"action": "raw_command", "command": "button 2"}))
        print(json.loads(await ws.recv()))
        await asyncio.sleep(1.0)

        print("[3/4] ENTER...")
        await ws.send(json.dumps({"action": "raw_command", "command": "button 5"}))
        print(json.loads(await ws.recv()))
        await asyncio.sleep(1.0)

        print("[4/4] ENTER...")
        await ws.send(json.dumps({"action": "raw_command", "command": "button 5"}))
        print(json.loads(await ws.recv()))

        print("\nDone! Check H2 - should be at main menu")

asyncio.run(run())
