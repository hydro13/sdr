"""
SDR IQ Decoders - Convert raw IQ samples from HackRF Gateway to parsed data.

Each decoder connects to the SDR Gateway WebSocket, receives IQ samples at
a specific frequency, demodulates and decodes the signal, then feeds text
lines to the existing parsers.

Architecture:
    HackRF One (USB) → Gateway (ws://localhost:5053) → Decoder → Parser → Dashboard

Decoders:
    - ADSBDecoder:    1090 MHz, Mode-S pulse demodulation, pyModeS decoding
    - ReconDecoder:   Sweeps frequencies, FFT-based signal detection
    - RDSDecoder:     FM band, FM demod + 57 kHz RDS subcarrier extraction
    - WeatherDecoder: 433/868 MHz, OOK/ASK envelope detection
    - APRSDecoder:    144.800 MHz, FM demod + Bell 202 AFSK
"""

from .base import BaseDecoder
from .adsb_decoder import ADSBDecoder
from .recon_decoder import ReconDecoder
from .rds_decoder import RDSDecoder
from .weather_decoder import WeatherDecoder
from .aprs_decoder import APRSDecoder
from .fm_audio_decoder import FMAudioDecoder
from .airband_decoder import AirbandDecoder

__all__ = [
    'BaseDecoder',
    'ADSBDecoder',
    'ReconDecoder',
    'RDSDecoder',
    'WeatherDecoder',
    'APRSDecoder',
    'FMAudioDecoder',
    'AirbandDecoder',
]
