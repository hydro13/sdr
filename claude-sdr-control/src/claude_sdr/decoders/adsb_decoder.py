"""
ADS-B Mode-S Decoder - Decodes aircraft transponder signals from 1090 MHz.

Algorithm:
1. Tune HackRF to 1090 MHz at 4 MSPS
2. AM demodulation (magnitude of IQ samples)
3. Detect Mode-S preamble (8 µs pattern)
4. Extract 112-bit extended squitters (DF17/DF18)
5. CRC-24 validation
6. Decode with pyModeS to get ICAO, callsign, altitude, speed, etc.
7. Combine even/odd messages into a position (see position_tracker.py)
8. Format as text lines compatible with existing ADSBParser

Output format (same as PortaPack ADSB.TXT):
    20251121232500 8D76CEF3EA3CA85D073C08B291C3 ICAO:76CEF3 Alt:31000 Lat:50.9544982 Lon:4.3914794
"""

import asyncio
import logging
import os
import time
from datetime import datetime
from typing import List, Optional, Tuple

import numpy as np

from .base import BaseDecoder

logger = logging.getLogger(__name__)

try:
    import pyModeS as pms
    if not hasattr(pms, 'adsb'):
        # Version 3 removed the functions used here
        raise ImportError("pyModeS 2.x is required")
    from .position_tracker import PositionTracker
    PYMODES_AVAILABLE = True
except ImportError as e:
    pms = None
    PYMODES_AVAILABLE = False
    logger.error(f"ADS-B decoding disabled: {e}. Install with: pip install 'pyModeS<3'")

MESSAGE_BITS = 112
PREAMBLE_HALF_BITS = 16           # 8 µs
MESSAGE_HALF_BITS = PREAMBLE_HALF_BITS + 2 * MESSAGE_BITS


def _crc_syndromes() -> np.ndarray:
    """CRC-24 remainder per message bit; a valid message XORs to zero."""
    syndromes = np.empty(MESSAGE_BITS, dtype=np.uint32)
    remainder = 1
    for bit in range(MESSAGE_BITS - 1, -1, -1):
        syndromes[bit] = remainder
        remainder <<= 1
        if remainder & 0x1000000:
            remainder ^= 0x1FFF409
    return syndromes


CRC_SYNDROMES = _crc_syndromes()


def receiver_position_from_env() -> Optional[Tuple[float, float]]:
    """Read SDR_RECEIVER_LAT / SDR_RECEIVER_LON, None if unset or invalid."""
    lat, lon = os.getenv('SDR_RECEIVER_LAT'), os.getenv('SDR_RECEIVER_LON')
    if not lat and not lon:
        return None
    try:
        position = float(lat), float(lon)
        if -90 <= position[0] <= 90 and -180 <= position[1] <= 180:
            return position
    except (TypeError, ValueError):
        pass
    logger.warning("[adsb] Ignoring invalid SDR_RECEIVER_LAT/SDR_RECEIVER_LON")
    return None


class ADSBDecoder(BaseDecoder):
    """Decode ADS-B Mode-S signals from raw IQ samples."""

    name = "adsb"
    default_frequency = 1090e6     # 1090 MHz
    # Pulses last 0.5 µs. At 2 MSPS that is one sample per pulse, and messages
    # that fall between two samples are lost. 4 MSPS avoids that.
    default_sample_rate = 4e6
    default_lna_gain = 40
    default_vga_gain = 40
    batch_samples = 131072         # one USB transfer, 33 ms: aircraft show up sooner

    # Pulses must average this many times the quiet parts of the preamble.
    # Kept low for weak signals; the CRC rejects false detections.
    PREAMBLE_RATIO = 2.0

    def __init__(self):
        super().__init__()
        self.messages_decoded = 0
        self.crc_failures = 0
        self.positions_decoded = 0
        self._tail = np.empty(0, dtype=np.complex64)   # end of the previous block
        self._tail_busy = 0                            # samples of it already decoded
        self.receiver_position = receiver_position_from_env()
        self.positions = PositionTracker(self.receiver_position) if PYMODES_AVAILABLE else None

    async def decode_iq(self, iq_samples: np.ndarray) -> List[str]:
        """
        Decode ADS-B messages from IQ samples.

        Returns list of text lines in PortaPack ADSB.TXT format.
        """
        if not PYMODES_AVAILABLE:
            return []
        # In a thread, so the web server stays responsive
        return await asyncio.to_thread(self._decode_block, iq_samples, time.monotonic())

    def _decode_block(self, iq_samples: np.ndarray, received_at: float) -> List[str]:
        """Decode one block of samples; received_at is in seconds."""
        # A message can be cut in two by the end of a block. Decode the part
        # that was too short to search again, together with the next block.
        block = np.concatenate((self._tail, iq_samples))
        started_at = received_at - len(block) / self.sample_rate
        half = self._half_bit_samples()
        message_samples = MESSAGE_HALF_BITS * half

        lines = []
        busy_until = self._tail_busy
        for sample, hex_msg in self._detect_messages(block, busy_until):
            busy_until = sample + message_samples
            line = self._decode_message(hex_msg, started_at + sample / self.sample_rate)
            if line:
                lines.append(line)

        keep = min(len(block), message_samples - 1)
        self._tail = block[len(block) - keep:].copy()
        self._tail_busy = max(0, busy_until - (len(block) - keep))
        return lines

    def _half_bit_samples(self) -> int:
        return max(1, round(self.sample_rate / 2e6))  # samples per 0.5 µs

    def _detect_messages(self, iq_samples: np.ndarray, next_free: int = 0) -> List[Tuple[int, str]]:
        """
        Find valid extended squitters. Returns (start sample, hex message).
        Messages starting before sample next_free are skipped.

        Every sample is tried as a message start, using array operations
        because a Python loop cannot keep up with the sample rate.
        """
        half = self._half_bit_samples()
        if len(iq_samples) < MESSAGE_HALF_BITS * half:
            return []

        # Remove the receiver's DC offset, then sum magnitude per 0.5 µs
        magnitude = np.abs(iq_samples - iq_samples.mean())
        if half > 1:
            magnitude = np.convolve(magnitude, np.ones(half, magnitude.dtype), 'valid')
        starts = len(magnitude) - (MESSAGE_HALF_BITS - 1) * half

        def at(position):
            return magnitude[position * half:position * half + starts]

        # Preamble: pulses at 0, 1, 3.5 and 4.5 µs, quiet in between and after
        pulses = (at(0) + at(2) + at(7) + at(9)) / 4
        quiet = (at(4) + at(5) + at(11) + at(12) + at(13)) / 5
        found = np.flatnonzero(pulses > self.PREAMBLE_RATIO * quiet)

        # Data: a bit is 1 when its first half is stronger than its second.
        # DF17 and DF18 both start with 100, which rules out most candidates.
        for bit, expected in enumerate((True, False, False)):
            first = found + (PREAMBLE_HALF_BITS + 2 * bit) * half
            found = found[(magnitude[first] > magnitude[first + half]) == expected]

        first = found[:, None] + (PREAMBLE_HALF_BITS + 2 * np.arange(MESSAGE_BITS)) * half
        bits = magnitude[first] > magnitude[first + half]
        downlink_format = bits[:, :5] @ np.array([16, 8, 4, 2, 1])
        squitter = (downlink_format == 17) | (downlink_format == 18)
        found, bits = found[squitter], bits[squitter]

        remainder = np.bitwise_xor.reduce(np.where(bits, CRC_SYNDROMES, 0), axis=1)
        valid = remainder == 0
        self.crc_failures += int(np.count_nonzero(~valid))

        messages = []
        for start, message_bits in zip(found[valid], bits[valid]):
            if start < next_free:
                continue  # same message, detected one sample later
            messages.append((int(start), np.packbits(message_bits).tobytes().hex().upper()))
            next_free = start + MESSAGE_HALF_BITS * half
        self.messages_decoded += len(messages)
        return messages

    def _decode_message(self, hex_msg: str, received_at: float) -> Optional[str]:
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
                        # pyModeS writes spaces as underscores
                        fields.append(callsign.replace('_', ' ').strip())
                    # Emitter category: set A-D from the type code, then 0-7
                    fields.append(f"Cat:{'DCBA'[tc - 1]}{pms.adsb.category(hex_msg)}")

                elif 5 <= tc <= 8:
                    # Position and speed on the ground
                    fields.append("Gnd:1")
                    speed, heading, _, _ = pms.adsb.surface_velocity(hex_msg)
                    if speed is not None:
                        fields.append(f"Spd:{int(speed)}")
                    if heading is not None:
                        fields.append(f"Hdg:{int(heading)}")
                    fields += self._position_fields(icao, hex_msg, received_at)

                elif 9 <= tc <= 18 or 20 <= tc <= 22:
                    # Airborne position (barometric or GNSS altitude)
                    alt = pms.adsb.altitude(hex_msg)
                    if alt is not None:
                        fields.append(f"Alt:{alt}")

                    fields += self._position_fields(icao, hex_msg, received_at)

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

                elif tc == 28 and int(hex_msg[8:10], 16) & 7 == 1:
                    # Aircraft status: squawk and emergency state
                    fields.append(f"Squawk:{pms.adsb.emergency_squawk(hex_msg)}")
                    fields.append(f"Emerg:{pms.adsb.emergency_state(hex_msg)}")

            # Format: timestamp hexdata ICAO:XXXXXX [fields...]
            fields_str = " ".join(fields)
            return f"{timestamp} {hex_msg} {fields_str}"

        except Exception as e:
            logger.debug(f"[adsb] Decode error: {e}")
            return None

    def _position_fields(self, icao: str, hex_msg: str, received_at: float) -> List[str]:
        position = self.positions.update(icao, hex_msg, received_at)
        if position is None:
            return []
        self.positions_decoded += 1
        return [f"Lat:{position[0]:.6f}", f"Lon:{position[1]:.6f}"]

    def get_status(self) -> dict:
        """Get ADS-B decoder status."""
        status = super().get_status()
        status.update({
            'messages_decoded': self.messages_decoded,
            'crc_failures': self.crc_failures,
            'positions_decoded': self.positions_decoded,
            'receiver_position_set': self.receiver_position is not None,
            'pymodes_available': PYMODES_AVAILABLE
        })
        return status
