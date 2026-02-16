"""
Weather/SubGHz Decoder - Decode 433/868/915 MHz ISM band signals.

Algorithm:
1. Tune HackRF to ISM frequency (433.92 MHz default)
2. AM/OOK envelope detection (magnitude)
3. Pulse width analysis
4. Protocol matching (common weather station protocols)
5. Format as JSON lines for WeatherStationParser and SubGHzParser

Supported protocols (basic detection):
- OOK (On-Off Keying): Most weather stations, remotes, doorbells
- FSK (Frequency Shift Keying): Some weather stations, TPMS
- ASK (Amplitude Shift Keying): Car keys, garage openers

Note: For full protocol support, consider using rtl_433 as external decoder.
This built-in decoder handles common OOK protocols.
"""

import json
import logging
from datetime import datetime
from typing import List, Optional, Tuple

import numpy as np

from .base import BaseDecoder

logger = logging.getLogger(__name__)


# Common ISM frequencies
ISM_FREQUENCIES = {
    315e6: "US ISM 315 MHz",
    390e6: "US car keys",
    418e6: "EU car keys",
    433.92e6: "EU ISM 433 MHz",
    868.35e6: "EU ISM 868 MHz",
    915e6: "US ISM 915 MHz",
}

# Common pulse widths for weather protocols (in microseconds)
PROTOCOL_SIGNATURES = {
    'acurite': {'short': 200, 'long': 400, 'gap': 600, 'bits': 56},
    'fine_offset': {'short': 500, 'long': 1000, 'gap': 500, 'bits': 40},
    'lacrosse': {'short': 550, 'long': 1400, 'gap': 1000, 'bits': 44},
    'oregon_v1': {'short': 480, 'long': 960, 'gap': 480, 'bits': 32},
    'princeton': {'short': 350, 'long': 1050, 'gap': 350, 'bits': 24},
}


class WeatherDecoder(BaseDecoder):
    """Decode OOK/ASK weather station and SubGHz signals."""

    name = "weather"
    default_frequency = 433.92e6   # EU ISM band
    default_sample_rate = 1e6      # 1 MSPS (sufficient for OOK)
    default_lna_gain = 24
    default_vga_gain = 32

    def __init__(self):
        super().__init__()
        self.signals_decoded = 0
        self.signal_count = 0
        self.mode = 'weather'  # 'weather' or 'subghz'
        self._prev_magnitude = None
        # Tracking for signal deduplication
        self._recent_signals = {}  # hash -> timestamp

    def set_mode(self, mode: str):
        """Set decoder mode: 'weather' or 'subghz'."""
        self.mode = mode
        logger.info(f"[weather] Mode set to: {mode}")

    async def decode_iq(self, iq_samples: np.ndarray) -> List[str]:
        """
        Decode OOK/ASK signals from IQ samples.

        Returns JSON lines for WeatherStationParser or SubGHzParser.
        """
        lines = []

        # AM demodulation (compute magnitude envelope)
        magnitude = np.abs(iq_samples)

        # Low-pass filter the envelope (smooth out noise)
        kernel_size = max(1, int(self.sample_rate / 200000))  # ~5µs smoothing
        if kernel_size > 1:
            kernel = np.ones(kernel_size) / kernel_size
            magnitude = np.convolve(magnitude, kernel, mode='same')

        # Adaptive threshold
        noise_floor = np.median(magnitude)
        threshold = noise_floor + 2 * np.std(magnitude[magnitude < np.percentile(magnitude, 75)])
        if threshold < 0.02:
            threshold = 0.02

        # Detect signal bursts
        bursts = self._detect_bursts(magnitude, threshold)

        for burst_start, burst_end, peak_power in bursts:
            # Extract pulse train from this burst
            burst_mag = magnitude[burst_start:burst_end]
            pulses = self._extract_pulses(burst_mag, threshold)

            if len(pulses) < 8:  # Need at least 8 pulses for meaningful data
                continue

            # Analyze pulse widths
            protocol, bits = self._analyze_pulses(pulses)

            if bits is not None and len(bits) >= 16:
                signal_power_db = 10 * np.log10(max(float(peak_power ** 2), 1e-20))

                if self.mode == 'weather':
                    line = self._format_weather(protocol, bits, signal_power_db)
                else:
                    line = self._format_subghz(protocol, bits, signal_power_db)

                if line:
                    # Deduplicate (same signal within 2 seconds)
                    sig_hash = hash(line)
                    now = datetime.now().timestamp()
                    if sig_hash not in self._recent_signals or \
                       now - self._recent_signals[sig_hash] > 2.0:
                        self._recent_signals[sig_hash] = now
                        lines.append(line)
                        self.signals_decoded += 1

        # Clean up old dedup entries
        now = datetime.now().timestamp()
        self._recent_signals = {k: v for k, v in self._recent_signals.items()
                                if now - v < 10.0}

        return lines

    def _detect_bursts(self, magnitude: np.ndarray, threshold: float) -> list:
        """Detect signal bursts (periods of continuous activity above threshold)."""
        bursts = []
        above = magnitude > threshold
        in_burst = False
        burst_start = 0
        min_burst_samples = int(self.sample_rate * 0.001)  # 1ms minimum
        max_gap_samples = int(self.sample_rate * 0.002)    # 2ms max gap

        gap_count = 0

        for i in range(len(above)):
            if above[i]:
                if not in_burst:
                    burst_start = i
                    in_burst = True
                gap_count = 0
            else:
                if in_burst:
                    gap_count += 1
                    if gap_count > max_gap_samples:
                        burst_end = i - gap_count
                        if burst_end - burst_start > min_burst_samples:
                            peak = np.max(magnitude[burst_start:burst_end])
                            bursts.append((burst_start, burst_end, peak))
                        in_burst = False
                        gap_count = 0

        # Handle burst at end
        if in_burst:
            burst_end = len(magnitude)
            if burst_end - burst_start > min_burst_samples:
                peak = np.max(magnitude[burst_start:burst_end])
                bursts.append((burst_start, burst_end, peak))

        return bursts[:20]  # Limit to 20 bursts per batch

    def _extract_pulses(self, burst_mag: np.ndarray, threshold: float) -> List[Tuple[int, int]]:
        """Extract individual pulses (high/low durations) from a burst."""
        pulses = []
        above = burst_mag > threshold
        state = above[0] if len(above) > 0 else False
        start = 0

        for i in range(1, len(above)):
            if above[i] != state:
                duration_us = int((i - start) * 1e6 / self.sample_rate)
                pulses.append((1 if state else 0, duration_us))
                state = above[i]
                start = i

        # Last pulse
        if len(above) > 0:
            duration_us = int((len(above) - start) * 1e6 / self.sample_rate)
            pulses.append((1 if state else 0, duration_us))

        return pulses

    def _analyze_pulses(self, pulses: List[Tuple[int, int]]) -> Tuple[Optional[str], Optional[List[int]]]:
        """
        Analyze pulse train and extract bits.

        Returns (protocol_name, bits) or (None, None).
        """
        # Get only high pulses (the actual data)
        high_pulses = [dur for level, dur in pulses if level == 1]
        low_pulses = [dur for level, dur in pulses if level == 0]

        if len(high_pulses) < 8:
            return None, None

        # Determine short/long threshold
        all_durations = high_pulses
        if len(all_durations) < 2:
            return None, None

        # Find natural clustering of pulse widths
        sorted_dur = sorted(all_durations)
        median_dur = sorted_dur[len(sorted_dur) // 2]

        # Simple threshold: midpoint between short and long
        short_pulses = [d for d in all_durations if d < median_dur]
        long_pulses = [d for d in all_durations if d >= median_dur]

        if not short_pulses or not long_pulses:
            return None, None

        short_avg = np.mean(short_pulses)
        long_avg = np.mean(long_pulses)
        bit_threshold = (short_avg + long_avg) / 2

        # Extract bits (short pulse = 0, long pulse = 1 - common OOK encoding)
        bits = []
        for level, dur in pulses:
            if level == 1:  # Only data pulses
                bits.append(1 if dur > bit_threshold else 0)

        # Try to match protocol
        protocol = self._match_protocol(short_avg, long_avg, len(bits))

        return protocol, bits

    def _match_protocol(self, short_us: float, long_us: float, num_bits: int) -> str:
        """Try to match pulse widths to known protocols."""
        best_match = 'unknown'
        best_score = float('inf')

        for name, sig in PROTOCOL_SIGNATURES.items():
            # Score based on pulse width similarity
            short_diff = abs(short_us - sig['short']) / sig['short']
            long_diff = abs(long_us - sig['long']) / sig['long']
            bits_diff = abs(num_bits - sig['bits']) / sig['bits']

            score = short_diff + long_diff + bits_diff

            if score < best_score and score < 1.0:  # Max 100% deviation
                best_score = score
                best_match = name

        return best_match

    def _format_weather(self, protocol: str, bits: List[int],
                        signal_db: float) -> Optional[str]:
        """Format decoded bits as WeatherStationParser JSON."""
        self.signal_count += 1
        raw_hex = self._bits_to_hex(bits)

        # Basic weather data extraction (protocol-specific)
        data = {
            'sensor_id': f"HRF-{raw_hex[:4] if len(raw_hex) >= 4 else 'UNKNOWN'}",
            'model': protocol.replace('_', ' ').title() if protocol != 'unknown' else 'Unknown Sensor',
            'protocol': protocol,
            'frequency': self.frequency / 1e6,
            'temperature': None,
            'humidity': None,
            'battery_ok': True,
        }

        # Try to extract temperature from common positions
        if protocol in ('acurite', 'fine_offset', 'lacrosse') and len(bits) >= 24:
            # Many protocols encode temp in bits 12-23 (varies by protocol)
            temp_bits = bits[12:24] if len(bits) >= 24 else bits[8:20]
            temp_raw = 0
            for b in temp_bits:
                temp_raw = (temp_raw << 1) | b

            # Common encoding: offset binary, 0.1°C resolution
            temp_c = (temp_raw - 400) / 10.0  # Typical offset
            if -40 <= temp_c <= 60:
                data['temperature'] = round(temp_c, 1)

            # Humidity often in bits 24-31
            if len(bits) >= 32:
                hum_bits = bits[24:32]
                humidity = 0
                for b in hum_bits:
                    humidity = (humidity << 1) | b
                if 0 <= humidity <= 100:
                    data['humidity'] = humidity

        return json.dumps(data)

    def _format_subghz(self, protocol: str, bits: List[int],
                       signal_db: float) -> Optional[str]:
        """Format decoded bits as SubGHzParser JSON."""
        self.signal_count += 1
        raw_hex = self._bits_to_hex(bits)

        data = {
            'capture_id': f"HRF-{self.signal_count:04d}",
            'frequency': self.frequency / 1e6,
            'protocol': protocol,
            'modulation': 'OOK',
            'raw_data': raw_hex,
            'bit_length': len(bits),
            'rssi': round(signal_db, 1),
            'device_type': self._guess_device_type(protocol, bits),
            'rolling_code': protocol == 'keeloq',
            'repeat_count': 1,
        }

        return json.dumps(data)

    def _bits_to_hex(self, bits: List[int]) -> str:
        """Convert bits to hex string."""
        hex_str = ""
        for i in range(0, len(bits) - 3, 4):
            val = bits[i] * 8 + bits[i+1] * 4 + bits[i+2] * 2 + bits[i+3]
            hex_str += format(val, 'X')
        return hex_str

    def _guess_device_type(self, protocol: str, bits: List[int]) -> str:
        """Guess device type from protocol and data."""
        if protocol in ('acurite', 'fine_offset', 'lacrosse', 'oregon_v1'):
            return 'weather_sensor'
        elif protocol == 'keeloq':
            return 'car_key'
        elif protocol == 'princeton':
            return 'remote'
        else:
            return 'unknown'

    def get_status(self) -> dict:
        status = super().get_status()
        status.update({
            'mode': self.mode,
            'signals_decoded': self.signals_decoded,
            'ism_frequency': ISM_FREQUENCIES.get(self.frequency, f"{self.frequency/1e6} MHz"),
        })
        return status
