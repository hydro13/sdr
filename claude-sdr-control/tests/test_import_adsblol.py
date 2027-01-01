"""Reading the adsb.lol archive: requests, the trace format, and storing a day."""

import gzip
import io
import json
import tarfile
from datetime import date, datetime, timezone

import import_adsblol as archive
from src.claude_sdr.airport_routes import Pressure
from src.claude_sdr.database import ADSBNetworkTrack, ADSBPressure
from test_airport_routes import approach, factory  # noqa: F401 (fixture)

DAY = date(2026, 12, 30)
MIDNIGHT = datetime(2026, 12, 30, tzinfo=timezone.utc).timestamp()


def trace(points):
    return {'icao': '4840d6', 'timestamp': MIDNIGHT, 'trace': [
        [time - MIDNIGHT, lat, lon, altitude, speed, heading, 0, -700,
         {'flight': 'KLM1    ', 'nav_qnh': 1003.2} if i % 4 == 0 else None]
        for i, (time, lat, lon, altitude, speed, heading) in enumerate(points)]}


def make_tar():
    landing = approach('25L', start=MIDNIGHT + 3600, until_km=1)
    taxi = [[landing[-1][0] + 60 + i, 50.9, 4.48, 'ground', 10, 90] for i in range(3)]
    far = [[MIDNIGHT + i * 10, 40.5, -73.5 + i / 100, 3000, 200, 90] for i in range(20)]
    content = io.BytesIO()
    with tarfile.open(fileobj=content, mode='w') as tar:
        for name, data in [('heatmap/00.bin.ttf', b'x' * 50000),
                           ('traces/d6/trace_full_4840d6.json', gzip.compress(json.dumps(trace(landing + taxi), separators=(',', ':')).encode())),
                           ('traces/01/trace_full_a00001.json', gzip.compress(json.dumps(trace(far), separators=(',', ':')).encode()))]:
            info = tarfile.TarInfo('./' + name)
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))
    return content.getvalue()


class Server:
    """Two files that are one archive, on a connection that fails now and then."""

    def __init__(self, data):
        self.files = {'https://a.test/aa': data[:30000], 'https://a.test/ab': data[30000:]}
        self.requests = 0

    def __call__(self, request, timeout):
        self.requests += 1
        if self.requests == 2:
            raise OSError('connection reset')
        start = int(request.get_header('Range')[6:-1])
        return io.BytesIO(self.files[request.full_url][start:])

    def file(self):
        return archive.RemoteFile([(name, len(data)) for name, data in self.files.items()], self)


def test_own_copy(tmp_path):
    data = make_tar()
    folder = tmp_path / '2026' / '2026-12-30'
    folder.mkdir(parents=True)
    (folder / 'day.tar.aa').write_bytes(data[:30000])
    (folder / 'day.tar.ab').write_bytes(data[30000:])
    assert archive.find_copy(tmp_path, DAY) is None       # not complete yet
    (folder / 'SHA256SUMS').write_text('')
    assert archive.find_copy(tmp_path, DAY).read() == data


def test_read_and_store(factory, monkeypatch):  # noqa: F811
    monkeypatch.setattr(archive.time, 'sleep', lambda seconds: None)
    data = make_tar()
    assert Server(data).file().read() == data

    monkeypatch.setattr(archive, 'SKIP_BY_REQUEST', 10000)
    file = Server(data).file()
    pressure = Pressure()
    rows = archive.read_archive(io.BufferedReader(file, 4096), pressure)
    assert len(rows) == 1 and file.received < len(data) - 20000      # the heatmap was skipped
    assert (rows[0].icao, rows[0].callsign, rows[0].source) == ('4840D6', 'KLM1', 'adsb.lol')

    archive.store(factory, DAY, rows, pressure)
    again = archive.read_archive(io.BufferedReader(Server(data).file()), pressure)
    archive.store(factory, DAY, again, pressure)
    with factory() as db:
        assert db.query(ADSBNetworkTrack).count() == 1
        assert archive.missing_days(factory, 3, date(2027, 1, 1)) == [date(2026, 12, 29), date(2026, 12, 31)]
        assert {row.qnh for row in db.query(ADSBPressure)} == {1003.2}
