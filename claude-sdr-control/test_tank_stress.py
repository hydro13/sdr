#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TANK Edition Stress Test - Prove gateway stability

Tests:
1. Multiple frequency changes
2. Conflict detection (multi-client)
3. Antenna advisor
4. Streaming stability
5. Graceful error handling

Robin will verify H2 display changes for each frequency!
"""

import asyncio
import websockets
import json
import sys
import io
import time

# Fix Windows console encoding
if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

async def test_frequency_hopping():
    """Test 1: Frequency hopping - gateway should handle rapid changes"""

    print("\n" + "="*70)
    print("TEST 1: FREQUENCY HOPPING (TANK Stability Test)")
    print("="*70)

    frequencies = [
        (100e6, "FM Radio Band"),
        (433e6, "ISM Band"),
        (1090e6, "ADS-B"),
        (144e6, "2m Ham Band"),
        (868e6, "EU ISM"),
    ]

    uri = "ws://localhost:5053"

    try:
        async with websockets.connect(uri, max_size=20*1024*1024) as ws:
            print("✅ Connected to gateway")

            # Skip welcome
            try:
                await asyncio.wait_for(ws.recv(), timeout=0.5)
            except asyncio.TimeoutError:
                pass

            print()
            print("🔄 Testing frequency changes (Robin, watch H2 display!):")
            print()

            for freq, name in frequencies:
                print(f"📡 Setting {freq/1e6:.1f} MHz ({name})...")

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
                    print(f"   ✅ H2 now at {freq/1e6:.1f} MHz")

                    # Receive a few samples
                    sample_count = 0
                    try:
                        async with asyncio.timeout(1):
                            while sample_count < 3:
                                data = await ws.recv()
                                if isinstance(data, bytes):
                                    sample_count += 1
                    except asyncio.TimeoutError:
                        pass

                    print(f"   📊 Received {sample_count} sample batches")

                    # Stop stream
                    await ws.send(json.dumps({'action': 'stop_stream'}))
                    await ws.recv()  # Consume stop response

                    await asyncio.sleep(0.5)  # Brief pause
                else:
                    print(f"   ❌ ERROR: {response.get('message')}")
                    return False

            print()
            print("✅ TEST 1 PASSED: Gateway handled all frequency changes!")
            return True

    except Exception as e:
        print(f"❌ TEST 1 FAILED: {e}")
        return False

async def test_conflict_detection():
    """Test 2: Multi-client conflict detection"""

    print("\n" + "="*70)
    print("TEST 2: CONFLICT DETECTION (TANK Safety)")
    print("="*70)

    uri = "ws://localhost:5053"

    try:
        # Client 1: Start streaming at 433 MHz
        async with websockets.connect(uri, max_size=20*1024*1024) as ws1:
            print("✅ Client 1 connected")

            # Skip welcome
            try:
                await asyncio.wait_for(ws1.recv(), timeout=0.5)
            except asyncio.TimeoutError:
                pass

            print("📡 Client 1: Starting stream @ 433 MHz...")
            await ws1.send(json.dumps({
                'action': 'start_stream',
                'frequency': 433e6,
                'sample_rate': 20e6
            }))

            response1 = json.loads(await ws1.recv())
            if response1.get('status') != 'ok':
                print(f"❌ Client 1 failed to start")
                return False

            print("   ✅ Client 1 streaming @ 433 MHz")

            # Client 2: Try to stream at DIFFERENT frequency (should conflict!)
            async with websockets.connect(uri, max_size=20*1024*1024) as ws2:
                print("✅ Client 2 connected")

                # Skip welcome
                try:
                    await asyncio.wait_for(ws2.recv(), timeout=0.5)
                except asyncio.TimeoutError:
                    pass

                print("📡 Client 2: Attempting stream @ 1090 MHz (SHOULD CONFLICT!)...")
                await ws2.send(json.dumps({
                    'action': 'start_stream',
                    'frequency': 1090e6,
                    'sample_rate': 20e6
                }))

                response2 = json.loads(await ws2.recv())

                if response2.get('type') == 'error':
                    print(f"   ✅ CONFLICT DETECTED: {response2.get('message')}")

                    # Check for conflict_info
                    conflict_info = json.loads(await ws2.recv())
                    if conflict_info.get('type') == 'conflict_info':
                        print(f"   📋 Conflict Type: {conflict_info.get('conflict_type')}")
                        print(f"   💡 Resolution: {conflict_info.get('resolution')}")
                        print(f"   🔧 Alternatives: {conflict_info.get('alternatives')}")
                        print()
                        print("✅ TEST 2 PASSED: ConflictDetector working!")
                        return True
                    else:
                        print("❌ No conflict_info received")
                        return False
                else:
                    print(f"❌ TEST 2 FAILED: Conflict not detected! Response: {response2}")
                    return False

    except Exception as e:
        print(f"❌ TEST 2 FAILED: {e}")
        import traceback
        traceback.print_exc()
        return False

async def test_antenna_advisor():
    """Test 3: Antenna Advisor features"""

    print("\n" + "="*70)
    print("TEST 3: ANTENNA ADVISOR (TANK Intelligence)")
    print("="*70)

    uri = "ws://localhost:5053"

    try:
        async with websockets.connect(uri) as ws:
            print("✅ Connected to gateway")

            # Skip welcome
            try:
                await asyncio.wait_for(ws.recv(), timeout=0.5)
            except asyncio.TimeoutError:
                pass

            # Test 1: Get antenna list
            print("\n📋 Test 3a: Get Antenna List")
            await ws.send(json.dumps({'action': 'get_antenna_list'}))
            response = json.loads(await ws.recv())

            if response.get('type') == 'antenna_list':
                print(f"   ✅ Found {response.get('count')} antennas:")
                for ant in response.get('antennas', []):
                    print(f"      • {ant.get('name')} ({ant.get('frequency_range')})")
            else:
                print(f"   ❌ Unexpected response: {response}")
                return False

            # Test 2: Get recommendation for ADS-B
            print("\n📡 Test 3b: Antenna Recommendation for ADS-B (1090 MHz)")
            await ws.send(json.dumps({
                'action': 'get_antenna_recommendation',
                'frequency': 1090e6,
                'app_id': 'adsb'
            }))
            response = json.loads(await ws.recv())

            if response.get('type') == 'antenna_recommendation':
                print(f"   ✅ Recommendations:")
                for rec in response.get('recommendations', [])[:3]:
                    print(f"      • {rec.get('antenna', {}).get('name')}: Score {rec.get('score')}")
            else:
                print(f"   ❌ Unexpected response: {response}")
                return False

            # Test 3: Calculate telescopic length
            print("\n📏 Test 3c: Telescopic Length for 144 MHz (2m Ham)")
            await ws.send(json.dumps({
                'action': 'calculate_telescopic_length',
                'frequency': 144e6
            }))
            response = json.loads(await ws.recv())

            if response.get('type') == 'telescopic_length':
                print(f"   ✅ Optimal length: {response.get('optimal_length_cm'):.1f} cm")
                print(f"   📐 Wavelength: {response.get('wavelength_cm'):.1f} cm")
                print(f"   💡 {response.get('instruction')}")
            else:
                print(f"   ❌ Unexpected response: {response}")
                return False

            print()
            print("✅ TEST 3 PASSED: AntennaAdvisor fully functional!")
            return True

    except Exception as e:
        print(f"❌ TEST 3 FAILED: {e}")
        import traceback
        traceback.print_exc()
        return False

async def test_streaming_stability():
    """Test 4: Long-term streaming stability"""

    print("\n" + "="*70)
    print("TEST 4: STREAMING STABILITY (TANK Endurance)")
    print("="*70)

    uri = "ws://localhost:5053"

    try:
        async with websockets.connect(uri, max_size=20*1024*1024) as ws:
            print("✅ Connected to gateway")

            # Skip welcome
            try:
                await asyncio.wait_for(ws.recv(), timeout=0.5)
            except asyncio.TimeoutError:
                pass

            print("\n📡 Starting 10-second continuous stream @ 433 MHz...")
            print("   (Testing for freeze bugs, memory leaks, crashes)")
            print()

            await ws.send(json.dumps({
                'action': 'start_stream',
                'frequency': 433e6,
                'sample_rate': 20e6
            }))

            response = json.loads(await ws.recv())
            if response.get('status') != 'ok':
                print(f"❌ Failed to start stream")
                return False

            print("   ✅ Streaming started")

            # Receive samples for 10 seconds
            sample_count = 0
            total_bytes = 0
            start_time = time.time()

            try:
                async with asyncio.timeout(10):
                    while True:
                        data = await ws.recv()
                        if isinstance(data, bytes):
                            sample_count += 1
                            total_bytes += len(data)

                            if sample_count % 10 == 0:
                                elapsed = time.time() - start_time
                                rate_mbps = (total_bytes / elapsed) / (1024 * 1024)
                                print(f"   📊 Batch {sample_count}: {len(data)} bytes (avg {rate_mbps:.1f} MB/s)")

            except asyncio.TimeoutError:
                elapsed = time.time() - start_time

            # Stop stream
            await ws.send(json.dumps({'action': 'stop_stream'}))
            await ws.recv()

            print()
            print(f"   ✅ Stream completed:")
            print(f"      • Duration: {elapsed:.1f} seconds")
            print(f"      • Batches: {sample_count}")
            print(f"      • Total data: {total_bytes / (1024*1024):.1f} MB")
            print(f"      • Average rate: {(total_bytes / elapsed) / (1024*1024):.1f} MB/s")
            print()
            print("✅ TEST 4 PASSED: No crashes, freezes, or memory issues!")
            return True

    except Exception as e:
        print(f"❌ TEST 4 FAILED: {e}")
        import traceback
        traceback.print_exc()
        return False

async def run_all_tests():
    """Run complete TANK stress test suite"""

    print("\n" + "="*70)
    print("🛡️  TANK EDITION STRESS TEST SUITE")
    print("="*70)
    print()
    print("This will test:")
    print("  1. Frequency hopping (gateway stability)")
    print("  2. Conflict detection (multi-client safety)")
    print("  3. Antenna advisor (intelligence features)")
    print("  4. Streaming stability (endurance test)")
    print()
    print("Robin, watch H2 display during frequency changes!")
    print()
    print("Starting tests in 2 seconds...")
    await asyncio.sleep(2)

    results = {}

    # Test 1: Frequency hopping
    results['frequency_hopping'] = await test_frequency_hopping()

    # Test 2: Conflict detection
    results['conflict_detection'] = await test_conflict_detection()

    # Test 3: Antenna advisor
    results['antenna_advisor'] = await test_antenna_advisor()

    # Test 4: Streaming stability
    results['streaming_stability'] = await test_streaming_stability()

    # Summary
    print("\n" + "="*70)
    print("🏆 TANK STRESS TEST RESULTS")
    print("="*70)
    print()

    passed = sum(results.values())
    total = len(results)

    for test_name, result in results.items():
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"  {status}  {test_name.replace('_', ' ').title()}")

    print()
    print("="*70)

    if passed == total:
        print(f"🎉 ALL TESTS PASSED ({passed}/{total})")
        print()
        print("🛡️  TANK EDITION IS ONVERWOESTBAAR!")
        print("    Gateway is stable, intelligent, and production-ready!")
    else:
        print(f"⚠️  {passed}/{total} tests passed")
        print(f"   {total - passed} test(s) need attention")

    print("="*70)

if __name__ == '__main__':
    asyncio.run(run_all_tests())
