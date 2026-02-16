"""
Weather Station Parser

Parses weather sensor data from 433/868/915 MHz ISM band receivers.
Supports common protocols: Acurite, Fine Offset, LaCrosse, Oregon Scientific.
"""

import json
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class WeatherReading:
    """Single weather reading from a sensor."""
    timestamp: datetime
    temperature: Optional[float] = None  # Celsius
    humidity: Optional[int] = None  # Percentage (0-100)
    pressure: Optional[float] = None  # hPa
    wind_speed: Optional[float] = None  # km/h
    wind_gust: Optional[float] = None  # km/h
    wind_direction: Optional[int] = None  # Degrees (0-359)
    rain_total: Optional[float] = None  # mm cumulative
    rain_rate: Optional[float] = None  # mm/h
    uv_index: Optional[float] = None
    battery_ok: bool = True

    def to_dict(self) -> dict:
        return {
            'timestamp': self.timestamp.isoformat(),
            'temperature': self.temperature,
            'humidity': self.humidity,
            'pressure': self.pressure,
            'wind_speed': self.wind_speed,
            'wind_gust': self.wind_gust,
            'wind_direction': self.wind_direction,
            'rain_total': self.rain_total,
            'rain_rate': self.rain_rate,
            'uv_index': self.uv_index,
            'battery_ok': self.battery_ok
        }


@dataclass
class WeatherSensor:
    """Represents a weather sensor/station."""
    sensor_id: str  # Unique ID (from protocol)
    model: Optional[str] = None  # Sensor model name
    protocol: Optional[str] = None  # Protocol (Acurite, FineOffset, etc.)
    channel: Optional[int] = None  # Channel number (1-8)
    frequency: Optional[float] = None  # MHz (433.92, 868.35, etc.)
    last_seen: Optional[datetime] = None
    first_seen: Optional[datetime] = None
    packets_received: int = 0

    # Current readings
    temperature: Optional[float] = None
    humidity: Optional[int] = None
    pressure: Optional[float] = None
    wind_speed: Optional[float] = None
    wind_gust: Optional[float] = None
    wind_direction: Optional[int] = None
    rain_total: Optional[float] = None
    rain_rate: Optional[float] = None
    uv_index: Optional[float] = None
    battery_ok: bool = True

    # History for graphs (last 24h worth of readings)
    history: List[WeatherReading] = field(default_factory=list)

    def add_reading(self, reading: WeatherReading):
        """Add a reading and update current values."""
        self.last_seen = reading.timestamp
        self.packets_received += 1

        if reading.temperature is not None:
            self.temperature = reading.temperature
        if reading.humidity is not None:
            self.humidity = reading.humidity
        if reading.pressure is not None:
            self.pressure = reading.pressure
        if reading.wind_speed is not None:
            self.wind_speed = reading.wind_speed
        if reading.wind_gust is not None:
            self.wind_gust = reading.wind_gust
        if reading.wind_direction is not None:
            self.wind_direction = reading.wind_direction
        if reading.rain_total is not None:
            self.rain_total = reading.rain_total
        if reading.rain_rate is not None:
            self.rain_rate = reading.rain_rate
        if reading.uv_index is not None:
            self.uv_index = reading.uv_index
        self.battery_ok = reading.battery_ok

        self.history.append(reading)
        # Keep last 1440 readings (~24h at 1/min)
        if len(self.history) > 1440:
            self.history = self.history[-1440:]

    def to_dict(self) -> dict:
        return {
            'sensor_id': self.sensor_id,
            'model': self.model,
            'protocol': self.protocol,
            'channel': self.channel,
            'frequency': self.frequency,
            'last_seen': self.last_seen.isoformat() if self.last_seen else None,
            'first_seen': self.first_seen.isoformat() if self.first_seen else None,
            'packets': self.packets_received,
            'temperature': self.temperature,
            'humidity': self.humidity,
            'pressure': self.pressure,
            'wind_speed': self.wind_speed,
            'wind_gust': self.wind_gust,
            'wind_direction': self.wind_direction,
            'rain_total': self.rain_total,
            'rain_rate': self.rain_rate,
            'uv_index': self.uv_index,
            'battery_ok': self.battery_ok
        }

    def get_history_data(self) -> List[dict]:
        """Get history for charts."""
        return [r.to_dict() for r in self.history[-288:]]  # Last ~5h at 1/min


WIND_DIRECTIONS = [
    "N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE",
    "S", "SSW", "SW", "WSW", "W", "WNW", "NW", "NNW"
]


def wind_direction_name(degrees: int) -> str:
    idx = round(degrees / 22.5) % 16
    return WIND_DIRECTIONS[idx]


class WeatherStationParser:
    """Parser for weather station data."""

    def __init__(self):
        self.sensors: Dict[str, WeatherSensor] = {}

    def parse_line(self, line: str, timestamp: Optional[datetime] = None) -> Optional[str]:
        """Parse a JSON line of weather data. Returns sensor_id if successful."""
        line = line.strip()
        if not line:
            return None

        ts = timestamp or datetime.now()

        try:
            data = json.loads(line)
        except json.JSONDecodeError:
            return None

        sensor_id = data.get('sensor_id') or data.get('id')
        if not sensor_id:
            return None

        sensor_id = str(sensor_id)

        if sensor_id not in self.sensors:
            self.sensors[sensor_id] = WeatherSensor(
                sensor_id=sensor_id,
                first_seen=ts
            )

        sensor = self.sensors[sensor_id]
        if 'model' in data:
            sensor.model = data['model']
        if 'protocol' in data:
            sensor.protocol = data['protocol']
        if 'channel' in data:
            sensor.channel = int(data['channel'])
        if 'frequency' in data:
            sensor.frequency = float(data['frequency'])

        reading = WeatherReading(
            timestamp=ts,
            temperature=data.get('temperature'),
            humidity=data.get('humidity'),
            pressure=data.get('pressure'),
            wind_speed=data.get('wind_speed'),
            wind_gust=data.get('wind_gust'),
            wind_direction=data.get('wind_direction'),
            rain_total=data.get('rain_total'),
            rain_rate=data.get('rain_rate'),
            uv_index=data.get('uv_index'),
            battery_ok=data.get('battery_ok', True)
        )

        sensor.add_reading(reading)
        return sensor_id

    def get_sensors_list(self, sort_by: str = 'last_seen') -> List[WeatherSensor]:
        sensors = list(self.sensors.values())
        if sort_by == 'last_seen':
            sensors.sort(key=lambda s: s.last_seen or datetime.min, reverse=True)
        elif sort_by == 'sensor_id':
            sensors.sort(key=lambda s: s.sensor_id)
        return sensors

    def clear(self):
        self.sensors.clear()
