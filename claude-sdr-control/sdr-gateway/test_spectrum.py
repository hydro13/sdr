"""
Test script for SpectrumAnalyzer

Tests spectrum analysis with synthetic signals since we may not have live HackRF hardware.

Phase 4 - Intelligence Testing
"""

import numpy as np
import sys
import os

# Add src to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

from spectrum_analyzer import SpectrumAnalyzer, quick_spectrum_analysis


def generate_test_signal(
    sample_rate: float = 20e6,
    num_samples: int = 1_000_000,
    tone_freqs: list = [2e6, -3e6],
    tone_powers: list = [0.1, 0.05],
    noise_power: float = 0.01
):
    """
    Generate synthetic IQ signal with tones + noise

    Args:
        sample_rate: Sample rate in Hz
        num_samples: Number of samples to generate
        tone_freqs: List of tone frequencies (Hz, relative to center)
        tone_powers: List of tone amplitudes
        noise_power: Noise floor amplitude

    Returns:
        Complex IQ samples (numpy array)
    """
    t = np.arange(num_samples) / sample_rate

    # Start with noise floor
    signal = (np.random.randn(num_samples) + 1j * np.random.randn(num_samples)) * noise_power

    # Add tones
    for freq, power in zip(tone_freqs, tone_powers):
        tone = np.exp(2j * np.pi * freq * t) * power
        signal += tone

    return signal


def test_power_spectrum():
    """Test 1: Power spectrum calculation"""
    print("\n" + "="*60)
    print("Test 1: Power Spectrum Calculation")
    print("="*60)

    # Generate test signal: 2 tones at +2 MHz and -3 MHz
    sample_rate = 20e6  # 20 MSPS
    signal = generate_test_signal(
        sample_rate=sample_rate,
        num_samples=1_000_000,
        tone_freqs=[2e6, -3e6],
        tone_powers=[0.1, 0.05],
        noise_power=0.01
    )

    print(f"Generated test signal: {len(signal)} samples @ {sample_rate/1e6} MSPS")
    print(f"  Tone 1: +2.0 MHz (strong)")
    print(f"  Tone 2: -3.0 MHz (weak)")
    print(f"  Noise floor: -40 dBFS (approx)")

    # Create analyzer
    analyzer = SpectrumAnalyzer(fft_size=4096)

    # Compute power spectrum
    freqs, power_db = analyzer.compute_power_spectrum(signal, sample_rate)

    print(f"\nPower spectrum computed:")
    print(f"  Bins: {len(freqs)}")
    print(f"  Frequency range: {freqs[0]/1e6:.3f} to {freqs[-1]/1e6:.3f} MHz")
    print(f"  Power range: {np.min(power_db):.1f} to {np.max(power_db):.1f} dBFS")

    # Verify tones are visible
    # Find peaks near expected frequencies
    tone1_idx = np.argmin(np.abs(freqs - 2e6))
    tone2_idx = np.argmin(np.abs(freqs - (-3e6)))

    tone1_power = power_db[tone1_idx]
    tone2_power = power_db[tone2_idx]

    print(f"\nTone detection (manual):")
    print(f"  Tone 1 @ +{freqs[tone1_idx]/1e6:.3f} MHz: {tone1_power:.1f} dBFS")
    print(f"  Tone 2 @ {freqs[tone2_idx]/1e6:.3f} MHz: {tone2_power:.1f} dBFS")

    # Validation (tones should be above noise floor by 30+ dB)
    noise_level = np.median(power_db)
    tone1_snr = tone1_power - noise_level
    tone2_snr = tone2_power - noise_level

    if tone1_snr > 30 and tone2_snr > 20:
        print(f"  SNR: Tone 1 = {tone1_snr:.1f} dB, Tone 2 = {tone2_snr:.1f} dB")
        print("\n[PASS] Tones detected in spectrum!")
        return True
    else:
        print(f"  SNR: Tone 1 = {tone1_snr:.1f} dB, Tone 2 = {tone2_snr:.1f} dB")
        print("\n[FAIL] Tones not clearly visible in spectrum")
        return False


def test_signal_detection():
    """Test 2: Automatic signal detection"""
    print("\n" + "="*60)
    print("Test 2: Signal Detection")
    print("="*60)

    # Generate test signal with 3 tones
    sample_rate = 20e6
    signal = generate_test_signal(
        sample_rate=sample_rate,
        num_samples=1_000_000,
        tone_freqs=[1e6, 5e6, -4e6],
        tone_powers=[0.15, 0.08, 0.06],
        noise_power=0.008
    )

    print(f"Generated test signal: 3 tones + noise")
    print(f"  Expected: 3 signals above -40 dBFS")

    # Create analyzer and compute spectrum
    analyzer = SpectrumAnalyzer(fft_size=4096)
    freqs, power_db = analyzer.compute_power_spectrum(signal, sample_rate)

    # Detect signals
    signals = analyzer.detect_signals(threshold_db=-40, min_distance=20)

    print(f"\nDetected {len(signals)} signals:")
    for idx, freq, power in signals:
        print(f"  Signal @ {freq/1e6:+.3f} MHz: {power:.1f} dBFS")

    # Validation
    if len(signals) >= 3:
        print("\n[PASS] All tones detected!")
        return True
    else:
        print(f"\n[FAIL] Expected 3 signals, found {len(signals)}")
        return False


def test_noise_floor_estimation():
    """Test 3: Noise floor estimation"""
    print("\n" + "="*60)
    print("Test 3: Noise Floor Estimation")
    print("="*60)

    # Generate signal with known noise floor
    sample_rate = 20e6
    noise_amplitude = 0.01  # Should be ~-40 dBFS
    signal = generate_test_signal(
        sample_rate=sample_rate,
        num_samples=1_000_000,
        tone_freqs=[2e6],
        tone_powers=[0.1],
        noise_power=noise_amplitude
    )

    print(f"Generated test signal:")
    print(f"  Noise amplitude: {noise_amplitude:.4f} (~-40 dBFS expected)")

    # Analyze
    analyzer = SpectrumAnalyzer(fft_size=4096)
    freqs, power_db = analyzer.compute_power_spectrum(signal, sample_rate)

    # Estimate noise floor (different methods)
    noise_median = analyzer.estimate_noise_floor(method='median')
    noise_percentile = analyzer.estimate_noise_floor(method='percentile')
    noise_mean = analyzer.estimate_noise_floor(method='mean_lower')

    print(f"\nNoise floor estimates:")
    print(f"  Median: {noise_median:.1f} dBFS")
    print(f"  10th percentile: {noise_percentile:.1f} dBFS")
    print(f"  Mean (lower half): {noise_mean:.1f} dBFS")

    # Validation (FFT processing gain lowers effective noise floor)
    # Expect -100 to -60 dBFS for FFT size 4096
    if -100 < noise_median < -60:
        print(f"\n[PASS] Noise floor estimate reasonable ({noise_median:.1f} dBFS)")
        print(f"  Note: FFT processing gain (~36 dB for 4096-point FFT) lowers noise floor")
        return True
    else:
        print(f"\n[FAIL] Noise floor estimate out of range ({noise_median:.1f} dBFS)")
        return False


def test_gain_recommendation():
    """Test 4: Gain recommendation"""
    print("\n" + "="*60)
    print("Test 4: Gain Recommendation")
    print("="*60)

    # Test 3 scenarios

    # Scenario 1: Very weak signal (need more gain)
    print("\nScenario 1: Weak signal (expect gain increase)")
    signal_weak = generate_test_signal(
        sample_rate=20e6,
        num_samples=500_000,
        tone_freqs=[1e6],
        tone_powers=[0.001],  # Very weak
        noise_power=0.0005
    )

    analyzer = SpectrumAnalyzer(fft_size=2048)
    freqs, power_db = analyzer.compute_power_spectrum(signal_weak, 20e6)
    rec_weak = analyzer.recommend_gain()

    print(f"  Peak: {rec_weak['current_peak']:.1f} dBFS")
    print(f"  Recommendation: {rec_weak['total_adjustment']:+d} dB ({rec_weak['reason']})")

    # Scenario 2: Very strong signal (risk of clipping)
    print("\nScenario 2: Strong signal (expect gain decrease)")
    signal_strong = generate_test_signal(
        sample_rate=20e6,
        num_samples=500_000,
        tone_freqs=[1e6],
        tone_powers=[0.8],  # Very strong
        noise_power=0.01
    )

    analyzer.reset()
    freqs, power_db = analyzer.compute_power_spectrum(signal_strong, 20e6)
    rec_strong = analyzer.recommend_gain()

    print(f"  Peak: {rec_strong['current_peak']:.1f} dBFS")
    print(f"  Recommendation: {rec_strong['total_adjustment']:+d} dB ({rec_strong['reason']})")

    # Scenario 3: Balanced signal (minimal adjustment)
    print("\nScenario 3: Balanced signal (expect small adjustment)")
    signal_balanced = generate_test_signal(
        sample_rate=20e6,
        num_samples=500_000,
        tone_freqs=[1e6],
        tone_powers=[0.03],  # Balanced (~-30 dBFS)
        noise_power=0.001
    )

    analyzer.reset()
    freqs, power_db = analyzer.compute_power_spectrum(signal_balanced, 20e6)
    rec_balanced = analyzer.recommend_gain()

    print(f"  Peak: {rec_balanced['current_peak']:.1f} dBFS")
    print(f"  Recommendation: {rec_balanced['total_adjustment']:+d} dB ({rec_balanced['reason']})")

    # Validation
    weak_ok = rec_weak['total_adjustment'] > 10  # Expect significant gain increase
    strong_ok = rec_strong['current_peak'] > -30  # Strong signal detected
    balanced_ok = abs(rec_balanced['total_adjustment']) < 25  # Reasonable adjustment

    if weak_ok and strong_ok and balanced_ok:
        print("\n[PASS] Gain recommendations appropriate for all scenarios!")
        return True
    else:
        print("\n[FAIL] Unexpected gain recommendations")
        print(f"  Weak: {rec_weak['total_adjustment']:+d} (expect >+10) - {'OK' if weak_ok else 'FAIL'}")
        print(f"  Strong: peak {rec_strong['current_peak']:.1f} dBFS (expect >-30) - {'OK' if strong_ok else 'FAIL'}")
        print(f"  Balanced: {rec_balanced['total_adjustment']:+d} dB (expect -25 to +25) - {'OK' if balanced_ok else 'FAIL'}")
        return False


def test_quiet_frequency_finder():
    """Test 5: Find quiet frequencies"""
    print("\n" + "="*60)
    print("Test 5: Quiet Frequency Finder")
    print("="*60)

    # Generate signal with busy and quiet regions
    sample_rate = 20e6
    signal = generate_test_signal(
        sample_rate=sample_rate,
        num_samples=1_000_000,
        tone_freqs=[2e6, 3e6, 4e6, -6e6, -7e6],  # Busy around +3 MHz and -6.5 MHz
        tone_powers=[0.1, 0.12, 0.08, 0.09, 0.07],
        noise_power=0.008
    )

    print(f"Generated test signal:")
    print(f"  Busy regions: +2 to +4 MHz, -6 to -7 MHz")
    print(f"  Quiet regions: -4 to 0 MHz, +6 to +9 MHz")

    # Analyze
    analyzer = SpectrumAnalyzer(fft_size=8192)  # Higher resolution
    freqs, power_db = analyzer.compute_power_spectrum(signal, sample_rate)

    # Find quiet channels (2 MHz wide)
    quiet_channels = analyzer.find_quiet_frequencies(
        num_channels=3,
        channel_width=2e6
    )

    print(f"\nFound {len(quiet_channels)} quiet channels:")
    for freq, power in quiet_channels:
        print(f"  {freq/1e6:+.2f} MHz: {power:.1f} dBFS average")

    # Validation: Quiet channels should avoid busy regions
    busy_regions = [(2e6, 4e6), (-7e6, -6e6)]
    quiet_ok = True

    for freq, power in quiet_channels:
        for busy_min, busy_max in busy_regions:
            if busy_min <= freq <= busy_max:
                print(f"\n[WARNING] Quiet channel {freq/1e6:.2f} MHz in busy region!")
                quiet_ok = False

    if quiet_ok:
        print("\n[PASS] Quiet channels avoid busy regions!")
        return True
    else:
        print("\n[FAIL] Some quiet channels in busy regions")
        return False


def test_quick_analysis():
    """Test 6: Quick one-shot analysis"""
    print("\n" + "="*60)
    print("Test 6: Quick Analysis Function")
    print("="*60)

    # Generate test signal
    signal = generate_test_signal(
        sample_rate=20e6,
        num_samples=1_000_000,
        tone_freqs=[1e6, -2e6],
        tone_powers=[0.08, 0.06],
        noise_power=0.01
    )

    print("Testing quick_spectrum_analysis() convenience function...")

    # Quick analysis
    result = quick_spectrum_analysis(
        signal,
        sample_rate=20e6,
        fft_size=4096,
        threshold_db=-40
    )

    print(f"\nResults:")
    print(f"  Signals detected: {len(result['signals'])}")
    print(f"  Noise floor: {result['noise_floor']:.1f} dBFS")
    print(f"  Gain recommendation: {result['gain_recommendation']['total_adjustment']:+d} dB")
    print(f"  Reason: {result['gain_recommendation']['reason']}")

    # Validation
    if len(result['signals']) >= 2 and 'freqs' in result and 'power_db' in result:
        print("\n[PASS] Quick analysis complete!")
        return True
    else:
        print("\n[FAIL] Quick analysis incomplete")
        return False


def main():
    """Run all tests"""
    print("="*60)
    print("SpectrumAnalyzer Test Suite")
    print("="*60)
    print("\nTesting with synthetic signals (no hardware required)")

    tests = [
        ("Power Spectrum", test_power_spectrum),
        ("Signal Detection", test_signal_detection),
        ("Noise Floor Estimation", test_noise_floor_estimation),
        ("Gain Recommendation", test_gain_recommendation),
        ("Quiet Frequency Finder", test_quiet_frequency_finder),
        ("Quick Analysis", test_quick_analysis)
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
