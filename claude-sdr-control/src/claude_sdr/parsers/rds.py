"""
RDS (Radio Data System) Parser for FM Radio

Parses RDS data from PortaPack H2 FM RDS receiver.
Supports: PS (Program Service), RT (Radio Text), PTY (Program Type),
          PI (Program Identification), AF (Alternative Frequencies).
"""

import json
from pathlib import Path
from typing import Dict, List, Optional
from dataclasses import dataclass, field
from datetime import datetime


# RDS Program Type codes (Europe)
PTY_CODES = {
    0: "None", 1: "News", 2: "Current Affairs", 3: "Information",
    4: "Sport", 5: "Education", 6: "Drama", 7: "Culture",
    8: "Science", 9: "Varied", 10: "Pop Music", 11: "Rock Music",
    12: "Easy Listening", 13: "Light Classical", 14: "Serious Classical",
    15: "Other Music", 16: "Weather", 17: "Finance", 18: "Children",
    19: "Social Affairs", 20: "Religion", 21: "Phone In", 22: "Travel",
    23: "Leisure", 24: "Jazz Music", 25: "Country Music", 26: "National Music",
    27: "Oldies Music", 28: "Folk Music", 29: "Documentary", 30: "Alarm Test",
    31: "Alarm"
}


@dataclass
class RDSStation:
    """Represents a detected FM station with RDS data."""
    frequency: float  # MHz (e.g., 100.7)
    pi_code: Optional[str] = None  # Program Identification (hex, e.g., "1FC5")
    ps_name: Optional[str] = None  # Program Service name (8 chars, e.g., "BBC R1  ")
    radio_text: Optional[str] = None  # Radio Text (up to 64 chars)
    pty_code: int = 0  # Program Type code (0-31)
    tp: bool = False  # Traffic Programme flag
    ta: bool = False  # Traffic Announcement flag
    music_speech: bool = True  # True=Music, False=Speech
    af_list: List[float] = field(default_factory=list)  # Alternative frequencies
    signal_strength: Optional[float] = None  # dBm or relative
    stereo: bool = True
    last_seen: Optional[datetime] = None
    first_seen: Optional[datetime] = None
    updates: int = 0

    # Radio Text history (for scrolling display)
    rt_history: List[str] = field(default_factory=list)

    @property
    def pty_name(self) -> str:
        return PTY_CODES.get(self.pty_code, "Unknown")

    def update_rt(self, text: str):
        """Update radio text and track history."""
        if text and text != self.radio_text:
            self.radio_text = text
            self.rt_history.append(text)
            if len(self.rt_history) > 20:
                self.rt_history = self.rt_history[-20:]

    def to_dict(self) -> dict:
        return {
            'frequency': self.frequency,
            'pi_code': self.pi_code,
            'ps_name': self.ps_name,
            'radio_text': self.radio_text,
            'pty_code': self.pty_code,
            'pty_name': self.pty_name,
            'tp': self.tp,
            'ta': self.ta,
            'music_speech': self.music_speech,
            'af_list': self.af_list,
            'signal_strength': self.signal_strength,
            'stereo': self.stereo,
            'last_seen': self.last_seen.isoformat() if self.last_seen else None,
            'first_seen': self.first_seen.isoformat() if self.first_seen else None,
            'updates': self.updates,
            'rt_history': self.rt_history[-5:]
        }


class RDSParser:
    """Parser for RDS FM radio data."""

    def __init__(self):
        self.stations: Dict[float, RDSStation] = {}  # keyed by frequency

    def parse_line(self, line: str, timestamp: Optional[datetime] = None) -> Optional[float]:
        """
        Parse a line of RDS data. Format: JSON or simple key=value.
        Returns frequency if successful.
        """
        line = line.strip()
        if not line:
            return None

        ts = timestamp or datetime.now()

        try:
            data = json.loads(line)
        except json.JSONDecodeError:
            return None

        freq = data.get('frequency')
        if not freq:
            return None

        freq = float(freq)

        if freq not in self.stations:
            self.stations[freq] = RDSStation(frequency=freq, first_seen=ts)

        st = self.stations[freq]
        st.last_seen = ts
        st.updates += 1

        if 'pi_code' in data:
            st.pi_code = data['pi_code']
        if 'ps_name' in data:
            st.ps_name = data['ps_name']
        if 'radio_text' in data:
            st.update_rt(data['radio_text'])
        if 'pty_code' in data:
            st.pty_code = int(data['pty_code'])
        if 'signal_strength' in data:
            st.signal_strength = float(data['signal_strength'])
        if 'stereo' in data:
            st.stereo = bool(data['stereo'])
        if 'tp' in data:
            st.tp = bool(data['tp'])
        if 'ta' in data:
            st.ta = bool(data['ta'])
        if 'af_list' in data:
            st.af_list = data['af_list']

        return freq

    def get_stations_list(self, sort_by: str = 'frequency') -> List[RDSStation]:
        stations = list(self.stations.values())
        if sort_by == 'frequency':
            stations.sort(key=lambda s: s.frequency)
        elif sort_by == 'signal':
            stations.sort(key=lambda s: s.signal_strength or -999, reverse=True)
        elif sort_by == 'last_seen':
            stations.sort(key=lambda s: s.last_seen or datetime.min, reverse=True)
        return stations

    def clear(self):
        self.stations.clear()
