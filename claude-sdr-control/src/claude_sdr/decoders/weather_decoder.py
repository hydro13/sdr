"""
Weather Decoder - Wireless thermometers and weather stations on 433 and 868 MHz.

rtl_433 (https://github.com/merbanan/rtl_433) does the decoding: it knows hundreds of
sensors with their checksums. This class gives it the samples of the gateway, so that the
HackRF stays shared, and passes on what it reads.
"""

import asyncio
import json
import logging
import shutil
from typing import Callable, Optional

import numpy as np
from scipy import signal as scipy_signal

from .tuned_decoder import Decimator, TunedDecoder

logger = logging.getLogger(__name__)

BANDS = (433.92, 868.3)         # MHz
CHANNEL_WIDTH = 380_000         # Hz on each side that is received


def rtl_433_path() -> Optional[str]:
    return shutil.which('rtl_433')


class WeatherDecoder(TunedDecoder):
    """Receive one band of weather sensors."""

    name = "weather"
    default_lna_gain = 40
    default_vga_gain = 36
    TUNING_OFFSET = MIN_OFFSET = MAX_OFFSET = 450_000       # keeps the DC spike out of the band
    SPECTRUM_PARTS = 8          # shows bursts that are much shorter than a block
    DECIMATION = 2

    def __init__(self, band_mhz: float, on_message: Callable[[dict], None]):
        super().__init__()
        if band_mhz not in BANDS:
            raise ValueError('Use ' + ' or '.join(f'{band} MHz' for band in BANDS))
        self.band_mhz = band_mhz
        self._on_message = on_message
        self._process: Optional[asyncio.subprocess.Process] = None
        rate = self.default_sample_rate
        self._channel = Decimator(scipy_signal.firwin(97, CHANNEL_WIDTH + 30_000, fs=rate), self.DECIMATION)
        self._aim(band_mhz * 1e6)

    async def run(self, gateway_url: str = "ws://localhost:5053", on_decoded=None):
        path = rtl_433_path()
        if not path:
            self.error = 'rtl_433 is not installed, see the README'
            return
        self._process = await asyncio.create_subprocess_exec(
            path, '-r', 'cs16:-', '-s', str(int(self.default_sample_rate / self.DECIMATION)),
            '-f', str(int(self.band_mhz * 1e6)), '-F', 'json', '-C', 'si',
            '-Y', 'autolevel', '-Y', 'magest',              # finds signals some 6 dB weaker
            stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL)
        reader = asyncio.create_task(self._read())
        try:
            await super().run(gateway_url, on_decoded)
        finally:
            self._process.stdin.close()
            try:
                await asyncio.wait_for(reader, 3)           # what it was still working on
                await asyncio.wait_for(self._process.wait(), 1)
            except asyncio.TimeoutError:
                self._process.kill()
                await self._process.wait()

    async def _read(self):
        async for line in self._process.stdout:
            try:
                self._on_message(json.loads(line))
            except (ValueError, KeyError, TypeError) as e:
                logger.warning(f"[weather] Skipped a line of rtl_433: {type(e).__name__}: {e}")

    async def decode_iq(self, iq_samples: np.ndarray) -> list:
        self.spectrum = self._measure_spectrum(iq_samples)
        band = self._channel.process(self._shift(iq_samples))
        samples = np.clip(band.view(np.float32), -1, 1) * 32767
        try:
            self._process.stdin.write(samples.astype('<i2').tobytes())
            await self._process.stdin.drain()
        except ConnectionError:
            self.error = 'rtl_433 stopped unexpectedly'
            self.active = False
        if self._audio_callback:
            await self._audio_callback(b'')                 # no sound: only tells there is news
        return []
