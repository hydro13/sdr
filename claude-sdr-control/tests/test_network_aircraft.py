"""Aircraft from adsb.fi: conversion, the request limit, and staying out of our own data."""

import asyncio
import json
import urllib.error
from types import SimpleNamespace

from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.claude_sdr.network_aircraft import (
    CENTER, INTERVAL, KEEP, MAX_WAIT, URL, NetworkAircraft, create_network_router, parse)

FLYING = {
    'hex': '4bb26b', 'flight': 'THY1BE  ', 'r': 'TC-LSK', 't': 'A21N', 'desc': 'AIRBUS A-321neo',
    'alt_baro': 23450, 'gs': 447.1, 'track': 106.37, 'baro_rate': 896, 'squawk': '0227',
    'emergency': 'none', 'category': 'A3', 'lat': 51.1, 'lon': 1.87, 'seen_pos': 0.2}
TAXIING = {'hex': '4840d6', 'alt_baro': 'ground', 'gs': 11.2, 'true_heading': 244.69,
           'lat': 50.9, 'lon': 4.48, 'seen_pos': 3}


class Source:
    """adsb.fi and a clock."""

    def __init__(self):
        self.now = 1000.0
        self.urls = []
        self.error = None

    def fetch(self, url):
        self.urls.append(url)
        if self.error:
            raise self.error
        return json.dumps({'ac': [FLYING, TAXIING, {'hex': '123456'}]}).encode()

    def network(self):
        return NetworkAircraft(self.fetch, lambda: self.now)


def test_conversion():
    ac = parse(FLYING)
    assert (ac['icao'], ac['callsign'], ac['altitude'], ac['speed'], ac['heading']) == (
        '4BB26B', 'THY1BE', 23450, 447, 106)
    assert ac['emergency'] is None and not ac['on_ground']
    ground = parse(TAXIING)
    assert ground['on_ground'] and ground['altitude'] is None and ground['heading'] == 245
    assert parse({**FLYING, 'squawk': '7600'})['emergency'] == 'Radio failure'
    assert parse({**FLYING, 'emergency': 'unlawful'})['emergency'] == 'Unlawful interference'
    assert parse({'hex': '4BB26B'}) is None
    assert parse({**FLYING, 'lat': 'x'}) is None


def test_many_browsers_make_one_request():
    source = Source()

    async def scenario():
        network = source.network()
        answers = await asyncio.gather(*(network.current() for _ in range(20)))
        assert len(source.urls) == 1 and all(len(answer) == 2 for answer in answers)
        source.now += INTERVAL - 1
        assert (await network.current())[0]['position_age'] == INTERVAL - 1 + 0.2
        assert len(source.urls) == 1
        source.now += 1
        await network.current()
        assert len(source.urls) == 2
    asyncio.run(scenario())


def test_failures_slow_down_and_old_data_disappears():
    source = Source()

    async def scenario():
        network = source.network()
        await network.current()
        source.error = OSError('offline')
        source.now += INTERVAL
        assert len(await network.current()) == 2        # a short failure goes unnoticed
        source.now += KEEP
        assert await network.current() == [] and not network.available
        requests = len(source.urls)
        for _ in range(3600):
            source.now += 1
            await network.current()
        assert len(source.urls) - requests <= 3600 / MAX_WAIT + 6

        source.error = None
        source.now += MAX_WAIT
        assert len(await network.current()) == 2 and network.available
    asyncio.run(scenario())


def test_retry_after_is_respected():
    source = Source()
    source.error = urllib.error.HTTPError(URL, 429, 'Too many requests', {'Retry-After': '900'}, None)

    async def scenario():
        network = source.network()
        await network.current()
        source.now += 899
        await network.current()
        assert len(source.urls) == 1
    asyncio.run(scenario())


def test_requests_hold_only_the_public_center(monkeypatch):
    monkeypatch.setenv('SDR_RECEIVER_LAT', '12.34567')
    monkeypatch.setenv('SDR_RECEIVER_LON', '76.54321')
    source = Source()
    asyncio.run(source.network().current())
    assert source.urls == [URL] and CENTER == (50.9014, 4.4844)
    assert '12.3' not in URL and '76.5' not in URL


def test_api():
    lookup = {'registration': None, 'type': 'A321', 'type_name': None, 'shape': 'L2J', 'owner': None,
              'military': False}
    registry = SimpleNamespace(lookup=lambda icao: lookup, operator=lambda callsign, icao: 'Turkish Airlines')
    app = FastAPI()
    app.include_router(create_network_router(
        Source().network(), SimpleNamespace(favourites={'4BB26B'}), registry))
    client = TestClient(app)
    answer = client.get('/api/adsb/network').json()
    first, second = answer['aircraft']
    assert answer['available'] and first['favourite'] and not second['favourite']
    assert (first['registration'], first['type'], first['type_name'], first['shape']) == (
        'TC-LSK', 'A321', 'AIRBUS A-321neo', 'L2J')
    assert client.get('/api/adsb/network', headers={'Origin': 'https://example.com'}).status_code == 403
