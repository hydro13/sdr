#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Test Gateway: Start streaming @ 1000 MHz

This test verifies that the gateway ACTUALLY configures H2 to 1000 MHz.
Robin will verify on H2 screen that frequency changes!
"""

import asyncio
import websockets
import json
import sys
import io

# Fix Windows console encoding for emojis
if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

async def test_stream_1000mhz():
    """Start streaming at 1000 MHz"""

    uri = "ws://localhost:5053"

    print("\n" + "=" * 60)
    print("TEST: HackRF H2 @ 1000 MHz - STREAMING MODE")
    print("=" * 60)
    print()

    try:
        async with websockets.connect(uri, max_size=20*1024*1024) as ws:
            print(f"✅ Connected to gateway: {uri}")

            # Skip welcome message if any
            try:
                welcome = await asyncio.wait_for(ws.recv(), timeout=0.5)
                if isinstance(welcome, str):
                    welcome_data = json.loads(welcome)
                    print(f"   Gateway: {welcome_data.get('message', 'connected')}")
            except asyncio.TimeoutError:
                pass  # No welcome message

            print()

            # Send start_stream command with 1000 MHz
            command = {
                'action': 'start_stream',
                'frequency': 1000e6,  # 1000 MHz = 1 GHz
                'sample_rate': 20e6,  # 20 MSPS
                'lna_gain': 16,
                'vga_gain': 20
            }

            print(f"📡 Sending start_stream command:")
            print(f"   Frequency: 1000 MHz")
            print(f"   Sample rate: 20 MSPS")
            print(f"   LNA gain: 16 dB")
            print(f"   VGA gain: 20 dB")
            print()

            await ws.send(json.dumps(command))

            # Wait for response
            print("⏳ Waiting for gateway response...")
            response_raw = await ws.recv()
            response = json.loads(response_raw)

            print()
            print("📥 Gateway response:")
            print(json.dumps(response, indent=2))
            print()

            if response.get('type') == 'status' and response.get('status') == 'ok':
                print("✅ SUCCESS: Gateway accepted start_stream command")
                print()
                print(f"🎯 H2 should now show: 1000.000 MHz on display")
                print()
                print("Robin, check H2 scherm - staat hij op 1000 MHz? 👀")
                print()

                # Wait for a few samples
                print("⏳ Waiting for 5 seconds to receive samples...")
                sample_count = 0

                try:
                    async with asyncio.timeout(5):
                        while True:
                            data = await ws.recv()

                            # Check if it's binary (samples) or JSON (status)
                            if isinstance(data, bytes):
                                sample_count += 1
                                if sample_count % 5 == 0:
                                    print(f"   📊 Received batch {sample_count}: {len(data)} bytes")
                            else:
                                msg = json.loads(data)
                                print(f"   📨 Message: {msg}")

                except asyncio.TimeoutError:
                    print()
                    print(f"✅ Received {sample_count} sample batches in 5 seconds")
                    print()

                    if sample_count > 0:
                        print("🎉 STREAMING WORKS! H2 is capturing and sending samples!")
                    else:
                        print("⚠️  No samples received - check gateway logs")

            elif response.get('type') == 'error':
                print(f"❌ ERROR: {response.get('error_code')}")
                print(f"   Message: {response.get('message')}")

            else:
                print(f"⚠️  Unexpected response type: {response.get('type')}")

            # Stop streaming
            print()
            print("🛑 Stopping stream...")
            await ws.send(json.dumps({'action': 'stop_stream'}))

            stop_response = await ws.recv()
            print(f"   {json.loads(stop_response)}")

    except ConnectionRefusedError:
        print("❌ ERROR: Cannot connect to gateway")
        print("   Is the gateway running on port 5053?")
    except Exception as e:
        print(f"❌ ERROR: {e}")
        import traceback
        traceback.print_exc()

    print()
    print("=" * 60)
    print("TEST COMPLETE")
    print("=" * 60)

if __name__ == '__main__':
    asyncio.run(test_stream_1000mhz())
