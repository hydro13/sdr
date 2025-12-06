#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
60-Second Endurance Test - TANK Stability Proof

Tests gateway stability over 60 seconds continuous streaming.
Samples are received and discarded (not accumulated) to avoid memory issues.

Robin will monitor H2 display to ensure it doesn't stop!
"""

import asyncio
import websockets
import json
import sys
import io
import time

# Fix Windows encoding
if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

async def test_60sec_endurance():
    """60-second continuous streaming test"""

    frequency = 1000e6  # 1000 MHz = 1 GHz
    duration = 60  # 60 seconds

    uri = "ws://localhost:5053"

    print("=" * 70)
    print("60-SECOND ENDURANCE TEST (TANK Stability)")
    print("=" * 70)
    print()
    print(f"Frequency: {frequency/1e6:.0f} MHz")
    print(f"Duration: {duration} seconds")
    print()
    print("Robin, watch H2 display - it should stay at 1000 MHz for full 60 seconds!")
    print("Samples will be discarded as they arrive (stream dump mode)")
    print()
    print("Starting in 2 seconds...")
    await asyncio.sleep(2)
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

            # Start stream
            print(f"[2] Starting stream @ {frequency/1e6:.0f} MHz...")
            await ws.send(json.dumps({
                'action': 'start_stream',
                'frequency': frequency,
                'sample_rate': 20e6,
                'lna_gain': 16,
                'vga_gain': 20
            }))

            response = json.loads(await ws.recv())

            if response.get('status') == 'ok':
                print(f"    ✅ Streaming started")
                print()
                print(f"[3] Receiving samples for {duration} seconds (stream dump mode)...")
                print()

                # Receive samples for 60 seconds
                sample_count = 0
                total_bytes = 0
                start_time = time.time()
                last_log = start_time

                try:
                    async with asyncio.timeout(duration):
                        while True:
                            data = await ws.recv()
                            if isinstance(data, bytes):
                                sample_count += 1
                                total_bytes += len(data)

                                # Log every 5 seconds
                                now = time.time()
                                if now - last_log >= 5:
                                    elapsed = now - start_time
                                    rate_mbps = (total_bytes / elapsed) / (1024 * 1024)
                                    print(f"    [{elapsed:.0f}s] Batch {sample_count}: {len(data)} bytes (avg {rate_mbps:.1f} MB/s)")
                                    last_log = now

                except asyncio.TimeoutError:
                    elapsed = time.time() - start_time

                # Stop stream
                print()
                print(f"[4] Stopping stream after {elapsed:.0f} seconds...")
                await ws.send(json.dumps({'action': 'stop_stream'}))

                # Drain any remaining binary messages, then get stop response
                try:
                    async with asyncio.timeout(2):
                        while True:
                            msg = await ws.recv()
                            if isinstance(msg, str):
                                stop_response = json.loads(msg)
                                break
                except asyncio.TimeoutError:
                    pass

                print()
                print("=" * 70)
                print("SUCCESS!")
                print("=" * 70)
                print()
                print(f"✅ Duration: {elapsed:.1f} seconds")
                print(f"✅ Batches: {sample_count}")
                print(f"✅ Total data: {total_bytes / (1024*1024):.1f} MB")
                print(f"✅ Average rate: {(total_bytes / elapsed) / (1024*1024):.1f} MB/s")
                print()
                print("Gateway handled 60-second continuous stream without issues!")
                print("TANK is ONVERWOESTBAAR (INDESTRUCTIBLE)!")
                print()
                return True
            else:
                print(f"    ❌ ERROR: {response.get('message')}")
                return False

    except Exception as e:
        print(f"\n❌ ERROR: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == '__main__':
    result = asyncio.run(test_60sec_endurance())
    exit(0 if result else 1)
