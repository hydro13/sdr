"""
RDS Decoder - Decode FM Radio Data System from IQ samples.

Algorithm:
1. Tune HackRF to FM frequency (87.5-108 MHz)
2. FM demodulate (differentiate phase of IQ samples)
3. Extract 57 kHz RDS subcarrier (3rd harmonic of 19 kHz pilot)
4. BPSK demodulate at 1187.5 bps
5. Sync to RDS groups (26 bits per block, 4 blocks per group)
6. Decode Program Identification, Program Service name, Radio Text, PTY

Output format: JSON lines compatible with existing RDSParser.
"""

import json
import logging
from datetime import datetime
from typing import List, Optional

import numpy as np
from scipy import signal as scipy_signal

from .base import BaseDecoder

logger = logging.getLogger(__name__)


# RDS constants
RDS_SUBCARRIER = 57000      # Hz (3 * 19 kHz pilot)
RDS_BITRATE = 1187.5        # bps (57000 / 48)
FM_PILOT = 19000            # Hz
RDS_BLOCK_BITS = 26         # 16 data + 10 checkword
RDS_GROUP_BLOCKS = 4        # A, B, C, D blocks per group

# RDS offset words for syndrome checking
RDS_OFFSETS = {
    'A': 0x0FC,
    'B': 0x198,
    'C': 0x168,
    'Cp': 0x350,
    'D': 0x1B4,
}

# RDS PTY codes (Europe/World)
PTY_NAMES = {
    0: "None", 1: "News", 2: "Current Affairs", 3: "Information",
    4: "Sport", 5: "Education", 6: "Drama", 7: "Culture",
    8: "Science", 9: "Varied", 10: "Pop Music", 11: "Rock Music",
    12: "Easy Listening", 13: "Light Classical", 14: "Serious Classical",
    15: "Other Music", 16: "Weather", 17: "Finance", 18: "Children",
    19: "Social Affairs", 20: "Religion", 21: "Phone In", 22: "Travel",
    23: "Leisure", 24: "Jazz Music", 25: "Country Music", 26: "National Music",
    27: "Oldies Music", 28: "Folk Music", 29: "Documentary", 30: "Alarm Test",
    31: "Alarm"
}


class RDSDecoder(BaseDecoder):
    """Decode FM RDS data from IQ samples."""

    name = "rds"
    default_frequency = 100e6      # Default FM frequency
    default_sample_rate = 2e6      # 2 MSPS (HackRF minimum is 1 MSPS; decimate in software)
    default_lna_gain = 24
    default_vga_gain = 30

    def __init__(self):
        super().__init__()
        self.current_frequency_mhz = 100.0
        self.stations_found = 0
        self._rds_state = {}  # Per-frequency RDS state

        # DSP state (persistent across IQ batches)
        self._prev_phase = 0.0
        self._rds_buffer = np.array([], dtype=np.float64)
        self._bit_buffer = []
        self._synced = False
        self._sync_offset = 0

        # FM scanning state
        self.scan_mode = False
        self.fm_frequencies = []  # List of FM frequencies to scan
        self.current_scan_index = 0
        self.dwell_batches = 20  # Stay on each frequency for N batches
        self.batch_on_freq = 0

    def set_frequency_mhz(self, freq_mhz: float):
        """Set the FM frequency to decode."""
        self.current_frequency_mhz = freq_mhz
        self.frequency = freq_mhz * 1e6
        self._reset_dsp_state()

    def configure_fm_scan(self, start_mhz: float = 87.5, end_mhz: float = 108.0,
                          step_mhz: float = 0.2, dwell_seconds: float = 5.0):
        """Configure FM band scanning."""
        self.scan_mode = True
        self.fm_frequencies = []
        freq = start_mhz
        while freq <= end_mhz:
            self.fm_frequencies.append(freq)
            freq += step_mhz
        self.current_scan_index = 0
        # Calculate batches based on sample rate
        batch_duration = 0.5  # ~0.5s per batch
        self.dwell_batches = max(1, int(dwell_seconds / batch_duration))
        logger.info(f"[rds] FM scan configured: {start_mhz}-{end_mhz} MHz, "
                     f"{len(self.fm_frequencies)} frequencies, "
                     f"dwell {dwell_seconds}s per frequency")

    def _reset_dsp_state(self):
        """Reset DSP state when changing frequency."""
        self._prev_phase = 0.0
        self._rds_buffer = np.array([], dtype=np.float64)
        self._bit_buffer = []
        self._synced = False
        self._sync_offset = 0

    async def decode_iq(self, iq_samples: np.ndarray) -> List[str]:
        """
        Decode RDS from FM IQ samples.

        Returns JSON lines for RDSParser.
        """
        lines = []

        # 1. FM demodulation
        fm_audio = self._fm_demodulate(iq_samples)

        if len(fm_audio) < 100:
            return lines

        # 2. Estimate signal strength from IQ magnitude
        signal_power = np.mean(np.abs(iq_samples) ** 2)
        signal_strength_db = 10 * np.log10(max(signal_power, 1e-20))

        # 3. Check if FM signal is present (carrier detection)
        if signal_strength_db < -40:
            # Too weak, skip
            if self.scan_mode:
                self._advance_scan()
            return lines

        # 4. Detect 19 kHz pilot tone
        pilot_power = self._detect_pilot(fm_audio)
        is_stereo = pilot_power > 0.01

        # 5. Extract RDS subcarrier (57 kHz)
        rds_baseband = self._extract_rds_subcarrier(fm_audio)

        if len(rds_baseband) < 10:
            if self.scan_mode:
                self._advance_scan()
            return lines

        # 6. BPSK demodulate to get bits
        bits = self._bpsk_demodulate(rds_baseband)

        if bits:
            # 7. Try to decode RDS groups
            rds_data = self._decode_rds_groups(bits)

            if rds_data:
                # Format as JSON line for RDSParser
                station_data = {
                    'frequency': self.current_frequency_mhz,
                    'signal_strength': round(float(signal_strength_db), 1),
                    'stereo': is_stereo,
                }
                station_data.update(rds_data)
                lines.append(json.dumps(station_data))
                self.stations_found += 1

        # Even without RDS, report the station if signal is strong enough
        if not lines and signal_strength_db > -30:
            basic_data = {
                'frequency': self.current_frequency_mhz,
                'signal_strength': round(float(signal_strength_db), 1),
                'stereo': is_stereo,
                'ps_name': f"FM {self.current_frequency_mhz:.1f}",
            }
            lines.append(json.dumps(basic_data))

        # Advance scan if in scanning mode
        if self.scan_mode:
            self._advance_scan()

        return lines

    def _fm_demodulate(self, iq: np.ndarray) -> np.ndarray:
        """FM demodulation using phase differentiation."""
        # Compute instantaneous phase
        phase = np.angle(iq)

        # Differentiate phase (frequency is rate of change of phase)
        # Handle phase wrapping
        phase_diff = np.diff(phase)
        phase_diff = np.mod(phase_diff + np.pi, 2 * np.pi) - np.pi

        # Scale to audio range
        fm_audio = phase_diff / np.pi  # Normalize to [-1, 1]

        return fm_audio

    def _detect_pilot(self, fm_audio: np.ndarray) -> float:
        """Detect 19 kHz pilot tone strength (indicates stereo broadcast)."""
        if len(fm_audio) < 256:
            return 0.0

        # Bandpass filter around 19 kHz
        nyq = self.sample_rate / 2
        if nyq <= FM_PILOT:
            return 0.0

        low = (FM_PILOT - 500) / nyq
        high = (FM_PILOT + 500) / nyq
        if high >= 1.0:
            return 0.0

        try:
            b, a = scipy_signal.butter(4, [low, high], btype='band')
            pilot = scipy_signal.lfilter(b, a, fm_audio)
            return float(np.mean(pilot ** 2))
        except Exception:
            return 0.0

    def _extract_rds_subcarrier(self, fm_audio: np.ndarray) -> np.ndarray:
        """Extract and demodulate the 57 kHz RDS subcarrier."""
        nyq = self.sample_rate / 2

        if nyq <= RDS_SUBCARRIER + 3000:
            return np.array([])

        # Bandpass filter around 57 kHz (+/- 2.4 kHz for RDS bandwidth)
        low = (RDS_SUBCARRIER - 2400) / nyq
        high = (RDS_SUBCARRIER + 2400) / nyq
        if high >= 1.0 or low <= 0:
            return np.array([])

        try:
            b, a = scipy_signal.butter(4, [low, high], btype='band')
            rds_signal = scipy_signal.lfilter(b, a, fm_audio)

            # Mix down to baseband with 57 kHz carrier
            t = np.arange(len(rds_signal)) / self.sample_rate
            carrier = np.cos(2 * np.pi * RDS_SUBCARRIER * t)
            rds_baseband = rds_signal * carrier * 2  # Multiply and scale

            # Low-pass filter to RDS bandwidth (~2.4 kHz)
            cutoff = 2400 / nyq
            if cutoff >= 1.0:
                return rds_baseband
            b_lp, a_lp = scipy_signal.butter(4, cutoff, btype='low')
            rds_baseband = scipy_signal.lfilter(b_lp, a_lp, rds_baseband)

            # Decimate to ~4x RDS bitrate for bit extraction
            target_rate = RDS_BITRATE * 4
            decimation = max(1, int(self.sample_rate / target_rate))
            rds_baseband = rds_baseband[::decimation]

            return rds_baseband

        except Exception as e:
            logger.debug(f"[rds] RDS extraction error: {e}")
            return np.array([])

    def _bpsk_demodulate(self, rds_baseband: np.ndarray) -> List[int]:
        """BPSK demodulate RDS baseband signal to get bits."""
        if len(rds_baseband) < 10:
            return []

        # Simple threshold-based BPSK
        # Samples per bit
        effective_rate = self.sample_rate / max(1, int(self.sample_rate / (RDS_BITRATE * 4)))
        samples_per_bit = max(1, int(effective_rate / RDS_BITRATE))

        if samples_per_bit < 1:
            return []

        bits = []
        # Integrate over bit periods
        for i in range(0, len(rds_baseband) - samples_per_bit, samples_per_bit):
            bit_energy = np.sum(rds_baseband[i:i + samples_per_bit])
            bits.append(1 if bit_energy > 0 else 0)

        return bits

    def _decode_rds_groups(self, bits: List[int]) -> Optional[dict]:
        """
        Try to decode RDS groups from bit stream.

        An RDS group = 4 blocks of 26 bits each (16 data + 10 checkword).
        Returns dict of decoded RDS data or None.
        """
        if len(bits) < RDS_BLOCK_BITS * RDS_GROUP_BLOCKS:
            return None

        # Add new bits to buffer
        self._bit_buffer.extend(bits)

        # Keep buffer manageable
        if len(self._bit_buffer) > 10000:
            self._bit_buffer = self._bit_buffer[-5000:]

        result = {}

        # Try to find and decode groups
        for start_pos in range(0, len(self._bit_buffer) - RDS_BLOCK_BITS * 4, 1):
            group_bits = self._bit_buffer[start_pos:start_pos + RDS_BLOCK_BITS * 4]

            # Extract 4 blocks (16 data bits each)
            blocks = []
            valid = True
            for block_idx in range(4):
                block_start = block_idx * RDS_BLOCK_BITS
                block_data = group_bits[block_start:block_start + 16]
                if len(block_data) < 16:
                    valid = False
                    break

                # Convert bits to 16-bit integer
                value = 0
                for bit in block_data:
                    value = (value << 1) | bit
                blocks.append(value)

            if not valid or len(blocks) < 4:
                continue

            block_a, block_b, block_c, block_d = blocks

            # Block A = PI code (Program Identification)
            pi_code = f"{block_a:04X}"

            # Block B: Group type (4 bits) + B0 flag + TP + PTY (5 bits)
            group_type = (block_b >> 12) & 0x0F
            b0_flag = (block_b >> 11) & 0x01
            tp = (block_b >> 10) & 0x01
            pty = (block_b >> 5) & 0x1F

            result['pi_code'] = pi_code
            result['pty_code'] = pty
            result['tp'] = bool(tp)

            # Group Type 0: Basic tuning + PS name
            if group_type == 0:
                ta = (block_b >> 4) & 0x01
                result['ta'] = bool(ta)

                # PS name segment (2 chars from block D)
                segment = block_b & 0x03
                char1 = (block_d >> 8) & 0xFF
                char2 = block_d & 0xFF

                if 32 <= char1 <= 126 and 32 <= char2 <= 126:
                    # Build PS name from segments
                    ps_key = f"_ps_{pi_code}"
                    if ps_key not in self._rds_state:
                        self._rds_state[ps_key] = ['_'] * 8
                    ps_chars = self._rds_state[ps_key]
                    ps_chars[segment * 2] = chr(char1)
                    ps_chars[segment * 2 + 1] = chr(char2)
                    result['ps_name'] = ''.join(ps_chars).strip('_')

            # Group Type 2: Radio Text
            elif group_type == 2:
                segment = block_b & 0x0F
                ab_flag = (block_b >> 4) & 0x01

                rt_key = f"_rt_{pi_code}"
                if rt_key not in self._rds_state:
                    self._rds_state[rt_key] = ['_'] * 64

                if b0_flag == 0:  # Type 2A (4 chars per segment)
                    chars = [
                        (block_c >> 8) & 0xFF, block_c & 0xFF,
                        (block_d >> 8) & 0xFF, block_d & 0xFF
                    ]
                    for idx, ch in enumerate(chars):
                        pos = segment * 4 + idx
                        if pos < 64 and 32 <= ch <= 126:
                            self._rds_state[rt_key][pos] = chr(ch)

                    rt = ''.join(self._rds_state[rt_key]).strip('_').strip()
                    if len(rt) > 2:
                        result['radio_text'] = rt

            # If we got meaningful data, return it
            if 'pi_code' in result and ('ps_name' in result or 'radio_text' in result):
                # Remove the processed bits
                self._bit_buffer = self._bit_buffer[start_pos + RDS_BLOCK_BITS * 4:]
                return result

        return result if 'pi_code' in result else None

    def _advance_scan(self):
        """Advance to next FM frequency in scan mode."""
        self.batch_on_freq += 1
        if self.batch_on_freq >= self.dwell_batches:
            self.batch_on_freq = 0
            self.current_scan_index = (self.current_scan_index + 1) % len(self.fm_frequencies)
            new_freq = self.fm_frequencies[self.current_scan_index]
            self.current_frequency_mhz = new_freq
            self._reset_dsp_state()
            # Frequency change will be requested in next batch

    def get_status(self) -> dict:
        status = super().get_status()
        status.update({
            'current_frequency_mhz': self.current_frequency_mhz,
            'stations_found': self.stations_found,
            'scan_mode': self.scan_mode,
            'rds_state_entries': len(self._rds_state),
        })
        return status
