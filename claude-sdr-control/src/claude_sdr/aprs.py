"""
APRS: what radio amateurs send about positions, weather and themselves.

read_report() reads the information of a packet, see http://www.aprs.org/doc/APRS101.PDF.
Stations keeps what was heard per station, for the APRS page.
"""

import re
from collections import deque
from typing import List, Optional

KNOT = 1.852                    # km/h
MILE = 1.609344                 # km
FOOT = 0.3048                   # m

MAX_STATIONS = 1000
MAX_TRACK = 500                 # positions per station
MAX_PACKETS = 20                # kept per station

PLAIN_POSITION = re.compile(
    r'(?P<lat>\d\d[\d ]{2}\.[\d ]{2})(?P<ns>[NSns])(?P<table>[/\\0-9A-Z])'
    r'(?P<lon>[01]\d\d[\d ]{2}\.[\d ]{2})(?P<ew>[EWew])(?P<code>[!-~])', re.ASCII)
COMPRESSED_POSITION = re.compile(r'[/\\A-Za-j][!-{]{8}[!-~][ -{]{2}[!-~]')
TIME = re.compile(r'\d{6}[zh/]', re.ASCII)
WEATHER_VALUES = {              # letter: name, digits, conversion
    'g': ('gust_km_h', 3, lambda v: v * MILE),
    't': ('temperature_C', 3, lambda v: (v - 32) / 1.8),
    'r': ('rain_hour_mm', 3, lambda v: v * 0.254),
    'p': ('rain_day_mm', 3, lambda v: v * 0.254),
    'h': ('humidity', 2, lambda v: v or 100),
    'b': ('pressure_hPa', 5, lambda v: v / 10),
}


def base91(text: str) -> int:
    value = 0
    for character in text:
        value = value * 91 + ord(character) - 33
    return value


def read_report(to: str, info: bytes) -> dict:
    """Everything that could be read, by name; kind is always there."""
    text = ''.join(c for c in info.decode('utf-8', 'replace') if c.isprintable() or c in '\x1c\x1d\x1e\x1f\x7f')
    kind, rest = text[:1], text[1:]
    try:
        if kind in '!=':
            return {'kind': 'position', **read_position(rest)}
        if kind in '/@':
            return {'kind': 'position', **read_position(rest[7:])}
        if kind in "`'":
            # Its bytes have a fixed place, also those that cannot be shown
            return {'kind': 'position', **read_mic_e(to, info.decode('latin-1')[1:])}
        if kind == ';' and rest[9:10] in ('*', '_'):
            return {'kind': 'object', 'object': rest[:9].strip(), 'ended': rest[9] == '_', **read_position(rest[17:])}
        if kind == ')':
            item = re.match(r'([^!_]{3,9})([!_])(.*)', rest)
            return {'kind': 'object', 'object': item[1].strip(), 'ended': item[2] == '_', **read_position(item[3])}
        if kind == '_':
            return {'kind': 'weather', 'weather': read_weather(rest[8:])[0]}
        if kind == '>':
            return {'kind': 'status', 'status': clean(rest[7:] if TIME.match(rest) else rest)}
        if kind == ':' and rest[9:10] == ':':
            return {'kind': 'message', 'for': rest[:9].strip(), 'message': clean(re.sub(r'\{\w{1,5}\}?\w{0,2}$', '', rest[10:]))}      # without its number
        if kind == 'T' and rest[:1] == '#':
            return {'kind': 'telemetry'}
        late = text.find('!')                   # allowed for old repeaters
        if 0 < late < 40:
            return {'kind': 'position', **read_position(text[late + 1:])}
    except (ValueError, IndexError, TypeError):
        pass
    return {'kind': 'other'}


def clean(comment: str) -> str:
    """Without the codes for telemetry and extra digits of the position."""
    comment = re.sub(r'\|[!-{]{4,14}\|', '', comment)
    comment = re.sub(r'![\x21-\x7b][ -{]{2}!', '', comment)
    return ''.join(c for c in comment if c.isprintable()).strip()


def read_position(text: str) -> dict:
    """Position with symbol, and what follows it; ValueError when there is none."""
    plain = PLAIN_POSITION.match(text)
    if plain:
        found = read_plain(plain)
        rest = text[plain.end():]
    elif COMPRESSED_POSITION.match(text):
        found = read_compressed(text)
        rest = text[13:]
    else:
        raise ValueError('no position')
    if abs(found['lat']) > 90 or abs(found['lon']) > 180 or (found['lat'] == 0 and found['lon'] == 0):
        raise ValueError('impossible position')
    if found['symbol'][1] == '_':
        found['weather'], rest = read_weather(rest)
        if 'speed_km_h' in found:               # the wind, in a compressed position
            found['weather'].update(wind_deg=found.pop('course'), wind_km_h=found.pop('speed_km_h'))
    else:
        moving = re.match(r'(\d{3})/(\d{3})', rest)
        if moving:
            if 1 <= int(moving[1]) <= 360:
                found.update(course=int(moving[1]) % 360, speed_km_h=round(int(moving[2]) * KNOT))
            rest = rest[7:]
        else:
            rest = re.sub(r'^(PHG\d{4,5}/?|RNG\d{4}|DFS\d{4})', '', rest)
    altitude = re.search(r'/A=(-?\d{5,6})', rest)
    if altitude:
        found['altitude_m'] = round(int(altitude[1]) * FOOT)
        rest = rest.replace(altitude[0], '')
    found['comment'] = clean(rest)
    return found


def read_plain(match) -> dict:
    # Spaces hide digits on purpose; the middle of what remains is the best guess
    def degrees(text: str) -> float:
        whole, minutes = text[:-5], text[-5:]
        step = {0: 0, 1: 0.1, 2: 1, 3: 10, 4: 60}[minutes.count(' ')]
        return int(whole) + (float(minutes.replace(' ', '0')) + step / 2) / 60

    lat, lon = degrees(match['lat']), degrees(match['lon'])
    found = {
        'lat': round(-lat if match['ns'] in 'Ss' else lat, 5),
        'lon': round(-lon if match['ew'] in 'Ww' else lon, 5),
        'symbol': match['table'] + match['code'],
    }
    if ' ' in match['lat']:
        found['rounded'] = True
    return found


def read_compressed(text: str) -> dict:
    table = text[0]
    if 'a' <= table <= 'j':                     # digits 0-9, which would look like a plain position
        table = chr(ord(table) - ord('a') + ord('0'))
    found = {
        'lat': round(90 - base91(text[1:5]) / 380926, 5),
        'lon': round(base91(text[5:9]) / 190463 - 180, 5),
        'symbol': table + text[9],
    }
    first, second, kind = text[10], text[11], ord(text[12]) - 33
    if first != ' ':
        if kind & 0x18 == 0x10:
            found['altitude_m'] = round(1.002 ** base91(first + second) * FOOT)
        elif '!' <= first <= 'z':
            found['course'] = (ord(first) - 33) * 4
            found['speed_km_h'] = round((1.08 ** (ord(second) - 33) - 1) * KNOT)
    return found


def read_mic_e(to: str, text: str) -> dict:
    """Mic-E, of most hand-held and car radios: half of the position is in the destination."""
    to = to.split('-')[0]
    if len(to) != 6 or len(text) < 8 or not re.fullmatch(r'[0-9A-LP-Z]{3}[0-9LP-Z]{3}', to):
        raise ValueError('no Mic-E')
    digits = ''.join(c if c.isdigit() else ' ' if c in 'KLZ' else str((ord(c) - ord('A')) % 15) for c in to)
    hidden = digits.count(' ')
    step = {0: 0, 1: 0.1, 2: 1, 3: 10, 4: 60}[hidden]
    number = digits.replace(' ', '0')
    if not re.match(r'[/\\0-9A-Z]', text[7]):
        raise ValueError('no symbol')
    lat = int(number[:2]) + (float(number[2:4] + '.' + number[4:]) + step / 2) / 60
    values = [ord(c) - 28 for c in text[:6]]
    lon = values[0] + (100 if to[4] >= 'P' else 0)
    if 180 <= lon <= 189:
        lon -= 80
    elif 190 <= lon <= 199:
        lon -= 190
    minutes = values[1] - 60 if values[1] >= 60 else values[1]
    lon += (minutes + values[2] / 100) / 60
    speed = values[3] * 10 + values[4] // 10
    course = values[4] % 10 * 100 + values[5]
    speed -= 800 if speed >= 800 else 0
    course -= 400 if course >= 400 else 0
    if lat > 90 or lon > 180 or not 0 <= minutes < 60 or not 0 <= values[2] < 100 or course > 360 or speed < 0:
        raise ValueError('impossible Mic-E')
    found = {
        'lat': round(lat if to[3] >= 'P' else -lat, 5), 'lon': round(-lon if to[5] >= 'P' else lon, 5),
        'symbol': text[7] + text[6], 'speed_km_h': round(speed * KNOT),
    }
    if course:
        found['course'] = course % 360
    if hidden:
        found['rounded'] = True
    comment = text[8:]
    # The first and last characters tell the brand of the radio
    if comment[:1] in ('>', ']'):
        comment = re.sub(r'[=^]$', '', comment.rstrip('\r\n ')[1:])
    elif comment[:1] in ('`', "'"):
        comment = comment.rstrip('\r\n ')[1:]
        comment = comment[:-2] if re.search(r'[_"(|^*:~\\][ -~]$', comment) else comment
    altitude = re.match(r'([!-{]{3})\}', comment)
    if altitude:
        found['altitude_m'] = base91(altitude[1]) - 10000
        comment = comment[4:]
    found['comment'] = clean(comment.encode('latin-1').decode('utf-8', 'replace'))
    return found


def read_weather(text: str):
    """Values of a weather station, and the text after them."""
    values = {}
    wind = re.match(r'(\d{3}|\.{3}|\s{3})/(\d{3}|\.{3}|\s{3})|c(\d{3}|\.{3}|\s{3})s(\d{3}|\.{3}|\s{3})', text)
    if wind:
        course, speed = wind[1] or wind[3], wind[2] or wind[4]
        if course.isdigit() and speed.isdigit():
            values.update(wind_deg=int(course) % 360, wind_km_h=round(int(speed) * MILE))
        text = text[wind.end():]
    while text:
        known = WEATHER_VALUES.get(text[0])
        digits = known[1] if known else {'P': 3, 's': 3, 'L': 3, 'l': 3}.get(text[0])
        value = text[1:1 + digits] if digits else ''
        if not digits or not re.fullmatch(r'-?\d+|\.+|\s+', value) or len(value) < digits:
            break
        if known and value.strip(' .'):
            values[known[0]] = round(known[2](int(value)), 1)
        text = text[1 + digits:]
    return values, text


class Stations:
    """What was heard, per station or object. The version changes with every packet."""

    def __init__(self):
        self._stations = {}
        self.version = 0
        self.packets = 0

    def add(self, packet: dict, time: str):
        """Take in a packet of ax25.read_frame(), heard at time (ISO)."""
        self.version += 1
        self.packets += 1
        info = packet['info']
        sender, to, path, by = packet['from'], packet['to'], packet['path'], None
        if info[:1] == b'}':                    # passed on from somewhere else, such as the internet
            inner = re.match(rb'\}([A-Z0-9-]{1,9})>([A-Z0-9-]{1,9})[^:]*:(.+)', info, re.DOTALL)
            if inner:
                by, sender, to, info = sender, inner[1].decode(), inner[2].decode(), inner[3]
        report = read_report(to, info)
        kind = report.pop('kind')
        name = sender
        if kind == 'object':
            name, by = report.pop('object'), sender
            if report.pop('ended'):
                self._stations.pop(name, None)
                return

        station = self._stations.pop(name, None) or {
            'name': name, 'packets': 0, 'track': [], 'raw': deque(maxlen=MAX_PACKETS)}
        self._stations[name] = station          # the latest is the last
        while len(self._stations) > MAX_STATIONS:
            del self._stations[next(iter(self._stations))]
        repeater = next((each.rstrip('*') for each in path if each.endswith('*')), None)
        station.update(time=time, by=by, via=repeater, object=kind == 'object')
        station['packets'] += 1
        raw = ','.join([packet['from'] + '>' + packet['to'], *packet['path']])
        station['raw'].append({
            'time': time, 'kind': kind, 'text': f"{raw}:{packet['info'].decode('utf-8', 'backslashreplace')}"})
        if 'lat' in report:
            for old in ('course', 'speed_km_h', 'rounded'):
                station.pop(old, None)
            where = [report['lat'], report['lon']]
            if not station['track'] or station['track'][-1][:2] != where:
                station['track'] = (station['track'] + [[*where, time]])[-MAX_TRACK:]
        if 'weather' in report:
            report['weather'] = {**station.get('weather', {}), **report['weather']}
        if not report.get('comment') and station.get('comment'):
            report.pop('comment', None)
        station.update(report)

    def to_list(self) -> List[dict]:
        """The latest first, without what only the details need."""
        return [{key: value for key, value in station.items() if key not in ('track', 'raw')}
                for station in reversed(self._stations.values())]

    def details(self, name: str) -> Optional[dict]:
        station = self._stations.get(name)
        return station and {**station, 'raw': list(station['raw'])[::-1]}
