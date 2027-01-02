"""
Short transmissions in a radio band: when, where, how strong, and the code of simple remotes.

Cheap remotes and doorbells send a fixed code over and over, as short and long pulses. Their
clock differs per device, so the pulses are measured here instead of compared with a list.
"""

from collections import Counter, deque
from typing import List, Optional

import numpy as np
from scipy import fft as scipy_fft

SIZE = 256                      # samples per spectrum: 4.7 kHz per step at 1.2 MS/s
SLOTS = 4                       # spectra per cell, 0.85 ms, in which a signal is looked for
CELLS = 32                      # cells that are looked at together, 27 ms
THRESHOLD = 8.0                 # times the noise at the same frequency, 9 dB
HALF_BAND = 400_000             # Hz on each side that is looked at
QUIET = 0.15                    # seconds without signal that end a burst
# Motors and power supplies give lone short pulses. A piece without longer gaps is a signal
# when it is on for some cells in a row, or often enough.
GAP = 0.02                      # seconds
MIN_ROW = 4                     # cells, 3.4 ms
MIN_CELLS = 12
MAX_KEPT = 1.0                  # seconds of samples kept to look at
NOISE_TIME = 3.0                # seconds; what is always there becomes part of the noise
MAX_RISE = 10                   # of the noise, as a ratio (10 dB); beyond that it is a signal
REFERENCE = 50_000              # Hz, the strength is compared with the noise in this width
SMOOTHING = 24                  # samples, 20 µs, for measuring pulses
SHORTEST_PULSE = 80e-6
PICTURE_RUNS = 160              # pulses and gaps for the picture on the page
MIN_REPEATS = 3                 # a code counts when it is read so many times


class Bursts:
    """
    Finds the bursts in a stream of samples. Every frequency is compared with its own noise,
    as in a waterfall: most signals are narrow, and drown in the noise of the whole band.
    """

    def __init__(self, rate: int):
        self.rate = rate
        self.position = 0                       # samples seen
        self._rest = np.zeros(0, np.complex64)
        self._window = np.hanning(SIZE).astype(np.float32)
        self._used = np.abs(np.fft.fftfreq(SIZE, 1 / rate)) < HALF_BAND
        self._noise = deque(maxlen=int(NOISE_TIME * rate / (SIZE * SLOTS * CELLS)))
        self._recent = deque()                  # (position, samples) of a bit more than MAX_KEPT
        self._piece: Optional[dict] = None      # start and end in samples, cells, row, power
        self._burst: Optional[dict] = None      # start and end in samples, power, samples

    def process(self, samples: np.ndarray) -> List[dict]:
        """Take in samples; returns the bursts that ended."""
        x = np.concatenate((self._rest, samples))
        size = SIZE * SLOTS * CELLS
        count = len(x) // size
        self._rest = x[count * size:]
        return [burst for i in range(count) for burst in self._look(x[i * size:(i + 1) * size])]

    def _look(self, x: np.ndarray) -> List[dict]:
        power = np.abs(scipy_fft.fft(x.reshape(-1, SIZE) * self._window, axis=1)) ** 2
        self._noise.append(np.median(power, axis=0) / np.log(2))        # its average, for noise
        noise = np.percentile(self._noise, 25, axis=0)
        cells = power.reshape(CELLS, SLOTS, SIZE).mean(axis=1)
        # Noise that rises everywhere at once comes from more gain, see gain_guard.py
        rise = np.median(self._noise[-1][self._used] / np.maximum(noise[self._used], 1e-12))
        ratio = cells / np.maximum(noise * np.clip(rise, 1, MAX_RISE), 1e-12)
        ratio = (ratio + np.roll(ratio, 1, axis=1) + np.roll(ratio, -1, axis=1)) / 3
        on = np.flatnonzero(np.any(ratio[:, self._used] > THRESHOLD, axis=1))

        self._recent.append((self.position, x))
        while self._recent[0][0] < self.position - (MAX_KEPT + 4 * QUIET) * self.rate:
            self._recent.popleft()
        step = SIZE * SLOTS
        ended = []
        for cell in on:
            first = self.position + int(cell) * step
            ended += self._pass(first, noise)
            above = np.maximum(cells[cell] - noise, 0) * self._used
            piece = self._piece
            if piece is None:
                piece = self._piece = {'start': first, 'end': first, 'cells': 0, 'row': 0, 'power': 0}
            piece['row'] = piece['row'] + 1 if piece['end'] == first else 1
            piece['end'] = first + step
            piece['cells'] += 1
            piece['power'] = piece['power'] + above
            if piece.get('signal'):
                self._burst['power'] = self._burst['power'] + above
            elif piece['row'] >= MIN_ROW or piece['cells'] >= MIN_CELLS:
                piece['signal'] = True
                if self._burst is None:
                    self._burst = {'start': piece['start'], 'power': 0, 'samples': None}
                self._burst['power'] = self._burst['power'] + piece['power']
            if piece.get('signal'):
                self._burst['end'] = piece['end']
        self.position += len(x)
        ended += self._pass(self.position, noise)
        burst = self._burst
        if burst and burst['samples'] is None and self.position - burst['start'] > MAX_KEPT * self.rate:
            burst['samples'] = self._samples(burst['start'], burst['start'] + int(MAX_KEPT * self.rate))
        return ended

    def _pass(self, now: int, noise: np.ndarray) -> List[dict]:
        """Nothing was heard until now: end the piece, and the burst, when that is long enough."""
        if self._piece and now - self._piece['end'] > GAP * self.rate:
            self._piece = None
        if self._burst and now - self._burst['end'] > QUIET * self.rate:
            burst, self._burst = self._burst, None
            return [self._measure(burst, noise)]
        return []

    def _samples(self, start: int, end: int) -> np.ndarray:
        return np.concatenate([x[max(start - at, 0):end - at] for at, x in self._recent
                               if at < end and at + len(x) > start])

    def _measure(self, burst: dict, noise: np.ndarray) -> dict:
        samples = burst['samples']
        if samples is None:
            samples = self._samples(burst['start'], burst['end'])
        density = float(np.mean(noise[self._used]) / np.sum(self._window ** 2) / self.rate)     # per Hz
        hz, half_width = where(burst['power'], self.rate)
        return {'start': burst['start'] / self.rate, 'end': burst['end'] / self.rate,
                **describe(samples, self.rate, density, hz, half_width)}


def where(power: np.ndarray, rate: int):
    """Middle and half the width (Hz) of a signal, from its strength per frequency."""
    frequencies = np.fft.fftfreq(len(power), 1 / rate)
    strong = power > power.max() / 10           # both tones for FSK
    low, high = frequencies[strong].min(), frequencies[strong].max()
    return float((low + high) / 2), float((high - low) / 2)


def only(samples: np.ndarray, rate: int, hz: float, half_width: float):
    """The samples of one channel, moved to 0 Hz; also the width in Hz of its noise."""
    size = scipy_fft.next_fast_len(len(samples))
    frequencies = np.abs(scipy_fft.fftfreq(size, 1 / rate))
    shape = np.clip((1.5 * half_width - frequencies) / half_width + 0.5, 0, 1).astype(np.float32)
    shifted = samples * np.exp(-2j * np.pi * hz / rate * np.arange(len(samples)))
    channel = scipy_fft.ifft(scipy_fft.fft(shifted, size) * shape)[:len(samples)]
    return channel, float(np.mean(shape ** 2) * rate)


def describe(samples: np.ndarray, rate: int, density: float, hz: float, half_width: float) -> dict:
    """Frequency (Hz from the middle), strength, kind, pulses and code of a burst."""
    samples, width = only(samples, rate, hz, max(half_width, 10_000) + 10_000)
    noise = density * width
    amplitude = np.sqrt(np.convolve(np.abs(samples) ** 2, np.ones(SMOOTHING) / SMOOTHING, 'same'))
    clear = amplitude[amplitude > 2 * np.sqrt(noise)]
    high = float(np.percentile(clear, 60)) if len(clear) else float(amplitude.max())
    on = amplitude > (high + np.sqrt(noise)) / 2
    runs = clean_runs(on, rate)
    signal = samples[on]

    size = 1024
    blocks = signal[:len(signal) // size * size].reshape(-1, size)[:400]
    if not len(blocks):
        blocks = np.pad(signal, (0, size - len(signal)))[None, :]
    power = np.mean(np.abs(np.fft.fft(blocks * np.hanning(size), axis=1)) ** 2, axis=0)
    frequencies = np.fft.fftfreq(size, 1 / rate)
    strong = power > power.max() / 10           # the middle of both tones for FSK
    middle = float(np.sum(frequencies[strong] * power[strong]) / np.sum(power[strong]))

    if float(np.mean(on)) < 0.85:
        kind = 'pulses'
    else:
        kind = 'FSK' if np.ptp(frequencies[strong]) > 10_000 else 'carrier'
    strength = max(high ** 2 - noise, 1e-12) / max(density * REFERENCE, 1e-15)
    return {
        'hz': hz + middle,
        'strength_db': float(10 * np.log10(max(strength, 1e-3))),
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
