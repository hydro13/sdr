"""Weather sensors that were heard: their latest values and a day of history."""

from datetime import datetime, timedelta
from typing import Dict, List

HISTORY = timedelta(hours=24)
HISTORY_STEP = timedelta(seconds=60)
MAX_SENSORS = 200               # the longest unheard go first

# Our name -> name in the messages of rtl_433 with -C si, and how to convert it
FIELDS = {
    'temperature': (('temperature_C', 1), ('temperature_1_C', 1)),
    'humidity': (('humidity', 1), ('humidity_1', 1)),
    'pressure': (('pressure_hPa', 1), ('pressure_kPa', 10)),
    'wind': (('wind_avg_km_h', 1), ('wind_avg_m_s', 3.6), ('wind_speed_km_h', 1)),
    'gust': (('wind_max_km_h', 1), ('wind_max_m_s', 3.6), ('wind_gust_km_h', 1)),
    'wind_direction': (('wind_dir_deg', 1),),
    'rain': (('rain_mm', 1),),
    'rain_rate': (('rain_rate_mm_h', 1),),
    'uv': (('uvi', 1), ('uv', 1)),
    'light': (('light_lux', 1),),
    'moisture': (('moisture', 1),),
}


def read_values(message: dict) -> dict:
    """The weather in a message of rtl_433; empty for remotes, tyres and the like."""
    if message.get('type') == 'TPMS':
        return {}
    values = {}
    for name, sources in FIELDS.items():
        for source, factor in sources:
            value = message.get(source)
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                values[name] = round(value * factor, 1)
                break
    return values


class WeatherSensors:
    """All sensors heard since the start."""

    def __init__(self):
        self.sensors: Dict[str, dict] = {}
        self._history: Dict[str, List[dict]] = {}
        self.others = 0         # messages of other devices

    def add(self, message: dict, band_mhz: float, now: datetime):
        """Take in a message of rtl_433."""
        values = read_values(message)
        if not values:
            self.others += 1
            return
        model = str(message['model'])
        key = '/'.join(str(part) for part in (model, message.get('channel', ''), message.get('id', '')))
        sensor = self.sensors.setdefault(key, {
            'key': key, 'model': model, 'id': message.get('id'), 'channel': message.get('channel'),
            'first_heard': now.isoformat(), 'times_heard': 0, 'last_heard': '', 'values': {}, 'battery_ok': None,
        })
        # Many sensors send everything a few times in a row
        if not sensor['last_heard'] or now - datetime.fromisoformat(sensor['last_heard']) > timedelta(seconds=5):
            sensor['times_heard'] += 1
        sensor['last_heard'] = now.isoformat()
        sensor['band_mhz'] = band_mhz
        sensor['values'].update(values)     # some stations spread their values over messages
        if 'battery_ok' in message:
            sensor['battery_ok'] = bool(message['battery_ok'])

        history = self._history.setdefault(key, [])
        if history and now - datetime.fromisoformat(history[-1]['time']) < HISTORY_STEP:
            history[-1].update(sensor['values'])
        else:
            history.append({'time': now.isoformat(), **sensor['values']})
        while now - datetime.fromisoformat(history[0]['time']) > HISTORY:
            history.pop(0)
        if len(self.sensors) > MAX_SENSORS:
            oldest = min(self.sensors.values(), key=lambda each: each['last_heard'])['key']
            del self.sensors[oldest], self._history[oldest]

    def to_list(self) -> List[dict]:
        return sorted(self.sensors.values(), key=lambda sensor: sensor['first_heard'])

    def history(self, key: str) -> List[dict]:
        return self._history[key]
