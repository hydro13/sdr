"""
Test Streaming Mode - Continuous Sample Reception

This test verifies that streaming mode eliminates the HackRF freeze bug:
- Connect ONCE to gateway
- Start streaming
- Receive 10 continuous batches
- No reconnects, no freeze
"""
import asyncio
import websockets
import json
import time
from datetime import datetime

async def test_streaming():
    uri = "ws://localhost:5053"

    print("=" * 70)
    print("STREAMING MODE TEST")
    print("=" * 70)
    print()
    print("This test will receive 10 continuous sample batches via streaming.")
    print("Expected: No freeze, persistent connection, ~1 batch/second")
    print()

    try:
        # Connect ONCE (persistent connection)
        async with websockets.connect(uri, max_size=50*1024*1024) as ws:
            print(f"[{datetime.now().strftime('%H:%M:%S.%f')[:-3]}] Connected to gateway")

            # Skip welcome message
            welcome = await ws.recv()
            if isinstance(welcome, str):
                welcome_data = json.loads(welcome)
                print(f"[{datetime.now().strftime('%H:%M:%S.%f')[:-3]}] Gateway ready (Phase {welcome_data.get('phase')})")

            # Send START_STREAM command (NEW!)
            command = {
                'action': 'start_stream',
                'frequency': 400e6,  # 400 MHz
                'sample_rate': 2e6,   # 2 MSPS
                'lna_gain': 32,
                'vga_gain': 40
            }

            print()
            print(f"[{datetime.now().strftime('%H:%M:%S.%f')[:-3]}] Sending start_stream command...")
            await ws.send(json.dumps(command))

            # Receive stream config
            stream_config = await ws.recv()
            if isinstance(stream_config, str):
                config_data = json.loads(stream_config)
                print(f"[{datetime.now().strftime('%H:%M:%S.%f')[:-3]}] Stream config: {config_data.get('frequency', 0)/1e6:.3f} MHz")

            # Receive status confirmation
            status_msg = await ws.recv()
            if isinstance(status_msg, str):
                status = json.loads(status_msg)
                print(f"[{datetime.now().strftime('%H:%M:%S.%f')[:-3]}] Status: {status.get('message', 'ok')}")
                print(f"                   Mode: {status.get('mode', 'unknown')}")
                print(f"                   Subscribers: {status.get('subscribers', 0)}")

            print()
            print("=" * 70)
            print("RECEIVING CONTINUOUS STREAM (10 batches)")
            print("=" * 70)
            print()

            # CONTINUOUS RECEIVE LOOP (NEW!)
            batches = []
            start_time = time.time()

            for i in range(10):
                try:
                    batch_start = time.time()

                    # Receive sample batch (with timeout for safety)
                    message = await asyncio.wait_for(ws.recv(), timeout=5.0)

                    if isinstance(message, bytes):
                        batch_time = time.time() - batch_start
                        batches.append({
                            'batch': i + 1,
                            'bytes': len(message),
                            'time': batch_time
                        })
                        print(f"[{datetime.now().strftime('%H:%M:%S.%f')[:-3]}] Batch {i+1}/10: {len(message):,} bytes in {batch_time:.3f}s")
                    elif isinstance(message, str):
                        # Could be config update or other message
                        data = json.loads(message)
                        print(f"[{datetime.now().strftime('%H:%M:%S.%f')[:-3]}] Message: {data.get('type', 'unknown')}")
                    else:
                        print(f"[{datetime.now().strftime('%H:%M:%S.%f')[:-3]}] Unexpected message type: {type(message)}")

                except asyncio.TimeoutError:
                    print(f"[{datetime.now().strftime('%H:%M:%S.%f')[:-3]}] [ERROR] Timeout waiting for batch {i+1}")
                    print()
                    print("[!] STREAM STALLED - No data received within 5 seconds")
                    break

            total_time = time.time() - start_time

            # Send STOP_STREAM command
            print()
            print(f"[{datetime.now().strftime('%H:%M:%S.%f')[:-3]}] Sending stop_stream command...")
            await ws.send(json.dumps({'action': 'stop_stream'}))

            # Receive stop confirmation
            stop_msg = await ws.recv()
            if isinstance(stop_msg, str):
                stop_data = json.loads(stop_msg)
                print(f"[{datetime.now().strftime('%H:%M:%S.%f')[:-3]}] {stop_data.get('message', 'Stopped')}")

            # Results summary
            print()
            print("=" * 70)
            if len(batches) == 10:
                print("[SUCCESS] STREAMING MODE TEST PASSED!")
                print()
                print(f"Total batches: {len(batches)}/10")
                print(f"Total time: {total_time:.2f}s")
                print(f"Average batch time: {sum(b['time'] for b in batches)/len(batches):.3f}s")
                print(f"Total data: {sum(b['bytes'] for b in batches)/1024/1024:.1f} MB")
                print()
                print("Key achievements:")
                print("  - No reconnects required (persistent connection)")
                print("  - No HackRF freeze (continuous RX mode)")
                print("  - Steady data flow")
            else:
                print(f"[PARTIAL] Received {len(batches)}/10 batches")
                print(f"          Stream may have stalled or encountered errors")
            print("=" * 70)

    except websockets.exceptions.ConnectionClosed as e:
        print()
        print(f"[ERROR] Connection closed: {e}")
        print("        Gateway may have crashed")
    except Exception as e:
        print()
        print(f"[ERROR] {type(e).__name__}: {e}")
        import traceback
        traceback.print_exc()

if __name__ == '__main__':
    print()
    print("Starting streaming mode test in 2 seconds...")
    print("(Make sure gateway is running on port 5053)")
    print()
    time.sleep(2)

    asyncio.run(test_streaming())
