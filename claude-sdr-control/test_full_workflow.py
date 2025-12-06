#!/usr/bin/env python3
"""Test full workflow: start app -> exit -> start other app -> exit."""

import asyncio
import websockets
import json
import time


async def start_app(ws, app_name: str):
    """Start an app."""
    print(f"\n  Starting {app_name.upper()}...", end=" ", flush=True)
    start = time.time()
    await ws.send(json.dumps({"action": "start_app", "app_name": app_name}))
    result = json.loads(await ws.recv())
    elapsed = time.time() - start
    print(f"{result['status']} ({elapsed:.2f}s)")
    return result['status'] == 'ok'


async def exit_to_menu(ws):
    """Exit current app with UP -> LEFT."""
    print("\n  Exiting to menu (UP -> LEFT)...", end=" ", flush=True)
    start = time.time()

    # UP button
    await ws.send(json.dumps({"action": "raw_command", "command": "button 4"}))
    await ws.recv()
    await asyncio.sleep(0.2)

    # LEFT button
    await ws.send(json.dumps({"action": "raw_command", "command": "button 2"}))
    await ws.recv()

    elapsed = time.time() - start
    print(f"ok ({elapsed:.2f}s)")


async def main():
    """Run full workflow test."""
    uri = "ws://localhost:5052/portapack"

    async with websockets.connect(uri) as ws:
        print("\n" + "="*60)
        print("FULL WORKFLOW TEST")
        print("="*60)

        # Workflow 1: ADS-B -> Exit
        print("\n[WORKFLOW 1] ADS-B -> Exit")
        if await start_app(ws, "adsbrx"):
            await asyncio.sleep(1.0)
            await exit_to_menu(ws)
            await asyncio.sleep(0.5)

        # Workflow 2: APRS -> Exit
        print("\n[WORKFLOW 2] APRS -> Exit")
        if await start_app(ws, "aprsrx"):
            await asyncio.sleep(1.0)
            await exit_to_menu(ws)
            await asyncio.sleep(0.5)

        # Workflow 3: ADS-B -> Exit
        print("\n[WORKFLOW 3] ADS-B -> Exit")
        if await start_app(ws, "adsbrx"):
            await asyncio.sleep(1.0)
            await exit_to_menu(ws)

        print("\n" + "="*60)
        print("WORKFLOW COMPLETE")
        print("="*60)
        print("H2 should be at main menu")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n\nTest interrupted")
    except Exception as e:
        print(f"\n\nError: {e}")
        import traceback
        traceback.print_exc()
