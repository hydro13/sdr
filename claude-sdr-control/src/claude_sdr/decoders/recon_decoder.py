"""
Recon Decoder - Frequency scanner using FFT-based signal detection.

Algorithm:
1. Sweep across frequency range using Gateway frequency changes
2. At each frequency, compute FFT and detect signals above noise floor
3. Log detected signals with frequency, signal strength, and band info
4. Format as JSON lines compatible with existing ReconParser

This decoder produces real spectrum scan results from the HackRF,
similar to the PortaPack Recon app.
"""

import json
import logging
from datetime import datetime
from typing import List, Optional

import numpy as np

from .base import BaseDecoder

logger = logging.getLogger(__name__)


# Common scan presets (start MHz, end MHz, step MHz, description)
SCAN_PRESETS = {
    'fm_broadcast': (87.5e6, 108e6, 0.2e6, "FM Broadcast Band"),
    'airband': (118e6, 137e6, 0.025e6, "Aviation Band"),
    'vhf_marine': (156e6, 162e6, 0.025e6, "Marine VHF"),
    '2m_ham': (144e6, 148e6, 0.025e6, "2m Amateur Radio"),
    'ism_433': (433e6, 435e6, 0.025e6, "ISM 433 MHz"),
    'pmr446': (446e6, 446.2e6, 0.0125e6, "PMR446"),
    '70cm_ham': (430e6, 440e6, 0.025e6, "70cm Amateur Radio"),
    'ism_868': (868e6, 870e6, 0.025e6, "ISM 868 MHz"),
    'wideband': (25e6, 1700e6, 1e6, "Wideband Sweep"),
}


class ReconDecoder(BaseDecoder):
    """Frequency scanner using FFT signal detection."""

    name = "recon"
    default_frequency = 100e6      # Start frequency
    default_sample_rate = 2e6      # 2 MSPS (covers 2 MHz bandwidth per step)
    default_lna_gain = 16
    default_vga_gain = 20

    def __init__(self):
        super().__init__()
        self.fft_size = 4096
        self.scan_start = 87.5e6   # Default: FM band
        self.scan_end = 108e6
        self.scan_step = 0.2e6
        self.squelch_db = -50.0    # dBFS threshold
        self.scanning = False
        self.current_scan_freq = None
        self.signals_found = 0

    def configure_scan(self, start_mhz: float = None, end_mhz: float = None,
                       step_mhz: float = None, squelch_db: float = None,
                       preset: str = None):
        """Configure scan range. Call before run()."""
        if preset and preset in SCAN_PRESETS:
            self.scan_start, self.scan_end, self.scan_step, desc = SCAN_PRESETS[preset]
            logger.info(f"[recon] Preset '{preset}': {desc}")
        else:
            if start_mhz is not None:
                self.scan_start = start_mhz * 1e6
            if end_mhz is not None:
                self.scan_end = end_mhz * 1e6
            if step_mhz is not None:
                self.scan_step = step_mhz * 1e6

        if squelch_db is not None:
            self.squelch_db = squelch_db

        self.frequency = self.scan_start

    async def decode_iq(self, iq_samples: np.ndarray) -> List[str]:
        """
        Analyze IQ samples with FFT and detect signals.

        Returns JSON lines for ReconParser.
        """
        lines = []

        # Compute FFT in chunks
        num_samples = len(iq_samples)
        chunk_size = self.fft_size
        num_chunks = num_samples // chunk_size

        # Average multiple FFT chunks for better SNR
        if num_chunks == 0:
            return lines

        power_sum = np.zeros(chunk_size)
        for i in range(min(num_chunks, 10)):
            start = i * chunk_size
            chunk = iq_samples[start:start + chunk_size]

            # Apply Hanning window
            windowed = chunk * np.hanning(chunk_size)

            # FFT
            fft_result = np.fft.fftshift(np.fft.fft(windowed))
            power = np.abs(fft_result) ** 2

            # Avoid log of zero
            power = np.maximum(power, 1e-20)
            power_sum += 10 * np.log10(power)

        # Average power spectrum (dBFS)
        avg_power = power_sum / min(num_chunks, 10)

        # Frequency axis for this center frequency
        freq_axis = np.linspace(
            self.frequency - self.sample_rate / 2,
            self.frequency + self.sample_rate / 2,
            chunk_size
        )

        # Detect signals above squelch
        noise_floor = np.median(avg_power)
        threshold = max(self.squelch_db, noise_floor + 6)  # At least 6 dB above noise

        # Find peaks above threshold
        above_threshold = avg_power > threshold
        if np.any(above_threshold):
            # Find contiguous regions above threshold
            regions = self._find_signal_regions(avg_power, freq_axis, threshold)

            for center_freq, peak_power, bandwidth in regions:
                freq_mhz = center_freq / 1e6
                bw_khz = bandwidth / 1e3

                # Determine modulation type (basic heuristic)
                modulation = self._guess_modulation(bw_khz)

                signal_data = {
                    'frequency': round(freq_mhz, 4),
                    'signal_strength': round(float(peak_power), 1),
                    'bandwidth': round(bw_khz, 1),
                    'modulation': modulation,
                    'description': f"Signal at {freq_mhz:.3f} MHz",
                }

                lines.append(json.dumps(signal_data))
                self.signals_found += 1

        # If scanning, advance to next frequency
        if self.scanning and self.gateway_ws:
            next_freq = self.frequency + self.scan_step
            if next_freq > self.scan_end:
                next_freq = self.scan_start  # Loop back

            # Report scan progress
            progress = ((self.frequency - self.scan_start) /
                        max(self.scan_end - self.scan_start, 1)) * 100
            progress_data = {
                'type': 'scan_progress',
                'current_freq': round(self.frequency / 1e6, 4),
                'progress': round(progress, 1)
            }
            lines.append(json.dumps(progress_data))

            # Request frequency change
            await self.change_frequency(next_freq)

        return lines

    def _find_signal_regions(self, power_db: np.ndarray, freqs: np.ndarray,
                             threshold: float) -> list:
        """Find contiguous signal regions above threshold."""
        regions = []
        above = power_db > threshold
        in_signal = False
        start_idx = 0

        for i in range(len(above)):
            if above[i] and not in_signal:
                start_idx = i
                in_signal = True
            elif not above[i] and in_signal:
                # End of signal region
                peak_idx = start_idx + np.argmax(power_db[start_idx:i])
                center_freq = freqs[peak_idx]
                peak_power = power_db[peak_idx]
                bandwidth = freqs[i-1] - freqs[start_idx]
                regions.append((center_freq, peak_power, bandwidth))
                in_signal = False

        # Handle signal at end of array
        if in_signal:
            peak_idx = start_idx + np.argmax(power_db[start_idx:])
            center_freq = freqs[peak_idx]
            peak_power = power_db[peak_idx]
            bandwidth = freqs[-1] - freqs[start_idx]
            regions.append((center_freq, peak_power, bandwidth))

        return regions

    def _guess_modulation(self, bandwidth_khz: float) -> str:
        """Guess modulation type from signal bandwidth (heuristic)."""
        if bandwidth_khz < 10:
            return "NFM"   # Narrow FM
        elif bandwidth_khz < 25:
            return "NFM"   # Standard NFM
        elif bandwidth_khz < 100:
            return "FM"    # Voice FM
        elif bandwidth_khz < 250:
            return "WFM"   # Wideband FM (broadcast)
        else:
            return "WFM"   # Very wide

    def start_scan(self):
        """Enable scanning mode (frequency sweep)."""
        self.scanning = True
        self.frequency = self.scan_start
        logger.info(f"[recon] Scanning: {self.scan_start/1e6:.1f} - "
                     f"{self.scan_end/1e6:.1f} MHz, step {self.scan_step/1e3:.1f} kHz")

    def stop_scan(self):
        """Stop scanning mode (stay on current frequency)."""
        self.scanning = False

    def get_status(self) -> dict:
        status = super().get_status()
        status.update({
            'scanning': self.scanning,
            'scan_start_mhz': self.scan_start / 1e6,
            'scan_end_mhz': self.scan_end / 1e6,
            'scan_step_khz': self.scan_step / 1e3,
            'squelch_db': self.squelch_db,
            'signals_found': self.signals_found,
            'presets': list(SCAN_PRESETS.keys())
        })
        return status
