"""Copying the archive: interruptions, damage, and days that are already there."""

import hashlib
import io
import json
import urllib.error
from datetime import date, timedelta

import pytest

import mirror_adsblol as mirror

DAY = date(2026, 12, 30)
FILES = {'day.tar.aa': b'a' * 3_000_000, 'day.tar.ab': b'b' * 1000}


class Response(io.BytesIO):
    status = 206


class Server:
    """GitHub, with a connection that is cut off halfway the first time."""

    def __init__(self, damaged=False):
        self.damaged = damaged
        self.downloads = []

    def __call__(self, url, start=0):
        if 'api.github.com' in url:
            if 'staging' in url:
                raise urllib.error.HTTPError(url, 404, 'Not Found', {}, None)
            return io.BytesIO(json.dumps({'assets': [{
                'name': name, 'size': len(data), 'browser_download_url': name,
                'digest': 'sha256:' + hashlib.sha256(data).hexdigest()} for name, data in FILES.items()]}).encode())
        self.downloads.append((url, start))
        data = FILES[url][start:]
        if self.damaged:
            data = b'x' * len(data)
        return Response(data[:2_000_000] if len(self.downloads) == 1 else data)


@pytest.fixture(autouse=True)
def quick(monkeypatch):
    monkeypatch.setattr(mirror.time, 'sleep', lambda seconds: None)
    monkeypatch.setattr(mirror, 'KEEP_FREE', 0)


def test_goes_on_after_an_interruption(tmp_path):
    server = Server()
    assert mirror.mirror_day(tmp_path, DAY, opener=server)
    folder = tmp_path / '2026' / '2026-12-30'
    assert {path.name: path.read_bytes() for path in folder.glob('*.tar.*')} == FILES
    assert server.downloads == [('day.tar.aa', 0), ('day.tar.aa', 2_000_000), ('day.tar.ab', 0)]
    assert len((folder / mirror.SUMS).read_text().splitlines()) == 2
    assert not mirror.mirror_day(tmp_path, DAY, opener=server) and len(server.downloads) == 3


def test_check_finds_damage_on_the_disk(tmp_path):
    server = Server()
    mirror.mirror_day(tmp_path, DAY, opener=server)
    folder = tmp_path / '2026' / '2026-12-30'
    assert mirror.check_day(folder)
    (folder / 'day.tar.ab').write_bytes(b'c' * 1000)
    assert not mirror.check_day(folder)
    server.downloads.clear()
    assert mirror.mirror_day(tmp_path, DAY, opener=server) and mirror.check_day(folder)
    assert [url for url, start in server.downloads] == ['day.tar.ab']


def test_damaged_files_are_not_kept(tmp_path):
    with pytest.raises(OSError, match='damaged'):
        mirror.mirror_day(tmp_path, DAY, opener=Server(damaged=True))
    assert not [path for path in tmp_path.rglob('*') if path.is_file()]


def test_last_day_of_the_year_is_in_the_next_repository():
    asked = []

    def opener(url, start=0):
        asked.append(url)
        if 'globe_history_2027' in url and 'v2026.12.31' in url and 'prod' in url:
            return Server()('https://api.github.com/')
        raise urllib.error.HTTPError(url, 404, 'Not Found', {}, None)

    assert len(mirror.find_files(date(2026, 12, 31), opener)) == 2
    with pytest.raises(LookupError):
        mirror.find_files(DAY, opener)
    assert not [url for url in asked if 'v2026.12.30' in url and '2027' in url]


def test_full_disk_and_missing_day(tmp_path, monkeypatch):
    with pytest.raises(LookupError):
        mirror.find_files(DAY, lambda url: (_ for _ in ()).throw(urllib.error.HTTPError(url, 404, '', {}, None)))
    monkeypatch.setattr(mirror, 'KEEP_FREE', 10 ** 18)
    with pytest.raises(mirror.DiskFull):
        mirror.mirror_day(tmp_path, DAY, opener=Server())


def test_new_days_go_first(tmp_path):
    yesterday = date.today() - timedelta(days=1)
    first = yesterday - timedelta(days=3)

    def complete(day):
        folder = tmp_path / str(day.year) / day.isoformat()
        folder.mkdir(parents=True)
        (folder / mirror.SUMS).write_text('')

    def following(failed=None, last=date.max):
        return mirror.next_day(tmp_path, first, last, failed or {})

    assert following() == yesterday and following(last=first) == first
    complete(yesterday)
    before = yesterday - timedelta(days=1)
    assert following() == before
    assert following({before: mirror.time.time()}) == before - timedelta(days=1)
    assert following({before: mirror.time.time() - mirror.TRY_AGAIN}) == before
    for day in (before, before - timedelta(days=1), first):
        complete(day)
    assert following() is None
