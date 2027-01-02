"""
Tuned Decoder - Base of the decoders that let you listen to one channel.

The HackRF is tuned next to the channel, away from its own DC spike. Channels that
it receives at the same time need no retuning. The spectrum of everything received
is kept for the waterfall.
"""

from typing import Callable, Optional

import numpy as np
from scipy import signal as scipy_signal

from .base import BaseDecoder


class Decimator:
    """Low-pass filter and decimation that continue seamlessly between blocks."""

    def __init__(self, taps: np.ndarray, factor: int):
        self.taps = taps.astype(np.float32)
        self.factor = factor
        self.rest = np.zeros(len(taps) - 1, dtype=np.complex64)

    def process(self, samples: np.ndarray) -> np.ndarray:
        x = np.concatenate((self.rest, samples))
        first = len(self.taps) - 1
        count = max(0, (len(x) - first + self.factor - 1) // self.factor)
        self.rest = x[count * self.factor:]
        if not count:
            return np.zeros(0, dtype=np.complex64)
        # upfirdn keeps every factor-th output; shift so that output 0 is at `first`
        skip = first % self.factor
        y = scipy_signal.upfirdn(self.taps, x[skip:], down=self.factor)
        start = (first - skip) // self.factor
        return y[start:start + count]


class TunedDecoder(BaseDecoder):
    """Receive one channel, next to the frequency of the HackRF, as audio for the browser."""

    default_sample_rate = 2.4e6     # / 50 = 48 kHz
    batch_samples = 240_000         # 0.1 s, for little delay

    AUDIO_RATE = 48000
    TUNING_OFFSET = 300_000         # Hz between the HackRF and the channel after retuning
    MIN_OFFSET, MAX_OFFSET = 50_000, 800_000    # Hz within which no retuning is needed
    SPECTRUM_HALF_WIDTH = 850_000   # Hz; the HackRF filters out what is further away
    FFT_SIZE = 2048
    SPECTRUM_PARTS = 1              # the strongest of so many parts of a block counts

    def __init__(self):
        super().__init__()
        self.spectrum = b''         # see _measure_spectrum
        self.noise_db = 0.0         # level of the noise in the spectrum
        self._audio_callback: Optional[Callable] = None
        self._retuning = False      # samples still come from the previous channel
        self._offset = 0.0          # Hz from the HackRF to the channel
        self._phase = 0.0           # of the shift to 0 Hz, in turns

    def _aim(self, carrier: float):
        """Choose the frequency of the HackRF for a channel; keep it when possible."""
        self._offset = carrier - self.frequency
        if not self.MIN_OFFSET <= abs(self._offset) <= self.MAX_OFFSET:
            self.frequency = carrier - self.TUNING_OFFSET
            self._offset = self.TUNING_OFFSET
        self._phase = 0.0

    async def _retune(self, before: float):
        """Tell the gateway, if the frequency is no longer the one of before."""
        if self.frequency == before:
            return
        self._target = int(self.frequency)
        self._retuning = self.gateway_ws is not None
        await self.change_frequency(self.frequency)

    def on_frequency_changed(self, frequency: float):
        if self._retuning and int(frequency) == self._target:
            self._retuning = False

    def set_audio_callback(self, callback: Callable):
        """Set the callback for audio: await callback(pcm_bytes)."""
        self._audio_callback = callback

    async def _send_audio(self, audio: np.ndarray):
        if self._audio_callback and len(audio):
            await self._audio_callback((audio * 32767).astype('<i2').tobytes())

    def _shift(self, iq: np.ndarray) -> np.ndarray:
        """Move the channel to 0 Hz."""
        step = self._offset / self.default_sample_rate
        shift = np.exp(-2j * np.pi * (self._phase + step * np.arange(len(iq)))).astype(np.complex64)
        self._phase = (self._phase + step * len(iq)) % 1
        return iq * shift

    def _measure_spectrum(self, iq: np.ndarray) -> bytes:
        """
        Strength per frequency around the HackRF's own frequency, one byte each:
        5 steps per dB, starting 5 dB below the noise.
        """
        size = self.FFT_SIZE
        count = len(iq) // size // self.SPECTRUM_PARTS * self.SPECTRUM_PARTS
        if not count:
            return b''
        blocks = iq[:count * size].reshape(-1, size)
        blocks = (blocks - iq.mean()) * np.hanning(size).astype(np.float32)
        power = np.abs(np.fft.fft(blocks, axis=1)) ** 2
        power = power.reshape(self.SPECTRUM_PARTS, -1, size).mean(axis=1).max(axis=0)
        power = np.fft.fftshift(power)
        middle = size // 2
        power[middle - 2:middle + 3] = (power[middle - 3] + power[middle + 3]) / 2   # DC spike
        half = int(self.SPECTRUM_HALF_WIDTH / self.default_sample_rate * size)
        power = power[middle - half:middle + half + 1]
        self.noise_db = float(10 * np.log10(max(np.median(power), 1e-12)))
        db = 10 * np.log10(np.maximum(power, 1e-12)) - self.noise_db
        return np.clip((db + 5) * 5, 0, 255).astype(np.uint8).tobytes()
