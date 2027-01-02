"""
RDS - Station name, radio text and more from the data signal of an FM station (EN 50067).

RdsBits finds the bits in the demodulated FM signal, RdsGroups finds the groups of
four blocks in those bits and RdsStation collects what they say. Every block has a
checkword, so noise does not turn into text.
"""

from collections import deque
from typing import List, Optional

import numpy as np
from scipy import signal as scipy_signal

BIT_RATE = 1187.5
SUBCARRIER = 57000                  # Hz

GENERATOR = 0x5B9
OFFSET_WORDS = {0x0FC: 0, 0x198: 1, 0x168: 2, 0x350: 2, 0x1B4: 3}   # -> place in the group

PROGRAM_TYPES = [
    '', 'News', 'Current affairs', 'Information', 'Sport', 'Education', 'Drama', 'Culture',
    'Science', 'Varied', 'Pop music', 'Rock music', 'Easy listening', 'Light classical',
    'Serious classical', 'Other music', 'Weather', 'Finance', 'Children', 'Social affairs',
    'Religion', 'Phone-in', 'Travel', 'Leisure', 'Jazz music', 'Country music',
    'National music', 'Oldies music', 'Folk music', 'Documentary', 'Alarm test', 'Alarm',
]

# Characters 0x80-0xFF; the ones before are ASCII
ACCENTED = (
    'áàéèíìóòúùÑÇŞß¡Ĳ' 'âäêëîïôöûüñçşğıĳ' 'ªα©‰Ğěňőπ€£$←↑→↓' 'º¹²³±İńűµ¿÷°¼½¾§'
    'ÁÀÉÈÍÌÓÒÚÙŘČŠŽĐĿ' 'ÂÄÊËÎÏÔÖÛÜřčšžđŀ' 'ÃÅÆŒŷÝÕØÞŊŔĆŚŹŦð' 'ãåæœŵýõøþŋŕćśźŧ '
)


def character(code: int) -> str:
    if code >= 0x80:
        return ACCENTED[code - 0x80]
    return chr(code) if 32 <= code < 127 else ' '


def remainder(value: int, bits: int = 26) -> int:
    """Of a polynomial division by the generator; 0 offset word for a valid block."""
    for i in range(bits - 1, 9, -1):
        if value >> i & 1:
            value ^= GENERATOR << (i - 10)
    return value


# Remainder of each single wrong bit and each pair of neighbours -> the bits to turn over
CORRECTIONS = {remainder(error << i): error << i
               for error, places in ((1, 26), (3, 25)) for i in range(places)}


class RdsBits:
    """Bits from the FM signal: shift to 0 Hz, matched filter, bit clock, phase."""

    CLOCK_STEPS = 24                # places within a bit where its clock is tried

    def __init__(self, rate: int):
        # Imported here: the decoders package imports this module
        from .decoders.tuned_decoder import Decimator
        self._rate = rate
        factor = rate // 24000
        self._samples = 0
        self._low_pass = Decimator(scipy_signal.firwin(16 * factor + 1, 3000, fs=rate), factor)
        self._bit = rate / factor / BIT_RATE            # samples per bit
        # A bit is one period: first half one way, second half the other way
        t = (np.arange(round(self._bit)) + 0.5) / round(self._bit)
        self._matched = Decimator(np.sin(2 * np.pi * t), 1)
        self._rest = np.zeros(0, dtype=np.complex64)
        self._clock = 0.0           # samples from the start of _rest to the next bit
        self._energy = np.zeros(self.CLOCK_STEPS)
        self._angle = 0.0
        self._turning = 0.0         # radians per bit
        self._power = 0.0
        self._last = 0

    def process(self, fm: np.ndarray) -> List[int]:
        n = (self._samples + np.arange(len(fm))) % self._rate
        self._samples = (self._samples + len(fm)) % self._rate
        baseband = self._low_pass.process(
            (fm * np.exp(-2j * np.pi * SUBCARRIER / self._rate * n)).astype(np.complex64))
        x = np.concatenate((self._rest, self._matched.process(baseband)))
        count = int((len(x) - 2 - self._clock) // self._bit) - 1
        if count < 1:
            self._rest = x
            return []

        # The bit clock is where the matched filter gives the most energy
        steps = np.arange(self.CLOCK_STEPS) / self.CLOCK_STEPS - 0.5
        at = self._clock + self._bit * (np.arange(1, count)[:, None] + steps)
        energy = np.mean(np.abs(self._at(x, at)) ** 2, axis=0) if count > 1 else 0
        self._energy = 0.9 * self._energy + energy
        best = int(np.argmax(self._energy))
        now = self.CLOCK_STEPS // 2
        if abs(best - now) > 2:
            if self._energy[best] > 1.1 * self._energy[now]:
                self._move_clock(best - now)
        elif best != now:
            self._move_clock(0.3 * (best - now))
        if self._clock < 0:
            self._clock += self._bit

        count = int((len(x) - 2 - self._clock) // self._bit)
        symbols = self._at(x, self._clock + self._bit * np.arange(count))
        used = self._clock + self._bit * count
        # Keep two bits of history, so that the clock can move back
        drop = max(0, int(used) - 1)
        self._rest, self._clock = x[drop:], used - drop
        return self._decide(symbols)

    @staticmethod
    def _at(x: np.ndarray, position: np.ndarray) -> np.ndarray:
        i = position.astype(int)
        part = position - i
        return x[i] * (1 - part) + x[i + 1] * part

    def _move_clock(self, steps: float):
        self._clock += steps / self.CLOCK_STEPS * self._bit
        whole = int(round(steps))
        if abs(steps) >= 1:
            self._energy = np.roll(self._energy, -whole)

    def _decide(self, symbols: np.ndarray) -> List[int]:
        """Follow the phase of the subcarrier and undo the differential coding."""
        bits = []
        for symbol in symbols.tolist():
            self._power += 0.02 * (abs(symbol) ** 2 - self._power)
            turned = symbol * complex(np.cos(self._angle), -np.sin(self._angle))
            error = turned.real * turned.imag / max(self._power, 1e-20)
            error = max(-1.0, min(1.0, error))
            self._turning += 0.0008 * error
            self._angle = (self._angle + self._turning + 0.06 * error) % (2 * np.pi)
            bit = int(turned.real > 0)
            bits.append(bit ^ self._last)
            self._last = bit
        return bits


class RdsGroups:
    """Groups of four 16-bit blocks; None for a block that was not received well."""

    SYNC_BLOCKS = 3                 # good blocks at the right distance to start
    WATCHED_BLOCKS = 40             # start again when fewer than 4 of these are good

    def __init__(self):
        self._word = 0
        self._count = 0
        self._synced = False
        self._place = 0             # of the next block in its group
        self._due = 0
        self._candidates = {}       # (bit count, place) of a chain -> blocks in it
        self._group: List[Optional[int]] = [None] * 4
        self._good = deque(maxlen=self.WATCHED_BLOCKS)

    @property
    def quality(self) -> float:
        """Share of the blocks that were received without errors."""
        return sum(self._good) / len(self._good) if self._synced and self._good else 0.0

    def process(self, bits: List[int]) -> List[List[Optional[int]]]:
        groups = []
        for bit in bits:
            self._word = (self._word << 1 | bit) & 0x3FFFFFF
            self._count += 1
            if not self._synced:
                self._search()
            elif self._count == self._due:
                self._due += 26
                group = self._next_block()
                if group:
                    groups.append(group)
        return groups

    def _search(self):
        place = OFFSET_WORDS.get(remainder(self._word))
        if place is None or self._count < 26:
            return
        chain = 1
        for blocks in (1, 2, 3):        # a bad block may be in between
            before = self._candidates.get((self._count - 26 * blocks, (place - blocks) % 4))
            if before:
                chain = max(chain, before + 1)
        self._candidates = {key: value for key, value in self._candidates.items()
                            if key[0] >= self._count - 78}
        self._candidates[self._count, place] = chain
        if chain >= self.SYNC_BLOCKS:
            self._synced = True
            self._candidates = {}
            self._good.clear()
            self._group = [None] * 4
            self._group[place] = self._word >> 10
            self._place = (place + 1) % 4
            self._due = self._count + 26

    def _next_block(self) -> Optional[List[Optional[int]]]:
        place, self._place = self._place, (self._place + 1) % 4
        if place == 0:
            self._group = [None] * 4
        rest = remainder(self._word)
        expected = [offset for offset, at in OFFSET_WORDS.items() if at == place]
        good = rest in expected
        self._good.append(good)
        if good:
            self._group[place] = self._word >> 10
        elif place != 1:                # a wrong second block would put text in the wrong place
            fixes = [CORRECTIONS[rest ^ offset] for offset in expected
                     if rest ^ offset in CORRECTIONS]
            if len(fixes) == 1:
                self._group[place] = (self._word ^ fixes[0]) >> 10
        if len(self._good) == self.WATCHED_BLOCKS and sum(self._good) < 4:
            self._synced = False
            return None
        return self._group if place == 3 else None


class RdsStation:
    """What a station says about itself."""

    def __init__(self):
        self.pi: Optional[int] = None       # identification; the rest waits until it is sure
        self.name = ''
        self.text = ''
        self.program_type = 0
        self.traffic_programme = False
        self.traffic_announcement = False
        self.alternatives: List[float] = []     # MHz
        self._new_pi = None
        self._name = [None] * 4
        self._text = {}
        self._text_flag = None

    def add(self, group: List[Optional[int]]):
        a, b, c, d = group
        if a is not None:
            if a != self.pi and a == self._new_pi:
                self.__init__()
                self.pi = a
            self._new_pi = a
        if self.pi is None or a not in (None, self.pi) or b is None:
            return
        self.program_type = b >> 5 & 31
        self.traffic_programme = bool(b >> 10 & 1)
        kind, version_b = b >> 12, b >> 11 & 1
        if kind == 0:
            self.traffic_announcement = bool(b >> 4 & 1)
            if d is not None:
                self._add_name(b & 3, d)
            if c is not None and not version_b:
                self._add_alternatives(c)
        elif kind == 2:
            self._add_text(b >> 4 & 1, b & 15, [d] if version_b else [c, d])

    def _add_name(self, place: int, chars: int):
        self._name[place] = character(chars >> 8) + character(chars & 255)
        if None not in self._name and place == 3:
            self.name = ''.join(self._name).strip()

    def _add_alternatives(self, codes: int):
        for code in (codes >> 8, codes & 255):
            if 1 <= code <= 204:
                mhz = round(87.5 + code / 10, 1)
                if mhz not in self.alternatives:
                    self.alternatives = sorted([*self.alternatives, mhz])

    def _add_text(self, flag: int, place: int, words: List[Optional[int]]):
        if flag != self._text_flag:         # turns over when there is a new text
            self._text, self._text_flag = {}, flag
        for i, word in enumerate(words):
            if word is not None:
                at = 2 * (place * len(words) + i)
                self._text[at], self._text[at + 1] = word >> 8, word & 255
        size = 32 * len(words)
        codes = [self._text.get(i) for i in range(size)]
        if 13 in codes:
            codes = codes[:codes.index(13)]
        if None not in codes:
            self.text = ' '.join(''.join(map(character, codes)).split())

    def to_dict(self) -> dict:
        return {
            'pi': None if self.pi is None else f'{self.pi:04X}',
            'name': self.name,
            'text': self.text,
            'program_type': PROGRAM_TYPES[self.program_type],
            'traffic_programme': self.traffic_programme,
            'traffic_announcement': self.traffic_announcement,
            'alternatives': self.alternatives,
        }
