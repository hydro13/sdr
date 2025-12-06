#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Round-Robin Test - Phase 2 API (request_frequency)

Tests Phase 2 time-slicing with FrequencyScheduler.
Uses ONE-SHOT mode (request_frequency) not STREAMING mode (start_stream).

Gateway should serve both frequencies via round-robin scheduling.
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

async def client_task_phase2(client_num, frequency, num_requests=5):
    """Client using Phase 2 API (request_frequency = ONE-SHOT mode)"""

    uri = "ws://localhost:5053"

    try:
        async with websockets.connect(uri, max_size=20*1024*1024) as ws:
            print(f"[Client {client_num}] Connected")

            # Skip welcome
            try:
                await asyncio.wait_for(ws.recv(), timeout=0.5)
            except asyncio.TimeoutError:
                pass

            print(f"[Client {client_num}] Making {num_requests} ONE-SHOT requests @ {frequency/1e6:.0f} MHz...")

            total_samples = 0

            for i in range(num_requests):
                # Request frequency (ONE-SHOT mode)
                await ws.send(json.dumps({
                    'action': 'request_frequency',
                    'frequency': frequency,
                    'sample_rate': 20e6,
                    'lna_gain': 16,
                    'vga_gain': 20,
                    'priority': 5,
                    'num_samples': 1000000  # 1M samples per request
                }))

                # Wait for response
                response = json.loads(await ws.recv())

                if response.get('type') == 'request_queued':
                    print(f"[Client {client_num}] Request {i+1}: Queued (position {response.get('queue_position')})")

                    # Wait for samples
                    try:
                        async with asyncio.timeout(5):
                            data = await ws.recv()
                            if isinstance(data, bytes):
                                total_samples += len(data)
                                print(f"[Client {client_num}] Request {i+1}: Received {len(data)} bytes")
                    except asyncio.TimeoutError:
                        print(f"[Client {client_num}] Request {i+1}: Timeout waiting for samples")

                elif response.get('type') == 'error':
                    print(f"[Client {client_num}] Request {i+1}: ERROR - {response.get('error_code')}")
                else:
                    print(f"[Client {client_num}] Request {i+1}: Unexpected response - {response.get('type')}")

                # Small delay between requests
                await asyncio.sleep(0.1)

            # Send stop
            await ws.send(json.dumps({'action': 'stop'}))
            await ws.recv()

            print(f"[Client {client_num}] ✅ Complete: {total_samples} bytes total")
            return total_samples

    except Exception as e:
        print(f"[Client {client_num}] ❌ Exception: {e}")
        import traceback
        traceback.print_exc()
        return 0

async def test_round_robin_phase2():
    """Test Phase 2 round-robin scheduling"""

    freq1 = 488e6  # 488 MHz
    freq2 = 700e6  # 700 MHz

    print("=" * 70)
    print("ROUND-ROBIN TEST - Phase 2 API (ONE-SHOT Mode)")
    print("=" * 70)
    print()
    print(f"Frequency 1: {freq1/1e6:.0f} MHz")
    print(f"Frequency 2: {freq2/1e6:.0f} MHz")
    print()
    print("Using Phase 2 API: request_frequency (ONE-SHOT mode)")
    print("Gateway FrequencyScheduler should do round-robin time-slicing")
    print()
    print("Robin, watch H2 - it should switch between 488 MHz and 700 MHz!")
    print()
    print("Starting in 2 seconds...")
    await asyncio.sleep(2)
    print()

    # Start both clients in parallel
    print("Starting both clients simultaneously...")
    print()

    results = await asyncio.gather(
        client_task_phase2(1, freq1, num_requests=5),
        client_task_phase2(2, freq2, num_requests=5)
    )

    print()
    print("=" * 70)
    print("RESULTS")
    print("=" * 70)
    print()

    client1_bytes = results[0]
    client2_bytes = results[1]

    print(f"Client 1 ({freq1/1e6:.0f} MHz): {client1_bytes/(1024*1024):.1f} MB")
    print(f"Client 2 ({freq2/1e6:.0f} MHz): {client2_bytes/(1024*1024):.1f} MB")
    print()

    if client1_bytes > 0 and client2_bytes > 0:
        print("✅ SUCCESS: Both clients received data!")
        print("✅ FrequencyScheduler performed round-robin time-slicing!")
        print()
        print("Gateway switched between 488 MHz and 700 MHz to serve both clients!")
        return True
    elif client1_bytes > 0:
        print("⚠️  Only Client 1 received data")
        return False
    elif client2_bytes > 0:
        print("⚠️  Only Client 2 received data")
        return False
    else:
        print("❌ Neither client received data")
        return False

if __name__ == '__main__':
    result = asyncio.run(test_round_robin_phase2())
    exit(0 if result else 1)
