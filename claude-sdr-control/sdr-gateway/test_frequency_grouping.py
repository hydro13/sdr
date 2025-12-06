"""
Test script for FrequencyScheduler wideband grouping (Phase 4)

Tests smart scheduling with wideband mode detection.

Phase 4 - Intelligence Testing
"""

import sys
import os

# Add src to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

from frequency_scheduler import FrequencyScheduler


def test_should_use_wideband_nearby():
    """Test 1: Nearby frequencies (should use wideband)"""
    print("\n" + "="*60)
    print("Test 1: Wideband Detection - Nearby Frequencies")
    print("="*60)

    scheduler = FrequencyScheduler()

    # Add 3 clients with nearby frequencies (144, 146, 162 MHz)
    scheduler.add_client('APRS', 144e6, 2e6, 32, 40, priority=0)
    scheduler.add_client('Ham2m', 146e6, 2e6, 32, 40, priority=0)
    scheduler.add_client('AIS', 162e6, 2e6, 32, 40, priority=0)

    print(f"Clients: APRS (144 MHz), Ham2m (146 MHz), AIS (162 MHz)")
    print(f"Span: 18 MHz (should fit in 20 MHz wideband)")

    # Check if wideband mode should be used
    use_wideband, center_freq, client_ids = scheduler.should_use_wideband()

    print(f"\nWideband decision:")
    print(f"  Use wideband: {use_wideband}")

    if use_wideband:
        print(f"  Center frequency: {center_freq/1e6:.3f} MHz")
        print(f"  Clients in group: {client_ids}")

    # Validation
    if use_wideband and center_freq is not None:
        # Center should be around 153 MHz (midpoint of 144-162)
        expected_center = 153e6
        center_ok = abs(center_freq - expected_center) < 1e6

        if center_ok and len(client_ids) == 3:
            print("\n[PASS] Wideband mode correctly detected!")
            return True
        else:
            print(f"\n[FAIL] Wideband params incorrect")
            print(f"  Center: {center_freq/1e6:.1f} MHz (expect ~153 MHz)")
            print(f"  Clients: {len(client_ids)} (expect 3)")
            return False
    else:
        print("\n[FAIL] Should use wideband for nearby frequencies")
        return False


def test_should_not_use_wideband_distant():
    """Test 2: Distant frequencies (should NOT use wideband)"""
    print("\n" + "="*60)
    print("Test 2: Wideband Detection - Distant Frequencies")
    print("="*60)

    scheduler = FrequencyScheduler()

    # Add 3 clients with distant frequencies
    scheduler.add_client('APRS', 144e6, 2e6, 32, 40, priority=0)
    scheduler.add_client('ISM', 433e6, 2e6, 32, 40, priority=0)
    scheduler.add_client('ADSB', 1090e6, 2e6, 32, 40, priority=0)

    print(f"Clients: APRS (144 MHz), ISM (433 MHz), ADS-B (1090 MHz)")
    print(f"Span: 946 MHz (does NOT fit in 20 MHz wideband)")

    # Check if wideband mode should be used
    use_wideband, center_freq, client_ids = scheduler.should_use_wideband()

    print(f"\nWideband decision:")
    print(f"  Use wideband: {use_wideband}")

    # Validation
    if not use_wideband:
        print("\n[PASS] Correctly rejected wideband for distant frequencies!")
        return True
    else:
        print(f"\n[FAIL] Should NOT use wideband for distant frequencies")
        print(f"  Unexpectedly returned: center={center_freq/1e6:.1f} MHz")
        return False


def test_should_not_use_wideband_single_freq():
    """Test 3: Single frequency (should NOT use wideband)"""
    print("\n" + "="*60)
    print("Test 3: Wideband Detection - Single Frequency")
    print("="*60)

    scheduler = FrequencyScheduler()

    # Add 3 clients all at same frequency
    scheduler.add_client('Client1', 1090e6, 2e6, 32, 40, priority=0)
    scheduler.add_client('Client2', 1090e6, 2e6, 32, 40, priority=0)
    scheduler.add_client('Client3', 1090e6, 2e6, 32, 40, priority=0)

    print(f"Clients: 3 clients all at 1090 MHz (ADS-B)")
    print(f"No benefit to wideband - all same frequency")

    # Check if wideband mode should be used
    use_wideband, center_freq, client_ids = scheduler.should_use_wideband()

    print(f"\nWideband decision:")
    print(f"  Use wideband: {use_wideband}")

    # Validation
    if not use_wideband:
        print("\n[PASS] Correctly rejected wideband for single frequency!")
        return True
    else:
        print(f"\n[FAIL] Should NOT use wideband for single frequency")
        return False


def test_find_wideband_groups_simple():
    """Test 4: Find wideband groups (simple case)"""
    print("\n" + "="*60)
    print("Test 4: Find Wideband Groups - Simple Case")
    print("="*60)

    scheduler = FrequencyScheduler()

    # Add 5 clients:
    # - Group 1: 144, 146, 162 MHz (18 MHz span - fits in 20 MHz)
    # - Group 2: 433 MHz (single client, no group)
    # - Group 3: 1090 MHz (single client, no group)
    scheduler.add_client('APRS', 144e6, 2e6, 32, 40, priority=0)
    scheduler.add_client('Ham2m', 146e6, 2e6, 32, 40, priority=0)
    scheduler.add_client('AIS', 162e6, 2e6, 32, 40, priority=0)
    scheduler.add_client('ISM', 433e6, 2e6, 32, 40, priority=0)
    scheduler.add_client('ADSB', 1090e6, 2e6, 32, 40, priority=0)

    print(f"Clients:")
    print(f"  APRS: 144 MHz")
    print(f"  Ham2m: 146 MHz")
    print(f"  AIS: 162 MHz")
    print(f"  ISM: 433 MHz")
    print(f"  ADS-B: 1090 MHz")

    print(f"\nExpected grouping:")
    print(f"  Group 1: APRS + Ham2m + AIS (144-162 MHz, 18 MHz span)")
    print(f"  Group 2: ISM (433 MHz, standalone)")
    print(f"  Group 3: ADS-B (1090 MHz, standalone)")

    # Find wideband groups
    groups = scheduler.find_wideband_groups()

    print(f"\nFound {len(groups)} wideband groups:")
    for i, (center, client_ids) in enumerate(groups):
        freqs = [scheduler.client_configs[cid]['frequency'] for cid in client_ids]
        print(f"  Group {i+1}: {center/1e6:.3f} MHz, {len(client_ids)} clients")
        print(f"    Frequencies: {[f/1e6 for f in freqs]} MHz")

    # Validation
    # Should find 1 group (only the 144-162 MHz group, single clients don't count)
    if len(groups) == 1:
        center, client_ids = groups[0]
        if len(client_ids) == 3 and set(client_ids) == {'APRS', 'Ham2m', 'AIS'}:
            print("\n[PASS] Correct grouping found!")
            return True
        else:
            print(f"\n[FAIL] Wrong clients in group: {client_ids}")
            return False
    else:
        print(f"\n[FAIL] Expected 1 group, found {len(groups)}")
        return False


def test_find_wideband_groups_multiple():
    """Test 5: Find wideband groups (multiple groups)"""
    print("\n" + "="*60)
    print("Test 5: Find Wideband Groups - Multiple Groups")
    print("="*60)

    scheduler = FrequencyScheduler()

    # Add 8 clients in 3 groups:
    # - Group 1: 144, 145, 146 MHz (VHF Ham)
    # - Group 2: 430, 432, 433, 435 MHz (UHF Ham)
    # - Group 3: 1088, 1090 MHz (ADS-B)
    scheduler.add_client('VHF1', 144e6, 2e6, 32, 40, priority=0)
    scheduler.add_client('VHF2', 145e6, 2e6, 32, 40, priority=0)
    scheduler.add_client('VHF3', 146e6, 2e6, 32, 40, priority=0)
    scheduler.add_client('UHF1', 430e6, 2e6, 32, 40, priority=0)
    scheduler.add_client('UHF2', 432e6, 2e6, 32, 40, priority=0)
    scheduler.add_client('UHF3', 433e6, 2e6, 32, 40, priority=0)
    scheduler.add_client('UHF4', 435e6, 2e6, 32, 40, priority=0)
    scheduler.add_client('ADSB1', 1088e6, 2e6, 32, 40, priority=0)
    scheduler.add_client('ADSB2', 1090e6, 2e6, 32, 40, priority=0)

    print(f"Clients (9 total):")
    print(f"  VHF Group: 144, 145, 146 MHz (3 clients)")
    print(f"  UHF Group: 430, 432, 433, 435 MHz (4 clients)")
    print(f"  ADS-B Group: 1088, 1090 MHz (2 clients)")

    # Find wideband groups
    groups = scheduler.find_wideband_groups()

    print(f"\nFound {len(groups)} wideband groups:")
    for i, (center, client_ids) in enumerate(groups):
        freqs = [scheduler.client_configs[cid]['frequency'] for cid in client_ids]
        print(f"  Group {i+1}: {center/1e6:.3f} MHz, {len(client_ids)} clients")

    # Validation
    if len(groups) == 3:
        # Check group sizes
        sizes = [len(client_ids) for _, client_ids in groups]
        if sorted(sizes) == [2, 3, 4]:
            print("\n[PASS] All 3 groups correctly identified!")
            return True
        else:
            print(f"\n[FAIL] Wrong group sizes: {sizes} (expect [2, 3, 4])")
            return False
    else:
        print(f"\n[FAIL] Expected 3 groups, found {len(groups)}")
        return False


def test_wideband_edge_case_20mhz():
    """Test 6: Edge case - exactly 20 MHz span"""
    print("\n" + "="*60)
    print("Test 6: Edge Case - Exactly 20 MHz Span")
    print("="*60)

    scheduler = FrequencyScheduler()

    # Add 2 clients exactly 20 MHz apart (edge of max bandwidth)
    scheduler.add_client('Client1', 140e6, 2e6, 32, 40, priority=0)
    scheduler.add_client('Client2', 160e6, 2e6, 32, 40, priority=0)

    print(f"Clients: 140 MHz and 160 MHz (exactly 20 MHz span)")

    # Check if wideband mode should be used
    use_wideband, center_freq, client_ids = scheduler.should_use_wideband()

    print(f"\nWideband decision:")
    print(f"  Use wideband: {use_wideband}")

    # Validation (span=20 MHz <= max_bandwidth=20 MHz → should work)
    if use_wideband:
        print("\n[PASS] Wideband mode enabled for 20 MHz span (edge case)!")
        return True
    else:
        print("\n[FAIL] Should enable wideband for exactly 20 MHz span")
        return False


def main():
    """Run all tests"""
    print("="*60)
    print("FrequencyScheduler Wideband Grouping Tests (Phase 4)")
    print("="*60)

    tests = [
        ("Nearby Frequencies", test_should_use_wideband_nearby),
        ("Distant Frequencies", test_should_not_use_wideband_distant),
        ("Single Frequency", test_should_not_use_wideband_single_freq),
        ("Simple Grouping", test_find_wideband_groups_simple),
        ("Multiple Groups", test_find_wideband_groups_multiple),
        ("20 MHz Edge Case", test_wideband_edge_case_20mhz)
    ]

    results = []

    for name, test_func in tests:
        try:
            passed = test_func()
            results.append((name, passed))
        except Exception as e:
            print(f"\n[ERROR] Test '{name}' crashed: {e}")
            import traceback
            traceback.print_exc()
            results.append((name, False))

    # Summary
    print("\n" + "="*60)
    print("Test Summary")
    print("="*60)

    passed_count = sum(1 for _, passed in results if passed)
    total_count = len(results)

    for name, passed in results:
        status = "[PASS]" if passed else "[FAIL]"
        print(f"{status} {name}")

    print()
    print(f"Total: {passed_count}/{total_count} tests passed")

    if passed_count == total_count:
        print("\n[OK] All tests PASSED!")
        return 0
    else:
        print(f"\n[X] {total_count - passed_count} test(s) FAILED")
        return 1


if __name__ == '__main__':
    exit(main())
