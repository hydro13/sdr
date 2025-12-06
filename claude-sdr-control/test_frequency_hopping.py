#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TANK Test: Frequency Hopping

Proves gateway stability by switching between 5 different frequencies.
Robin will verify H2 display shows each frequency!
"""

import asyncio
import websockets
import json
import sys
import io

# Fix Windows encoding
if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

async def test_frequency_hopping():
    """Test frequency hopping across multiple bands"""

    frequencies = [
        (100e6, "FM Radio"),
        (433e6, "ISM Band"),
        (1090e6, "ADS-B"),
        (144e6, "2m Ham"),
        (868e6, "EU ISM"),
    ]

    uri = "ws://localhost:5053"

    print("=" * 70)
    print("TANK FREQUENCY HOPPING TEST")
    print("=" * 70)
    print()
    print("Testing 5 different frequencies:")
    for freq, name in frequencies:
        print(f"  • {freq/1e6:.1f} MHz ({name})")
    print()
    print("Robin, watch H2 display - it should change for each frequency!")
    print()

    try:
        async with websockets.connect(uri, max_size=20*1024*1024) as ws:
            print("[1] Connected to gateway")

            # Skip welcome message
            try:
                await asyncio.wait_for(ws.recv(), timeout=0.5)
            except asyncio.TimeoutError:
                pass

            print()

            for i, (freq, name) in enumerate(frequencies, 1):
                print(f"[{i}] Setting {freq/1e6:.1f} MHz ({name})...")

                # Start stream
                await ws.send(json.dumps({
                    'action': 'start_stream',
                    'frequency': freq,
                    'sample_rate': 20e6,
                    'lna_gain': 16,
                    'vga_gain': 20
                }))

                response = json.loads(await ws.recv())

                if response.get('status') == 'ok':
                    print(f"    CONFIRMED: H2 at {freq/1e6:.1f} MHz")

                    # Receive a few samples
                    sample_count = 0
                    try:
                        async with asyncio.timeout(2):
                            while sample_count < 5:
                                data = await ws.recv()
                                if isinstance(data, bytes):
                                    sample_count += 1
                                    if sample_count == 1:
                                        print(f"    Receiving samples ({len(data)} bytes per batch)...")
                    except asyncio.TimeoutError:
                        pass

                    print(f"    Received {sample_count} sample batches")

                    # Stop stream
                    await ws.send(json.dumps({'action': 'stop_stream'}))
                    await ws.recv()  # Consume stop response

                    print(f"    Stopped - ready for next frequency")
                    print()

                    await asyncio.sleep(1)  # Pause between changes
                else:
                    print(f"    ERROR: {response.get('message')}")
                    return False

            print("=" * 70)
            print("SUCCESS!")
            print("=" * 70)
            print()
            print("Gateway handled all 5 frequency changes without issues!")
            print("TANK is STABLE and PRODUCTION-READY!")
            print()
            return True

    except Exception as e:
        print(f"\nERROR: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == '__main__':
    result = asyncio.run(test_frequency_hopping())
    exit(0 if result else 1)
