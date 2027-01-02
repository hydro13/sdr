"""
What the night photos of the routes page need from the server: the weather as an
airport reported it, and turning pictures into a video.

Weather reports: Iowa Environmental Mesonet, https://mesonet.agron.iastate.edu.
When that does not answer, calculated weather: https://open-meteo.com (CC BY 4.0).
Only the code or place of the airport and the days are sent there.
"""

import asyncio
import csv
import io
import json
import re
import secrets
import shutil
import subprocess
import sys
import threading
import time
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from .adsb_api import same_origin

WEATHER_SOURCE = 'https://mesonet.agron.iastate.edu/cgi-bin/request/asos.py'
CALCULATED_SOURCE = 'https://historical-forecast-api.open-meteo.com/v1/forecast'
CALCULATED = ['cloud_cover_low', 'cloud_cover_mid', 'cloud_cover_high', 'visibility', 'wind_speed_10m', 'wind_direction_10m',
              'rain', 'snowfall']
BASES = [0.9, 3.5, 8.0]         # km, about where low, middle and high clouds are
COLUMNS = ['drct', 'sknt', 'vsby', 'skyc1', 'skyl1', 'skyc2', 'skyl2', 'skyc3', 'skyl3', 'skyc4', 'skyl4', 'wxcodes']
COVER = {'FEW': 0.2, 'SCT': 0.45, 'BKN': 0.75, 'OVC': 1.0, 'VV': 1.0}     # part of the sky
KM_PER_FOOT, KM_PER_MILE = 0.0003048, 1.609344
CLEAR = 9.9                     # km; reports do not say how much further one can see
WAIT = 120                      # s before asking again after no answer
COMPLETE = 6 * 3600             # s after the end of a day in which reports can still arrive
MAX_DAYS = 32

MAX_PICTURE = 40_000_000        # bytes
MAX_PICTURES = 18000             # five minutes of 60 pictures per second
IDLE = 90                       # s without a picture after which a video is given up
VIDEO_NAME = re.compile(r'[A-Za-z0-9-]{1,80}\.mp4')


def download(url: str) -> str:
    request = urllib.request.Request(url, headers={'User-Agent': 'sdr-dashboard'})
    with urllib.request.urlopen(request, timeout=10) as response:
        return response.read().decode('utf-8', 'replace')


def parse_reports(text: str) -> List[dict]:
    """Reports in order of time; distances in km, clouds as [part of the sky, height of the base]."""
    def number(value: Optional[str]) -> Optional[float]:
        try:
            return float(value)
        except (TypeError, ValueError):
            return None

    reports = {}
    for row in csv.DictReader(io.StringIO(text)):
        try:
            moment = datetime.strptime(row['valid'], '%Y-%m-%d %H:%M').replace(tzinfo=timezone.utc).timestamp()
        except (KeyError, TypeError, ValueError):
            continue
        clouds = []
        for i in range(1, 5):
            cover, base = COVER.get((row.get(f'skyc{i}') or '').strip()), number(row.get(f'skyl{i}'))
            if cover and base is not None:
                clouds.append([cover, round(base * KM_PER_FOOT, 3)])
        miles = number(row.get('vsby'))
        sight = None if miles is None or miles * KM_PER_MILE > CLEAR else round(miles * KM_PER_MILE, 2)
        reports[moment] = {
            'time': int(moment), 'wind': [number(row.get('drct')), number(row.get('sknt')) or 0],
            'sight': sight, 'clouds': clouds, 'weather': (row.get('wxcodes') or '').strip()}
    return [reports[moment] for moment in sorted(reports)]


def parse_calculated(text: str) -> List[dict]:
    hours = json.loads(text)['hourly']
    reports = []
    for i, moment in enumerate(hours['time']):
        low, mid, high, sight, wind, bearing, rain, snow = (hours[name][i] for name in CALCULATED)
        reports.append({
            'time': moment, 'wind': [bearing, round((wind or 0) / 1.852, 1)],
            'sight': round(sight / 1000, 2) if sight is not None and sight / 1000 <= CLEAR else None,
            'clouds': [[cover / 100, base] for cover, base in zip((low, mid, high), BASES) if cover and cover >= 5],
            'weather': 'SN' if snow else 'RA' if rain else '', 'calculated': True})
    return reports


class Weather:
    """Reports of airports. Days that are over are kept on disk."""

    def __init__(self, folder: Path, fetch: Callable[[str], str] = download):
        self.folder = Path(folder)
        self._fetch = fetch
        self._lock = threading.Lock()
        self._recent: Dict[tuple, tuple] = {}       # (code, day) -> (when asked, reports)
        self._silent = 0.0                          # when the service last did not answer

    def _known(self, code: str, day: date) -> Optional[List[dict]]:
        asked, reports = self._recent.get((code, day), (0, None))
        if time.time() - asked < 600:
            return reports
        try:
            return json.loads((self.folder / f'{code}-{day}.json').read_text(encoding='utf-8'))
        except (OSError, ValueError):
            return None

    def _ask(self, code: str, first: date, last: date) -> Dict[date, List[dict]]:
        # American airports are known there without the K
        station = code[1:] if re.fullmatch('K[A-Z0-9]{3}', code) else code
        after = last + timedelta(days=1)
        query = [('station', station), *(('data', column) for column in COLUMNS),
                 ('year1', first.year), ('month1', first.month), ('day1', first.day),
                 ('year2', after.year), ('month2', after.month), ('day2', after.day),
                 ('tz', 'Etc/UTC'), ('format', 'onlycomma'), ('latlon', 'no'), ('missing', 'empty'),
                 ('trace', 'empty'), ('report_type', 3), ('report_type', 4)]
        text = self._fetch(f'{WEATHER_SOURCE}?{urllib.parse.urlencode(query)}')
        if not text.startswith('station,'):
            raise OSError('The weather service gave another answer than expected')
        days = {first + timedelta(days=i): [] for i in range((last - first).days + 1)}
        for report in parse_reports(text):
            day = datetime.fromtimestamp(report['time'], timezone.utc).date()
            if day in days:
                days[day].append(report)
        return days

    def _calculate(self, place: Tuple[float, float], first: date, last: date) -> Dict[date, List[dict]]:
        query = {'latitude': place[0], 'longitude': place[1], 'start_date': first, 'end_date': last,
                 'hourly': ','.join(CALCULATED), 'timeformat': 'unixtime', 'timezone': 'UTC'}
        days: Dict[date, List[dict]] = {}
        for report in parse_calculated(self._fetch(f'{CALCULATED_SOURCE}?{urllib.parse.urlencode(query)}')):
            days.setdefault(datetime.fromtimestamp(report['time'], timezone.utc).date(), []).append(report)
        return days

    def _find(self, code: str, place: Tuple[float, float], first: date, last: date) -> Dict[date, List[dict]]:
        if time.time() - self._silent > WAIT:
            try:
                days = self._ask(code, first, last)
                if any(days.values()):
                    return days
            except OSError:
                self._silent = time.time()
        return self._calculate(place, first, last)

    def reports(self, code: str, place: Tuple[float, float], since: float, until: float) -> List[dict]:
        first, last = (datetime.fromtimestamp(moment, timezone.utc).date() for moment in (since, until))
        last = min(last, datetime.now(timezone.utc).date())
        with self._lock:
            days = {first + timedelta(days=i): None for i in range((last - first).days + 1)}
            for day in days:
                days[day] = self._known(code, day)
            missing = [day for day, reports in days.items() if reports is None]
            if missing:
                for day, reports in self._find(code, place, missing[0], missing[-1]).items():
                    days[day] = reports
                    self._recent[code, day] = (time.time(), reports)
                    over = datetime(day.year, day.month, day.day, tzinfo=timezone.utc).timestamp() + 86400
                    if reports and 'calculated' not in reports[0] and time.time() > over + COMPLETE:
                        self.folder.mkdir(parents=True, exist_ok=True)
                        (self.folder / f'{code}-{day}.json').write_text(json.dumps(reports), encoding='utf-8')
            if len(self._recent) > 200:
                self._recent = dict(list(self._recent.items())[-100:])
        return [report for day in days for report in days[day] or []]


class VideoRequest(BaseModel):
    width: int = Field(ge=256, le=3840, multiple_of=2)
    height: int = Field(ge=256, le=3840, multiple_of=2)
    fps: int = Field(ge=10, le=60)
    title: str = Field('night', pattern='^[A-Za-z0-9-]{1,50}$')


def encoder(ffmpeg: str) -> List[str]:
    """The graphics card when it can, or else the processor."""
    card = ['-c:v', 'h264_nvenc', '-preset', 'p6', '-rc', 'vbr', '-cq', '19', '-b:v', '0']
    try:
        test = subprocess.run([ffmpeg, '-v', 'error', '-f', 'lavfi', '-i', 'color=s=256x256:d=0.1', *card, '-f', 'null', '-'],
                              stdin=subprocess.DEVNULL, capture_output=True, timeout=20, **quiet())
        if test.returncode == 0:
            return card
    except (OSError, subprocess.TimeoutExpired):
        pass
    return ['-c:v', 'libx264', '-preset', 'medium', '-crf', '18']


def quiet() -> dict:
    """Without a window, and after the radio when the computer is busy."""
    if sys.platform != 'win32':
        return {}
    return {'creationflags': subprocess.CREATE_NO_WINDOW | subprocess.BELOW_NORMAL_PRIORITY_CLASS}


class Video:
    """Pictures go in one by one; the file gets its name when it is finished."""

    def __init__(self, folder: Path, ffmpeg: str, codec: List[str], settings: VideoRequest):
        self.id = secrets.token_hex(8)
        self.name = f'{settings.title}-{self.id[:6]}.mp4'
        self.part, self.path = folder / f'{self.name}.part', folder / self.name
        self.count, self.touched = 0, time.monotonic()
        folder.mkdir(parents=True, exist_ok=True)
        self.process = subprocess.Popen(
            [ffmpeg, '-y', '-v', 'error', '-f', 'image2pipe', '-c:v', 'mjpeg', '-framerate', str(settings.fps), '-i', '-',
             '-vf', f'scale={settings.width}:{settings.height}:in_range=pc:in_color_matrix=bt601:out_range=tv:out_color_matrix=bt709,'
                    'format=yuv420p,setsar=1',
             '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', *codec,
             '-movflags', '+faststart', '-f', 'mp4', str(self.part)],
            stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **quiet())

    def add(self, picture: bytes):
        self.process.stdin.write(picture)
        self.process.stdin.flush()
        self.count += 1
        self.touched = time.monotonic()

    def finish(self) -> bool:
        try:
            self.process.stdin.close()
            done = self.process.wait(300) == 0 and self.count > 0
        except (OSError, subprocess.TimeoutExpired):
            done = False
        if not done:
            self.cancel()
            return False
        self.part.replace(self.path)
        return True

    def cancel(self):
        self.process.kill()
        self.process.wait()
        try:
            self.process.stdin.close()
        except OSError:
            pass
        self.part.unlink(missing_ok=True)


def create_night_router(airports, weather: Weather, videos: Path) -> APIRouter:
    """airports is an AirportList; finished videos are kept in the folder videos."""
    router = APIRouter(prefix='/api/adsb', dependencies=[Depends(same_origin)])
    lock = asyncio.Lock()
    state: dict = {'video': None, 'codec': None}

    @router.get('/weather')
    def get_weather(airport: str = Query(max_length=10), since: float = Query(ge=0, le=1e11),
                    until: float = Query(ge=0, le=1e11)):
        """Weather reports of an airport in a period."""
        if not 0 < until - since <= MAX_DAYS * 86400:
            raise HTTPException(422, f'Choose a period of at most {MAX_DAYS} days')
        found = airports.get(airport)
        if not found:
            raise HTTPException(404, 'Unknown airport')
        try:
            return {'reports': weather.reports(airport, (found.lat, found.lon), since, until)}
        except (OSError, ValueError, KeyError):
            raise HTTPException(502, 'The weather services do not answer')

    def current(video_id: str) -> Video:
        video = state['video']
        if not video or video.id != video_id:
            raise HTTPException(404, 'This video is not being made')
        return video

    @router.post('/videos')
    async def start_video(settings: VideoRequest):
        ffmpeg = shutil.which('ffmpeg')
        if not ffmpeg:
            raise HTTPException(501, 'FFmpeg is not installed on the receiver computer')
        async with lock:
            busy = state['video']
            if busy and time.monotonic() - busy.touched < IDLE:
                raise HTTPException(409, 'Another video is being made')
            if busy:
                await asyncio.to_thread(busy.cancel)
                state['video'] = None
            state['codec'] = state['codec'] or await asyncio.to_thread(encoder, ffmpeg)
            state['video'] = await asyncio.to_thread(Video, videos, ffmpeg, state['codec'], settings)
            return {'id': state['video'].id}

    @router.put('/videos/{video_id}/{number}')
    async def add_picture(video_id: str, number: int, request: Request):
        """A JPEG picture; they have to come in order."""
        if int(request.headers.get('content-length') or MAX_PICTURE + 1) > MAX_PICTURE:
            raise HTTPException(413, 'The picture is too large')
        picture = await request.body()
        async with lock:
            video = current(video_id)
            if number != video.count or number >= MAX_PICTURES:
                raise HTTPException(409, f'Picture {video.count} was expected')
            if not picture.startswith(b'\xff\xd8'):
                raise HTTPException(415, 'Only JPEG pictures')
            try:
                await asyncio.to_thread(video.add, picture)
            except OSError:
                state['video'] = None
                await asyncio.to_thread(video.cancel)
                raise HTTPException(500, 'FFmpeg stopped')
        return {'count': video.count}

    @router.post('/videos/{video_id}/finish')
    async def finish_video(video_id: str):
        async with lock:
            video = current(video_id)
            state['video'] = None
            if not await asyncio.to_thread(video.finish):
                raise HTTPException(500, 'FFmpeg could not make the video')
        return {'name': video.name, 'bytes': video.path.stat().st_size}

    @router.delete('/videos/{video_id}')
    async def cancel_video(video_id: str):
        async with lock:
            video = current(video_id)
            state['video'] = None
            await asyncio.to_thread(video.cancel)
        return {}

    @router.get('/videos/{name}')
    def get_video(name: str):
        path = videos / name
        if not VIDEO_NAME.fullmatch(name) or not path.is_file():
            raise HTTPException(404, 'Unknown video')
        return FileResponse(path, media_type='video/mp4', filename=name)

    return router
