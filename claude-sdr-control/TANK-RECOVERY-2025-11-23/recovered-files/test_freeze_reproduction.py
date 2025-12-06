"""
Test to reproduce HackRF freeze bug

This test simulates Looking Glass behavior:
- Connect to gateway
- Request samples repeatedly (5 times)
- Watch for freeze after 2-3 cycles

Expected behavior (BUG): Freeze after 2-3 sample requests
"""
import asyncio
import websockets
import json
import time
from datetime import datetime

async def test_freeze():
    uri = "ws://localhost:5053"

    print("=" * 70)
    print("FREEZE REPRODUCTION TEST")
    print("=" * 70)
    print()
    print("This test will request samples 5 times in rapid succession.")
    print("Expected: Gateway freezes after 2-3 requests (known bug)")
    print()

    try:
        # Connect with large max_size for IQ samples
        async with websockets.connect(uri, max_size=20*1024*1024, open_timeout=10) as ws:
            print(f"[{datetime.now().strftime('%H:%M:%S.%f')[:-3]}] Connected to gateway")

            # Skip welcome message
            welcome = await ws.recv()
            if isinstance(welcome, str):
                welcome_data = json.loads(welcome)
                print(f"[{datetime.now().strftime('%H:%M:%S.%f')[:-3]}] Gateway ready")

            # Simulate Looking Glass: Repeated sample requests
            for cycle in range(1, 6):  # 5 cycles
                print()
                print(f"{'='*70}")
                print(f"CYCLE {cycle}/5")
                print(f"{'='*70}")

                # Request samples (400 MHz - safe frequency)
                command = {
                    'action': 'request_frequency',
                    'frequency': 400e6,  # 400 MHz
                    'sample_rate': 2e6,   # 2 MSPS
                    'lna_gain': 32,
                    'vga_gain': 40
                }

                start_time = time.time()
                print(f"[{datetime.now().strftime('%H:%M:%S.%f')[:-3]}] Requesting samples...")
                await ws.send(json.dumps(command))

                # Get status response
                try:
                    status_msg = await asyncio.wait_for(ws.recv(), timeout=5.0)
                    if isinstance(status_msg, str):
                        status = json.loads(status_msg)
                        print(f"[{datetime.now().strftime('%H:%M:%S.%f')[:-3]}] Status: {status.get('message', 'ok')}")
                except asyncio.TimeoutError:
                    print(f"[{datetime.now().strftime('%H:%M:%S.%f')[:-3]}] [ERROR] TIMEOUT waiting for status!")
                    print()
                    print("[!] FREEZE DETECTED! Gateway did not respond within 5 seconds.")
                    print(f"   Froze after {cycle-1} successful cycles")
                    return

                # Get sample data
                try:
                    samples_msg = await asyncio.wait_for(ws.recv(), timeout=5.0)
                    if isinstance(samples_msg, bytes):
                        elapsed = time.time() - start_time
                        print(f"[{datetime.now().strftime('%H:%M:%S.%f')[:-3]}] [OK] Received {len(samples_msg)} bytes in {elapsed:.3f}s")
                    else:
                        print(f"[{datetime.now().strftime('%H:%M:%S.%f')[:-3]}] Unexpected message type: {type(samples_msg)}")
                except asyncio.TimeoutError:
                    print(f"[{datetime.now().strftime('%H:%M:%S.%f')[:-3]}] [ERROR] TIMEOUT waiting for samples!")
                    print()
                    print("[!] FREEZE DETECTED! Gateway did not send samples within 5 seconds.")
                    print(f"   Froze after {cycle-1} successful cycles")
                    return

                # Small delay before next cycle (simulate Looking Glass timing)
                await asyncio.sleep(0.5)

            print()
            print("=" * 70)
            print("[SUCCESS] TEST PASSED! All 5 cycles completed without freeze.")
            print("          (This means the bug is NOT present or has been fixed)")
            print("=" * 70)

    except websockets.exceptions.ConnectionClosed as e:
        print()
        print(f"[ERROR] Connection closed: {e}")
        print("        Gateway may have crashed or frozen")
    except Exception as e:
        print()
        print(f"[ERROR] {type(e).__name__}: {e}")
        import traceback
        traceback.print_exc()

if __name__ == '__main__':
    print()
    print("Starting freeze reproduction test in 2 seconds...")
    print("(Make sure gateway is running on port 5053)")
    print()
    time.sleep(2)

    asyncio.run(test_freeze())
