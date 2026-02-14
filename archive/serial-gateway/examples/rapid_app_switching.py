#!/usr/bin/env python3
"""Test rapid app switching without input prompts."""

import asyncio
import websockets
import json
import time


async def switch_app(app_name: str):
    """Switch to a different app."""
    uri = "ws://localhost:5052/portapack"

    async with websockets.connect(uri) as ws:
        start_time = time.time()

        # Send app start command
        await ws.send(json.dumps({"action": "start_app", "app_name": app_name}))
        result = json.loads(await ws.recv())

        elapsed = time.time() - start_time

        return {
            "app": app_name,
            "status": result['status'],
            "time": elapsed
        }


async def main():
    """Run rapid switching tests."""
    print("\n" + "="*60)
    print("RAPID APP SWITCHING TEST")
    print("="*60)

    tests = [
        ("APRS", "aprsrx"),
        ("ADS-B", "adsbrx"),
        ("APRS", "aprsrx"),
        ("ADS-B", "adsbrx"),
        ("APRS", "aprsrx"),
        ("ADS-B", "adsbrx"),
    ]

    times = []

    for i, (name, app) in enumerate(tests, 1):
        print(f"\n[{i}/{len(tests)}] Switching to {name}...", end=" ", flush=True)
        result = await switch_app(app)
        times.append(result["time"])
        print(f"{result['status']} ({result['time']:.2f}s)")

        # Small delay between switches
        await asyncio.sleep(0.5)

    print("\n" + "="*60)
    print("RESULTS")
    print("="*60)
    print(f"Switches: {len(times)}")
    print(f"Average: {sum(times)/len(times):.2f}s")
    print(f"Min: {min(times):.2f}s")
    print(f"Max: {max(times):.2f}s")
    print(f"Total: {sum(times):.2f}s")
    print("="*60)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n\nTest interrupted")
    except Exception as e:
        print(f"\n\nError: {e}")
        import traceback
        traceback.print_exc()
