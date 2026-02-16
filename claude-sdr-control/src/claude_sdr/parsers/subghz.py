"""
Sub-GHz Protocol Parser

Parses captured Sub-GHz signals from 300-928 MHz ISM bands.
Supports: OOK/ASK remotes, car keys, doorbells, IoT devices.
"""

import json
from typing import Dict, List, Optional
from dataclasses import dataclass, field
from datetime import datetime


# Known Sub-GHz protocols
PROTOCOLS = {
    'princeton': {'name': 'Princeton', 'bits': 24, 'desc': 'Common remote control'},
    'keeloq': {'name': 'KeeLoq', 'bits': 66, 'desc': 'Rolling code (car keys, garage doors)'},
    'nice_flo': {'name': 'Nice FLO', 'bits': 12, 'desc': 'Gate/garage opener'},
    'came_twee': {'name': 'CAME TWEE', 'bits': 12, 'desc': 'Gate opener'},
    'linear': {'name': 'Linear', 'bits': 10, 'desc': 'Garage door opener'},
    'honeywell': {'name': 'Honeywell', 'bits': 48, 'desc': 'Security sensor'},
    'oregon_v1': {'name': 'Oregon V1', 'bits': 32, 'desc': 'Weather sensor'},
    'x10': {'name': 'X10', 'bits': 32, 'desc': 'Home automation'},
    'unknown': {'name': 'Unknown', 'bits': 0, 'desc': 'Unidentified signal'},
}

# Common Sub-GHz frequencies
COMMON_FREQUENCIES = {
    315.0: "US ISM (315 MHz)",
    390.0: "US car keys",
    418.0: "EU car keys",
    433.92: "EU ISM (433 MHz)",
    868.35: "EU ISM (868 MHz)",
    915.0: "US ISM (915 MHz)",
}


@dataclass
class SubGHzSignal:
    """Represents a captured Sub-GHz signal."""
    capture_id: str  # Unique capture identifier
    timestamp: datetime
    frequency: float  # MHz
    protocol: str  # Protocol name
    modulation: str = "OOK"  # OOK, ASK, FSK, GFSK
    raw_data: Optional[str] = None  # Hex string of captured data
    bit_length: int = 0
    rssi: Optional[float] = None  # dBm
    device_type: Optional[str] = None  # "car_key", "remote", "doorbell", etc.
    device_name: Optional[str] = None  # User-assigned name
    rolling_code: bool = False  # True if rolling code detected
    repeat_count: int = 1  # How many times signal was repeated

    def to_dict(self) -> dict:
        freq_label = COMMON_FREQUENCIES.get(self.frequency, f"{self.frequency} MHz")
        proto_info = PROTOCOLS.get(self.protocol, PROTOCOLS['unknown'])
        return {
            'capture_id': self.capture_id,
            'timestamp': self.timestamp.isoformat(),
            'frequency': self.frequency,
            'frequency_label': freq_label,
            'protocol': self.protocol,
            'protocol_name': proto_info['name'],
            'protocol_desc': proto_info['desc'],
            'modulation': self.modulation,
            'raw_data': self.raw_data,
            'bit_length': self.bit_length,
            'rssi': self.rssi,
            'device_type': self.device_type,
            'device_name': self.device_name,
            'rolling_code': self.rolling_code,
            'repeat_count': self.repeat_count
        }


class SubGHzParser:
    """Parser for Sub-GHz signal captures."""

    def __init__(self):
        self.signals: List[SubGHzSignal] = []
        self.signal_count = 0
        # Stats
        self.protocol_counts: Dict[str, int] = {}
        self.frequency_counts: Dict[float, int] = {}

    def parse_line(self, line: str, timestamp: Optional[datetime] = None) -> Optional[str]:
        """Parse a JSON line of SubGHz capture data. Returns capture_id."""
        line = line.strip()
        if not line:
            return None

        ts = timestamp or datetime.now()

        try:
            data = json.loads(line)
        except json.JSONDecodeError:
            return None

        self.signal_count += 1
        capture_id = data.get('capture_id', f"SIG-{self.signal_count:04d}")

        signal = SubGHzSignal(
            capture_id=capture_id,
            timestamp=ts,
            frequency=float(data.get('frequency', 433.92)),
            protocol=data.get('protocol', 'unknown'),
            modulation=data.get('modulation', 'OOK'),
            raw_data=data.get('raw_data'),
            bit_length=int(data.get('bit_length', 0)),
            rssi=data.get('rssi'),
            device_type=data.get('device_type'),
            device_name=data.get('device_name'),
            rolling_code=data.get('rolling_code', False),
            repeat_count=int(data.get('repeat_count', 1))
        )

        self.signals.append(signal)

        # Update stats
        proto = signal.protocol
        self.protocol_counts[proto] = self.protocol_counts.get(proto, 0) + 1
        self.frequency_counts[signal.frequency] = self.frequency_counts.get(signal.frequency, 0) + 1

        # Keep last 500 signals
        if len(self.signals) > 500:
            self.signals = self.signals[-500:]

        return capture_id

    def get_signals_list(self, sort_by: str = 'timestamp') -> List[SubGHzSignal]:
        signals = list(self.signals)
        if sort_by == 'timestamp':
            signals.sort(key=lambda s: s.timestamp, reverse=True)
        elif sort_by == 'frequency':
            signals.sort(key=lambda s: s.frequency)
        elif sort_by == 'rssi':
            signals.sort(key=lambda s: s.rssi or -999, reverse=True)
        return signals

    def get_stats(self) -> dict:
        return {
            'total_captures': len(self.signals),
            'protocols': dict(self.protocol_counts),
            'frequencies': {str(k): v for k, v in self.frequency_counts.items()},
            'unique_protocols': len(self.protocol_counts),
            'unique_frequencies': len(self.frequency_counts)
        }

    def clear(self):
        self.signals.clear()
        self.signal_count = 0
        self.protocol_counts.clear()
        self.frequency_counts.clear()
