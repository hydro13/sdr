"""Airband channels per airport, from the files of OurAirports."""

import os
import time

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.claude_sdr.airband_channels import FILE, channel_name, create_airband_router
from src.claude_sdr.airport import SOURCE, AirportList

AIRPORTS = '''ident,type,name,latitude_deg,longitude_deg,elevation_ft,iso_country,municipality,icao_code,iata_code
XX-1,large_airport,Testville International,52,4,0,XX,Testville,XTST,TST
XSIL,small_airport,Testville Silent Field,52,5,0,XX,Testville,XSIL,
'''
RUNWAYS = '''airport_ident,closed,le_ident,le_latitude_deg,le_longitude_deg,he_ident,he_latitude_deg,he_longitude_deg
XX-1,0,09,52,4,27,52,4.1
XSIL,0,09,52,5,27,52,5.1
'''
FREQUENCIES = '''airport_ident,type,description,frequency_mhz
XX-1,TWR,RWY 09,118.1
XX-1,APP,Test Approach,119.055
XX-1,DEP,Test Departure,119.055
XX-1,ATIS,ATIS,132.62
XX-1,OPS,Company,140.575
XX-1,NDB,,0.35
'''


@pytest.fixture
def files():
    return {SOURCE + 'airports.csv': AIRPORTS, SOURCE + 'runways.csv': RUNWAYS, SOURCE + FILE: FREQUENCIES}


def client(folder, files):
    def fetch(url):
        if url not in files:
            raise OSError('offline')
        return files[url].encode()
    app = FastAPI()
    app.include_router(create_airband_router(AirportList(folder, fetch)))
    return TestClient(app)


@pytest.mark.parametrize('text, channel', [
    ('118.1', '118.100'), ('118.62', '118.625'), ('118.67', '118.675'), ('118.024', '118.025'),
    ('132.98', '132.980'), ('136.99', '136.990'), ('117.9', None), ('137', None), ('118.012', None),
    ('', None), ('nan', None), ('inf', None)])
def test_channel_names(text, channel):
    assert channel_name(text) == channel


def test_channels_of_an_airport(tmp_path, files):
    found = client(tmp_path, files).get('/api/airband/airports/xtst').json()
    assert found['name'] == 'Testville International'
    assert [(c['channel'], c['kinds'], c['notes']) for c in found['channels']] == [
        ('132.625', ['ATIS'], []),
        ('118.100', ['Tower'], ['RWY 09']),
        ('119.055', ['Approach', 'Departure'], ['Test Approach', 'Test Departure'])]


def test_search_gives_only_airports_with_channels(tmp_path, files):
    api = client(tmp_path, files)
    assert [each['code'] for each in api.get('/api/airband/airports?search=testville').json()] == ['XTST']
    assert api.get('/api/airband/airports/NONE').status_code == 404


def test_without_internet(tmp_path, files):
    assert client(tmp_path, {}).get('/api/airband/airports?search=test').status_code == 503
    assert client(tmp_path, files).get('/api/airband/airports/XTST').status_code == 200
    old = time.time() - 40 * 86400
    os.utime(tmp_path / FILE, (old, old))
    assert len(client(tmp_path, {}).get('/api/airband/airports/XTST').json()['channels']) == 3
    files[SOURCE + FILE] = FREQUENCIES.replace('118.1', '118.2')
    renewed = client(tmp_path, files).get('/api/airband/airports/XTST').json()
    assert renewed['channels'][1]['channel'] == '118.200'
