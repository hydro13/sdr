"""
Type definitions for Claude SDR Control

Enums and dataclasses used across the library.
"""

from enum import Enum
from dataclasses import dataclass
from typing import Optional


class SDRBackend(Enum):
    """Supported SDR backends"""
    PORTAPACK = "portapack"
    SDRSHARP = "sdrsharp"
    SDRCONSOLE = "sdrconsole"
    HACKRF = "hackrf"
    GNURADIO = "gnuradio"


class Modulation(Enum):
    """Supported modulation types"""
    AM = "AM"
    FM = "FM"
    NFM = "NFM"  # Narrow FM
    WFM = "WFM"  # Wide FM
    USB = "USB"
    LSB = "LSB"
    CW = "CW"
    RAW = "RAW"  # Raw IQ


@dataclass
class SDRStatus:
    """Current SDR state"""
    frequency: float  # Hz
    modulation: Optional[Modulation] = None
    gain_lna: Optional[int] = None  # dB
    gain_vga: Optional[int] = None  # dB
    signal_strength: Optional[float] = None  # dBm
    squelch_enabled: bool = False
    squelch_threshold: Optional[int] = None
    recording: bool = False
    current_app: Optional[str] = None
