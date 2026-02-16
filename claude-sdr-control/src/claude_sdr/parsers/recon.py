"""
Recon (Frequency Scanner) Parser

Parses frequency scan results from PortaPack H2 Recon app.
Tracks found signals, frequency activity, and signal strength over time.
"""

import json
from typing import Dict, List, Optional
from dataclasses import dataclass, field
from datetime import datetime


# Common frequency band definitions
FREQUENCY_BANDS = [
    {'name': 'VHF Low', 'start': 30.0, 'end': 88.0, 'desc': 'Business, government'},
    {'name': 'FM Broadcast', 'start': 88.0, 'end': 108.0, 'desc': 'FM radio stations'},
    {'name': 'Airband', 'start': 108.0, 'end': 137.0, 'desc': 'Aviation communications'},
    {'name': '2m Ham', 'start': 144.0, 'end': 148.0, 'desc': 'Amateur radio 2m band'},
    {'name': 'Marine VHF', 'start': 156.0, 'end': 162.0, 'desc': 'Maritime communications'},
    {'name': 'Weather', 'start': 162.4, 'end': 162.6, 'desc': 'NOAA weather radio'},
    {'name': 'PMR446', 'start': 446.0, 'end': 446.2, 'desc': 'License-free walkie-talkies'},
    {'name': '70cm Ham', 'start': 430.0, 'end': 440.0, 'desc': 'Amateur radio 70cm band'},
    {'name': 'ISM 433', 'start': 433.0, 'end': 434.8, 'desc': 'ISM band (remotes, sensors)'},
    {'name': 'ISM 868', 'start': 868.0, 'end': 870.0, 'desc': 'ISM band EU (LoRa, IoT)'},
    {'name': 'GSM 900', 'start': 935.0, 'end': 960.0, 'desc': 'GSM mobile downlink'},
    {'name': 'ADS-B', 'start': 1090.0, 'end': 1090.0, 'desc': 'Aircraft transponders'},
]


@dataclass
class ReconSignal:
    """A signal found during frequency scanning."""
    frequency: float  # MHz
    signal_strength: float  # dBm or relative
    bandwidth: Optional[float] = None  # kHz
    modulation: Optional[str] = None  # AM, FM, WFM, etc.
    description: Optional[str] = None
    band_name: Optional[str] = None
    first_seen: Optional[datetime] = None
    last_seen: Optional[datetime] = None
    hit_count: int = 1  # Number of times detected
    active: bool = True  # Currently active

    # Signal strength history for sparkline
    strength_history: List[float] = field(default_factory=list)

    def update(self, strength: float, timestamp: datetime):
        self.signal_strength = strength
        self.last_seen = timestamp
        self.hit_count += 1
        self.active = True
        self.strength_history.append(strength)
        if len(self.strength_history) > 60:
            self.strength_history = self.strength_history[-60:]

    def to_dict(self) -> dict:
        return {
            'frequency': self.frequency,
            'signal_strength': self.signal_strength,
            'bandwidth': self.bandwidth,
            'modulation': self.modulation,
            'description': self.description,
            'band_name': self.band_name,
            'first_seen': self.first_seen.isoformat() if self.first_seen else None,
            'last_seen': self.last_seen.isoformat() if self.last_seen else None,
            'hit_count': self.hit_count,
            'active': self.active,
            'strength_history': self.strength_history[-20:]
        }


@dataclass
class ScanRange:
    """Defines a frequency scan range."""
    start_freq: float  # MHz
    end_freq: float  # MHz
    step: float = 0.0125  # MHz (12.5 kHz default)
    squelch: float = -60.0  # dBm threshold
    current_freq: Optional[float] = None
    progress: float = 0.0  # 0-100%

    def to_dict(self) -> dict:
        return {
            'start_freq': self.start_freq,
            'end_freq': self.end_freq,
            'step': self.step,
            'squelch': self.squelch,
            'current_freq': self.current_freq,
            'progress': self.progress
        }


class ReconParser:
    """Parser for Recon frequency scan results."""

    def __init__(self):
        self.signals: Dict[str, ReconSignal] = {}  # keyed by freq string
        self.scan_range: Optional[ScanRange] = None
        self.scanning: bool = False
        self.total_scans: int = 0

    def parse_line(self, line: str, timestamp: Optional[datetime] = None) -> Optional[float]:
        """Parse a JSON line of scan data. Returns frequency if signal found."""
        line = line.strip()
        if not line:
            return None

        ts = timestamp or datetime.now()

        try:
            data = json.loads(line)
        except json.JSONDecodeError:
            return None

        # Scan progress update
        if data.get('type') == 'scan_progress':
            if self.scan_range:
                self.scan_range.current_freq = data.get('current_freq')
                self.scan_range.progress = data.get('progress', 0)
            return None

        freq = data.get('frequency')
        if not freq:
            return None

        freq = float(freq)
        freq_key = f"{freq:.4f}"
        strength = float(data.get('signal_strength', -80))

        if freq_key in self.signals:
            self.signals[freq_key].update(strength, ts)
        else:
            band_name = self._get_band_name(freq)
            self.signals[freq_key] = ReconSignal(
                frequency=freq,
                signal_strength=strength,
                bandwidth=data.get('bandwidth'),
                modulation=data.get('modulation'),
                description=data.get('description'),
                band_name=band_name,
                first_seen=ts,
                last_seen=ts,
                strength_history=[strength]
            )

        return freq

    def _get_band_name(self, freq: float) -> Optional[str]:
        for band in FREQUENCY_BANDS:
            if band['start'] <= freq <= band['end']:
                return band['name']
        return None

    def get_signals_list(self, sort_by: str = 'signal_strength', active_only: bool = False) -> List[ReconSignal]:
        signals = list(self.signals.values())
        if active_only:
            signals = [s for s in signals if s.active]
        if sort_by == 'signal_strength':
            signals.sort(key=lambda s: s.signal_strength, reverse=True)
        elif sort_by == 'frequency':
            signals.sort(key=lambda s: s.frequency)
        elif sort_by == 'hit_count':
            signals.sort(key=lambda s: s.hit_count, reverse=True)
        return signals

    def get_band_activity(self) -> List[dict]:
        """Get signal counts per frequency band."""
        band_counts = {}
        for sig in self.signals.values():
            band = sig.band_name or "Other"
            if band not in band_counts:
                band_counts[band] = {'name': band, 'signals': 0, 'strongest': -999}
            band_counts[band]['signals'] += 1
            if sig.signal_strength > band_counts[band]['strongest']:
                band_counts[band]['strongest'] = sig.signal_strength
        return sorted(band_counts.values(), key=lambda b: b['signals'], reverse=True)

    def get_stats(self) -> dict:
        return {
            'total_signals': len(self.signals),
            'active_signals': sum(1 for s in self.signals.values() if s.active),
            'scanning': self.scanning,
            'scan_range': self.scan_range.to_dict() if self.scan_range else None,
            'band_activity': self.get_band_activity()
        }

    def clear(self):
        self.signals.clear()
        self.total_scans = 0
