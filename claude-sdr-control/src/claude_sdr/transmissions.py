"""The latest short transmissions that were heard, for the SubGHz page."""

from collections import deque
from typing import List

MAX_TRANSMISSIONS = 200
KINDS = {'pulses': 'Unknown pulses', 'FSK': 'Unknown data (FSK)', 'carrier': 'Unknown carrier'}
NOT_SHOWN = ('model', 'mic', 'type')


def describe_device(device: dict) -> dict:
    """Name, key (the same for every transmission of a device) and facts from rtl_433's message."""
    if device.get('type') == 'TPMS':
        # Their numbers would tell which cars pass by
        return {'name': 'Tyre pressure sensor', 'key': '', 'facts': {}}
    facts = {name: value for name, value in device.items() if name not in NOT_SHOWN}
    parts = [device['model']] + [device[name] for name in ('id', 'channel', 'unit', 'button') if name in device]
    return {'name': str(device['model']), 'key': '/'.join(map(str, parts)), 'facts': facts}


class Transmissions:
    """Newest first. The version changes with every change."""

    def __init__(self):
        self._list = deque(maxlen=MAX_TRANSMISSIONS)
        self.version = 0

    def add(self, transmission: dict):
        """Take in a transmission of SubGHzDecoder, or one that now has a device."""
        self.version += 1
        if transmission['device']:
            about = describe_device(transmission['device'])
        elif transmission['code']:
            code = transmission['code']
            about = {'name': 'Simple remote', 'key': f"code/{code['bits']}/{code['hex']}",
                     'facts': {'code': code['hex'], 'bits': code['bits'], 'repeats': code['repeats']}}
        else:
            about = {'name': KINDS[transmission['kind']], 'key': '', 'facts': {}}
        entry = {name: transmission[name] for name in (
            'time', 'duration_ms', 'band_mhz', 'mhz', 'strength_db', 'kind', 'pulses_us')}
        entry.update(about)
        known = next((each for each in self._list if each['time'] == transmission['time']), None)
        if known:
            known.update(entry)
        else:
            self._list.appendleft({'id': self.version, **entry})

    def to_list(self) -> List[dict]:
        return list(self._list)
