"""
APRS Decoder - Position reports and messages of radio amateurs, on one frequency per region.

1. Shift the channel to 0 Hz and filter out its neighbours, at 48 kHz
2. FM demodulate
3. Find the packets in the tones, see claude_sdr.ax25
"""

import logging
from typing import Callable

import numpy as np
from scipy import signal as scipy_signal

from ..ax25 import Modem, read_frame
from .tuned_decoder import Decimator, TunedDecoder

logger = logging.getLogger(__name__)


class APRSDecoder(TunedDecoder):
    """Receive one frequency and give every packet to on_packet."""

    name = "aprs"
    default_lna_gain = 32
    default_vga_gain = 30
    SPECTRUM_PARTS = 2

    # Europe, North America, New Zealand, Japan, Australia, Brazil and the space station
    FREQUENCIES = (144.8, 144.39, 144.575, 144.66, 145.175, 145.57, 145.825)
    HALF_WIDTH = 8_500              # Hz, with room for transmitters that are a bit off
    DEVIATION = 3_000               # Hz

    def __init__(self, mhz: float, on_packet: Callable[[dict], None]):
        super().__init__()
        if mhz not in self.FREQUENCIES:
            raise ValueError('Use one of ' + ', '.join(f'{each} MHz' for each in self.FREQUENCIES))
        self.band_mhz = mhz
        self._on_packet = on_packet
        self._aim(mhz * 1e6)
        rate = self.default_sample_rate
        self._first = Decimator(scipy_signal.firwin(81, 60_000, fs=rate), 10)
        self._second = Decimator(scipy_signal.firwin(121, self.HALF_WIDTH, fs=rate / 10), 5)
        self._previous = np.zeros(1, dtype=np.complex64)
        self._modem = Modem()

    async def decode_iq(self, iq_samples: np.ndarray) -> list:
        self.spectrum = self._measure_spectrum(iq_samples)
        channel = self._second.process(self._first.process(self._shift(iq_samples)))
        channel = np.concatenate((self._previous, channel))
        self._previous = channel[-1:]
        fm = np.angle(channel[1:] * channel[:-1].conj())
        fm *= self.AUDIO_RATE / (2 * np.pi * self.DEVIATION)
        for frame in self._modem.process(fm.astype(np.float32)):
            packet = read_frame(frame)
            if packet:
                try:
                    self._on_packet(packet)
                except Exception as e:                  # one odd packet must not stop the rest
                    logger.warning(f"[aprs] Skipped a packet: {type(e).__name__}: {e}")
        if self._audio_callback:
            await self._audio_callback(b'')             # no sound: only tells there is news
        return []
