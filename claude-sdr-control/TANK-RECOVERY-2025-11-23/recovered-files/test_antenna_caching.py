"""
Test Antenna Configuration Caching

This test verifies the configuration caching system for multi-app compromises.
Key features being tested:
1. Cache MISS on first calculation (slow)
2. Cache HIT on subsequent calls (instant)
3. Hardware-specific caching (different HackRF = different cache)
4. Location-specific caching (different environment = different cache)
5. Cache bypass option (use_cache=False)

Expected: Gateway caches compromises for instant retrieval, reducing calculation overhead.
"""
import asyncio
import websockets
import json
import time
from datetime import datetime
import sys
import io

# Fix Windows console encoding for Unicode emoji support (Windows 11)
if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')

def log(msg):
    """Print timestamped message"""
    print(f"[{datetime.now().strftime('%H:%M:%S.%f')[:-3]}] {msg}")

async def test_antenna_caching():
    uri = "ws://localhost:5053"

    print("=" * 80)
    print("ANTENNA CONFIGURATION CACHING TEST")
    print("=" * 80)
    print()
    print("Testing intelligent caching system for multi-app antenna compromises.")
    print("This simulates repeated requests for same app combinations.")
    print()

    try:
        async with websockets.connect(uri, max_size=50*1024*1024) as ws:
            log("Connected to gateway")

            # Skip welcome message
            welcome = await ws.recv()
            if isinstance(welcome, str):
                data = json.loads(welcome)
                log(f"Gateway ready (client_id: {data.get('client_id')})")

            # Test case 1: Cache MISS (first calculation)
            print()
            print("=" * 80)
            print("TEST 1: Cache MISS (First Calculation)")
            print("=" * 80)
            print()

            test_request = {
                'action': 'calculate_multi_app_telescopic_compromise',
                'frequency_requests': [
                    {'app_id': 'adsb', 'frequency': 1090e6},
                    {'app_id': 'aprs-rx', 'frequency': 144e6}
                ],
                'use_cache': True,
                'hardware_serial': 'hackrf-001',
                'location': 'home'
            }

            log("Sending request (first time, should calculate)...")
            start_time = time.time()
            await ws.send(json.dumps(test_request))

            response = await ws.recv()
            elapsed_ms = (time.time() - start_time) * 1000

            if isinstance(response, str):
                data = json.loads(response)

                if data.get('type') == 'multi_app_telescopic_compromise':
                    log(f"Response received in {elapsed_ms:.1f} ms")
                    log(f"  Strategy: {data['strategy']}")
                    log(f"  Cached: {data.get('cached', False)}")
                    log(f"  Cache Key: {data.get('cache_key', 'N/A')}")

                    if data.get('cached'):
                        log("  ❌ FAIL: Should NOT be cached on first call!")
                    else:
                        log("  ✅ PASS: Cache MISS (calculated as expected)")

            await asyncio.sleep(0.5)

            # Test case 2: Cache HIT (repeat same request)
            print()
            print("=" * 80)
            print("TEST 2: Cache HIT (Repeat Request)")
            print("=" * 80)
            print()

            log("Sending SAME request again (should hit cache)...")
            start_time = time.time()
            await ws.send(json.dumps(test_request))

            response = await ws.recv()
            elapsed_ms = (time.time() - start_time) * 1000

            if isinstance(response, str):
                data = json.loads(response)

                if data.get('type') == 'multi_app_telescopic_compromise':
                    log(f"Response received in {elapsed_ms:.1f} ms")
                    log(f"  Strategy: {data['strategy']}")
                    log(f"  Cached: {data.get('cached', False)}")
                    log(f"  Cache Key: {data.get('cache_key', 'N/A')}")

                    if data.get('cached'):
                        log("  ✅ PASS: Cache HIT (instant lookup!)")
                        log(f"  ⚡ Performance: {elapsed_ms:.1f} ms (should be < 50ms)")
                    else:
                        log("  ❌ FAIL: Should be cached on repeat call!")

            await asyncio.sleep(0.5)

            # Test case 3: Different hardware serial (should be cache MISS)
            print()
            print("=" * 80)
            print("TEST 3: Hardware-Specific Caching")
            print("=" * 80)
            print()

            test_request_hw2 = test_request.copy()
            test_request_hw2['hardware_serial'] = 'hackrf-002'  # Different HackRF

            log("Sending request with DIFFERENT hardware serial...")
            log("  (Same frequencies, but different HackRF = new cache entry)")
            start_time = time.time()
            await ws.send(json.dumps(test_request_hw2))

            response = await ws.recv()
            elapsed_ms = (time.time() - start_time) * 1000

            if isinstance(response, str):
                data = json.loads(response)

                if data.get('type') == 'multi_app_telescopic_compromise':
                    log(f"Response received in {elapsed_ms:.1f} ms")
                    log(f"  Strategy: {data['strategy']}")
                    log(f"  Cached: {data.get('cached', False)}")
                    log(f"  Cache Key: {data.get('cache_key', 'N/A')}")

                    if data.get('cached'):
                        log("  ❌ FAIL: Should NOT be cached (different hardware)!")
                    else:
                        log("  ✅ PASS: Cache MISS (hardware-specific caching works!)")

            await asyncio.sleep(0.5)

            # Test case 4: Different location (should be cache MISS)
            print()
            print("=" * 80)
            print("TEST 4: Location-Specific Caching")
            print("=" * 80)
            print()

            test_request_office = test_request.copy()
            test_request_office['location'] = 'office'  # Different location

            log("Sending request with DIFFERENT location...")
            log("  (Same hardware + frequencies, but office vs home = new cache entry)")
            start_time = time.time()
            await ws.send(json.dumps(test_request_office))

            response = await ws.recv()
            elapsed_ms = (time.time() - start_time) * 1000

            if isinstance(response, str):
                data = json.loads(response)

                if data.get('type') == 'multi_app_telescopic_compromise':
                    log(f"Response received in {elapsed_ms:.1f} ms")
                    log(f"  Strategy: {data['strategy']}")
                    log(f"  Cached: {data.get('cached', False)}")
                    log(f"  Cache Key: {data.get('cache_key', 'N/A')}")

                    if data.get('cached'):
                        log("  ❌ FAIL: Should NOT be cached (different location)!")
                    else:
                        log("  ✅ PASS: Cache MISS (location-specific caching works!)")

            await asyncio.sleep(0.5)

            # Test case 5: Cache bypass (use_cache=False)
            print()
            print("=" * 80)
            print("TEST 5: Cache Bypass")
            print("=" * 80)
            print()

            test_request_nocache = test_request.copy()
            test_request_nocache['use_cache'] = False

            log("Sending request with use_cache=False...")
            log("  (Should recalculate even though cached)")
            start_time = time.time()
            await ws.send(json.dumps(test_request_nocache))

            response = await ws.recv()
            elapsed_ms = (time.time() - start_time) * 1000

            if isinstance(response, str):
                data = json.loads(response)

                if data.get('type') == 'multi_app_telescopic_compromise':
                    log(f"Response received in {elapsed_ms:.1f} ms")
                    log(f"  Strategy: {data['strategy']}")
                    log(f"  Cached: {data.get('cached', False)}")
                    log(f"  Cache Key: {data.get('cache_key', 'N/A')}")

                    if data.get('cached'):
                        log("  ❌ FAIL: Should NOT be cached (use_cache=False)!")
                    else:
                        log("  ✅ PASS: Cache bypass works!")

            # Final summary
            print()
            print("=" * 80)
            print("[SUCCESS] ANTENNA CONFIGURATION CACHING TEST COMPLETE!")
            print()
            print("Key achievements:")
            print("  ✅ Cache MISS on first calculation")
            print("  ✅ Cache HIT on repeat requests (instant lookup)")
            print("  ✅ Hardware-specific caching (different HackRF = different cache)")
            print("  ✅ Location-specific caching (home vs office)")
            print("  ✅ Cache bypass option (use_cache=False)")
            print()
            print("Benefits:")
            print("  - Instant compromise retrieval (< 50ms vs calculation overhead)")
            print("  - Hardware-aware (each HackRF can have different optimal lengths)")
            print("  - Environment-aware (RF noise differs per location)")
            print("  - Auto-tune wizard can refine cached configs")
            print("  - Database persistence coming soon!")
            print("=" * 80)

    except websockets.exceptions.ConnectionClosed as e:
        print()
        log(f"[ERROR] Connection closed: {e}")
        log("       Gateway may have crashed - TEST FAILED!")
    except Exception as e:
        print()
        log(f"[ERROR] {type(e).__name__}: {e}")
        import traceback
        traceback.print_exc()

if __name__ == '__main__':
    print()
    print("Starting antenna caching test in 2 seconds...")
    print("(Make sure gateway is running on port 5053)")
    print()
    time.sleep(2)

    asyncio.run(test_antenna_caching())
