"""
Airband Decoder - Listen to aviation voice (AM, 118-137 MHz) through the HackRF.

1. Tune the HackRF next to the channel, away from its own DC spike
2. Shift the channel to 0 Hz and decimate to 48 kHz; channels that the HackRF
   receives at the same time need no retuning
3. Filter to one channel and measure its carrier against the noise (squelch)
4. AM demodulate: envelope, divided by the carrier level
5. Voice filter, then 16-bit PCM through the audio callback

The spectrum of everything received is kept for the waterfall.
"""

import logging
from typing import Callable, List, Optional

import numpy as np
from scipy import signal as scipy_signal

from .base import BaseDecoder

logger = logging.getLogger(__name__)

AIRBAND_START_KHZ = 118000
AIRBAND_END_KHZ = 137000
# Last two digits of a channel name (mod 25 kHz) -> offset of the real frequency.
# 118.000 and 118.005 are the same frequency with a 25 and an 8.33 kHz channel.
CHANNEL_OFFSETS_HZ = {0: 0.0, 5: 0.0, 10: 25000 / 3, 15: 50000 / 3}


def channel_to_hz(channel_mhz: float) -> float:
    """Real carrier frequency of an airband channel name such as 118.110."""
    khz = round(channel_mhz * 1000)
    offset = CHANNEL_OFFSETS_HZ.get(khz % 25)
    if (not AIRBAND_START_KHZ <= khz < AIRBAND_END_KHZ or offset is None
            or abs(channel_mhz * 1000 - khz) > 0.01):
        raise ValueError(f'{channel_mhz} is not an airband channel (118.000-136.990)')
    return (khz - khz % 25) * 1000 + offset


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


class AirbandDecoder(BaseDecoder):
    """Receive one airband channel as audio for the browser."""

    name = "airband"
    default_sample_rate = 2.4e6     # / 50 = 48 kHz
    default_lna_gain = 40
    default_vga_gain = 30
    batch_samples = 240_000         # 0.1 s, for little delay

    AUDIO_RATE = 48000
    TUNING_OFFSET = 300_000         # Hz between the HackRF and the channel after retuning
    MIN_OFFSET, MAX_OFFSET = 50_000, 800_000    # Hz within which no retuning is needed
    SPECTRUM_HALF_WIDTH = 850_000   # Hz; the HackRF filters out what is further away
    FFT_SIZE = 2048
    CHANNEL_HALF_WIDTH = 4000       # Hz
    SQUELCH_HYSTERESIS = 3.0        # dB below the threshold before it closes
    SQUELCH_HANG_BLOCKS = 3         # blocks it stays open after the signal is gone

    def __init__(self, channel_mhz: float = 118.0):
        super().__init__()
        self.squelch_db = 10.0
        self.spectrum = b''         # see _measure_spectrum
        self._audio_callback: Optional[Callable] = None
        self._retuning = False      # samples still come from the previous channel
        self._set_channel(channel_mhz)

    def _set_channel(self, channel_mhz: float):
        carrier = channel_to_hz(channel_mhz)
        self._offset = carrier - self.frequency
        if not self.MIN_OFFSET <= abs(self._offset) <= self.MAX_OFFSET:
            self.frequency = carrier - self.TUNING_OFFSET
            self._offset = self.TUNING_OFFSET
        self.channel_mhz = channel_mhz
        self._reset_state()

    def _reset_state(self):
        rate = self.default_sample_rate
        self._phase = 0.0           # of the shift to 0 Hz, in turns
        self._stage1 = Decimator(scipy_signal.firwin(65, 60000, fs=rate), 10)
        self._stage2 = Decimator(scipy_signal.firwin(81, 16000, fs=rate / 10), 5)
        self._channel = Decimator(
            scipy_signal.firwin(257, self.CHANNEL_HALF_WIDTH, fs=self.AUDIO_RATE), 1)
        self._voice = scipy_signal.butter(4, [250, 3400], 'bandpass',
                                          fs=self.AUDIO_RATE, output='sos')
        self._voice_zi = np.zeros((len(self._voice), 2))
        self._carrier = 0.0
        self._gate = 0.0            # audio gain at the end of the last block
        self._hang = 0
        self.snr_db = 0.0
        self.squelch_open = False

    def set_audio_callback(self, callback: Callable):
        """Set the callback for audio: await callback(pcm_bytes)."""
        self._audio_callback = callback

    async def change_channel(self, channel_mhz: float):
        """Tune to another channel, also while receiving."""
        channel_to_hz(channel_mhz)          # refuse before anything changes
        before = self.frequency
        self._set_channel(channel_mhz)
        if self.frequency == before:
            return
        self._target = int(self.frequency)
        self._retuning = self.gateway_ws is not None
        await self.change_frequency(self.frequency)

    def on_frequency_changed(self, frequency: float):
        if self._retuning and int(frequency) == self._target:
            self._retuning = False

    def _measure_snr(self, baseband: np.ndarray) -> float:
        """Power in the channel against the noise around it, in dB."""
        power = np.abs(np.fft.fft(baseband * np.hanning(len(baseband)))) ** 2
        freqs = np.abs(np.fft.fftfreq(len(baseband), 1 / self.AUDIO_RATE))
        # The median ignores carriers of neighbouring channels; for noise it is
        # ln 2 times the mean
        noise = np.median(power[(freqs > 5000) & (freqs < 14000)]) / np.log(2)
        inside = np.mean(power[freqs < self.CHANNEL_HALF_WIDTH])
        return float(10 * np.log10(max(inside, 1e-12) / max(noise, 1e-12)))

    def _measure_spectrum(self, iq: np.ndarray) -> bytes:
        """
        Strength per frequency around the HackRF's own frequency, one byte each:
        5 steps per dB, starting 5 dB below the noise.
        """
        size = self.FFT_SIZE
        blocks = iq[:len(iq) // size * size].reshape(-1, size)
        if not len(blocks):
            return b''
        blocks = (blocks - iq.mean()) * np.hanning(size).astype(np.float32)
        power = np.fft.fftshift(np.mean(np.abs(np.fft.fft(blocks, axis=1)) ** 2, axis=0))
        middle = size // 2
        power[middle - 2:middle + 3] = (power[middle - 3] + power[middle + 3]) / 2   # DC spike
        half = int(self.SPECTRUM_HALF_WIDTH / self.default_sample_rate * size)
        power = power[middle - half:middle + half + 1]
        db = 10 * np.log10(np.maximum(power, 1e-12) / max(np.median(power), 1e-12))
        return np.clip((db + 5) * 5, 0, 255).astype(np.uint8).tobytes()

    def _update_squelch(self, snr_db: float):
        threshold = self.squelch_db
        if self.squelch_open:
            threshold -= self.SQUELCH_HYSTERESIS
        if self.squelch_db <= 0 or snr_db >= threshold:
            self.squelch_open = True
            self._hang = self.SQUELCH_HANG_BLOCKS
        elif self._hang > 0:
            self._hang -= 1
        else:
            self.squelch_open = False

    def demodulate(self, iq: np.ndarray) -> np.ndarray:
        """Turn IQ samples into audio between -1 and 1; silence while squelched."""
        step = self._offset / self.default_sample_rate
        shift = np.exp(-2j * np.pi * (self._phase + step * np.arange(len(iq)))).astype(np.complex64)
        self._phase = (self._phase + step * len(iq)) % 1
        baseband = self._stage2.process(self._stage1.process(iq * shift))
        if len(baseband) < 64:
            return np.zeros(0)

        self.snr_db = self._measure_snr(baseband)
        was_open = self.squelch_open
        self._update_squelch(self.snr_db)

        envelope = np.abs(self._channel.process(baseband))
        level = float(np.mean(envelope))
        previous = self._carrier if was_open and self._carrier > 0 else level
        self._carrier = previous + 0.5 * (level - previous)
        carrier = np.linspace(previous, self._carrier, len(envelope))
        audio = envelope / np.maximum(carrier, 1e-6) - 1.0
        audio, self._voice_zi = scipy_signal.sosfilt(self._voice, audio, zi=self._voice_zi)

        # Fade over 5 ms when the squelch opens or closes, against clicks
        target = 1.0 if self.squelch_open else 0.0
        gate = np.full(len(audio), target)
        ramp = min(len(audio), self.AUDIO_RATE // 200)
        gate[:ramp] = np.linspace(self._gate, target, ramp)
        self._gate = target
        return np.clip(audio * gate * 0.8, -1.0, 1.0)

    async def decode_iq(self, iq_samples: np.ndarray) -> List[str]:
        """Send the audio through the callback; there are no text lines."""
        if self._retuning:
            return []
        self.spectrum = self._measure_spectrum(iq_samples)
        audio = self.demodulate(iq_samples)
        if self._audio_callback and len(audio):
            await self._audio_callback((audio * 32767).astype('<i2').tobytes())
        return []

    def get_status(self) -> dict:
        status = super().get_status()
        status.update({
            'channel_mhz': self.channel_mhz,
            'snr_db': round(self.snr_db, 1),
            'squelch_db': self.squelch_db,
            'squelch_open': self.squelch_open,
            'audio_rate': self.AUDIO_RATE,
        })
        return status
