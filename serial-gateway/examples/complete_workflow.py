#!/usr/bin/env python3
"""Complete workflow: ADS-B -> Exit -> APRS -> Exit (with correct sequences)."""

import asyncio, websockets, json, time


async def exit_adsb(ws):
    """Exit ADS-B: UP 1x, LEFT 1x, ENTER, ENTER."""
    print("\nExiting ADS-B (UP 1x, LEFT 1x)...")
    await ws.send(json.dumps({"action": "raw_command", "command": "button 4"}))
    await ws.recv()
    await asyncio.sleep(0.3)

    await ws.send(json.dumps({"action": "raw_command", "command": "button 2"}))
    await ws.recv()
    await asyncio.sleep(0.3)

    await ws.send(json.dumps({"action": "raw_command", "command": "button 5"}))
    await ws.recv()
    await asyncio.sleep(0.3)

    await ws.send(json.dumps({"action": "raw_command", "command": "button 5"}))
    await ws.recv()
    print("  -> Should be at main menu")


async def exit_aprs(ws):
    """Exit APRS: UP 1x, LEFT 6x, ENTER, ENTER."""
    print("\nExiting APRS (UP 1x, LEFT 6x)...")
    await ws.send(json.dumps({"action": "raw_command", "command": "button 4"}))
    await ws.recv()
    await asyncio.sleep(0.3)

    for i in range(6):
        await ws.send(json.dumps({"action": "raw_command", "command": "button 2"}))
        await ws.recv()
        await asyncio.sleep(0.3)

    await ws.send(json.dumps({"action": "raw_command", "command": "button 5"}))
    await ws.recv()
    await asyncio.sleep(0.3)

    await ws.send(json.dumps({"action": "raw_command", "command": "button 5"}))
    await ws.recv()
    print("  -> Should be at main menu")


async def run():
    uri = "ws://localhost:5052/portapack"
    async with websockets.connect(uri) as ws:
        print("="*60)
        print("COMPLETE WORKFLOW TEST")
        print("="*60)

        # Test 1: ADS-B -> Exit
        print("\n[1/4] Starting ADS-B...")
        start = time.time()
        await ws.send(json.dumps({"action": "start_app", "app_name": "adsbrx"}))
        await ws.recv()
        print(f"  -> Started in {time.time() - start:.2f}s")
        await asyncio.sleep(2)

        start = time.time()
        await exit_adsb(ws)
        print(f"  -> Exited in {time.time() - start:.2f}s")
        await asyncio.sleep(1)

        # Test 2: APRS -> Exit
        print("\n[2/4] Starting APRS...")
        start = time.time()
        await ws.send(json.dumps({"action": "start_app", "app_name": "aprsrx"}))
        await ws.recv()
        print(f"  -> Started in {time.time() - start:.2f}s")
        await asyncio.sleep(2)

        start = time.time()
        await exit_aprs(ws)
        print(f"  -> Exited in {time.time() - start:.2f}s")
        await asyncio.sleep(1)

        # Test 3: ADS-B -> Exit (again)
        print("\n[3/4] Starting ADS-B (again)...")
        start = time.time()
        await ws.send(json.dumps({"action": "start_app", "app_name": "adsbrx"}))
        await ws.recv()
        print(f"  -> Started in {time.time() - start:.2f}s")
        await asyncio.sleep(2)

        start = time.time()
        await exit_adsb(ws)
        print(f"  -> Exited in {time.time() - start:.2f}s")

        print("\n" + "="*60)
        print("WORKFLOW COMPLETE - H2 should be at main menu")
        print("="*60)


asyncio.run(run())
