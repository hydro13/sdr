"""
Claude SDR Control - Natural Language Control for Software Defined Radio

A Python library for controlling SDR hardware/software through natural language
via Claude Code integration.

Author: Robin (RetryR) + Claude Code
License: TBD
Version: 0.1.0
"""

from .controllers.portapack import PortaPackController
from .controllers.unified import UnifiedSDRController
from .types import SDRBackend, Modulation, SDRStatus

__version__ = "0.1.0"
__all__ = [
    "PortaPackController",
    "UnifiedSDRController",
    "SDRBackend",
    "Modulation",
    "SDRStatus",
]
