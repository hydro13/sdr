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
    - FMDecoder:      87.5-108 MHz, FM radio sound and RDS
    - WeatherDecoder: 433/868 MHz, weather sensors, through rtl_433
    - SubGHzDecoder:  315-915 MHz, remotes and other short transmissions, through rtl_433
    - APRSDecoder:    144.800 MHz and other regions, positions of radio amateurs
"""

from .base import BaseDecoder
from .adsb_decoder import ADSBDecoder
from .recon_decoder import ReconDecoder
from .weather_decoder import WeatherDecoder
from .subghz_decoder import SubGHzDecoder
from .aprs_decoder import APRSDecoder
from .fm_decoder import FMDecoder
from .airband_decoder import AirbandDecoder

__all__ = [
    'BaseDecoder',
    'ADSBDecoder',
    'ReconDecoder',
    'WeatherDecoder',
    'SubGHzDecoder',
    'APRSDecoder',
    'FMDecoder',
    'AirbandDecoder',
]
