#!/usr/bin/env python3
"""
Direct Gateway Test - 1000 MHz, 60 seconds
Tests if gateway can stream continuously without Looking Glass app
"""
import asyncio
import websockets
import json
import time
from datetime import datetime

async def test_gateway_streaming():
    """Test gateway streaming for 60 seconds at 1000 MHz"""

    gateway_url = "ws://localhost:5053"
    frequency = 1000e6  # 1000 MHz
    sample_rate = 2e6   # 2 MSPS

    print(f"[{datetime.now().strftime('%H:%M:%S')}] Connecting to gateway @ {gateway_url}")

    try:
        async with websockets.connect(gateway_url, max_size=50*1024*1024) as ws:
            print(f"[{datetime.now().strftime('%H:%M:%S')}] Connected!")

            # Skip welcome message
            welcome = await ws.recv()
            if isinstance(welcome, str):
                welcome_data = json.loads(welcome)
                print(f"[{datetime.now().strftime('%H:%M:%S')}] Welcome: {welcome_data.get('message')}")

            # Send start_stream command
            start_cmd = {
                'action': 'start_stream',
                'frequency': int(frequency),
                'sample_rate': int(sample_rate),
                'lna_gain': 32,
                'vga_gain': 40
            }

            print(f"[{datetime.now().strftime('%H:%M:%S')}] Sending start_stream: {frequency/1e6:.1f} MHz, {sample_rate/1e6:.1f} MSPS")
            await ws.send(json.dumps(start_cmd))

            # Get status response
            status_msg = await ws.recv()
            if isinstance(status_msg, str):
                status_data = json.loads(status_msg)
                print(f"[{datetime.now().strftime('%H:%M:%S')}] Status: {status_data.get('message')}")

            # Receive samples for 60 seconds
            start_time = time.time()
            sample_count = 0
            last_report = start_time

            print(f"[{datetime.now().strftime('%H:%M:%S')}] Starting 60-second test...")

            while time.time() - start_time < 60:
                message = await ws.recv()

                if isinstance(message, bytes):
                    sample_count += 1
                    elapsed = time.time() - start_time

                    # Report every 5 seconds
                    if time.time() - last_report >= 5:
                        print(f"[{datetime.now().strftime('%H:%M:%S')}] {elapsed:.1f}s - Received {sample_count} sample batches ({len(message)} bytes)")
                        last_report = time.time()

                elif isinstance(message, str):
                    data = json.loads(message)
                    print(f"[{datetime.now().strftime('%H:%M:%S')}] JSON message: {data}")

            # Test complete
            elapsed = time.time() - start_time
            print(f"\n[{datetime.now().strftime('%H:%M:%S')}] ✅ TEST COMPLETE!")
            print(f"  Duration: {elapsed:.1f} seconds")
            print(f"  Total sample batches: {sample_count}")
            print(f"  Average: {sample_count/elapsed:.2f} batches/sec")

            # Stop streaming
            print(f"[{datetime.now().strftime('%H:%M:%S')}] Sending stop_stream...")
            await ws.send(json.dumps({'action': 'stop_stream'}))

            stop_msg = await ws.recv()
            if isinstance(stop_msg, str):
                stop_data = json.loads(stop_msg)
                print(f"[{datetime.now().strftime('%H:%M:%S')}] {stop_data.get('message')}")

    except Exception as e:
        print(f"\n[{datetime.now().strftime('%H:%M:%S')}] ❌ ERROR: {type(e).__name__}: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    print("=" * 70)
    print("GATEWAY DIRECT TEST - 1000 MHz, 60 seconds")
    print("=" * 70)
    asyncio.run(test_gateway_streaming())
