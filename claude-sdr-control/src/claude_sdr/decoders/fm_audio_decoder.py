"""
FM Audio Decoder - Listen to FM radio through the HackRF.

Algorithm:
1. Tune HackRF to FM frequency (87.5-108 MHz)
2. FM demodulate at full sample rate (conjugate multiply)
3. Low-pass filter + decimate to 48 kHz audio
4. De-emphasis filter (50us EU / 75us US)
5. Stream 16-bit PCM over WebSocket to browser

Output: Raw PCM audio bytes (int16, 48 kHz, mono) sent via audio callback.
"""

import asyncio
import logging
from typing import Optional, Callable, List

import numpy as np
from scipy import signal as scipy_signal

from .base import BaseDecoder

logger = logging.getLogger(__name__)

# FM broadcast constants
FM_BAND_START = 87.5e6
FM_BAND_END = 108.0e6
FM_DEVIATION = 75000     # FM broadcast deviation (+/-75 kHz)


class FMAudioDecoder(BaseDecoder):
    """Decode FM broadcast radio to audio PCM for browser playback."""

    name = "fm_audio"
    default_frequency = 100e6      # Default FM frequency (100.0 MHz)
    default_sample_rate = 2.4e6    # 2.4 MSPS → exactly 48 kHz after ÷50
    default_lna_gain = 32          # LNA gain
    default_vga_gain = 30          # VGA gain (conservative to avoid clipping)

    # Audio output rate (2.4M / 50 = 48000 exactly)
    DECIMATION_TOTAL = 50
    AUDIO_RATE = 48000

    def __init__(self):
        super().__init__()
        self.current_frequency_mhz = 100.0
        self._audio_callback: Optional[Callable] = None

        # Volume (0.0 - 1.0)
        self.volume = 0.7
        self.stereo = False

        # === Persistent state across batches ===
        self._prev_iq_sample = None    # Last IQ sample for demod continuity
        self._deemph_state = 0.0       # De-emphasis IIR state

        # Two-stage decimation: ÷10 then ÷5 = ÷50 total
        self._stage1_dec = 10   # 2.4M → 240k
        self._stage2_dec = 5    # 240k → 48k

        # FIR anti-alias filter for stage 1 (before ÷10)
        # Cutoff 100 kHz at 2.4 MHz sampling → passes FM audio + subcarriers
        # Nyquist after ÷10 = 120 kHz, so 100 kHz cutoff gives 20 kHz guard
        self._fir1 = scipy_signal.firwin(65, 100000, fs=self.default_sample_rate)
        self._fir1_zi = None

        # FIR anti-alias filter for stage 2 (before ÷5)
        # Cutoff 16 kHz at 240 kHz sampling → mono audio only
        # Nyquist after ÷5 = 24 kHz, so 16 kHz cutoff gives 8 kHz guard
        self._fir2 = scipy_signal.firwin(65, 16000, fs=240000)
        self._fir2_zi = None

        # De-emphasis: tau = 50us for EU
        # Single-pole IIR: y[n] = alpha * x[n] + (1-alpha) * y[n-1]
        tau = 50e-6
        self._deemph_alpha = 1.0 - np.exp(-1.0 / (tau * self.AUDIO_RATE))

        self._log_counter = 0

    def _reset_state(self):
        """Reset all persistent DSP state (call on frequency change)."""
        self._prev_iq_sample = None
        self._deemph_state = 0.0
        self._fir1_zi = None
        self._fir2_zi = None
        self._log_counter = 0

    def set_frequency_mhz(self, freq_mhz: float):
        """Set FM frequency to tune to."""
        self.current_frequency_mhz = freq_mhz
        self.frequency = freq_mhz * 1e6
        self._reset_state()

    def set_audio_callback(self, callback: Callable):
        """Set callback for audio data: callback(pcm_bytes: bytes)."""
        self._audio_callback = callback

    async def decode_iq(self, iq_samples: np.ndarray) -> List[str]:
        """
        Decode FM IQ samples to audio PCM.

        Returns empty list (audio goes through the audio callback).
        """
        if len(iq_samples) < 200:
            return []

        try:
            # === 1. FM demodulation at full sample rate (2.4 MSPS) ===
            # Prepend last sample from previous batch for phase continuity
            if self._prev_iq_sample is not None:
                iq = np.concatenate(([self._prev_iq_sample], iq_samples))
            else:
                iq = iq_samples

            self._prev_iq_sample = iq_samples[-1]

            # Conjugate multiply: instantaneous frequency
            product = iq[1:] * np.conj(iq[:-1])
            fm_demod = np.angle(product)  # -π to π, real-valued

            # === 2. Stage 1: lowpass + decimate ÷10 (2.4M → 240k) ===
            if self._fir1_zi is None:
                self._fir1_zi = np.zeros(len(self._fir1) - 1)
            filtered1, self._fir1_zi = scipy_signal.lfilter(
                self._fir1, [1.0], fm_demod, zi=self._fir1_zi)
            stage1 = filtered1[::self._stage1_dec]

            # === 3. Stage 2: lowpass + decimate ÷5 (240k → 48k) ===
            if self._fir2_zi is None:
                self._fir2_zi = np.zeros(len(self._fir2) - 1)
            filtered2, self._fir2_zi = scipy_signal.lfilter(
                self._fir2, [1.0], stage1, zi=self._fir2_zi)
            audio = filtered2[::self._stage2_dec]

            # === 4. Normalize: ±π → ±1 ===
            audio = audio / np.pi

            # === 5. De-emphasis (simple one-pole IIR with state) ===
            alpha = self._deemph_alpha
            state = self._deemph_state
            for i in range(len(audio)):
                state = alpha * audio[i] + (1.0 - alpha) * state
                audio[i] = state
            self._deemph_state = state

            # === 6. Volume + boost + clip ===
            audio = audio * self.volume * 5.0
            audio = np.clip(audio, -1.0, 1.0)

            # === 7. Convert to 16-bit PCM ===
            pcm_int16 = (audio * 32767).astype(np.int16)
            pcm_bytes = pcm_int16.tobytes()

            # === 8. Diagnostic logging (every 20 batches) ===
            self._log_counter += 1
            if self._log_counter <= 3 or self._log_counter % 20 == 0:
                iq_mag = np.mean(np.abs(iq_samples[:1000]))
                demod_rms = np.sqrt(np.mean(fm_demod[:1000]**2))
                audio_rms = np.sqrt(np.mean(audio**2))
                logger.info(f"[fm_audio] Batch {self._log_counter}: "
                           f"IQ_mag={iq_mag:.3f} demod_rms={demod_rms:.3f} "
                           f"audio_rms={audio_rms:.4f} "
                           f"pcm_samples={len(pcm_int16)} "
                           f"iq_in={len(iq_samples)}")

            # === 9. Send audio through callback ===
            if self._audio_callback and len(pcm_bytes) > 0:
                await self._audio_callback(pcm_bytes)

        except Exception as e:
            logger.error(f"[fm_audio] Decode error: {type(e).__name__}: {e}")

        return []

    async def change_frequency(self, new_freq: float):
        """Override to reset DSP state on frequency change."""
        self._reset_state()
        await super().change_frequency(new_freq)
        self.current_frequency_mhz = new_freq / 1e6

    def get_status(self) -> dict:
        status = super().get_status()
        status.update({
            'current_frequency_mhz': self.current_frequency_mhz,
            'volume': self.volume,
            'audio_rate': self.AUDIO_RATE,
            'stereo': self.stereo,
        })
        return status
