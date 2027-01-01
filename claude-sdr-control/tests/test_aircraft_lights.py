"""Lamps of every type of aircraft."""

import asyncio
import csv
import sqlite3
import time
from contextlib import closing

import duckdb
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.claude_sdr import aircraft_lights
from src.claude_sdr.aircraft_lights import SIZES, all_types, create_lights_router, keep_up_to_date, profile
from src.claude_sdr.aircraft_registry import AircraftRegistry


@pytest.fixture
def registry(tmp_path):
    registry = AircraftRegistry(tmp_path / 'aircraft.db')
    with closing(sqlite3.connect(registry.path)) as db, db:
        db.executemany('INSERT INTO types VALUES (?, ?, ?)', [
            ('A20N', 'AIRBUS A-320neo', 'L2J'), ('B738', 'BOEING 737-800', 'L2J'), ('NEW1', 'Something new', 'L1P')])
        db.executemany('INSERT INTO aircraft VALUES (?, ?, ?, ?, ?, 0)', [
            ('4CA001', 'EI-AAA', 'A20N', '', ''), ('4CA002', 'EI-AAB', 'B738', '', ''), ('4CA003', 'EI-AAC', '', '', '')])
    return registry


def test_families_flash_as_described():
    neo, old = profile('A20N', 'AIRBUS A-320neo', 'L2J'), profile('A320', 'AIRBUS A-320', 'L2J')
    boeing, heavy = profile('B738', 'BOEING 737-800', 'L2J'), profile('B77W', 'BOEING 777-300ER', 'L2J')
    assert (neo['flashes'], neo['period'], neo['together'], neo['led'], neo['pattern_from']) == (2, 1.0, True, True, 'type')
    assert old['flashes'] == 2 and not old['led']
    assert profile('A359', 'AIRBUS A-350-900', 'L2J')['pattern_from'] == 'family'
    assert boeing['flashes'] == 1 and not boeing['together']
    assert heavy['class'] == 'heavy jet' and heavy['span'] > 60 and heavy['size_from'] == 'type'


@pytest.mark.parametrize('code, name, shape, group', [
    ('C172', 'CESSNA 172 Skyhawk', 'L1P', 'light'), ('EC35', 'AIRBUS HELICOPTERS EC-135/635', 'H2T', 'helicopter'),
    ('AT76', 'ATR-72-600', 'L2T', 'large propeller'), ('BE20', 'BEECH 200 Super King Air', 'L2T', 'twin propeller'),
    ('F16', 'GENERAL DYNAMICS F-16', 'L1J', 'fighter'), ('GLF4', 'GULFSTREAM 4', 'L2J', 'business jet'),
    ('DUOD', 'SCHEMPP-HIRTH Duo Discus', None, 'glider'), ('BALL', '', 'B0-', 'balloon or drone'),
    ('GND', '', 'V0-', 'vehicle'), ('TWR', '', 'T0-', 'no aircraft'), ('XXXX', None, None, 'unknown'), (None, None, None, 'unknown')])
def test_every_type_gets_lamps(code, name, shape, group):
    found = profile(code, name, shape)
    assert found['class'] == group
    assert found['span'] > 0 and found['length'] > 0 and 0.6 <= found['period'] <= 1.5      # 40 to 100 a minute


def test_sizes_are_in_metres():
    assert len(SIZES) > 350
    assert SIZES['A388'][0] == pytest.approx(79.8, abs=0.5) and SIZES['C172'][0] == pytest.approx(11, abs=0.2)
    assert all(3 < span < 100 for span, _, _ in SIZES.values())


def test_api(registry):
    app = FastAPI()
    app.include_router(create_lights_router(registry))
    client = TestClient(app)
    answer = client.post('/api/adsb/lights', json={'icao': ['4CA001', '4CA002', '4CA003', 'ABCDEF', '~12345A']}).json()
    assert answer['types'] == {'4CA001': 'A20N', '4CA002': 'B738', '4CA003': '', 'ABCDEF': '', '~12345A': ''}
    assert set(answer['profiles']) == {'A20N', 'B738', ''} and answer['profiles']['A20N']['flashes'] == 2
    assert client.post('/api/adsb/lights', json={'icao': ['x']}).status_code == 422


def test_overview_has_types_from_the_archive_too(registry, tmp_path):
    folder = tmp_path / 'archive' / 'parquet' / 'aircraft'
    folder.mkdir(parents=True)
    with closing(duckdb.connect()) as db:
        db.execute("CREATE TABLE a AS SELECT * FROM (VALUES ('4CA001', 'A20N', 'AIRBUS A-320neo'), "
                   "('3D0001', 'DUOD', 'SCHEMPP-HIRTH Duo Discus'), ('000001', NULL, NULL)) AS t(icao, type, type_name)")
        for day in ('2026-12-29', '2026-12-30'):
            db.execute(f"COPY a TO '{(folder / f'{day}.parquet').as_posix()}'")
    rows = {row['type']: row for row in all_types(registry.path, tmp_path / 'archive')}
    assert set(rows) == {'A20N', 'B738', 'NEW1', 'DUOD'}
    assert rows['DUOD']['class'] == 'glider' and rows['DUOD']['flown_days'] == 2 and rows['DUOD']['flown_aircraft'] == 1
    assert rows['B738']['flown_days'] == 0 and rows['B738']['registered'] == 1


def test_lists_are_renewed_every_week(registry, tmp_path, monkeypatch):
    asked = []
    monkeypatch.setattr(registry, 'update', lambda: asked.append(1) or setattr(registry, 'updated_at', time.time()))

    def run():
        async def briefly():
            task = asyncio.create_task(keep_up_to_date(registry, tmp_path / 'lights.csv', None, wait=0.02))
            await asyncio.sleep(0.5)
            task.cancel()
        asyncio.run(briefly())
    run()                                       # never downloaded: that stays a choice of the user
    assert not asked and not (tmp_path / 'lights.csv').exists()
    registry.updated_at = time.time() - aircraft_lights.REFRESH - 1
    run()
    assert len(asked) == 1
    with (tmp_path / 'lights.csv').open(encoding='utf-8') as file:
        assert {row['type'] for row in csv.DictReader(file)} == {'A20N', 'B738', 'NEW1'}
