"""
Fill the routes around Brussels Airport with days from the adsb.lol archive.

    python import_adsblol.py 2026-12-30            one day
    python import_adsblol.py 2026-12-24 2026-12-30 all days from the first to the last
    python import_adsblol.py --missing 7           those of the last 7 days that are not there yet

A day is read from https://github.com/adsblol/globe_history_2026 (one repository
per year), about 2.7 GB, and appears there the next morning. Nothing of it is
kept except the flights to and from the airport and the air pressure. With
--copy FOLDER nothing is downloaded: days are read from an own copy, made with
adsblol-mirror. The data
is from adsb.lol under the Open Database License (ODbL) 1.0.
"""

import argparse
import gzip
import io
import json
import re
import sys
import tarfile
import time
import urllib.error
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Iterator, List, Optional, Tuple

from src.claude_sdr.adsb_history import FLIGHT_GAP
from src.claude_sdr.airport import BRUSSELS
from src.claude_sdr.airport_routes import Pressure, RADIUS_KM, network_row, relevant
from src.claude_sdr.database import ADSBNetworkTrack, Base, create_session_factory

SOURCE = 'adsb.lol'
RELEASES = 'https://api.github.com/repos/adsblol/globe_history_{year}/releases/tags/v{day}-planes-readsb-{server}-0'
HEADERS = {'User-Agent': 'sdr-dashboard'}
SKIP_BY_REQUEST = 4_000_000       # bytes; a smaller piece is quicker to read than to request around
# Most aircraft in the archive never came near Belgium; this finds out without parsing
NEARBY = re.compile(rb',(?:49|50|51)\.\d+,[2-6]\.\d+,')


class RemoteFile(io.RawIOBase):
    """Files on a web server as one file, of which only the needed parts are requested."""

    def __init__(self, parts: List[Tuple[str, int]], opener=urllib.request.urlopen):
        self.parts = parts
        self.size = sum(size for _, size in parts)
        self.opener = opener
        self.position = 0
        self.received = 0
        self._response = None
        self._at = 0              # position of the open response

    def readable(self):
        return True

    def seekable(self):
        return True

    def tell(self):
        return self.position

    def seek(self, offset, whence=io.SEEK_SET):
        self.position = offset + {io.SEEK_SET: 0, io.SEEK_CUR: self.position, io.SEEK_END: self.size}[whence]
        return self.position

    def readinto(self, buffer):
        for attempt in range(6):
            try:
                data = self._read(min(len(buffer), self.size - self.position))
                buffer[:len(data)] = data
                return len(data)
            except OSError:                       # includes failed and interrupted requests
                self._response = None
                if attempt == 5:
                    raise
                time.sleep(2 ** attempt)

    def _read(self, size: int) -> bytes:
        if size <= 0:
            return b''
        gap = self.position - self._at
        if self._response is None or not 0 <= gap <= SKIP_BY_REQUEST:
            self._open()
        while self._at < self.position:
            skipped = len(self._response.read(min(self.position - self._at, 1 << 20)))
            if not skipped:
                break                             # the next part starts here
            self._at += skipped
            self.received += skipped
        data = self._response.read(size) if self._at == self.position else b''
        if not data:
            self._open()
            data = self._response.read(size)
            if not data:
                raise OSError('The download stopped')
        self._at += len(data)
        self.received += len(data)
        self.position += len(data)
        return data

    def _open(self):
        if self._response:
            self._response.close()
        start = self.position
        for url, size in self.parts:
            if start < size:
                break
            start -= size
        request = urllib.request.Request(url, headers={**HEADERS, 'Range': f'bytes={start}-'})
        self._response = self.opener(request, timeout=60)
        self._at = self.position


def open_copy(request, timeout):
    """Like urlopen, for a file of an own copy."""
    stream = open(request.full_url.removeprefix('copy:'), 'rb')
    stream.seek(int(request.get_header('Range')[6:-1]))
    return stream


def find_copy(copy: Path, day: date) -> Optional[RemoteFile]:
    """A complete day in a copy made by adsblol-mirror."""
    folder = copy / str(day.year) / day.isoformat()
    if not (folder / 'SHA256SUMS').exists():
        return None
    return RemoteFile([(f'copy:{path}', path.stat().st_size) for path in sorted(folder.glob('*.tar*'))
                       if path.suffix != '.part'], open_copy)


def find_release(day: date) -> List[Tuple[str, int]]:
    """Files of a day; the second server is the spare for when the first was down."""
    found = []
    # The last day of a year is published in the next one
    years = sorted({day.year, (day + timedelta(days=1)).year}, reverse=True)
    for server, year in ((server, year) for server in ('prod', 'staging') for year in years):
        url = RELEASES.format(year=year, day=day.strftime('%Y.%m.%d'), server=server)
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=HEADERS), timeout=30) as response:
                assets = json.load(response)['assets']
        except urllib.error.HTTPError as e:
            if e.code != 404:
                raise
            continue
        found.append(sorted((asset['browser_download_url'], asset['size']) for asset in assets))
    if not found:
        raise LookupError(f'adsb.lol has no archive of {day} yet')
    sizes = [sum(size for _, size in files) for files in found]
    return found[1] if len(found) > 1 and sizes[0] < sizes[1] / 2 else found[0]


def flights(trace: dict, pressure: Pressure) -> Iterator[Tuple[Optional[str], List[list]]]:
    """Callsign and points of each flight near the airport in a trace file of readsb."""
    callsign, points = None, []
    for entry in trace['trace']:
        seconds, lat, lon, altitude, speed, heading = entry[:6]
        moment = trace['timestamp'] + seconds
        distance = BRUSSELS.distance(lat, lon)
        if points and (altitude == 'ground' or moment - points[-1][0] > FLIGHT_GAP):
            yield callsign, points
            callsign, points = None, []
        if altitude == 'ground' or distance > RADIUS_KM:
            continue
        details = entry[8] or {}
        callsign = (details.get('flight') or '').strip() or callsign
        if distance <= 50:
            pressure.add(moment, altitude, details.get('nav_qnh'))
        points.append([round(moment, 1), round(lat, 5), round(lon, 5), altitude,
                       speed and round(speed), None if heading is None else round(heading)])
    if points:
        yield callsign, points


def read_archive(file, pressure: Pressure, progress=lambda: None) -> List[ADSBNetworkTrack]:
    rows = []
    with tarfile.open(fileobj=file, mode='r:') as archive:
        for member in archive:
            archive.members = []                  # tarfile remembers all of them otherwise
            match = re.search(r'traces/../trace_full_([0-9a-f]{6})\.json$', member.name)
            if not match:
                continue
            progress()
            data = archive.extractfile(member).read()
            if data[:2] == b'\x1f\x8b':
                data = gzip.decompress(data)
            if not NEARBY.search(data):
                continue
            for callsign, points in flights(json.loads(data), pressure):
                if relevant(points):
                    rows.append(network_row(SOURCE, match[1].upper(), callsign, points))
    return rows


def store(session_factory, day: date, rows: List[ADSBNetworkTrack], pressure: Pressure):
    """Replace what was imported of this day before."""
    start = datetime(day.year, day.month, day.day, tzinfo=timezone.utc).timestamp()
    with session_factory() as db:
        db.query(ADSBNetworkTrack).filter(
            ADSBNetworkTrack.source == SOURCE, ADSBNetworkTrack.start_time >= start,
            ADSBNetworkTrack.start_time < start + 86400).delete()
        db.add_all(rows)
        pressure.save(db)
        db.commit()


def import_day(session_factory, day: date, copy: Optional[Path] = None):
    file = find_copy(copy, day) if copy else RemoteFile(find_release(day))
    if file is None:
        raise LookupError('not in the own copy')
    began = shown = time.monotonic()

    def progress():
        nonlocal shown
        if time.monotonic() - shown >= 30:
            shown = time.monotonic()
            print(f'{day}: {file.position / file.size:.0%}, {file.received / 1e9:.2f} GB read', flush=True)

    pressure = Pressure()
    rows = read_archive(io.BufferedReader(file, 1 << 18), pressure, progress)
    if not rows:
        raise LookupError(f'The archive of {day} has no flights near the airport')
    store(session_factory, day, rows, pressure)
    print(f'{day}: {len(rows)} flights, {file.received / 1e9:.2f} GB in '
          f'{(time.monotonic() - began) / 60:.0f} minutes', flush=True)


def missing_days(session_factory, count: int, today: date) -> List[date]:
    """Those of the last days, without today, that were not imported."""
    missing = []
    with session_factory() as db:
        for day in (today - timedelta(days=back) for back in range(count, 0, -1)):
            start = datetime(day.year, day.month, day.day, tzinfo=timezone.utc).timestamp()
            if not db.query(ADSBNetworkTrack.id).filter(
                    ADSBNetworkTrack.source == SOURCE, ADSBNetworkTrack.start_time >= start,
                    ADSBNetworkTrack.start_time < start + 86400).first():
                missing.append(day)
    return missing


def main():
    parser = argparse.ArgumentParser(description='Add days from the adsb.lol archive to the airport routes.')
    parser.add_argument('first', type=date.fromisoformat, nargs='?', help='day as YYYY-MM-DD')
    parser.add_argument('last', type=date.fromisoformat, nargs='?', help='last day, when more than one')
    parser.add_argument('--missing', type=int, metavar='DAYS', help='the last days, as far as not imported yet')
    parser.add_argument('--copy', type=Path, metavar='FOLDER', help='read the days from an own copy, download nothing')
    parser.add_argument('--log', help='write to the end of this file instead of the screen')
    options = parser.parse_args()
    if (options.first is None) == (options.missing is None):
        parser.error('give a day, or --missing')
    if options.log:
        sys.stdout = sys.stderr = open(options.log, 'a', encoding='utf-8')
    if options.copy and not options.copy.is_dir():
        sys.exit(f'{options.copy} does not exist. Is the disk connected?')
    session_factory = create_session_factory()
    Base.metadata.create_all(session_factory.kw['bind'])
    if options.missing is not None:
        days = missing_days(session_factory, options.missing, datetime.now(timezone.utc).date())
        if options.copy:
            # Days that are still being copied come next time; the newest are the most wanted
            days = [day for day in reversed(days) if find_copy(options.copy, day)]
    else:
        last = options.last or options.first
        days = [options.first + timedelta(days=i) for i in range((last - options.first).days + 1)]
    print(f'{datetime.now():%Y-%m-%d %H:%M} to import: {", ".join(map(str, days)) or "nothing"}', flush=True)
    failed = False
    for day in days:
        try:
            import_day(session_factory, day, options.copy)
        except (LookupError, OSError, tarfile.TarError) as e:
            print(f'{day}: {e}', file=sys.stderr, flush=True)
            failed = True
    sys.exit(failed)


if __name__ == '__main__':
    main()
