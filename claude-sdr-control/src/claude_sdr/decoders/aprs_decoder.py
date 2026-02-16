"""
APRS Decoder - Decode Amateur Packet Radio from 144.800 MHz.

Algorithm:
1. Tune HackRF to 144.800 MHz (EU APRS frequency)
2. FM demodulate
3. Bell 202 AFSK demodulation (1200/2200 Hz tones, 1200 baud)
4. NRZI decoding
5. HDLC frame extraction (flag, address, control, PID, info, FCS)
6. Format as APRS packets for existing APRSParser

The APRS protocol uses AX.25 over FM radio at 1200 baud AFSK.
"""

import json
import logging
from datetime import datetime
from typing import List, Optional

import numpy as np
from scipy import signal as scipy_signal

from .base import BaseDecoder

logger = logging.getLogger(__name__)


# APRS constants
APRS_FREQ_EU = 144.8e6    # 144.800 MHz (Europe)
APRS_FREQ_US = 144.39e6   # 144.390 MHz (North America)
AFSK_BAUD = 1200           # 1200 baud
AFSK_MARK = 1200           # Hz (mark tone = 1)
AFSK_SPACE = 2200          # Hz (space tone = 0)
HDLC_FLAG = 0x7E           # 01111110


class APRSDecoder(BaseDecoder):
    """Decode APRS AX.25 packets from FM IQ samples."""

    name = "aprs"
    default_frequency = APRS_FREQ_EU   # 144.800 MHz (EU)
    default_sample_rate = 2e6          # 2 MSPS (HackRF minimum is 1 MSPS; decimate in software)
    default_lna_gain = 24
    default_vga_gain = 30

    def __init__(self, region: str = 'eu'):
        super().__init__()
        self.region = region
        if region == 'us':
            self.frequency = APRS_FREQ_US
            self.default_frequency = APRS_FREQ_US

        self.packets_decoded = 0
        self.crc_failures = 0

        # DSP state
        self._audio_rate = 48000  # Target audio sample rate after FM demod
        self._mark_filter = None
        self._space_filter = None
        self._init_filters()

    def _init_filters(self):
        """Initialize bandpass filters for AFSK tones."""
        nyq = self._audio_rate / 2
        bw = 200  # Filter bandwidth around each tone

        # Mark tone (1200 Hz) bandpass
        low_mark = max(0.001, (AFSK_MARK - bw) / nyq)
        high_mark = min(0.999, (AFSK_MARK + bw) / nyq)
        self._mark_b, self._mark_a = scipy_signal.butter(4, [low_mark, high_mark], btype='band')

        # Space tone (2200 Hz) bandpass
        low_space = max(0.001, (AFSK_SPACE - bw) / nyq)
        high_space = min(0.999, (AFSK_SPACE + bw) / nyq)
        self._space_b, self._space_a = scipy_signal.butter(4, [low_space, high_space], btype='band')

    async def decode_iq(self, iq_samples: np.ndarray) -> List[str]:
        """
        Decode APRS packets from IQ samples.

        Returns list of APRS packet strings for APRSParser.
        """
        lines = []

        # 1. Decimate IQ to narrow bandwidth around APRS channel
        # HackRF delivers 2 MSPS but APRS is narrowband (12.5 kHz)
        # Decimate to ~48 kHz before FM demod
        decimation_iq = max(1, int(self.sample_rate / self._audio_rate))
        if decimation_iq > 1:
            # Low-pass filter before decimation to avoid aliasing
            nyq = self.sample_rate / 2
            cutoff = (self._audio_rate / 2) / nyq
            if cutoff < 1.0:
                try:
                    b, a = scipy_signal.butter(4, cutoff, btype='low')
                    iq_filtered = scipy_signal.lfilter(b, a, iq_samples)
                    iq_samples = iq_filtered[::decimation_iq]
                except Exception:
                    iq_samples = iq_samples[::decimation_iq]
            else:
                iq_samples = iq_samples[::decimation_iq]

        # 2. FM demodulation
        fm_audio = self._fm_demodulate(iq_samples)

        if len(fm_audio) < 100:
            return lines

        # 3. Resample to audio rate if still needed
        effective_rate = self.sample_rate / decimation_iq
        if effective_rate != self._audio_rate:
            decimation = max(1, int(effective_rate / self._audio_rate))
            fm_audio = fm_audio[::decimation]

        # 3. AFSK demodulation (extract mark/space tones)
        bits = self._afsk_demodulate(fm_audio)

        if len(bits) < 16:
            return lines

        # 4. NRZI decode
        nrzi_bits = self._nrzi_decode(bits)

        # 5. Find HDLC frames
        frames = self._extract_hdlc_frames(nrzi_bits)

        # 6. Parse AX.25 frames into APRS packets
        for frame in frames:
            packet = self._parse_ax25_frame(frame)
            if packet:
                lines.append(packet)
                self.packets_decoded += 1

        return lines

    def _fm_demodulate(self, iq: np.ndarray) -> np.ndarray:
        """FM demodulation using phase differentiation."""
        phase = np.angle(iq)
        phase_diff = np.diff(phase)
        phase_diff = np.mod(phase_diff + np.pi, 2 * np.pi) - np.pi
        return phase_diff / np.pi

    def _afsk_demodulate(self, audio: np.ndarray) -> List[int]:
        """
        AFSK demodulation using matched filter (Goertzel-like) approach.

        Compares energy at 1200 Hz (mark) vs 2200 Hz (space).
        """
        try:
            # Apply bandpass filters
            mark_signal = scipy_signal.lfilter(self._mark_b, self._mark_a, audio)
            space_signal = scipy_signal.lfilter(self._space_b, self._space_a, audio)

            # Compute envelope (energy) of each tone
            mark_env = np.abs(mark_signal)
            space_env = np.abs(space_signal)

            # Smooth the envelopes
            samples_per_bit = int(self._audio_rate / AFSK_BAUD)
            if samples_per_bit < 1:
                return []

            kernel = np.ones(samples_per_bit) / samples_per_bit
            mark_env = np.convolve(mark_env, kernel, mode='same')
            space_env = np.convolve(space_env, kernel, mode='same')

            # Sample at bit centers
            bits = []
            for i in range(samples_per_bit // 2, len(mark_env) - samples_per_bit, samples_per_bit):
                # Mark (1200 Hz) = 1, Space (2200 Hz) = 0
                if mark_env[i] > space_env[i]:
                    bits.append(1)
                else:
                    bits.append(0)

            return bits

        except Exception as e:
            logger.debug(f"[aprs] AFSK demod error: {e}")
            return []

    def _nrzi_decode(self, bits: List[int]) -> List[int]:
        """
        NRZI (Non-Return-to-Zero Inverted) decoding.

        In NRZI: no transition = 1, transition = 0
        """
        decoded = []
        prev_bit = bits[0] if bits else 0

        for bit in bits:
            if bit == prev_bit:
                decoded.append(1)  # No transition = 1
            else:
                decoded.append(0)  # Transition = 0
            prev_bit = bit

        return decoded

    def _extract_hdlc_frames(self, bits: List[int]) -> List[List[int]]:
        """
        Extract HDLC frames delimited by 0x7E flags.

        Also removes bit stuffing (zero after five consecutive ones).
        """
        frames = []

        # Convert to bytes to find flags
        # HDLC flag: 01111110
        flag_pattern = [0, 1, 1, 1, 1, 1, 1, 0]

        # Find flag positions
        flag_positions = []
        for i in range(len(bits) - 8):
            if bits[i:i+8] == flag_pattern:
                flag_positions.append(i)

        # Extract data between flags
        for idx in range(len(flag_positions) - 1):
            start = flag_positions[idx] + 8
            end = flag_positions[idx + 1]

            if end - start < 16:  # Minimum frame: at least 2 bytes
                continue

            frame_bits = bits[start:end]

            # Remove bit stuffing (remove 0 after five consecutive 1s)
            destuffed = self._remove_bit_stuffing(frame_bits)

            if destuffed and len(destuffed) >= 8 * 15:  # Minimum AX.25 frame
                frames.append(destuffed)

        return frames

    def _remove_bit_stuffing(self, bits: List[int]) -> Optional[List[int]]:
        """Remove HDLC bit stuffing (zero after five 1s)."""
        result = []
        ones_count = 0

        for bit in bits:
            if bit == 1:
                ones_count += 1
                result.append(1)
                if ones_count > 5:
                    # Six consecutive 1s = invalid (abort)
                    return None
            else:
                if ones_count == 5:
                    # Skip stuffed zero
                    ones_count = 0
                    continue
                ones_count = 0
                result.append(0)

        return result

    def _parse_ax25_frame(self, bits: List[int]) -> Optional[str]:
        """
        Parse AX.25 frame bits into APRS packet string.

        AX.25 frame structure:
        - Destination address: 7 bytes (6 callsign + 1 SSID)
        - Source address: 7 bytes
        - Digipeater path: 0-8 * 7 bytes
        - Control: 1 byte
        - PID: 1 byte
        - Information: variable
        - FCS: 2 bytes (CRC-16)
        """
        # Convert bits to bytes
        num_bytes = len(bits) // 8
        if num_bytes < 15:  # Minimum: 14 addr + 1 control
            return None

        frame_bytes = []
        for i in range(0, num_bytes * 8, 8):
            byte = 0
            for j in range(8):
                byte |= bits[i + j] << j  # LSB first in AX.25
            frame_bytes.append(byte)

        if len(frame_bytes) < 15:
            return None

        # FCS check (last 2 bytes)
        fcs = frame_bytes[-2] | (frame_bytes[-1] << 8)
        data_bytes = frame_bytes[:-2]

        computed_fcs = self._compute_fcs(data_bytes)
        if computed_fcs != fcs:
            self.crc_failures += 1
            return None

        # Parse addresses
        try:
            # Destination (7 bytes)
            dest_call = self._decode_ax25_address(data_bytes[0:7])
            # Source (7 bytes)
            src_call = self._decode_ax25_address(data_bytes[7:14])

            # Digipeater path
            path = []
            addr_idx = 14
            while addr_idx + 7 <= len(data_bytes):
                # Check if previous address had "last" bit set
                if data_bytes[addr_idx - 1] & 0x01:
                    break
                digi = self._decode_ax25_address(data_bytes[addr_idx:addr_idx + 7])
                path.append(digi)
                addr_idx += 7

            # Control + PID (skip)
            info_start = addr_idx + 2
            if info_start >= len(data_bytes):
                return None

            # Information field
            info = bytes(data_bytes[info_start:]).decode('ascii', errors='ignore')

            # Build APRS packet string
            path_str = ",".join(path) if path else ""
            if path_str:
                packet = f"{src_call}>{dest_call},{path_str}:{info}"
            else:
                packet = f"{src_call}>{dest_call}:{info}"

            return packet

        except Exception as e:
            logger.debug(f"[aprs] Frame parse error: {e}")
            return None

    def _decode_ax25_address(self, addr_bytes: List[int]) -> str:
        """Decode AX.25 address field (6 chars + SSID)."""
        callsign = ""
        for i in range(6):
            ch = (addr_bytes[i] >> 1) & 0x7F
            if ch != 0x20:  # Space
                callsign += chr(ch)

        ssid = (addr_bytes[6] >> 1) & 0x0F
        if ssid > 0:
            callsign += f"-{ssid}"

        return callsign

    def _compute_fcs(self, data: List[int]) -> int:
        """Compute CRC-16-CCITT for AX.25 FCS."""
        crc = 0xFFFF
        for byte in data:
            for i in range(8):
                bit = (byte >> i) & 1
                if (crc & 1) ^ bit:
                    crc = (crc >> 1) ^ 0x8408
                else:
                    crc >>= 1
        return crc ^ 0xFFFF

    def get_status(self) -> dict:
        status = super().get_status()
        status.update({
            'region': self.region,
            'packets_decoded': self.packets_decoded,
            'crc_failures': self.crc_failures,
            'aprs_frequency_mhz': self.frequency / 1e6,
        })
        return status
