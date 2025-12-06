#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Dual Frequency Test - Can Gateway Combine 488 MHz + 700 MHz?

Tests if gateway can serve two different frequencies simultaneously.
Gateway ConflictDetector should analyze if they can be combined.

488 MHz and 700 MHz are 212 MHz apart - too far for wideband (20 MHz).
Gateway should detect conflict and suggest alternatives.
"""

import asyncio
import websockets
import json
import sys
import io

# Fix Windows encoding
if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

async def test_dual_frequency():
    """Test two frequencies: 488 MHz + 700 MHz"""

    freq1 = 488e6  # 488 MHz
    freq2 = 700e6  # 700 MHz

    uri = "ws://localhost:5053"

    print("=" * 70)
    print("DUAL FREQUENCY TEST - ConflictDetector Analysis")
    print("=" * 70)
    print()
    print(f"Frequency 1: {freq1/1e6:.0f} MHz")
    print(f"Frequency 2: {freq2/1e6:.0f} MHz")
    print(f"Separation: {abs(freq2-freq1)/1e6:.0f} MHz")
    print()
    print("Gateway wideband capture = 20 MHz")
    print("These frequencies are 212 MHz apart - TOO FAR for single capture!")
    print()
    print("ConflictDetector should analyze and suggest alternatives...")
    print()

    try:
        # Client 1: Start streaming at 488 MHz
        async with websockets.connect(uri, max_size=20*1024*1024) as ws1:
            print("[1] Client 1 connected")

            # Skip welcome
            try:
                await asyncio.wait_for(ws1.recv(), timeout=0.5)
            except asyncio.TimeoutError:
                pass

            print(f"[2] Client 1: Requesting stream @ {freq1/1e6:.0f} MHz...")
            await ws1.send(json.dumps({
                'action': 'start_stream',
                'frequency': freq1,
                'sample_rate': 20e6,
                'lna_gain': 16,
                'vga_gain': 20
            }))

            response1 = json.loads(await ws1.recv())

            if response1.get('status') == 'ok':
                print(f"    ✅ Client 1 streaming @ {freq1/1e6:.0f} MHz")
                print()

                # Receive a few samples to confirm
                sample_count = 0
                try:
                    async with asyncio.timeout(2):
                        while sample_count < 3:
                            data = await ws1.recv()
                            if isinstance(data, bytes):
                                sample_count += 1
                except asyncio.TimeoutError:
                    pass

                print(f"    📊 Client 1 received {sample_count} sample batches")
                print()

                # Client 2: Try to stream at 700 MHz (should conflict!)
                async with websockets.connect(uri, max_size=20*1024*1024) as ws2:
                    print("[3] Client 2 connected")

                    # Skip welcome
                    try:
                        await asyncio.wait_for(ws2.recv(), timeout=0.5)
                    except asyncio.TimeoutError:
                        pass

                    print(f"[4] Client 2: Requesting stream @ {freq2/1e6:.0f} MHz...")
                    print(f"    (This should CONFLICT - 212 MHz separation!)")
                    print()

                    await ws2.send(json.dumps({
                        'action': 'start_stream',
                        'frequency': freq2,
                        'sample_rate': 20e6,
                        'lna_gain': 16,
                        'vga_gain': 20
                    }))

                    response2 = json.loads(await ws2.recv())

                    if response2.get('type') == 'error':
                        print(f"    ✅ CONFLICT DETECTED!")
                        print(f"    Error: {response2.get('error_code')}")
                        print(f"    Message: {response2.get('message')}")
                        print()

                        # Check for conflict_info
                        try:
                            async with asyncio.timeout(1):
                                conflict_info = json.loads(await ws2.recv())

                                if conflict_info.get('type') == 'conflict_info':
                                    print(f"    📋 ConflictDetector Analysis:")
                                    print(f"       Conflict Type: {conflict_info.get('conflict_type')}")
                                    print(f"       Resolution: {conflict_info.get('resolution')}")
                                    print()
                                    print(f"    💡 Suggested Alternatives:")
                                    for alt in conflict_info.get('alternatives', []):
                                        print(f"       • {alt.get('type')}: {alt.get('description')}")
                                    print()

                                    print("=" * 70)
                                    print("SUCCESS: ConflictDetector Working Correctly!")
                                    print("=" * 70)
                                    print()
                                    print("Gateway CANNOT combine 488 MHz + 700 MHz (too far apart)")
                                    print("ConflictDetector correctly rejected the request")
                                    print()
                                    return True
                        except asyncio.TimeoutError:
                            print("    ⚠️  No conflict_info received")

                    elif response2.get('status') == 'ok':
                        print(f"    ⚠️  Client 2 was ACCEPTED @ {freq2/1e6:.0f} MHz")
                        print(f"    This means gateway changed frequency (rejected Client 1)")
                        print()

                        # Check if Client 1 is still receiving
                        print("    Checking if Client 1 is still streaming...")
                        try:
                            async with asyncio.timeout(2):
                                data = await ws1.recv()
                                if isinstance(data, bytes):
                                    print(f"    ✅ Client 1 still receiving samples")
                                else:
                                    msg = json.loads(data)
                                    print(f"    📨 Client 1 got message: {msg}")
                        except asyncio.TimeoutError:
                            print(f"    ❌ Client 1 stopped receiving (frequency changed)")

                        print()
                        return False

                # Stop Client 1
                await ws1.send(json.dumps({'action': 'stop_stream'}))

            else:
                print(f"    ❌ Client 1 failed: {response1}")
                return False

    except Exception as e:
        print(f"\n❌ ERROR: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == '__main__':
    result = asyncio.run(test_dual_frequency())
    exit(0 if result else 1)
