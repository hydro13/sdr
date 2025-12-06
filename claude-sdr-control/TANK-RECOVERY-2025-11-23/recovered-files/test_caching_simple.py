"""
Simple Antenna Caching Test (No Unicode Emojis)

Tests the configuration caching system for multi-app compromises.
"""
import asyncio
import websockets
import json
import time

async def test_caching():
    uri = "ws://localhost:5053"

    print("=" * 70)
    print("ANTENNA CONFIGURATION CACHING TEST (Simple)")
    print("=" * 70)
    print()

    async with websockets.connect(uri, max_size=50*1024*1024) as ws:
        # Welcome
        welcome = await ws.recv()
        data = json.loads(welcome)
        print(f"Connected - Client ID: {data.get('client_id')}")
        print()

        # Test case: Same request twice
        request = {
            'action': 'calculate_multi_app_telescopic_compromise',
            'frequency_requests': [
                {'app_id': 'adsb', 'frequency': 1090e6},
                {'app_id': 'aprs-rx', 'frequency': 144e6}
            ],
            'hardware_serial': 'test-serial',
            'location': 'test-location'
        }

        # First request (should be cache MISS)
        print("TEST 1: First request (should calculate)")
        await ws.send(json.dumps(request))
        response = await ws.recv()
        data = json.loads(response)

        if data.get('type') == 'multi_app_telescopic_compromise':
            print(f"  Strategy: {data['strategy']}")
            print(f"  Compromise length: {data.get('compromise_length_cm', 'N/A')} cm")
            print(f"  Cached: {data.get('cached', False)}")
            print(f"  Cache key: {data.get('cache_key', 'N/A')}")

            if data.get('cached'):
                print("  [FAIL] Should NOT be cached on first request")
            else:
                print("  [PASS] Cache MISS (calculated as expected)")

        print()
        await asyncio.sleep(0.5)

        # Second request (should be cache HIT)
        print("TEST 2: Second request (should use cache)")
        await ws.send(json.dumps(request))
        response = await ws.recv()
        data = json.loads(response)

        if data.get('type') == 'multi_app_telescopic_compromise':
            print(f"  Strategy: {data['strategy']}")
            print(f"  Compromise length: {data.get('compromise_length_cm', 'N/A')} cm")
            print(f"  Cached: {data.get('cached', False)}")
            print(f"  Cache key: {data.get('cache_key', 'N/A')}")

            if data.get('cached'):
                print("  [PASS] Cache HIT (instant lookup!)")
            else:
                print("  [FAIL] Should be cached on second request")

        print()
        await asyncio.sleep(0.5)

        # Different hardware serial (should be cache MISS)
        print("TEST 3: Different hardware serial (new cache entry)")
        request_hw2 = request.copy()
        request_hw2['hardware_serial'] = 'different-serial'
        await ws.send(json.dumps(request_hw2))
        response = await ws.recv()
        data = json.loads(response)

        if data.get('type') == 'multi_app_telescopic_compromise':
            print(f"  Strategy: {data['strategy']}")
            print(f"  Cached: {data.get('cached', False)}")
            print(f"  Cache key: {data.get('cache_key', 'N/A')}")

            if data.get('cached'):
                print("  [FAIL] Should NOT be cached (different hardware)")
            else:
                print("  [PASS] Cache MISS (hardware-specific caching works!)")

        print()
        print("=" * 70)
        print("CACHING TEST COMPLETE!")
        print("=" * 70)

if __name__ == '__main__':
    print()
    print("Starting simple caching test...")
    print()
    time.sleep(1)

    asyncio.run(test_caching())
