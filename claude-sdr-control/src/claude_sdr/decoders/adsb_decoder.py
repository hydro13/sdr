"""
ADS-B Mode-S Decoder - Decodes aircraft transponder signals from 1090 MHz.

Algorithm:
1. Tune HackRF to 1090 MHz at 2 MSPS
2. AM demodulation (magnitude of IQ samples)
3. Detect Mode-S preamble (8 µs pattern)
4. Extract 56-bit (short) or 112-bit (long) messages
5. CRC-24 validation
6. Decode with pyModeS to get ICAO, position, altitude, speed, etc.
7. Format as text lines compatible with existing ADSBParser

Output format (same as PortaPack ADSB.TXT):
    20251121232500 8D76CEF3EA3CA85D073C08B291C3 ICAO:76CEF3 Alt:31000 Lat:50.9544982 Lon:4.3914794
"""

import logging
from datetime import datetime
from typing import List, Optional

import numpy as np

from .base import BaseDecoder

logger = logging.getLogger(__name__)

try:
    import pyModeS as pms
    PYMODES_AVAILABLE = True
except ImportError:
    pms = None
    PYMODES_AVAILABLE = False
    logger.warning("pyModeS not available. Install with: pip install pyModeS")


class ADSBDecoder(BaseDecoder):
    """Decode ADS-B Mode-S signals from raw IQ samples."""

    name = "adsb"
    default_frequency = 1090e6     # 1090 MHz
    default_sample_rate = 2e6      # 2 MSPS (standard for ADS-B)
    default_lna_gain = 32
    default_vga_gain = 40

    # Mode-S preamble: 8 µs = 16 samples at 2 MSPS
    # Pattern: 1010000101000000 (pulse positions at 0, 2, 7, 9 µs)
    PREAMBLE_US = 8
    LONG_MSG_BITS = 112
    SHORT_MSG_BITS = 56

    def __init__(self):
        super().__init__()
        self.messages_decoded = 0
        self.crc_failures = 0
        self.samples_per_bit = 2  # At 2 MSPS, 1 bit = 1 µs = 2 samples

    async def decode_iq(self, iq_samples: np.ndarray) -> List[str]:
        """
        Decode ADS-B messages from IQ samples.

        Returns list of text lines in PortaPack ADSB.TXT format.
        """
        if not PYMODES_AVAILABLE:
            return []

        # AM demodulation - compute magnitude (amplitude envelope)
        magnitude = np.abs(iq_samples)

        # Find messages in the magnitude signal
        hex_messages = self._detect_messages(magnitude)

        # Decode each message with pyModeS
        lines = []
        for hex_msg in hex_messages:
            line = self._decode_message(hex_msg)
            if line:
                lines.append(line)

        return lines

    def _detect_messages(self, magnitude: np.ndarray) -> List[str]:
        """
        Detect Mode-S messages in magnitude (AM) signal.

        Uses preamble correlation and PPM bit extraction.
        """
        messages = []
        spb = self.samples_per_bit  # Samples per bit (2 at 2 MSPS)
        preamble_samples = self.PREAMBLE_US * spb  # 16 samples

        # Minimum message length: preamble (16) + 56 bits (112 samples) = 128 samples
        min_msg_samples = preamble_samples + self.SHORT_MSG_BITS * spb

        if len(magnitude) < min_msg_samples:
            return messages

        # Compute adaptive noise threshold
        noise_floor = np.median(magnitude)
        threshold = noise_floor + 0.5 * np.std(magnitude)
        if threshold < 0.01:
            threshold = 0.01

        # Scan for preambles
        i = 0
        end = len(magnitude) - preamble_samples - self.LONG_MSG_BITS * spb

        while i < end:
            # Quick check: first sample must be above threshold
            if magnitude[i] < threshold:
                i += 1
                continue

            # Check preamble pattern
            if self._check_preamble(magnitude, i, spb, threshold):
                # Try to extract long message (112 bits) first
                msg_start = i + preamble_samples
                bits = self._extract_bits(magnitude, msg_start, self.LONG_MSG_BITS, spb, threshold)

                if bits is not None:
                    hex_msg = self._bits_to_hex(bits)

                    # Validate with CRC-24
                    try:
                        if pms.crc(hex_msg) == 0:
                            messages.append(hex_msg)
                            self.messages_decoded += 1
                            # Skip past this message
                            i = msg_start + self.LONG_MSG_BITS * spb
                            continue
                    except Exception:
                        pass

                    # Try short message (56 bits)
                    hex_short = hex_msg[:14]  # 56 bits = 14 hex chars
                    try:
                        if len(hex_short) == 14 and pms.crc(hex_short) == 0:
                            messages.append(hex_short)
                            self.messages_decoded += 1
                            i = msg_start + self.SHORT_MSG_BITS * spb
                            continue
                    except Exception:
                        pass

                    self.crc_failures += 1

            i += 1

        return messages

    def _check_preamble(self, mag: np.ndarray, pos: int, spb: int,
                        threshold: float) -> bool:
        """
        Check if position contains Mode-S preamble.

        Preamble pattern (8 µs):
        Pulse at: 0, 1, 3.5, 4.5 µs (high)
        Quiet at: 1.5, 2, 2.5, 3, 5, 5.5, 6, 6.5, 7, 7.5 µs (low)

        At 2 MSPS (spb=2), sample positions:
        High: 0,1, 2,3, 7,8, 9,10
        Low:  3,4, 5,6, 10,11,12,13,14,15
        """
        # Preamble sample positions (high)
        high_positions = [0, 1, 2, 3, 7, 8, 9, 10]
        # Quiet zone positions (low)
        low_positions = [4, 5, 6, 11, 12, 13, 14, 15]

        # All high positions must be above threshold
        for hp in high_positions:
            if pos + hp >= len(mag) or mag[pos + hp] < threshold:
                return False

        # Compute mean of high and low
        high_mean = np.mean([mag[pos + hp] for hp in high_positions])
        low_mean = np.mean([mag[pos + lp] for lp in low_positions if pos + lp < len(mag)])

        # High signals must be significantly stronger than low
        if high_mean < 2.0 * low_mean:
            return False

        return True

    def _extract_bits(self, mag: np.ndarray, start: int, num_bits: int,
                      spb: int, threshold: float) -> Optional[List[int]]:
        """
        Extract bits using Pulse Position Modulation (PPM).

        Each bit period is 1 µs (2 samples at 2 MSPS):
        - Bit 1: high in first half, low in second half
        - Bit 0: low in first half, high in second half
        """
        if start + num_bits * spb > len(mag):
            return None

        bits = []
        for bit_idx in range(num_bits):
            bit_start = start + bit_idx * spb

            # Compare first half vs second half of bit period
            first_half = mag[bit_start]
            second_half = mag[bit_start + 1] if bit_start + 1 < len(mag) else 0

            if first_half > second_half:
                bits.append(1)
            else:
                bits.append(0)

        return bits

    def _bits_to_hex(self, bits: List[int]) -> str:
        """Convert list of bits to hex string."""
        hex_str = ""
        for i in range(0, len(bits), 4):
            nibble = bits[i:i+4]
            if len(nibble) == 4:
                val = nibble[0] * 8 + nibble[1] * 4 + nibble[2] * 2 + nibble[3]
                hex_str += format(val, 'X')
        return hex_str

    def _decode_message(self, hex_msg: str) -> Optional[str]:
        """
        Decode a Mode-S hex message using pyModeS.

        Returns a text line in PortaPack ADSB.TXT format, or None.
        """
        try:
            # Get downlink format
            df = pms.df(hex_msg)

            # Only process ADS-B messages (DF17, DF18)
            if df not in (17, 18):
                return None

            # Get ICAO address
            icao = pms.icao(hex_msg)
            if not icao:
                return None

            # Get type code
            tc = pms.typecode(hex_msg)

            # Build fields
            timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
            fields = [f"ICAO:{icao.upper()}"]

            # Decode based on type code
            if tc is not None:
                if 1 <= tc <= 4:
                    # Aircraft identification (callsign)
                    callsign = pms.adsb.callsign(hex_msg)
                    if callsign:
                        fields.append(callsign.strip())

                elif 9 <= tc <= 18:
                    # Airborne position (with barometric altitude)
                    alt = pms.adsb.altitude(hex_msg)
                    if alt is not None:
                        fields.append(f"Alt:{alt}")

                    # Position requires two messages (odd/even), so we store the raw
                    # hex for the parser. For single-message decoding we can use
                    # the compact position if available.
                    try:
                        oe = pms.adsb.oe_flag(hex_msg)
                        fields.append(f"OE:{oe}")
                    except Exception:
                        pass

                elif tc == 19:
                    # Airborne velocity
                    velocity = pms.adsb.velocity(hex_msg)
                    if velocity:
                        speed, heading, vrate, _ = velocity
                        if speed is not None:
                            fields.append(f"Spd:{int(speed)}")
                        if heading is not None:
                            fields.append(f"Hdg:{int(heading)}")
                        if vrate is not None:
                            fields.append(f"Vrate:{int(vrate)}")

                elif 20 <= tc <= 22:
                    # Airborne position (with GNSS altitude)
                    alt = pms.adsb.altitude(hex_msg)
                    if alt is not None:
                        fields.append(f"Alt:{alt}")

            # Format: timestamp hexdata ICAO:XXXXXX [fields...]
            fields_str = " ".join(fields)
            return f"{timestamp} {hex_msg} {fields_str}"

        except Exception as e:
            logger.debug(f"[adsb] Decode error: {e}")
            return None

    def get_status(self) -> dict:
        """Get ADS-B decoder status."""
        status = super().get_status()
        status.update({
            'messages_decoded': self.messages_decoded,
            'crc_failures': self.crc_failures,
            'pymodes_available': PYMODES_AVAILABLE
        })
        return status
