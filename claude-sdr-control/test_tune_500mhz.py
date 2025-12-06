"""
Quick test: Try to tune to 500 MHz to check if H2 responds
"""
import asyncio
import websockets
import json
import time

async def test_500mhz():
    uri = "ws://localhost:5053"

    print("Testing 500 MHz tune...")
    print("(This will timeout if H2 is frozen)")
    print()

    try:
        async with websockets.connect(uri, max_size=20*1024*1024, open_timeout=5) as ws:
            print("[1] Connected to gateway")

            # Skip welcome
            welcome = await ws.recv()
            print("[2] Gateway ready")

            # Request 500 MHz
            command = {
                'action': 'request_frequency',
                'frequency': 500e6,  # 500 MHz
                'sample_rate': 2e6,
                'lna_gain': 32,
                'vga_gain': 40
            }

            print("[3] Requesting 500 MHz...")
            await ws.send(json.dumps(command))

            # Wait for response (with timeout)
            status_msg = await asyncio.wait_for(ws.recv(), timeout=5.0)
            if isinstance(status_msg, str):
                status = json.loads(status_msg)
                print(f"[4] Response: {status.get('message', 'ok')}")
                print()
                print("[SUCCESS] H2 is responding! Check display for 500 MHz")

    except asyncio.TimeoutError:
        print()
        print("[FROZEN] H2 did not respond within 5 seconds")
        print("Action needed: Restart gateway (kill PID and restart)")
    except Exception as e:
        print()
        print(f"[ERROR] {type(e).__name__}: {e}")

if __name__ == '__main__':
    asyncio.run(test_500mhz())
