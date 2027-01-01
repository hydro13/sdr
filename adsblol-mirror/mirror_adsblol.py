"""
Keep an own copy of the adsb.lol archive: all aircraft positions in the world,
one folder per day, in the original files.

    python mirror_adsblol.py E:/adsblol 2026-01-01

Newest day first, also when new days appear meanwhile, one file at a time. Every file is checked against the SHA-256
that GitHub gives. Run it again after an interruption and it goes on where it
was; days that are complete are skipped. Needs only Python, about 3.5 GB per day.

The data is from adsb.lol under the Open Database License (ODbL) 1.0.
"""

import argparse
import hashlib
import json
import math
import shutil
import sys
import time
import urllib.error
import urllib.request
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Callable, Dict, List, Optional

RELEASES = 'https://api.github.com/repos/adsblol/globe_history_{year}/releases/tags/v{day}-planes-readsb-{server}-0'
SERVERS = ('prod', 'staging')     # the second is the spare for when the first was down
HEADERS = {'User-Agent': 'adsblol-mirror'}
BLOCK = 1 << 20
KEEP_FREE = 20 * 10 ** 9          # bytes left free on the disk
SUMS = 'SHA256SUMS'               # written last, so its presence means the day is complete
ATTEMPTS = 8
TRY_AGAIN = 3 * 3600             # s before a day that failed is tried again

ABOUT = """Archive of adsb.lol: positions of all aircraft its receivers heard, one folder per day.

Source:  https://github.com/adsblol (globe_history_YEAR)
License: Open Database License (ODbL) 1.0, https://opendatacommons.org/licenses/odbl/1-0/
         Name adsb.lol when you publish something made with it.

The files of a day are one tar archive in pieces. To unpack a day:
    cat v2026.12.30-*.tar.* | tar -xf -
Inside, traces/XX/trace_full_ICAO.json holds one aircraft (gzip compressed JSON):
https://github.com/wiedehopf/readsb/blob/dev/README-json.md#trace-jsons

A day is complete when it has a file SHA256SUMS.
"""


class DiskFull(Exception):
    pass


def log(text: str):
    print(f'{datetime.now():%Y-%m-%d %H:%M:%S} {text}', flush=True)


def open_url(url: str, start: int = 0):
    headers = {**HEADERS, 'Range': f'bytes={start}-'} if start else HEADERS
    return urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=60)


def get_release(url: str, opener: Callable) -> Optional[List[dict]]:
    """Files of a release, or None when it does not exist."""
    for attempt in range(ATTEMPTS):
        try:
            with opener(url) as response:
                return json.load(response)['assets']
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            if attempt == ATTEMPTS - 1:
                raise
            reset = e.headers.get('x-ratelimit-reset', '') if e.headers else ''
            wait = max(int(reset) - time.time(), 0) + 5 if e.code in (403, 429) and reset.isdigit() else 2 ** attempt
            log(f'GitHub asks to wait {wait:.0f} s')
            time.sleep(min(wait, 3700))
        except OSError:
            if attempt == ATTEMPTS - 1:
                raise
            time.sleep(2 ** attempt)


def find_files(day: date, opener: Callable = open_url) -> List[dict]:
    """Name, size, url and checksum of the files of a day."""
    found = []
    for server in SERVERS:
        # The last day of a year is published in the next one
        assets = None
        for year in sorted({day.year, (day + timedelta(days=1)).year}, reverse=True):
            assets = assets or get_release(
                RELEASES.format(year=year, day=day.strftime('%Y.%m.%d'), server=server), opener)
        if assets:
            found.append(sorted(({
                'name': Path(asset['name']).name, 'size': asset['size'], 'url': asset['browser_download_url'],
                'sha256': (asset.get('digest') or '').removeprefix('sha256:')} for asset in assets),
                key=lambda each: each['name']))
    if not found:
        raise LookupError('not in the archive')
    sizes = [sum(each['size'] for each in files) for files in found]
    return found[1] if len(found) > 1 and sizes[0] < sizes[1] / 2 else found[0]


def download(file: dict, folder: Path, max_speed: float = 0, opener: Callable = open_url) -> str:
    """Get one file, or the rest of it, and return its checksum. max_speed is in bytes per second."""
    final, part = folder / file['name'], folder / (file['name'] + '.part')
    source = final if final.exists() else part
    checksum, size = hashlib.sha256(), 0
    if source.exists():
        with open(source, 'rb') as stream:
            while block := stream.read(BLOCK):
                checksum.update(block)
                size += len(block)
    failures = 0
    while size < file['size']:
        if shutil.disk_usage(folder).free - (file['size'] - size) < KEEP_FREE:
            raise DiskFull('The disk is full')
        try:
            with opener(file['url'], size) as response, open(part, 'ab') as stream:
                if size and getattr(response, 'status', 206) != 206:
                    raise OSError('The server does not continue halfway')
                began, received = time.monotonic(), 0
                while block := response.read(BLOCK):
                    stream.write(block)
                    checksum.update(block)
                    size += len(block)
                    received += len(block)
                    failures = 0
                    if max_speed:
                        time.sleep(max(0, received / max_speed - (time.monotonic() - began)))
            if size < file['size']:
                raise OSError('The connection was closed')
        except OSError as e:
            failures += 1
            if failures == ATTEMPTS or not folder.exists():
                raise
            log(f"{file['name']}: {e}, trying again")
            time.sleep(2 ** failures)
    if size != file['size'] or (file['sha256'] and checksum.hexdigest() != file['sha256']):
        source = final if final.exists() else part
        source.unlink()
        raise OSError(f"{file['name']} was damaged and has been removed; the next run gets it again")
    if part.exists():
        part.replace(final)
    return checksum.hexdigest()


def mirror_day(target: Path, day: date, max_speed: float = 0, opener: Callable = open_url) -> bool:
    """Returns False when the day was already complete."""
    folder = target / str(day.year) / day.isoformat()
    if (folder / SUMS).exists():
        return False
    files = find_files(day, opener)
    folder.mkdir(parents=True, exist_ok=True)
    began = time.monotonic()
    sums = [f"{download(file, folder, max_speed, opener)}  {file['name']}\n" for file in files]
    (folder / SUMS).write_text(''.join(sums), encoding='ascii', newline='\n')
    size = sum(file['size'] for file in files)
    log(f'{day}: {size / 1e9:.1f} GB in {(time.monotonic() - began) / 60:.0f} minutes')
    return True


def next_day(target: Path, first: date, last: date, failed: Dict[date, float]) -> Optional[date]:
    """The newest day that is not complete and did not just fail. Yesterday is the newest there can be."""
    day = min(last, date.today() - timedelta(days=1))
    while day >= first:
        if (time.time() - failed.get(day, -math.inf) >= TRY_AGAIN
                and not (target / str(day.year) / day.isoformat() / SUMS).exists()):
            return day
        day -= timedelta(days=1)
    return None


def check_day(folder: Path) -> bool:
    """Read a complete day back from the disk. Damaged files are removed, so the next run gets them again."""
    intact = True
    for line in (folder / SUMS).read_text(encoding='ascii').splitlines():
        expected, name = line.split('  ', 1)
        checksum = hashlib.sha256()
        try:
            with open(folder / name, 'rb') as stream:
                while block := stream.read(BLOCK):
                    checksum.update(block)
        except FileNotFoundError:
            pass
        if checksum.hexdigest() != expected:
            log(f'{folder.name}: {name} is damaged or missing')
            (folder / name).unlink(missing_ok=True)
            intact = False
    if not intact:
        (folder / SUMS).unlink()
    return intact


def main():
    parser = argparse.ArgumentParser(description='Keep an own copy of the adsb.lol archive.')
    parser.add_argument('target', type=Path, help='existing folder on the disk for the archive')
    parser.add_argument('first', type=date.fromisoformat, help='day as YYYY-MM-DD')
    parser.add_argument('last', type=date.fromisoformat, nargs='?', help='last day, without it: yesterday')
    parser.add_argument('--max-mbit', type=float, default=0, help='highest speed in Mbit/s, to keep the connection usable')
    parser.add_argument('--check', action='store_true', help='read back the days that are complete, download nothing')
    parser.add_argument('--log', help='write to the end of this file instead of the screen')
    options = parser.parse_args()
    if options.log:
        sys.stdout = sys.stderr = open(options.log, 'a', encoding='utf-8')
    if not options.target.is_dir():
        # Never create it: without the disk, this would fill another one
        sys.exit(f'{options.target} does not exist. Is the disk connected?')
    if options.check:
        last = (options.last or date.max).isoformat()
        folders = [each.parent for each in sorted(options.target.glob(f'*/*/{SUMS}'))
                   if options.first.isoformat() <= each.parent.name <= last]
        damaged = [folder.name for folder in folders if not check_day(folder)]
        log(f'{len(folders)} days read back. Damaged: {", ".join(damaged) or "none"}')
        sys.exit(bool(damaged))
    about = options.target / 'README.txt'
    if not about.exists():
        about.write_text(ABOUT, encoding='utf-8')

    failed: Dict[date, float] = {}
    while day := next_day(options.target, options.first, options.last or date.max, failed):
        try:
            mirror_day(options.target, day, options.max_mbit * 1e6 / 8)
        except DiskFull as e:
            sys.exit(str(e))
        except (LookupError, OSError) as e:
            log(f'{day}: {e}')
            if not options.target.is_dir():
                sys.exit('The disk is gone')
            failed[day] = time.time()
    log(f'Done. Missing: {", ".join(map(str, sorted(failed))) or "nothing"}')
    sys.exit(bool(failed))


if __name__ == '__main__':
    main()
