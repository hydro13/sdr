"""Night photos: weather reports, making a video, and the calculations of the sky."""

import json
import shutil
import subprocess
from datetime import date, datetime, timezone
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.claude_sdr.night_photo import Weather, create_night_router, parse_reports
from test_airport_archive import airports  # noqa: F401 (fixture)

STATIC = Path(__file__).parent.parent / 'static'
NOON = datetime(2026, 12, 30, 12, tzinfo=timezone.utc).timestamp()
PLACE = (52.3, 4.8)
HEADER = 'station,valid,drct,sknt,vsby,skyc1,skyl1,skyc2,skyl2,skyc3,skyl3,skyc4,skyl4,wxcodes\n'
REPORTS = HEADER + '''EHAM,2026-12-30 12:25,220.00,18.00,6.21,BKN,1500.00,FEW,1100.00,,,,,-RA
EHAM,2026-12-30 11:55,,0.00,0.12,VV ,100.00,,,,,,,FG
EHAM,broken,,,,,,,,,,,,
EHAM,2026-12-31 00:25,200.00,,,CLR,,,,,,,,
'''
CALCULATED = json.dumps({'hourly': {
    'time': [int(NOON)], 'cloud_cover_low': [50], 'cloud_cover_mid': [0], 'cloud_cover_high': [100], 'visibility': [4000],
    'wind_speed_10m': [18.52], 'wind_direction_10m': [200], 'rain': [0.2], 'snowfall': [0]}})


def test_reports():
    first, second, third = parse_reports(REPORTS)
    assert first == {'time': NOON - 300, 'wind': [None, 0], 'sight': 0.19, 'clouds': [[1.0, 0.03]], 'weather': 'FG'}
    assert second['clouds'] == [[0.75, 0.457], [0.2, 0.335]] and second['wind'] == [220, 18]
    assert second['sight'] is None              # 10 km or more
    assert third['clouds'] == [] and third['wind'] == [200, 0]


def test_weather_is_asked_once(tmp_path):
    asked = []

    def fetch(url):
        asked.append(url)
        return REPORTS
    assert len(Weather(tmp_path, fetch).reports('EHAM', PLACE, NOON - 3600, NOON + 3600)) == 2
    assert 'station=EHAM&' in asked[0] and 'day1=30' in asked[0] and 'day2=31' in asked[0]
    # Also after a restart, as the day is over
    assert len(Weather(tmp_path, fetch).reports('EHAM', PLACE, NOON - 3600, NOON + 3600)) == 2
    assert len(asked) == 1


def test_american_airports_are_known_without_the_k(tmp_path):
    asked = []
    Weather(tmp_path, lambda url: asked.append(url) or (HEADER if 'iastate' in url else CALCULATED)).reports('KDEN', PLACE, NOON, NOON + 1)
    assert 'station=DEN&' in asked[0]


def test_a_day_without_reports_is_not_kept(tmp_path):
    fetch = {True: HEADER, False: CALCULATED}
    reports = Weather(tmp_path, lambda url: fetch['iastate' in url]).reports('EHAM', PLACE, NOON, NOON + 1)
    assert reports == [{'time': NOON, 'wind': [200, 10.0], 'sight': 4.0, 'clouds': [[0.5, 0.9], [1.0, 8.0]],
                        'weather': 'RA', 'calculated': True}]
    assert not list(tmp_path.iterdir())


def test_a_silent_service_is_left_alone_for_a_while(tmp_path):
    asked = []

    def fetch(url):
        asked.append('iastate' in url)
        if asked[-1]:
            raise OSError('no answer')
        return CALCULATED
    weather = Weather(tmp_path, fetch)
    assert weather.reports('EHAM', PLACE, NOON, NOON + 1)[0]['calculated']
    weather.reports('EDDF', PLACE, NOON, NOON + 1)
    assert asked == [True, False, False]


@pytest.fixture
def client(airports, tmp_path):  # noqa: F811
    def fetch(url):
        if 'EHAM' in url:
            return REPORTS
        raise OSError('no answer')
    app = FastAPI()
    app.include_router(create_night_router(airports, Weather(tmp_path / 'weather', fetch), tmp_path / 'videos'))
    return TestClient(app)


def test_weather_api(client):
    def status(**query):
        return client.get('/api/adsb/weather', params={'airport': 'EHAM', 'since': NOON, 'until': NOON + 60, **query}).status_code
    assert status() == 200
    assert status(airport='XXXX') == 404
    assert status(airport='KDEN') == 502
    assert status(until=NOON + 40 * 86400) == 422
    other = client.get('/api/adsb/weather', params={'airport': 'EHAM', 'since': NOON, 'until': NOON + 60},
                       headers={'origin': 'http://example.com'})
    assert other.status_code == 403


SETTINGS = {'width': 256, 'height': 256, 'fps': 30, 'title': 'night-EHAM'}


@pytest.mark.skipif(not shutil.which('ffmpeg'), reason='needs FFmpeg')
def test_video(client, tmp_path):
    picture = subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'color=red:s=256x256', '-frames:v', '1',
                              '-c:v', 'mjpeg', '-f', 'image2pipe', '-'], capture_output=True, check=True).stdout
    made = client.post('/api/adsb/videos', json=SETTINGS).json()['id']
    assert client.post('/api/adsb/videos', json=SETTINGS).status_code == 409        # one at a time
    for i in range(10):
        assert client.put(f'/api/adsb/videos/{made}/{i}', content=picture).json() == {'count': i + 1}
    assert client.put(f'/api/adsb/videos/{made}/5', content=picture).status_code == 409
    assert client.put(f'/api/adsb/videos/{made}/10', content=b'<svg>').status_code == 415
    answer = client.post(f'/api/adsb/videos/{made}/finish').json()
    video = client.get(f'/api/adsb/videos/{answer["name"]}')
    assert video.status_code == 200 and len(video.content) == answer['bytes'] and video.content[4:8] == b'ftyp'

    # A cancelled video leaves nothing behind
    made = client.post('/api/adsb/videos', json=SETTINGS).json()['id']
    client.put(f'/api/adsb/videos/{made}/0', content=picture)
    assert client.delete(f'/api/adsb/videos/{made}').status_code == 200
    assert [each.name for each in (tmp_path / 'videos').iterdir()] == [answer['name']]


def test_video_settings_are_checked(client):
    for wrong in ({'width': 257}, {'width': 8000}, {'title': '../x'}, {'title': 'a b'}, {'fps': 1}):
        assert client.post('/api/adsb/videos', json={**SETTINGS, **wrong}).status_code == 422
    assert client.get('/api/adsb/videos/..%5Csecret.mp4').status_code == 404
    assert client.put('/api/adsb/videos/none/0', content=b'\xff\xd8').status_code == 404


SKY = '''
import { readFileSync } from 'node:fs';
const load = name => import('data:text/javascript;base64,' + readFileSync(process.argv[1] + '/' + name).toString('base64'));
const sky = await load('night-sky.js');
const at = (...date) => Date.UTC(...date) / 1000;
const place = [50.9014, 4.4844];
const seen = (direction) => [sky.bearing(direction), sky.altitude(direction)];
const night = [[2026, 11, 30, 23], [2026, 11, 31, 4]].map(date => {
    const time = at(...date), moon = sky.moonFrom(time, ...place);
    return { moon: seen(moon.direction), lit: moon.lit, sun: seen(sky.toLocal(sky.sun(time).at, time, ...place)),
        sirius: seen(sky.toLocal(sky.precession(time)(sky.fromDegrees(101.28716, -16.71612)), time, ...place)),
        ...Object.fromEntries(sky.planets(time).map(each => [each.name, seen(sky.toLocal(each.at, time, ...place))])) };
});
console.log(JSON.stringify({ night, sidereal: sky.siderealTime(at(1987, 3, 10), 0),
    sun: sky.toDegrees(sky.sun(at(1992, 9, 13) - 69).at), stars: JSON.parse(readFileSync(process.argv[1] + '/night-stars.json')).stars }));
'''


@pytest.mark.skipif(not shutil.which('node'), reason='needs Node.js')
def test_sky():
    answer = json.loads(subprocess.run(['node', '--input-type=module', '-e', SKY, str(STATIC)],
                                       capture_output=True, check=True, text=True).stdout)
    # Examples of Meeus
    assert answer['sidereal'] == pytest.approx(197.693195, abs=1e-5)
    assert answer['sun'] == pytest.approx([198.38083, -7.78507], abs=0.001)
    # Bearing and height as calculated by Astropy
    expected = [
        {'moon': (87.444, -13.435), 'sun': (338.474, -60.887), 'sirius': (166.912, 21.44), 'Venus': (54.313, -43.044),
         'Mars': (95.761, 18.731), 'Jupiter': (105.097, 29.133), 'Saturn': (263.082, 6.908)},
        {'moon': (150.102, 24.519), 'sun': (85.293, -34.110), 'sirius': (238.28, 3.173), 'Venus': (117.209, 1.957),
         'Mars': (182.326, 49.986), 'Jupiter': (203.490, 50.713), 'Saturn': (329.961, -34.039)}]
    for night, known in zip(answer['night'], expected):
        for name, place in known.items():
            assert night[name] == pytest.approx(place, abs=0.12), name
        assert night['lit'] == pytest.approx(0.47, abs=0.02)
    assert len(answer['stars']) > 5000 and answer['stars'][0][:2] == [101.287, -16.716]
