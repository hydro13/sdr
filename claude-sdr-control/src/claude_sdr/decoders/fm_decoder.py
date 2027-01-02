"""
FM Decoder - Listen to FM radio (87.5-108 MHz) through the HackRF, with RDS.

1. Shift the station to 0 Hz and filter out its neighbours, at 240 kHz
2. FM demodulate
3. Up to 15 kHz: the sound, with de-emphasis, as 16-bit PCM at 48 kHz
4. Around 57 kHz: RDS, see claude_sdr.rds
"""

import asyncio
from typing import Callable, List, Optional

import numpy as np
from scipy import signal as scipy_signal

from ..rds import RdsBits, RdsGroups, RdsStation
from .tuned_decoder import Decimator, TunedDecoder

FM_START_MHZ = 87.5
FM_END_MHZ = 108.0

SCAN_STEP_MHZ = 1.5
SCAN_BLOCKS = 3                     # of 0.1 s per step
STATION_MIN_DB = 8                  # above the noise to count as a station
PILOT_SECONDS = 0.5                 # to wait for the pilot tone of a real station
PILOT_MIN_DB = 10
PILOT_BINS = 1900                   # 19 kHz in steps of 10 Hz
NAME_SECONDS = 2.0                  # to wait for signs of RDS
NAME_MAX_SECONDS = 6.0              # to wait for the name when there is RDS


def check_station(mhz: float) -> float:
    """The frequency on the 50 kHz raster; ValueError outside the FM band."""
    if not FM_START_MHZ <= mhz <= FM_END_MHZ:
        raise ValueError(f'{mhz} is not an FM frequency (87.5-108.0)')
    return round(round(mhz * 20) / 20, 2)


def find_stations(levels: dict) -> List[float]:
    """Stations, strongest first, from the strength in dB per 0.1 MHz."""
    if not levels:
        return []
    noise = np.percentile(list(levels.values()), 10)

    def strongest_here(mhz):
        near = [levels.get(round(mhz + step / 10, 1), -np.inf) for step in (-2, -1, 1, 2)]
        return levels[mhz] >= max(near)

    found = [mhz for mhz, db in levels.items() if db > noise + STATION_MIN_DB and strongest_here(mhz)]
    return sorted(found, key=lambda mhz: -levels[mhz])


class FMDecoder(TunedDecoder):
    """Receive one FM station as audio for the browser, and its RDS."""

    name = "fm"
    default_lna_gain = 32
    default_vga_gain = 30

    FM_RATE = 240_000
    DEVIATION = 75_000              # Hz
    DE_EMPHASIS = 50e-6             # s; 75 in America

    def __init__(self, station_mhz: float = 100.0):
        super().__init__()
        self.scan_progress: Optional[float] = None      # 0-1 while scanning
        self._looking = False       # only the spectrum is wanted
        self._blocks = 0
        self._new_block = asyncio.Event()
        self._set_station(station_mhz)

    def _set_station(self, station_mhz: float):
        self.station_mhz = check_station(station_mhz)
        self._aim(self.station_mhz * 1e6)
        rate = self.default_sample_rate
        self._filter = Decimator(scipy_signal.firwin(121, 100_000, fs=rate), 10)
        self._sound = Decimator(scipy_signal.firwin(97, 16_000, fs=self.FM_RATE), 5)
        self._previous = np.zeros(1, dtype=np.complex64)
        self._alpha = 1 - np.exp(-1 / (self.DE_EMPHASIS * self.AUDIO_RATE))
        self._emphasis = np.zeros(1)
        self._bits = RdsBits(self.FM_RATE)
        self._groups = RdsGroups()
        self.rds = RdsStation()
        self.snr_db = 0.0
        self.pilot_db = 0.0         # pilot tone above what is around it

    async def change_station(self, station_mhz: float):
        """Tune to another station, also while receiving."""
        check_station(station_mhz)          # refuse before anything changes
        before = self.frequency
        self._set_station(station_mhz)
        await self._retune(before)

    @property
    def rds_quality(self) -> float:
        return self._groups.quality

    def _measure_snr(self) -> float:
        """Strength of the station above the emptiest part of the spectrum, in dB."""
        db = np.frombuffer(self.spectrum, np.uint8) / 5
        bin_hz = self.default_sample_rate / self.FFT_SIZE
        middle = len(db) // 2 + round(self._offset / bin_hz)
        half = round(self.DEVIATION / bin_hz)
        station = 10 * np.log10(np.mean(10 ** (db[max(0, middle - half):middle + half + 1] / 10)))
        return float(station - np.percentile(db, 10))

    def _measure_pilot(self, fm: np.ndarray):
        """Nearly every station sends a tone of 19 kHz, for stereo; interference does not."""
        size = self.FM_RATE // 10
        if len(fm) < size:
            return
        power = np.abs(np.fft.rfft(fm[:size] * np.hanning(size))) ** 2
        tone = power[PILOT_BINS - 3:PILOT_BINS + 4].max()
        around = np.r_[power[PILOT_BINS - 150:PILOT_BINS - 30], power[PILOT_BINS + 30:PILOT_BINS + 150]]
        db = 10 * np.log10(max(tone, 1e-12) / max(np.mean(around), 1e-12))
        self.pilot_db += 0.3 * (float(db) - self.pilot_db)

    def demodulate(self, iq: np.ndarray) -> np.ndarray:
        """Turn IQ samples into audio between -1 and 1, and read the RDS."""
        station = np.concatenate((self._previous, self._filter.process(self._shift(iq))))
        self._previous = station[-1:]
        fm = np.angle(station[1:] * station[:-1].conj())
        fm *= self.FM_RATE / (2 * np.pi * self.DEVIATION)       # 1 is the full deviation
        self._measure_pilot(fm)
        for group in self._groups.process(self._bits.process(fm)):
            self.rds.add(group)
        audio = self._sound.process(fm.astype(np.complex64)).real
        audio, self._emphasis = scipy_signal.lfilter(
            [self._alpha], [1, self._alpha - 1], audio, zi=self._emphasis)
        return np.clip(audio * 0.9, -1.0, 1.0)

    async def decode_iq(self, iq_samples: np.ndarray) -> List[str]:
        """Send the audio through the callback; there are no text lines."""
        if self._retuning:
            return []
        self.spectrum = self._measure_spectrum(iq_samples)
        if self.spectrum:
            self.snr_db = self._measure_snr()
        audio = np.zeros(0) if self._looking else self.demodulate(iq_samples)
        if self.scan_progress is not None:
            audio = np.zeros(0)
        # Also without sound, because the spectrum goes along
        if self._audio_callback:
            await self._audio_callback((audio * 32767).astype('<i2').tobytes())
        self._blocks += 1
        self._new_block.set()
        return []

    async def _receive(self, blocks: int):
        """Wait until so many blocks of the present frequency were processed."""
        end = self._blocks + blocks
        while self._blocks < end:
            self._new_block.clear()
            await asyncio.wait_for(self._new_block.wait(), 10)

    def _levels(self) -> dict:
        """Strength in dB per 0.1 MHz in the present spectrum."""
        power = 10 ** ((np.frombuffer(self.spectrum, np.uint8) / 5 - 5 + self.noise_db) / 10)
        bin_hz = self.default_sample_rate / self.FFT_SIZE
        mhz = (self.frequency + (np.arange(len(power)) - len(power) // 2) * bin_hz) / 1e6
        levels = {}
        for tenth in range(int(np.ceil((mhz[0] + 0.06) * 10)), int((mhz[-1] - 0.06) * 10) + 1):
            if FM_START_MHZ <= tenth / 10 <= FM_END_MHZ:
                near = abs(mhz - tenth / 10) < 0.06
                levels[tenth / 10] = float(10 * np.log10(np.mean(power[near])))
        return levels

    async def scan(self, found: Callable):
        """
        Go through the whole band and then along the stations for their names;
        found(mhz, snr_db, rds) is called for each. Returns to the present station.
        """
        station = self.station_mhz
        try:
            self.scan_progress = 0.0
            self._looking = True
            levels = {}
            centers = np.arange(FM_START_MHZ + SCAN_STEP_MHZ / 2, FM_END_MHZ + 0.5, SCAN_STEP_MHZ)
            for i, center in enumerate(centers):
                before, self.frequency = self.frequency, float(center * 1e6)
                await self._retune(before)
                await self._receive(SCAN_BLOCKS)
                for mhz, db in self._levels().items():
                    levels[mhz] = max(db, levels.get(mhz, -np.inf))
                self.scan_progress = 0.2 * (i + 1) / len(centers)
            self._looking = False
            stations = find_stations(levels)
            noise = np.percentile(list(levels.values()), 10)
            for i, mhz in enumerate(stations):
                await self.change_station(mhz)
                for block in range(int(NAME_MAX_SECONDS * 10)):
                    await self._receive(1)
                    real = self.pilot_db >= PILOT_MIN_DB or self.rds.pi is not None
                    if (self.rds.name or (block >= PILOT_SECONDS * 10 and not real)
                            or (block >= NAME_SECONDS * 10 and self.rds.pi is None)):
                        break
                if real:
                    found(mhz, levels[mhz] - noise, self.rds)
                self.scan_progress = 0.2 + 0.8 * (i + 1) / len(stations)
        finally:
            self._looking = False
            self.scan_progress = None
            if self.active:
                await self.change_station(station)

    def get_status(self) -> dict:
        status = super().get_status()
        status.update({
            'station_mhz': self.station_mhz,
            'snr_db': round(self.snr_db, 1),
            'rds': self.rds.to_dict(),
            'audio_rate': self.AUDIO_RATE,
        })
        return status
