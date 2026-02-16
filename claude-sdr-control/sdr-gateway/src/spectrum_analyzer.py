"""
Spectrum Analyzer for SDR Gateway

Analyzes RF spectrum from IQ samples for signal detection, noise floor estimation,
and optimization recommendations.

Phase 4 - Intelligence (Smart Scheduling)
"""

import numpy as np
from scipy import signal
from typing import List, Tuple, Dict, Optional
import logging

logger = logging.getLogger('spectrum_analyzer')


class SpectrumAnalyzer:
    """
    Analyzes RF spectrum for signal detection and optimization

    Features:
    - Power spectrum calculation (FFT-based)
    - Signal detection (peak finding with threshold)
    - Noise floor estimation (median power)
    - Auto-gain recommendation
    - Frequency recommendation (find quiet channels)
    """

    def __init__(self, fft_size: int = 4096):
        """
        Initialize SpectrumAnalyzer

        Args:
            fft_size: FFT size for spectrum analysis (larger = better frequency resolution)
        """
        self.fft_size = fft_size
        self.last_spectrum: Optional[np.ndarray] = None
        self.last_freqs: Optional[np.ndarray] = None

        logger.info(f"SpectrumAnalyzer initialized (FFT size: {fft_size})")

    def compute_power_spectrum(
        self,
        iq_samples: np.ndarray,
        sample_rate: float,
        apply_window: bool = True
    ) -> Tuple[np.ndarray, np.ndarray]:
        """
        Compute power spectrum from IQ samples

        Args:
            iq_samples: Complex IQ samples (numpy array of complex64/128)
            sample_rate: Sample rate in Hz
            apply_window: Apply Hann window to reduce spectral leakage

        Returns:
            (frequencies, power_db) tuple
            - frequencies: Frequency bins in Hz (relative to center)
            - power_db: Power spectral density in dBFS
        """
        # Ensure complex numpy array
        if not isinstance(iq_samples, np.ndarray):
            iq_samples = np.array(iq_samples, dtype=np.complex64)

        # Apply window to reduce spectral leakage
        if apply_window:
            window = signal.windows.hann(len(iq_samples))
            windowed = iq_samples * window
        else:
            windowed = iq_samples

        # Compute FFT (use fft_size, zero-pad if needed)
        spectrum = np.fft.fftshift(np.fft.fft(windowed, n=self.fft_size))

        # Compute power (magnitude squared)
        power = np.abs(spectrum) ** 2

        # Normalize by FFT size (FFT has inherent gain of N)
        # This converts power to power spectral density
        power_normalized = power / (self.fft_size ** 2)

        # Convert to dBFS (decibels relative to full scale)
        # 0 dBFS = full scale (maximum signal = 1.0 RMS)
        # Noise floor should be around -80 to -70 dBFS
        # Strong signals around -40 to -30 dBFS
        power_db = 10 * np.log10(power_normalized + 1e-10)

        # Frequency bins (relative to center frequency)
        freqs = np.fft.fftshift(np.fft.fftfreq(self.fft_size, d=1.0/sample_rate))

        # Cache for later analysis
        self.last_spectrum = power_db
        self.last_freqs = freqs

        logger.debug(f"Power spectrum computed: {len(freqs)} bins, {sample_rate/1e6:.1f} MSPS")
        logger.debug(f"  Power range: {np.min(power_db):.1f} to {np.max(power_db):.1f} dBFS")

        return freqs, power_db

    def detect_signals(
        self,
        power_db: Optional[np.ndarray] = None,
        threshold_db: float = -60,
        min_distance: int = 10
    ) -> List[Tuple[int, float, float]]:
        """
        Detect signals above threshold in power spectrum

        Args:
            power_db: Power spectrum in dB (uses last computed if None)
            threshold_db: Threshold in dBFS (default: -60 dBFS)
            min_distance: Minimum distance between peaks (bins)

        Returns:
            List of (bin_index, frequency_hz, power_db) for detected signals
        """
        # Use last computed spectrum if not provided
        if power_db is None:
            if self.last_spectrum is None:
                logger.warning("No spectrum computed yet - call compute_power_spectrum() first")
                return []
            power_db = self.last_spectrum
            freqs = self.last_freqs
        else:
            # If power_db provided without compute_power_spectrum(), we don't have freqs
            if self.last_freqs is None or len(self.last_freqs) != len(power_db):
                # Generate frequency axis (assume centered)
                freqs = np.arange(len(power_db)) - len(power_db) // 2
            else:
                freqs = self.last_freqs

        # Find peaks above threshold
        peaks, properties = signal.find_peaks(
            power_db,
            height=threshold_db,
            distance=min_distance
        )

        # Create result list with frequency information
        signals = []
        for idx in peaks:
            freq_hz = freqs[idx]
            power = power_db[idx]
            signals.append((idx, freq_hz, power))

        logger.info(f"Signal detection: {len(signals)} signals above {threshold_db} dBFS")
        for idx, freq, pwr in signals:
            logger.debug(f"  Signal @ {freq/1e6:+.3f} MHz: {pwr:.1f} dBFS")

        return signals

    def estimate_noise_floor(
        self,
        power_db: Optional[np.ndarray] = None,
        method: str = 'median'
    ) -> float:
        """
        Estimate noise floor from power spectrum

        Args:
            power_db: Power spectrum in dB (uses last computed if None)
            method: Estimation method ('median', 'percentile', 'mean_lower')

        Returns:
            Estimated noise floor in dBFS
        """
        # Use last computed spectrum if not provided
        if power_db is None:
            if self.last_spectrum is None:
                logger.warning("No spectrum computed yet - call compute_power_spectrum() first")
                return -80.0  # Default fallback
            power_db = self.last_spectrum

        if method == 'median':
            # Median is robust to outliers (signals)
            noise_floor = np.median(power_db)

        elif method == 'percentile':
            # 10th percentile (assumes signals are <10% of spectrum)
            noise_floor = np.percentile(power_db, 10)

        elif method == 'mean_lower':
            # Mean of lower 50% of spectrum (below median)
            median = np.median(power_db)
            lower_half = power_db[power_db < median]
            noise_floor = np.mean(lower_half)

        else:
            logger.warning(f"Unknown method '{method}', using median")
            noise_floor = np.median(power_db)

        logger.info(f"Noise floor estimate ({method}): {noise_floor:.1f} dBFS")

        return noise_floor

    def recommend_gain(
        self,
        power_db: Optional[np.ndarray] = None,
        target_peak: float = -30,
        target_noise: float = -70
    ) -> Dict[str, int]:
        """
        Recommend optimal gain settings based on spectrum

        Analyzes current signal levels and recommends gain adjustments to:
        - Prevent clipping (max signal below target_peak)
        - Maintain good SNR (noise floor near target_noise)

        Args:
            power_db: Power spectrum in dB (uses last computed if None)
            target_peak: Target peak power in dBFS (default: -30)
            target_noise: Target noise floor in dBFS (default: -70)

        Returns:
            Dictionary with gain recommendations:
            {
                'lna_adjustment': int (dB change, -40 to +40),
                'vga_adjustment': int (dB change, -62 to +62),
                'total_adjustment': int (dB change),
                'reason': str (explanation)
            }
        """
        # Use last computed spectrum if not provided
        if power_db is None:
            if self.last_spectrum is None:
                logger.warning("No spectrum computed yet - call compute_power_spectrum() first")
                return {
                    'lna_adjustment': 0,
                    'vga_adjustment': 0,
                    'total_adjustment': 0,
                    'reason': 'No spectrum data available'
                }
            power_db = self.last_spectrum

        # Analyze current spectrum
        max_power = np.max(power_db)
        noise_floor = self.estimate_noise_floor(power_db, method='median')

        # Calculate adjustments
        peak_adjustment = target_peak - max_power
        noise_adjustment = target_noise - noise_floor

        # Decision logic
        if max_power > -10:
            # Clipping risk - reduce gain
            total_adjustment = int(np.clip(peak_adjustment, -40, 0))
            reason = f"Risk of clipping (peak: {max_power:.1f} dBFS)"

        elif max_power < -60:
            # Very weak signal - increase gain
            total_adjustment = int(np.clip(peak_adjustment, 0, 40))
            reason = f"Weak signal (peak: {max_power:.1f} dBFS)"

        elif noise_floor > -50:
            # Noise floor too high - reduce gain
            total_adjustment = int(np.clip(noise_adjustment, -40, 0))
            reason = f"High noise floor ({noise_floor:.1f} dBFS)"

        else:
            # Balanced - small adjustment to optimize
            total_adjustment = int(np.clip((peak_adjustment + noise_adjustment) / 2, -10, 10))
            reason = f"Fine-tuning (peak: {max_power:.1f}, noise: {noise_floor:.1f} dBFS)"

        # Distribute between LNA and VGA (prefer LNA for large adjustments)
        if abs(total_adjustment) <= 20:
            # Small adjustment - use VGA only
            lna_adj = 0
            vga_adj = total_adjustment
        else:
            # Large adjustment - split between LNA and VGA
            lna_adj = int(total_adjustment * 0.6)  # 60% to LNA
            vga_adj = total_adjustment - lna_adj   # 40% to VGA

        recommendation = {
            'lna_adjustment': lna_adj,
            'vga_adjustment': vga_adj,
            'total_adjustment': total_adjustment,
            'reason': reason,
            'current_peak': max_power,
            'current_noise_floor': noise_floor
        }

        logger.info(f"Gain recommendation: {total_adjustment:+d} dB ({reason})")
        logger.info(f"  LNA: {lna_adj:+d} dB, VGA: {vga_adj:+d} dB")

        return recommendation

    def find_quiet_frequencies(
        self,
        power_db: Optional[np.ndarray] = None,
        freqs: Optional[np.ndarray] = None,
        num_channels: int = 5,
        channel_width: float = 2e6
    ) -> List[Tuple[float, float]]:
        """
        Find quiet frequency channels (low power) in spectrum

        Useful for recommending frequencies for new applications.

        Args:
            power_db: Power spectrum in dB (uses last computed if None)
            freqs: Frequency bins in Hz (uses last computed if None)
            num_channels: Number of quiet channels to find
            channel_width: Channel width in Hz (for averaging)

        Returns:
            List of (center_frequency, avg_power_db) for quietest channels
        """
        # Use last computed spectrum if not provided
        if power_db is None or freqs is None:
            if self.last_spectrum is None or self.last_freqs is None:
                logger.warning("No spectrum computed yet - call compute_power_spectrum() first")
                return []
            power_db = self.last_spectrum
            freqs = self.last_freqs

        # Calculate bins per channel
        freq_resolution = freqs[1] - freqs[0]  # Hz per bin
        bins_per_channel = int(channel_width / freq_resolution)

        if bins_per_channel < 1:
            bins_per_channel = 1

        # Slide window across spectrum, compute average power per channel
        channels = []

        for i in range(0, len(power_db) - bins_per_channel, bins_per_channel // 2):
            # Window for this channel
            window = power_db[i:i+bins_per_channel]
            avg_power = np.mean(window)
            center_freq = freqs[i + bins_per_channel // 2]

            channels.append((center_freq, avg_power))

        # Sort by power (ascending - quietest first)
        channels.sort(key=lambda x: x[1])

        # Return top N quietest channels
        quiet_channels = channels[:num_channels]

        logger.info(f"Found {num_channels} quiet channels (width: {channel_width/1e6:.1f} MHz)")
        for freq, power in quiet_channels:
            logger.info(f"  {freq/1e6:+.3f} MHz: {power:.1f} dBFS")

        return quiet_channels

    def get_stats(self) -> Dict:
        """
        Get spectrum analyzer statistics

        Returns:
            Statistics dictionary
        """
        if self.last_spectrum is None:
            return {
                'spectrum_computed': False,
                'fft_size': self.fft_size
            }

        return {
            'spectrum_computed': True,
            'fft_size': self.fft_size,
            'num_bins': len(self.last_spectrum),
            'power_range': {
                'min': float(np.min(self.last_spectrum)),
                'max': float(np.max(self.last_spectrum)),
                'mean': float(np.mean(self.last_spectrum))
            },
            'noise_floor': float(self.estimate_noise_floor())
        }

    def reset(self):
        """
        Reset analyzer state (for testing)
        """
        self.last_spectrum = None
        self.last_freqs = None
        logger.info("SpectrumAnalyzer reset")


# Convenience function for quick spectrum analysis
def quick_spectrum_analysis(
    iq_samples: np.ndarray,
    sample_rate: float,
    fft_size: int = 4096,
    threshold_db: float = -60
) -> Dict:
    """
    Quick one-shot spectrum analysis

    Args:
        iq_samples: Complex IQ samples
        sample_rate: Sample rate in Hz
        fft_size: FFT size
        threshold_db: Signal detection threshold

    Returns:
        Dictionary with analysis results:
        {
            'freqs': frequency bins,
            'power_db': power spectrum,
            'signals': detected signals,
            'noise_floor': estimated noise floor,
            'gain_recommendation': gain adjustment recommendation
        }
    """
    analyzer = SpectrumAnalyzer(fft_size=fft_size)

    freqs, power_db = analyzer.compute_power_spectrum(iq_samples, sample_rate)
    signals = analyzer.detect_signals(threshold_db=threshold_db)
    noise_floor = analyzer.estimate_noise_floor()
    gain_rec = analyzer.recommend_gain()

    return {
        'freqs': freqs,
        'power_db': power_db,
        'signals': signals,
        'noise_floor': noise_floor,
        'gain_recommendation': gain_rec,
        'stats': analyzer.get_stats()
    }
