"""
SubGHz Decoder - Remotes, doorbells, alarms and other short transmissions.

Every transmission is found and measured here (see bursts.py); rtl_433 tells which device
it was. What rtl_433 reads without a clear transmission at that moment is noise, and is
left out.
"""

from datetime import datetime, timedelta
from typing import Callable, List

import numpy as np

from ..bursts import Bursts
from .rtl_433_decoder import Rtl433Decoder

MARGIN = 0.1                    # seconds between the clocks of rtl_433 and the bursts
REMEMBERED = 10.0               # seconds to wait for the other one
MIN_STRENGTH = 18               # dB; rtl_433 misreads weaker transmissions


class SubGHzDecoder(Rtl433Decoder):
    """Receive one band; on_transmission(transmission) is called again when a device is found."""

    name = "subghz"
    BANDS = (315.0, 433.92, 868.3, 915.0)

    def __init__(self, band_mhz: float, on_transmission: Callable[[dict], None]):
        super().__init__(band_mhz, self._name_device)
        self._on_transmission = on_transmission
        self._bursts = Bursts(self.BAND_RATE)
        self._recent: List[dict] = []
        self._messages: List[tuple] = []        # (seconds, message) without a burst so far

    def on_band(self, band: np.ndarray):
        bursts = self._bursts.process(band)
        now = self._bursts.position / self.BAND_RATE
        for burst in bursts:
            transmission = {
                'time': (datetime.now().astimezone() - timedelta(seconds=now - burst['start'])).isoformat(),
                'start': burst['start'], 'end': burst['end'],
                'duration_ms': round((burst['end'] - burst['start']) * 1000),
                'band_mhz': self.band_mhz,
                'mhz': round(self.band_mhz + burst['hz'] / 1e6, 3),
                'strength_db': round(burst['strength_db']),
                'kind': burst['kind'], 'pulses_us': burst['pulses_us'],
                'code': burst['code'], 'device': None,
            }
            self._recent.append(transmission)
            self._on_transmission(transmission)
        self._recent = [each for each in self._recent if each['end'] > now - REMEMBERED]
        waiting, self._messages = self._messages, []
        for at, message in waiting:
            if at > now - REMEMBERED:
                self._match(at, message)

    def _name_device(self, message: dict):
        self._match(float(message.pop('time').strip('@s')), message)

    def _match(self, at: float, message: dict):
        for transmission in self._recent:
            if transmission['start'] - MARGIN <= at <= transmission['end'] + MARGIN:
                # The first counts: some devices fit more than one description
                if transmission['device'] is None and transmission['strength_db'] >= MIN_STRENGTH:
                    transmission['device'] = message
                    self._on_transmission(transmission)
                return
        self._messages.append((at, message))
