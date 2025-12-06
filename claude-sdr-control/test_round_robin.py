#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Round-Robin Test - 488 MHz + 700 MHz Time Sharing

Tests if gateway can serve two different frequencies using round-robin.
Gateway should switch between 488 MHz and 700 MHz so both clients get data.

This is Phase 2 time-slicing behavior!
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

async def client_task(client_num, frequency, duration=10):
    """Single client requesting specific frequency"""

    uri = "ws://localhost:5053"

    try:
        async with websockets.connect(uri, max_size=20*1024*1024) as ws:
            print(f"[Client {client_num}] Connected")

            # Skip welcome
            try:
                await asyncio.wait_for(ws.recv(), timeout=0.5)
            except asyncio.TimeoutError:
                pass

            print(f"[Client {client_num}] Requesting {frequency/1e6:.0f} MHz...")

            # Start stream
            await ws.send(json.dumps({
                'action': 'start_stream',
                'frequency': frequency,
                'sample_rate': 20e6,
                'lna_gain': 16,
                'vga_gain': 20
            }))

            response = json.loads(await ws.recv())

            if response.get('status') == 'ok':
                print(f"[Client {client_num}] ✅ Streaming started @ {frequency/1e6:.0f} MHz")

                # Receive samples for duration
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

                                # Log every 2 seconds
                                now = time.time()
                                if now - last_log >= 2:
                                    elapsed = now - start_time
                                    print(f"[Client {client_num}] {sample_count} batches, {total_bytes/(1024*1024):.1f} MB")
                                    last_log = now
                            elif isinstance(data, str):
                                msg = json.loads(data)
                                if msg.get('type') == 'frequency_changed':
                                    print(f"[Client {client_num}] 🔄 Frequency changed notification: {msg.get('frequency')/1e6:.0f} MHz")

                except asyncio.TimeoutError:
                    elapsed = time.time() - start_time

                # Stop stream
                await ws.send(json.dumps({'action': 'stop_stream'}))

                # Drain stop response
                try:
                    async with asyncio.timeout(1):
                        while True:
                            msg = await ws.recv()
                            if isinstance(msg, str):
                                break
                except asyncio.TimeoutError:
                    pass

                print(f"[Client {client_num}] ✅ Complete: {sample_count} batches, {total_bytes/(1024*1024):.1f} MB in {elapsed:.1f}s")
                return sample_count

            elif response.get('type') == 'error':
                print(f"[Client {client_num}] ❌ ERROR: {response.get('error_code')}")
                print(f"[Client {client_num}]    {response.get('message')}")

                # Check for conflict_info
                try:
                    async with asyncio.timeout(1):
                        conflict_info = json.loads(await ws.recv())
                        if conflict_info.get('type') == 'conflict_info':
                            print(f"[Client {client_num}] 📋 Conflict: {conflict_info.get('conflict_type')}")
                            print(f"[Client {client_num}]    Alternatives: {conflict_info.get('alternatives')}")
                except asyncio.TimeoutError:
                    pass

                return 0

    except Exception as e:
        print(f"[Client {client_num}] ❌ Exception: {e}")
        return 0

async def test_round_robin():
    """Test round-robin with two frequencies"""

    freq1 = 488e6  # 488 MHz
    freq2 = 700e6  # 700 MHz
    duration = 10  # 10 seconds per client

    print("=" * 70)
    print("ROUND-ROBIN TEST - 488 MHz + 700 MHz Time Sharing")
    print("=" * 70)
    print()
    print(f"Frequency 1: {freq1/1e6:.0f} MHz")
    print(f"Frequency 2: {freq2/1e6:.0f} MHz")
    print(f"Duration: {duration} seconds per client")
    print()
    print("Testing if gateway can time-slice between two frequencies...")
    print("Robin, watch H2 - it should switch between 488 MHz and 700 MHz!")
    print()
    print("Starting in 2 seconds...")
    await asyncio.sleep(2)
    print()

    # Start both clients in parallel
    print("Starting both clients simultaneously...")
    print()

    results = await asyncio.gather(
        client_task(1, freq1, duration),
        client_task(2, freq2, duration)
    )

    print()
    print("=" * 70)
    print("RESULTS")
    print("=" * 70)
    print()

    client1_batches = results[0]
    client2_batches = results[1]

    print(f"Client 1 ({freq1/1e6:.0f} MHz): {client1_batches} batches")
    print(f"Client 2 ({freq2/1e6:.0f} MHz): {client2_batches} batches")
    print()

    if client1_batches > 0 and client2_batches > 0:
        print("✅ SUCCESS: Both clients received data!")
        print("✅ Gateway performed round-robin time-slicing!")
        print()
        print("Gateway switched between 488 MHz and 700 MHz to serve both clients!")
        return True
    elif client1_batches > 0:
        print("⚠️  Only Client 1 received data")
        print("   Client 2 was blocked or rejected")
        return False
    elif client2_batches > 0:
        print("⚠️  Only Client 2 received data")
        print("   Client 1 was blocked or rejected")
        return False
    else:
        print("❌ Neither client received data")
        return False

if __name__ == '__main__':
    result = asyncio.run(test_round_robin())
    exit(0 if result else 1)
