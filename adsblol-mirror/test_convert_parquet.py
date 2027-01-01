"""Turning trace files into sorted Parquet files."""

import gzip
import io
import json
import tarfile
from datetime import datetime, timezone

import duckdb
import pytest

import convert_parquet as convert

MIDNIGHT = datetime(2026, 12, 30, tzinfo=timezone.utc).timestamp()


def trace(icao, **more):
    return {'icao': icao, 'timestamp': MIDNIGHT, 'r': 'D-AEAA', 't': 'A306', 'ownOp': 'EAT Leipzig', 'dbFlags': 0,
            'trace': [
                [10.5, 51.42, 12.24, 'ground', 12.4, 260.2, 0, None, {'flight': 'BCS1    ', 'nav_qnh': 1003.2}, 'adsb_icao', None],
                [70, 51.43, 12.20, 1200, 160.6, 259.8, 2, 2000, None, 'adsb_icao', 1350],
                [80, 51.44, 12.10, None, None, None, 0, None, None, 'mlat', None]], **more}


@pytest.fixture
def copy(tmp_path):
    content = io.BytesIO()
    with tarfile.open(fileobj=content, mode='w') as tar:
        for icao in ('ff0001', '3c0001', '~2b0001', '3c0000'):
            data = gzip.compress(json.dumps(trace(icao)).encode())
            info = tarfile.TarInfo(f'./traces/{icao[-2:]}/trace_full_{icao}.json')
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))
    folder = tmp_path / '2026' / '2026-12-30'
    folder.mkdir(parents=True)
    data = content.getvalue()
    (folder / 'day.tar.aa').write_bytes(data[:1000])
    (folder / 'day.tar.ab').write_bytes(data[1000:])
    return folder


def test_convert_day(copy, tmp_path, monkeypatch):
    monkeypatch.setattr(convert, 'BATCH', 300)
    output = tmp_path / 'parquet'
    assert convert.convert_day(copy, output, workers=1, scratch=tmp_path) == 12
    positions = (output / 'positions' / '2026-12-30.parquet').as_posix()
    rows = duckdb.sql(f"SELECT icao, epoch(time), altitude, on_ground, speed, callsign, qnh, altitude_geom, source "
                      f"FROM '{positions}'").fetchall()
    assert [row[0] for row in rows[::3]] == ['3c0000', '3c0001', 'ff0001', '~2b0001']
    assert rows[0][1:5] == (MIDNIGHT + 10.5, None, True, 12)
    assert rows[1][1:6] == (MIDNIGHT + 70, 1200, False, 161, 'BCS1') and rows[1][7] == 1350
    assert rows[2][2] is None and not rows[2][3] and rows[2][8] == 'mlat'
    aircraft = (output / 'aircraft' / '2026-12-30.parquet').as_posix()
    assert duckdb.sql(f"SELECT registration, owner, positions FROM '{aircraft}' LIMIT 1").fetchall() == [
        ('D-AEAA', 'EAT Leipzig', 3)]
    assert not list(tmp_path.glob(convert.TEMPORARY + '*')) and not list(output.rglob('*.part'))
