"""
Short transmissions in a radio band: when, where, how strong, and the code of simple remotes.

Cheap remotes and doorbells send a fixed code over and over, as short and long pulses. Their
clock differs per device, so the pulses are measured here instead of compared with a list.
"""

from collections import Counter, deque
from typing import List, Optional

import numpy as np

BIN = 60                        # samples, 50 µs at 1.2 MS/s, for finding bursts
THRESHOLD = 4.0                 # times the noise, 6 dB
QUIET = 0.15                    # seconds without signal that end a burst
MIN_ON = 0.001                  # seconds of signal within a burst
MIN_LENGTH = 0.003
MAX_KEPT = 1.0                  # seconds of samples kept to look at
NOISE_BLOCKS = 30               # the noise is the quietest of so many blocks
SMOOTHING = 24                  # samples, 20 µs, for measuring pulses
SHORTEST_PULSE = 80e-6
PICTURE_RUNS = 160              # pulses and gaps for the picture on the page
MIN_REPEATS = 3                 # a code counts when it is read so many times


class Bursts:
    """Finds the bursts in a stream of samples."""

    def __init__(self, rate: int):
        self.rate = rate
        self.position = 0                       # samples seen
        self._rest = np.zeros(0, np.complex64)
        self._noise = deque(maxlen=NOISE_BLOCKS)
        self._before = np.zeros(0, np.complex64)
        self._parts: List[np.ndarray] = []      # samples of the burst that is going on
        self._kept = 0
        self._start: Optional[int] = None       # of the burst, in samples
        self._end = 0
        self._on_bins = 0

    def process(self, samples: np.ndarray) -> List[dict]:
        """Take in samples; returns the bursts that ended."""
        x = np.concatenate((self._rest, samples))
        count = len(x) // BIN
        self._rest = x[count * BIN:]
        if not count:
            return []
        x = x[:count * BIN]
        power = np.mean(np.abs(x.reshape(-1, BIN)) ** 2, axis=1)
        self._noise.append(float(np.percentile(power, 20)))
        noise = float(np.median(self._noise))
        on = np.flatnonzero(power > noise * THRESHOLD)
        ended = []
        quiet_bins = int(QUIET * self.rate / BIN)
        groups = np.split(on, np.flatnonzero(np.diff(on) > quiet_bins) + 1) if len(on) else []
        used = 0                                # samples of x already given to a burst
        for group in groups:
            first = self.position + int(group[0]) * BIN
            if self._start is not None and first - self._end > quiet_bins * BIN:
                ended += self._finish(noise)
            if self._start is None:
                self._start, self._on_bins = first, 0
                used = int(group[0]) * BIN
                self._parts, self._kept = [], 0
            self._end = self.position + int(group[-1] + 1) * BIN
            self._on_bins += len(group)
            stop = int(group[-1] + 1) * BIN
            self._keep(x[used:stop])
            used = stop
        self.position += len(x)
        if self._start is not None:
            if self.position - self._end > quiet_bins * BIN:
                ended += self._finish(noise)
            else:
                self._keep(x[used:])            # the gap may turn out to be part of the burst
        return ended

    def _keep(self, samples: np.ndarray):
        room = int(MAX_KEPT * self.rate) - self._kept
        if room > 0 and len(samples):
            self._parts.append(samples[:room].copy())
            self._kept += len(self._parts[-1])

    def _finish(self, noise: float) -> List[dict]:
        start, self._start = self._start, None
        length = (self._end - start) / self.rate
        if length < MIN_LENGTH or self._on_bins * BIN < MIN_ON * self.rate:
            return []
        samples = np.concatenate(self._parts)[:self._end - start]
        self._parts = []
        return [{'start': start / self.rate, 'end': self._end / self.rate, **describe(samples, self.rate, noise)}]


def describe(samples: np.ndarray, rate: int, noise: float) -> dict:
    """Frequency (Hz from the middle), strength, kind, pulses and code of a burst."""
    amplitude = np.sqrt(np.convolve(np.abs(samples) ** 2, np.ones(SMOOTHING) / SMOOTHING, 'same'))
    high = float(np.percentile(amplitude[amplitude > 2 * np.sqrt(noise)], 60)) if \
        np.any(amplitude > 2 * np.sqrt(noise)) else float(amplitude.max())
    on = amplitude > (high + np.sqrt(noise)) / 2
    runs = clean_runs(on, rate)
    signal = samples[on[:len(samples)]]

    size = 1024
    blocks = signal[:len(signal) // size * size].reshape(-1, size)[:400]
    if not len(blocks):
        blocks = np.pad(signal, (0, size - len(signal)))[None, :]
    power = np.mean(np.abs(np.fft.fft(blocks * np.hanning(size), axis=1)) ** 2, axis=0)
    frequencies = np.fft.fftfreq(size, 1 / rate)
    strong = power > power.max() / 10           # the middle of both tones for FSK
    hz = float(np.sum(frequencies[strong] * power[strong]) / np.sum(power[strong]))

    share = float(np.mean(on))
    if share < 0.85:
        kind = 'pulses'
    else:
        kind = 'FSK' if np.ptp(frequencies[strong]) > 10_000 else 'carrier'
    return {
        'hz': hz,
        'strength_db': float(10 * np.log10(max(high ** 2 / max(noise, 1e-12), 1e-3))),
        'kind': kind,
        'pulses_us': [round(length * 1e6 / rate) for length in runs[:PICTURE_RUNS]],
        'code': read_code(runs, rate) if kind == 'pulses' else None,
    }


def clean_runs(on: np.ndarray, rate: int) -> List[int]:
    """Lengths of pulse, gap, pulse, ... in samples, without spikes and dropouts."""
    edges = np.flatnonzero(np.diff(on.astype(np.int8)))
    bounds = np.concatenate(([0], edges + 1, [len(on)]))
    lengths = np.diff(bounds).tolist()
    if not on[0]:
        lengths = lengths[1:]
    shortest = SHORTEST_PULSE * rate
    runs: List[int] = []
    merge = False                               # the next run belongs to the one before
    for length in lengths:
        if merge:
            runs[-1] += length
            merge = False
        elif length < shortest and runs:
            runs[-1] += length
            merge = True
        else:
            runs.append(length)
    return runs


def read_code(runs: List[int], rate: int) -> Optional[dict]:
    """
    The code of a remote that sends every bit as a short pulse and a long gap (0) or a long
    pulse and a short gap (1), and repeats itself. None for anything else.
    """
    pairs = np.array(runs[:len(runs) // 2 * 2], float).reshape(-1, 2)
    if len(runs) % 2:
        pairs = np.vstack((pairs, (runs[-1], 1e9)))
    if len(pairs) < 20:
        return None
    period = float(np.median(pairs.sum(axis=1)))
    codes, frame, good = Counter(), '', True
    frames = 0
    for pulse, gap in pairs:
        if gap > 2 * period:                    # the gap between two repeats
            if 10 <= len(frame):
                frames += 1
                if good:
                    codes[frame] += 1
            frame, good = '', True
            continue
        part = pulse / (pulse + gap)
        if abs(pulse + gap - period) > 0.25 * period or not (0.12 < part < 0.4 or 0.6 < part < 0.88):
            good = False
        frame += '1' if part > 0.5 else '0'
    if not codes:
        return None
    (bits, count), = codes.most_common(1)
    # Anything that is not a code gives a different result every time
    if count < MIN_REPEATS or count < frames / 2 or len(set(bits)) < 2:
        return None
    return {
        'bits': len(bits),
        'hex': f'{int(bits, 2):0{(len(bits) + 3) // 4}X}',
        'repeats': count,
        'bit_us': round(period * 1e6 / rate),
    }
