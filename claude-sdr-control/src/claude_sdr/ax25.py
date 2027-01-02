"""
Packet radio as used for APRS: AX.25 frames at 1200 baud, as tones of 1200 and 2200 Hz.

Transmitters differ: some make the high tone weaker than others, and clocks are not exact.
So the tones are compared at several balances at the same time, each with its own clock.
"""

import re
from typing import List, Optional

import numpy as np
from scipy import signal as scipy_signal

RATE = 48_000
BAUD = 1200
TONES = (1200, 2200)            # Hz
BIT = RATE // BAUD              # samples
BALANCES = (0.4, 0.63, 1.0, 1.6, 2.5, 4.0)      # of the high tone against the low one
CLOCK_GAIN = 0.25               # how much of an error in the clock is corrected at once
MIN_FRAME, MAX_FRAME = 17, 330  # bytes, with checksum
SAME_FRAME = RATE // 10         # samples in which the same frame is from another balance

CRC_TABLE = []
for _byte in range(256):
    for _ in range(8):
        _byte = _byte >> 1 ^ (0x8408 if _byte & 1 else 0)
    CRC_TABLE.append(_byte)


def checksum(data: bytes) -> int:
    crc = 0xFFFF
    for byte in data:
        crc = crc >> 8 ^ CRC_TABLE[(crc ^ byte) & 0xFF]
    return crc ^ 0xFFFF


class Frames:
    """Turns the changes between the two tones into frames (HDLC), for one balance."""

    def __init__(self):
        self.edge = 0.0         # where the clock expects a change, in samples
        self.last = 0.0         # the last change
        self.value = False      # of the bits that are being counted
        self.count = 0
        self.bits: Optional[List[int]] = None       # None until a flag

    def change(self, at: float, value: bool) -> Optional[bytes]:
        """The signal had this value until now; returns a frame that is complete."""
        # Bits are read in the middle between two expected changes
        middles = int((at - self.edge) / BIT + 0.5) - int((self.last - self.edge) / BIT + 0.5)
        error = (at - self.edge + BIT / 2) % BIT - BIT / 2
        self.last = at
        frame = None
        if middles > 0:
            if value == self.value:
                self.count += middles
            else:
                frame = self._run(self.count)
                self.value, self.count = value, middles
        self.edge += error * CLOCK_GAIN
        whole = int((at - self.edge) / BIT)
        self.edge += whole * BIT
        return frame

    def _run(self, length: int) -> Optional[bytes]:
        """A change is a 0 and no change is a 1, so equal bits are ones that end with a 0."""
        ones = length - 1
        bits = self.bits
        if ones == 6:                           # a flag: 01111110
            self.bits = []
            return self._frame(bits[:-1]) if bits else None
        if ones > 6 or ones < 0:
            self.bits = None
        elif bits is not None:
            bits.extend([1] * ones)
            if ones < 5:                        # after five ones a 0 was added
                bits.append(0)
            if len(bits) > MAX_FRAME * 8:
                self.bits = None
        return None

    @staticmethod
    def _frame(bits: List[int]) -> Optional[bytes]:
        if len(bits) % 8 or not MIN_FRAME * 8 <= len(bits) <= MAX_FRAME * 8:
            return None
        data = np.packbits(np.array(bits, np.uint8), bitorder='little').tobytes()
        if checksum(data[:-2]) != int.from_bytes(data[-2:], 'little'):
            return None
        return data[:-2]


class Modem:
    """Finds the frames in FM audio at 48 kHz."""

    def __init__(self):
        self._filter = scipy_signal.firwin(97, (900, 2600), pass_zero=False, fs=RATE)
        self._rest = np.zeros(len(self._filter) + BIT - 2, np.float32)
        window = np.hanning(BIT + 2)[1:-1] ** 0.5
        self._tones = [window * np.exp(2j * np.pi * tone / RATE * np.arange(BIT)) for tone in TONES]
        self._branches = [Frames() for _ in BALANCES]
        self._before = np.zeros(len(BALANCES))  # last difference of each balance
        self._position = 0
        self._heard: dict = {}                  # frame -> position

    def process(self, audio: np.ndarray) -> List[bytes]:
        """Take in audio; returns new frames, without their checksum."""
        if not len(audio):
            return []
        x = np.concatenate((self._rest, audio))
        self._rest = x[-len(self._rest):]
        x = scipy_signal.oaconvolve(x, self._filter, 'valid')
        low, high = (np.abs(scipy_signal.oaconvolve(x, tone, 'valid')) for tone in self._tones)
        frames = []
        for i, (balance, branch) in enumerate(zip(BALANCES, self._branches)):
            difference = np.concatenate((self._before[i:i + 1], low - balance * high))
            self._before[i] = difference[-1]
            positive = difference > 0
            for at in np.flatnonzero(positive[1:] != positive[:-1]).tolist():
                a, b = difference[at], difference[at + 1]
                frame = branch.change(self._position + at + a / (a - b), bool(positive[at]))
                if frame:
                    if self._position + at - self._heard.get(frame, -RATE) > SAME_FRAME:
                        frames.append(frame)
                    self._heard[frame] = self._position + at
        self._position += len(audio)
        self._heard = {frame: at for frame, at in self._heard.items() if self._position - at < RATE}
        return frames


def read_address(data: bytes) -> str:
    """Call sign and number (SSID); ValueError for anything else."""
    call = bytes(byte >> 1 for byte in data[:6]).decode('ascii').rstrip()
    if not re.fullmatch(r'[A-Z0-9]{1,6}', call) or any(byte & 1 for byte in data[:6]):
        raise ValueError('not a call sign')
    number = data[6] >> 1 & 15
    return f'{call}-{number}' if number else call


def read_frame(frame: bytes) -> Optional[dict]:
    """Sender, destination, path and information of an APRS frame; None for other frames."""
    addresses = []
    repeated = -1                               # the last repeater that sent it on
    for start in range(0, 70, 7):
        field = frame[start:start + 7]
        if len(field) < 7:
            return None
        try:
            addresses.append(read_address(field))
        except ValueError:
            return None
        if start >= 14 and field[6] & 0x80:
            repeated = len(addresses) - 1
        if field[6] & 1:
            break
    else:
        return None
    rest = frame[len(addresses) * 7:]
    if len(addresses) < 2 or rest[:2] != b'\x03\xf0' or len(rest) < 3:
        return None
    return {
        'from': addresses[1], 'to': addresses[0],
        'path': [address + ('*' if i == repeated else '') for i, address in enumerate(addresses)][2:],
        'info': rest[2:],
    }
