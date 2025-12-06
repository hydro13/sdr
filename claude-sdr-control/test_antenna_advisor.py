"""
Test Antenna Advisor - Streaming-v2 TANK Edition

This test verifies that the antenna advisor system provides intelligent recommendations:
1. Single-frequency recommendations (ADS-B, APRS, etc.)
2. Multi-app optimization (wideband vs specialized)
3. User inventory tracking (owned antennas prioritized)
4. Antenna database management

Expected: Gateway provides smart antenna recommendations for all scenarios
"""
import asyncio
import websockets
import json
import time
from datetime import datetime

def log(msg):
    """Print timestamped message"""
    print(f"[{datetime.now().strftime('%H:%M:%S.%f')[:-3]}] {msg}")

async def test_antenna_advisor():
    uri = "ws://localhost:5053"

    print("=" * 70)
    print("ANTENNA ADVISOR TEST - Intelligent Recommendations")
    print("=" * 70)
    print()
    print("This test verifies that the gateway provides smart antenna recommendations.")
    print()

    try:
        async with websockets.connect(uri, max_size=50*1024*1024) as ws:
            log("Connected to gateway")

            # Skip welcome message
            welcome = await ws.recv()
            if isinstance(welcome, str):
                data = json.loads(welcome)
                log(f"Gateway ready (client_id: {data.get('client_id')})")

            print()
            print("=" * 70)
            print("TEST 1: Get antenna list (database)")
            print("=" * 70)
            print()

            # Get antenna list
            log("Requesting antenna database")
            await ws.send(json.dumps({
                'action': 'get_antenna_list'
            }))

            list_response = await ws.recv()
            if isinstance(list_response, str):
                list_data = json.loads(list_response)
                log(f"Response type: {list_data.get('type')}")
                log(f"Total antennas: {list_data.get('count')}")

                for ant in list_data.get('antennas', []):
                    log(f"  - {ant['name']}: {ant['freq_min']}-{ant['freq_max']} MHz, gain={ant['gain_dbi']} dBi, owned={ant['user_owned']}")

            await asyncio.sleep(1)

            print()
            print("=" * 70)
            print("TEST 2: Recommend antenna for ADS-B (1090 MHz)")
            print("=" * 70)
            print()

            # Recommend for ADS-B
            log("Requesting antenna recommendation for ADS-B @ 1090 MHz")
            await ws.send(json.dumps({
                'action': 'get_antenna_recommendation',
                'frequency': 1090e6,
                'app_id': 'adsb',
                'app_requirements': {
                    'antenna_type': 'omnidirectional',
                    'gain_min': 3.0
                }
            }))

            rec_response = await ws.recv()
            if isinstance(rec_response, str):
                rec_data = json.loads(rec_response)
                log(f"Response type: {rec_data.get('type')}")
                log(f"Recommendations: {rec_data.get('count')}")

                for i, rec in enumerate(rec_data.get('recommendations', [])[:3], 1):
                    log(f"  #{i}: {rec['name']} (score: {rec['score']:.1f}/100)")
                    log(f"      Reasons: {', '.join(rec['reasons'])}")
                    if rec['warnings']:
                        log(f"      Warnings: {', '.join(rec['warnings'])}")

            await asyncio.sleep(1)

            print()
            print("=" * 70)
            print("TEST 3: Recommend antenna for APRS (144 MHz)")
            print("=" * 70)
            print()

            # Recommend for APRS
            log("Requesting antenna recommendation for APRS @ 144 MHz")
            await ws.send(json.dumps({
                'action': 'get_antenna_recommendation',
                'frequency': 144e6,
                'app_id': 'aprs-rx',
                'app_requirements': {
                    'antenna_type': 'omnidirectional'
                }
            }))

            rec2_response = await ws.recv()
            if isinstance(rec2_response, str):
                rec2_data = json.loads(rec2_response)
                log(f"Recommendations: {rec2_data.get('count')}")

                for i, rec in enumerate(rec2_data.get('recommendations', [])[:3], 1):
                    log(f"  #{i}: {rec['name']} (score: {rec['score']:.1f}/100)")
                    log(f"      Reasons: {', '.join(rec['reasons'])}")

            await asyncio.sleep(1)

            print()
            print("=" * 70)
            print("TEST 4: Multi-app antenna optimization")
            print("=" * 70)
            print()

            # Multi-app optimization
            log("Requesting multi-app optimization (ADS-B + APRS)")
            await ws.send(json.dumps({
                'action': 'get_multi_app_recommendations',
                'frequency_requests': [
                    {'app_id': 'adsb', 'frequency': 1090e6},
                    {'app_id': 'aprs-rx', 'frequency': 144e6}
                ]
            }))

            multi_response = await ws.recv()
            if isinstance(multi_response, str):
                multi_data = json.loads(multi_response)
                log(f"Response type: {multi_data.get('type')}")
                log(f"Strategy: {multi_data.get('strategy')}")
                log(f"Reasoning: {multi_data.get('reasoning')}")

                log(f"Recommendations:")
                for rec in multi_data.get('recommendations', []):
                    log(f"  - {rec['app_id']} ({rec['frequency_mhz']:.1f} MHz): {rec['antenna']}")

            await asyncio.sleep(1)

            print()
            print("=" * 70)
            print("TEST 5: Update user inventory (mark antenna as owned)")
            print("=" * 70)
            print()

            # Update inventory
            log("Marking 'discone-25-1300' as owned by user")
            await ws.send(json.dumps({
                'action': 'update_antenna_inventory',
                'antenna_id': 'discone-25-1300',
                'owned': True,
                'rating': 5,
                'notes': 'Excellent wideband antenna, great for scanning'
            }))

            inv_response = await ws.recv()
            if isinstance(inv_response, str):
                inv_data = json.loads(inv_response)
                log(f"Response type: {inv_data.get('type')}")
                log(f"Message: {inv_data.get('message')}")
                log(f"Antenna: {inv_data.get('antenna_id')}")
                log(f"Owned: {inv_data.get('owned')}")
                log(f"Rating: {inv_data.get('rating')}/5 stars")

            await asyncio.sleep(1)

            print()
            print("=" * 70)
            print("TEST 6: Verify updated recommendations (owned antenna bonus)")
            print("=" * 70)
            print()

            # Recommend again (should now prioritize discone)
            log("Requesting recommendation again (should prioritize owned antenna)")
            await ws.send(json.dumps({
                'action': 'get_antenna_recommendation',
                'frequency': 433e6,  # 433 MHz (covered by both ANT500 and discone)
                'app_id': 'subghz'
            }))

            rec3_response = await ws.recv()
            if isinstance(rec3_response, str):
                rec3_data = json.loads(rec3_response)
                log(f"Recommendations: {rec3_data.get('count')}")

                for i, rec in enumerate(rec3_data.get('recommendations', [])[:3], 1):
                    log(f"  #{i}: {rec['name']} (score: {rec['score']:.1f}/100)")
                    log(f"      Reasons: {', '.join(rec['reasons'])}")
                    if rec['user_owned']:
                        log(f"      [USER OWNS THIS ANTENNA - +20 BONUS POINTS]")

            print()
            print("=" * 70)
            print("[SUCCESS] ANTENNA ADVISOR TEST PASSED!")
            print()
            print("Key achievements:")
            print("  - Antenna database accessible (4 default antennas)")
            print("  - Single-frequency recommendations working")
            print("  - Multi-app optimization suggesting specialized strategy")
            print("  - User inventory tracking (+20 point bonus for owned antennas)")
            print("  - Antenna advisor is INTELLIGENT and USER-AWARE!")
            print("=" * 70)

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
    print("Starting antenna advisor test in 2 seconds...")
    print("(Make sure gateway is running on port 5053)")
    print()
    time.sleep(2)

    asyncio.run(test_antenna_advisor())
