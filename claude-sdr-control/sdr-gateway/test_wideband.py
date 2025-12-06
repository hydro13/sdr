"""
Test script for WidebandCapture (Digital Down Conversion)

Tests wideband capture and DDC filtering with synthetic signals.

Phase 4 - Intelligence Testing
"""

import numpy as np
import sys
import os

# Add src to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

from wideband_capture import WidebandCapture, DigitalDownConverter, optimal_wideband_config


def generate_multitone_signal(
    sample_rate: float,
    num_samples: int,
    tones: list  # List of (freq_hz, amplitude) tuples
) -> np.ndarray:
    """
    Generate multi-tone IQ signal

    Args:
        sample_rate: Sample rate (Hz)
        num_samples: Number of samples
        tones: List of (frequency_hz, amplitude) tuples

    Returns:
        Complex IQ samples
    """
    t = np.arange(num_samples) / sample_rate
    signal = np.zeros(num_samples, dtype=np.complex64)

    for freq, amp in tones:
        tone = np.exp(2j * np.pi * freq * t) * amp
        signal += tone

    # Add noise
    noise = (np.random.randn(num_samples) + 1j * np.random.randn(num_samples)) * 0.01
    signal += noise

    return signal


def iq_to_bytes(iq_samples: np.ndarray) -> bytes:
    """Convert IQ samples to int8 bytes (for HackRF format)"""
    i_samples = np.real(iq_samples)
    q_samples = np.imag(iq_samples)

    i_int8 = np.clip(i_samples * 127, -128, 127).astype(np.int8)
    q_int8 = np.clip(q_samples * 127, -128, 127).astype(np.int8)

    interleaved = np.empty(len(i_int8) * 2, dtype=np.int8)
    interleaved[0::2] = i_int8
    interleaved[1::2] = q_int8

    return interleaved.tobytes()


def bytes_to_iq(raw_bytes: bytes) -> np.ndarray:
    """Convert int8 bytes to IQ samples"""
    raw = np.frombuffer(raw_bytes, dtype=np.int8)
    i_samples = raw[0::2].astype(np.float32) / 128.0
    q_samples = raw[1::2].astype(np.float32) / 128.0
    return i_samples + 1j * q_samples


def test_ddc_frequency_shift():
    """Test 1: DDC frequency shift"""
    print("\n" + "="*60)
    print("Test 1: DDC Frequency Shift")
    print("="*60)

    # Generate signal: tone at +2 MHz offset from wideband center
    sample_rate = 20e6  # 20 MSPS
    center_freq = 150e6  # Wideband center
    target_freq = 152e6  # Target frequency (+2 MHz offset)

    signal = generate_multitone_signal(
        sample_rate=sample_rate,
        num_samples=1_000_000,
        tones=[(2e6, 0.2)]  # Tone at +2 MHz offset (relative to wideband)
    )

    print(f"Generated signal: Tone at {target_freq/1e6:.1f} MHz")
    print(f"  Wideband center: {center_freq/1e6:.1f} MHz")
    print(f"  Offset: +2.0 MHz")

    # Create DDC to extract this tone
    ddc = DigitalDownConverter(
        center_freq=center_freq,
        target_freq=target_freq,
        wideband_sample_rate=sample_rate,
        channel_bandwidth=2e6,
        output_sample_rate=2e6
    )

    # Process
    filtered = ddc.process(signal)

    print(f"\nDDC output:")
    print(f"  Input samples: {len(signal)}")
    print(f"  Output samples: {len(filtered)}")
    print(f"  Decimation: {len(signal) // len(filtered)}x")

    # Analyze output frequency (should be near DC after shift)
    # Compute FFT to verify tone is at baseband
    fft = np.fft.fftshift(np.fft.fft(filtered[:10000]))
    freqs = np.fft.fftshift(np.fft.fftfreq(10000, d=1/2e6))
    power = np.abs(fft) ** 2

    peak_idx = np.argmax(power)
    peak_freq = freqs[peak_idx]

    print(f"\nOutput spectrum analysis:")
    print(f"  Peak at {peak_freq/1e3:+.1f} kHz (expect near 0 Hz)")

    # Validation
    if abs(peak_freq) < 100e3:  # Within 100 kHz of DC
        print("\n[PASS] Frequency shift correct (tone at baseband)!")
        return True
    else:
        print(f"\n[FAIL] Frequency shift incorrect (peak at {peak_freq/1e3:+.1f} kHz)")
        return False


def test_wideband_dual_client():
    """Test 2: Wideband capture with 2 clients"""
    print("\n" + "="*60)
    print("Test 2: Wideband Capture - Dual Client")
    print("="*60)

    # Scenario: APRS @ 144 MHz and AIS @ 162 MHz
    # Wideband capture: 143-163 MHz (20 MHz bandwidth)
    center_freq = 153e6  # Center at 153 MHz
    aprs_freq = 144e6
    ais_freq = 162e6

    print(f"Scenario: 2 clients within 20 MHz")
    print(f"  Client A (APRS): {aprs_freq/1e6:.1f} MHz")
    print(f"  Client B (AIS): {ais_freq/1e6:.1f} MHz")
    print(f"  Wideband center: {center_freq/1e6:.1f} MHz (20 MHz BW)")

    # Generate wideband signal with 2 tones
    # Tones at -9 MHz and +9 MHz relative to center
    signal = generate_multitone_signal(
        sample_rate=20e6,
        num_samples=2_000_000,
        tones=[
            (-9e6, 0.15),  # APRS (144 MHz = 153 - 9)
            (+9e6, 0.12)   # AIS (162 MHz = 153 + 9)
        ]
    )

    # Convert to bytes (HackRF format)
    raw_bytes = iq_to_bytes(signal)

    print(f"\nGenerated wideband signal: {len(raw_bytes)} bytes ({len(raw_bytes)/(1024*1024):.1f} MB)")

    # Create wideband capture
    wideband = WidebandCapture(
        center_freq=center_freq,
        bandwidth=20e6,
        sample_rate=20e6
    )

    # Add clients
    added_a = wideband.add_client('A', aprs_freq, 2e6, 2e6)
    added_b = wideband.add_client('B', ais_freq, 2e6, 2e6)

    print(f"\nClients added:")
    print(f"  Client A: {'OK' if added_a else 'FAILED'}")
    print(f"  Client B: {'OK' if added_b else 'FAILED'}")

    if not (added_a and added_b):
        print("\n[FAIL] Clients not added")
        return False

    # Process samples
    client_samples = wideband.process_samples(raw_bytes)

    print(f"\nProcessed samples:")
    for client_id, samples in client_samples.items():
        print(f"  Client {client_id}: {len(samples)} bytes ({len(samples)/(1024*1024):.2f} MB)")

    # Validation
    if 'A' in client_samples and 'B' in client_samples:
        # Check that we got some samples
        if len(client_samples['A']) > 10000 and len(client_samples['B']) > 10000:
            print("\n[PASS] Both clients received samples!")
            return True
        else:
            print("\n[FAIL] Insufficient samples received")
            return False
    else:
        print("\n[FAIL] Missing client samples")
        return False


def test_wideband_frequency_accuracy():
    """Test 3: Verify frequency accuracy of DDC filtering"""
    print("\n" + "="*60)
    print("Test 3: Frequency Accuracy Verification")
    print("="*60)

    # Generate wideband signal with 3 tones
    center_freq = 150e6
    sample_rate = 20e6

    # Tones at -5 MHz, 0 MHz, +5 MHz relative to center
    signal = generate_multitone_signal(
        sample_rate=sample_rate,
        num_samples=2_000_000,
        tones=[
            (-5e6, 0.2),   # 145 MHz
            (0e6, 0.15),   # 150 MHz
            (+5e6, 0.18)   # 155 MHz
        ]
    )

    raw_bytes = iq_to_bytes(signal)

    print(f"Generated signal with 3 tones:")
    print(f"  Tone 1: {(center_freq-5e6)/1e6:.1f} MHz")
    print(f"  Tone 2: {center_freq/1e6:.1f} MHz")
    print(f"  Tone 3: {(center_freq+5e6)/1e6:.1f} MHz")

    # Create wideband capture
    wideband = WidebandCapture(center_freq, 20e6, sample_rate)

    # Add client for tone 2 (center frequency)
    wideband.add_client('tone2', 150e6, 2e6, 2e6)

    # Process
    client_samples = wideband.process_samples(raw_bytes)

    # Analyze tone2 output - should have strong signal at DC
    iq = bytes_to_iq(client_samples['tone2'])

    # FFT analysis
    fft = np.fft.fftshift(np.fft.fft(iq[:20000]))
    power_db = 10 * np.log10(np.abs(fft)**2 + 1e-10)

    peak_power = np.max(power_db)
    peak_idx = np.argmax(power_db)
    freqs = np.fft.fftshift(np.fft.fftfreq(20000, d=1/2e6))
    peak_freq = freqs[peak_idx]

    print(f"\nClient 'tone2' output analysis:")
    print(f"  Peak power: {peak_power:.1f} dBFS")
    print(f"  Peak frequency: {peak_freq/1e3:+.1f} kHz (expect ~0 kHz)")

    # Validation
    if abs(peak_freq) < 50e3 and peak_power > -40:
        print("\n[PASS] Frequency extraction accurate!")
        return True
    else:
        print(f"\n[FAIL] Frequency accuracy issue (peak @ {peak_freq/1e3:+.1f} kHz)")
        return False


def test_optimal_wideband_config():
    """Test 4: Optimal wideband configuration calculator"""
    print("\n" + "="*60)
    print("Test 4: Optimal Wideband Configuration")
    print("="*60)

    # Test Case 1: Nearby frequencies (should fit)
    freqs_nearby = [144e6, 146e6, 162e6]  # Span: 18 MHz
    result = optimal_wideband_config(freqs_nearby, max_bandwidth=20e6)

    print(f"Test Case 1: Nearby frequencies")
    print(f"  Input: {[f/1e6 for f in freqs_nearby]} MHz")

    if result:
        center, bw = result
        print(f"  Optimal config: Center {center/1e6:.3f} MHz, BW {bw/1e6:.1f} MHz")
        case1_ok = True
    else:
        print(f"  Result: Cannot fit in 20 MHz")
        case1_ok = False

    # Test Case 2: Distant frequencies (should NOT fit)
    freqs_distant = [144e6, 433e6, 1090e6]  # Span: 946 MHz
    result = optimal_wideband_config(freqs_distant, max_bandwidth=20e6)

    print(f"\nTest Case 2: Distant frequencies")
    print(f"  Input: {[f/1e6 for f in freqs_distant]} MHz")

    if result is None:
        print(f"  Result: Cannot fit in 20 MHz (expected)")
        case2_ok = True
    else:
        center, bw = result
        print(f"  Unexpected: {center/1e6:.3f} MHz, {bw/1e6:.1f} MHz (should be None)")
        case2_ok = False

    # Test Case 3: Single frequency (should return None - need 2+)
    freqs_single = [144e6]
    result = optimal_wideband_config(freqs_single, max_bandwidth=20e6)

    print(f"\nTest Case 3: Single frequency")
    print(f"  Input: {[f/1e6 for f in freqs_single]} MHz")

    if result is None:
        print(f"  Result: None (expected, need 2+ frequencies)")
        case3_ok = True
    else:
        print(f"  Unexpected result (should be None for single frequency)")
        case3_ok = False

    if case1_ok and case2_ok and case3_ok:
        print("\n[PASS] Optimal config calculator working correctly!")
        return True
    else:
        print(f"\n[FAIL] Some test cases failed")
        print(f"  Case 1 (nearby): {'OK' if case1_ok else 'FAIL'}")
        print(f"  Case 2 (distant): {'OK' if case2_ok else 'FAIL'}")
        print(f"  Case 3 (single): {'OK' if case3_ok else 'FAIL'}")
        return False


def test_client_management():
    """Test 5: Client add/remove"""
    print("\n" + "="*60)
    print("Test 5: Client Management")
    print("="*60)

    wideband = WidebandCapture(150e6, 20e6, 20e6)

    print(f"Initial state: {wideband.get_client_count()} clients")

    # Add clients
    added1 = wideband.add_client('A', 145e6, 2e6, 2e6)
    added2 = wideband.add_client('B', 155e6, 2e6, 2e6)

    print(f"\nAdded 2 clients:")
    print(f"  Client A: {'OK' if added1 else 'FAILED'}")
    print(f"  Client B: {'OK' if added2 else 'FAILED'}")
    print(f"  Total clients: {wideband.get_client_count()}")

    # Try to add client outside range
    added3 = wideband.add_client('C', 200e6, 2e6, 2e6)  # 200 MHz outside 20 MHz BW

    print(f"\nTried to add out-of-range client:")
    print(f"  Client C (200 MHz): {'UNEXPECTED' if added3 else 'Rejected (expected)'}")

    # Remove client
    removed = wideband.remove_client('A')

    print(f"\nRemoved client A: {'OK' if removed else 'FAILED'}")
    print(f"  Remaining clients: {wideband.get_client_count()}")

    # Validation
    if (added1 and added2 and not added3 and removed and
        wideband.get_client_count() == 1):
        print("\n[PASS] Client management working correctly!")
        return True
    else:
        print("\n[FAIL] Client management issues")
        return False


def test_stats():
    """Test 6: Statistics reporting"""
    print("\n" + "="*60)
    print("Test 6: Statistics Reporting")
    print("="*60)

    wideband = WidebandCapture(153e6, 20e6, 20e6)
    wideband.add_client('APRS', 144e6, 2e6, 2e6)
    wideband.add_client('AIS', 162e6, 2e6, 2e6)

    stats = wideband.get_stats()

    print(f"Wideband capture statistics:")
    print(f"  Center frequency: {stats['center_freq']/1e6:.1f} MHz")
    print(f"  Bandwidth: {stats['bandwidth']/1e6:.1f} MHz")
    print(f"  Sample rate: {stats['sample_rate']/1e6:.1f} MSPS")
    print(f"  Client count: {stats['client_count']}")

    print(f"\nClient details:")
    for client_id, info in stats['clients'].items():
        print(f"  {client_id}:")
        print(f"    Target freq: {info['target_freq']/1e6:.1f} MHz")
        print(f"    Offset: {info['freq_offset']/1e6:+.1f} MHz")
        print(f"    Channel BW: {info['channel_bw']/1e6:.1f} MHz")

    # Validation
    if (stats['client_count'] == 2 and
        'APRS' in stats['clients'] and
        'AIS' in stats['clients']):
        print("\n[PASS] Statistics complete!")
        return True
    else:
        print("\n[FAIL] Statistics incomplete")
        return False


def main():
    """Run all tests"""
    print("="*60)
    print("WidebandCapture Test Suite")
    print("="*60)
    print("\nTesting Digital Down Conversion (DDC) with synthetic signals")

    tests = [
        ("DDC Frequency Shift", test_ddc_frequency_shift),
        ("Dual Client Wideband", test_wideband_dual_client),
        ("Frequency Accuracy", test_wideband_frequency_accuracy),
        ("Optimal Config Calculator", test_optimal_wideband_config),
        ("Client Management", test_client_management),
        ("Statistics Reporting", test_stats)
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
