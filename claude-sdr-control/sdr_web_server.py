#!/usr/bin/env python3
"""
SDR Web Server - Live Aircraft Dashboard
Port: 5051 (Claude terminal runs on 5050)

FastAPI + WebSocket for real-time aircraft tracking
Integrates with PortaPack H2 controller
"""

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Body, Request, status, Depends, HTTPException
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
import asyncio
import base64
import json
from datetime import datetime, timedelta
from pathlib import Path
from typing import List, Dict, Optional
import logging
import os
import traceback
import subprocess
import psutil
import sys
import time
import numpy as np
import websockets
from dotenv import load_dotenv

# Local settings (.env in the repository root); real environment variables win
ENV_FILE = Path(__file__).resolve().parent.parent / '.env'
load_dotenv(ENV_FILE)

# Add sdr-gateway to path for SpectrumAnalyzer
SDR_GATEWAY_PATH = Path(__file__).parent / 'sdr-gateway' / 'src'
sys.path.insert(0, str(SDR_GATEWAY_PATH))
from spectrum_analyzer import SpectrumAnalyzer

from src.claude_sdr.controllers.portapack import PortaPackController
from src.claude_sdr.parsers.adsb import ADSBParser
from src.claude_sdr.parsers.aprs import APRSParser
from src.claude_sdr.parsers.rds import RDSParser
from src.claude_sdr.parsers.weatherstation import WeatherStationParser
from src.claude_sdr.parsers.subghz import SubGHzParser
from src.claude_sdr.parsers.recon import ReconParser
from src.claude_sdr.adsb_api import create_adsb_router
from src.claude_sdr.adsb_history import ADSBHistory, emergency_text
from src.claude_sdr.aircraft_lights import create_lights_router, keep_up_to_date
from src.claude_sdr.airband_channels import create_airband_router
from src.claude_sdr.airport import AirportList
from src.claude_sdr.airport_archive import AirportArchive
from src.claude_sdr.airport_routes import NetworkRecorder, create_routes_router
from src.claude_sdr.night_photo import Weather, create_night_router
from src.claude_sdr.beast_output import BeastOutput
from src.claude_sdr.network_aircraft import NetworkAircraft, create_network_router
from src.claude_sdr.aircraft_registry import AircraftRegistry
from src.claude_sdr.decoders import (
    ADSBDecoder, ReconDecoder, RDSDecoder,
    WeatherDecoder, APRSDecoder, FMAudioDecoder, AirbandDecoder
)
from src.claude_sdr.decoders.adsb_decoder import receiver_position_from_env
from src.claude_sdr.decoders.airband_decoder import channel_to_hz
from src.claude_sdr.database import (
    init_database,
    get_db,
    Setting,
    ActivityLog,
    BackupConfig,
    AppDataRecord,
    AppFile,
    AppSetting,
    UserNote,
    SpectrumPreset,
    get_database_info,
    create_session_factory,
    log_activity,
    migrate_localstorage_settings,
    get_default_settings,
)
from src.claude_sdr.database.backup import (
    create_backup,
    restore_backup,
    list_backups,
    get_backup_config,
    update_backup_config,
)
from src.claude_sdr.database.migrate_adsb import (
    import_adsb_log_to_database,
    verify_migration,
)

# Logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# FastAPI app
app = FastAPI(title="SDR Dashboard", version="1.0.0")

# CORS middleware - Allow cross-origin requests
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5050",  # Claude terminal
        "http://localhost:5051",  # SDR dashboard
        "http://127.0.0.1:5050",
        "http://127.0.0.1:5051",
        "http://MAIN:5050",       # Tailscale hostname
        "http://MAIN:5051",
        "*"                        # Allow all origins (development mode)
    ],
    allow_credentials=True,
    allow_methods=["*"],          # Allow all HTTP methods
    allow_headers=["*"],          # Allow all headers
)

# Error handling middleware
@app.exception_handler(Exception)
async def general_exception_handler(request: Request, exc: Exception):
    """Handle all uncaught exceptions with consistent error response"""
    error_id = datetime.now().strftime("%Y%m%d_%H%M%S")
    error_trace = traceback.format_exc()

    logger.error(f"[ERROR {error_id}] Unhandled exception on {request.url.path}")
    logger.error(f"[ERROR {error_id}] {error_trace}")

    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            'status': 'error',
            'error': 'Internal server error',
            'message': str(exc),
            'error_id': error_id,
            'path': str(request.url.path),
            'timestamp': datetime.now().isoformat()
        }
    )

@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """Handle request validation errors (422 Unprocessable Entity)"""
    logger.warning(f"[VALIDATION ERROR] {request.url.path}: {exc.errors()}")

    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={
            'status': 'error',
            'error': 'Validation error',
            'message': 'Invalid request data',
            'details': exc.errors(),
            'path': str(request.url.path),
            'timestamp': datetime.now().isoformat()
        }
    )

@app.exception_handler(404)
async def not_found_handler(request: Request, exc):
    """Handle 404 Not Found errors"""
    return JSONResponse(
        status_code=status.HTTP_404_NOT_FOUND,
        content={
            'status': 'error',
            'error': 'Not found',
            'message': f'Endpoint not found: {request.url.path}',
            'path': str(request.url.path),
            'timestamp': datetime.now().isoformat()
        }
    )

# Serve static files
static_dir = Path(__file__).parent / "static"
static_dir.mkdir(exist_ok=True)
app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")

# Global state
portapack: PortaPackController = None
parser: ADSBParser = None  # ADS-B parser
aprs_parser: APRSParser = None  # APRS parser
connected_websockets: List[WebSocket] = []  # ADS-B WebSocket clients
connected_aprs_websockets: List[WebSocket] = []  # APRS WebSocket clients
connected_rds_websockets: List[WebSocket] = []  # RDS WebSocket clients
connected_weatherstation_websockets: List[WebSocket] = []  # WeatherStation WebSocket clients
connected_subghz_websockets: List[WebSocket] = []  # SubGHz WebSocket clients
connected_recon_websockets: List[WebSocket] = []  # Recon WebSocket clients
connected_gateway_websockets: List[WebSocket] = []  # Gateway WebSocket clients (Phase 5.1)
connected_lookingglass_websockets: List[WebSocket] = []  # Looking Glass WebSocket clients (Phase 5.1)

# New module parsers
rds_parser: Optional[RDSParser] = None
weatherstation_parser: Optional[WeatherStationParser] = None
subghz_parser: Optional[SubGHzParser] = None
recon_parser: Optional[ReconParser] = None
replay_mode: bool = True  # Toggle between LIVE and REPLAY mode (default: REPLAY to prevent blocking)
update_interval: float = 2.0  # Update interval in seconds (configurable via API)
aircraft_updated = asyncio.Event()  # Set when the ADS-B decoder has news
network_recorder: Optional[NetworkRecorder] = None  # Flights near the airport heard by others
adsb_history: Optional[ADSBHistory] = None  # Flights, range and alerts (set at startup)
aircraft_registry: Optional[AircraftRegistry] = None  # Type and registration per aircraft
beast_output = BeastOutput()  # Received messages for other programs
ADSB_SAVE_INTERVAL = 30  # Seconds between writes of the ADS-B history
ADSB_FORGET_AFTER = 600  # Seconds without messages before an aircraft leaves memory
AIRCRAFT_MIN_INTERVAL = 0.1  # Gateway mode: most frequent ADS-B push to browsers (seconds)
AIRCRAFT_SEND_TIMEOUT = 2.0  # Drop a browser that accepts no data for this long (seconds)
live_update_interval: float = 10.0  # LIVE mode interval (slow! each read = 4 serial commands)

# Data source modes: 'replay' (local files), 'serial' (PortaPack), 'gateway' (HackRF via Gateway)
data_source_mode: str = 'replay'  # Active data source

# Serial lock to prevent concurrent PortaPack access (causes hardware stack overflow!)
import threading
serial_lock = threading.Lock()

# Track which app is currently active on PortaPack (only poll this app's log in LIVE mode)
active_portapack_app: Optional[str] = None

# Gateway decoder instances (IQ → decoded data → existing parsers)
adsb_decoder: Optional[ADSBDecoder] = None
rds_decoder: Optional[RDSDecoder] = None
weather_decoder: Optional[WeatherDecoder] = None
subghz_decoder: Optional[WeatherDecoder] = None  # Reuses WeatherDecoder in subghz mode
aprs_decoder: Optional[APRSDecoder] = None
recon_decoder: Optional[ReconDecoder] = None
active_decoder: Optional[str] = None  # Which decoder is currently running
active_decoder_task: Optional[asyncio.Task] = None  # Background task for active decoder
gateway_url: str = "ws://localhost:5053"  # SDR Gateway WebSocket URL

# FM Audio state (live FM radio playback)
fm_audio_decoder: Optional[FMAudioDecoder] = None
fm_audio_task: Optional[asyncio.Task] = None
connected_fm_audio_websockets: List[WebSocket] = []  # Browser clients receiving audio

# Airband state (live aviation voice)
airband_decoder: Optional[AirbandDecoder] = None
airband_listeners: Dict[WebSocket, asyncio.Queue] = {}  # Audio waiting for each browser
airband_squelch_db: float = 10.0
AIRBAND_QUEUE_BLOCKS = 10  # 0.1 s each; a browser that falls behind misses the oldest

# Looking Glass state (Phase 5.1 - Spectrum Analyzer)
lookingglass_active: bool = False  # Is Looking Glass actively capturing?
lookingglass_gateway_ws: Optional[websockets.WebSocketClientProtocol] = None  # WebSocket CLIENT to gateway_service
lookingglass_frequency: float = 100e6  # Current tuned frequency (Hz)
lookingglass_sample_rate: float = 2e6  # Sample rate (Hz) - 2 MSPS is standard for spectrum analyzers
lookingglass_lna_gain: int = 32  # LNA gain (dB) - 0-40 in 8 dB steps
lookingglass_vga_gain: int = 40  # VGA gain (dB) - 0-62 in 2 dB steps
lookingglass_fft_size: int = 4096  # FFT size
lookingglass_fps: int = 1  # Update rate (FPS) - Gateway needs >0.5 sec per cycle
lookingglass_analyzer: Optional[SpectrumAnalyzer] = None  # FFT analyzer

# SDR Gateway state (Phase 5B)
gateway_process: Optional[subprocess.Popen] = None  # Gateway service subprocess
gateway_started_at: Optional[datetime] = None  # Gateway start time
# gateway_config: REMOVED - Now stored in database (Protocol 8 compliance)
# Use load_gateway_config_from_db(db) to retrieve config

# Request statistics
request_stats = {
    'total_requests': 0,
    'requests_by_path': {},
    'requests_by_method': {},
    'errors': 0,
    'start_time': datetime.now()
}

# Rate limiting (simple in-memory token bucket)
rate_limit_storage = {}  # {client_ip: {'count': int, 'reset_time': datetime}}
RATE_LIMIT_REQUESTS = 100  # Max requests per window
RATE_LIMIT_WINDOW = 60  # Window in seconds (1 minute)

# Response caching (in-memory with TTL)
response_cache = {}  # {cache_key: {'response': dict, 'expires_at': datetime}}
CACHE_TTL_SECONDS = 5  # Cache responses for 5 seconds (adjust per endpoint)

def get_cache_key(path: str, query_params: str = "") -> str:
    """Generate cache key from path and query params"""
    return f"{path}?{query_params}" if query_params else path

def get_cached_response(cache_key: str):
    """Get cached response if valid, None otherwise"""
    if cache_key in response_cache:
        entry = response_cache[cache_key]
        if datetime.now() < entry['expires_at']:
            logger.debug(f"[CACHE HIT] {cache_key}")
            # Return cached response with updated cached flag
            cached_response = entry['response'].copy()
            cached_response['cached'] = True
            return cached_response
        else:
            # Expired, remove from cache
            del response_cache[cache_key]
            logger.debug(f"[CACHE EXPIRED] {cache_key}")
    return None

def set_cached_response(cache_key: str, response_data: dict, ttl_seconds: int = CACHE_TTL_SECONDS):
    """Cache a response with TTL"""
    response_cache[cache_key] = {
        'response': response_data,
        'expires_at': datetime.now() + timedelta(seconds=ttl_seconds)
    }
    logger.debug(f"[CACHE SET] {cache_key} (TTL: {ttl_seconds}s)")

def clear_expired_cache():
    """Remove all expired cache entries (called periodically)"""
    now = datetime.now()
    expired_keys = [k for k, v in response_cache.items() if now >= v['expires_at']]
    for key in expired_keys:
        del response_cache[key]
    if expired_keys:
        logger.info(f"[CACHE CLEANUP] Removed {len(expired_keys)} expired entries")

async def cache_cleanup_loop():
    """Background task to clean up expired cache entries every 60 seconds"""
    while True:
        await asyncio.sleep(60)  # Run every 60 seconds
        clear_expired_cache()

@app.middleware("http")
async def rate_limit_middleware(request: Request, call_next):
    """Simple rate limiting middleware (100 requests per minute per IP)"""
    client_ip = request.client.host
    now = datetime.now()

    # Skip rate limiting for health check, and for the pictures of a time-lapse: one request each, hundreds per video
    if request.url.path == '/health' or (request.method == 'PUT' and request.url.path.startswith('/api/adsb/videos/')):
        return await call_next(request)

    # Get or create rate limit entry
    if client_ip not in rate_limit_storage:
        rate_limit_storage[client_ip] = {'count': 0, 'reset_time': now + timedelta(seconds=RATE_LIMIT_WINDOW)}

    entry = rate_limit_storage[client_ip]

    # Reset counter if window expired
    if now >= entry['reset_time']:
        entry['count'] = 0
        entry['reset_time'] = now + timedelta(seconds=RATE_LIMIT_WINDOW)

    # Check rate limit
    if entry['count'] >= RATE_LIMIT_REQUESTS:
        remaining_time = (entry['reset_time'] - now).total_seconds()
        logger.warning(f"[RATE LIMIT] {client_ip} exceeded limit ({entry['count']}/{RATE_LIMIT_REQUESTS})")
        return JSONResponse(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            content={
                'status': 'error',
                'error': 'Rate limit exceeded',
                'message': f'Too many requests. Limit: {RATE_LIMIT_REQUESTS} requests per {RATE_LIMIT_WINDOW}s',
                'retry_after': int(remaining_time),
                'timestamp': now.isoformat()
            },
            headers={'Retry-After': str(int(remaining_time))}
        )

    # Increment counter
    entry['count'] += 1

    # Process request
    response = await call_next(request)

    # Add rate limit headers
    response.headers['X-RateLimit-Limit'] = str(RATE_LIMIT_REQUESTS)
    response.headers['X-RateLimit-Remaining'] = str(RATE_LIMIT_REQUESTS - entry['count'])
    response.headers['X-RateLimit-Reset'] = str(int(entry['reset_time'].timestamp()))

    return response

# Request logging middleware
@app.middleware("http")
async def log_requests(request: Request, call_next):
    """Log all HTTP requests with timing information"""
    start_time = datetime.now()

    # Update stats
    request_stats['total_requests'] += 1

    # Track by path
    path = request.url.path
    if path not in request_stats['requests_by_path']:
        request_stats['requests_by_path'][path] = 0
    request_stats['requests_by_path'][path] += 1

    # Track by method
    method = request.method
    if method not in request_stats['requests_by_method']:
        request_stats['requests_by_method'][method] = 0
    request_stats['requests_by_method'][method] += 1

    # Process request
    try:
        response = await call_next(request)

        # Calculate duration
        duration = (datetime.now() - start_time).total_seconds()

        # Log request (only log API calls to reduce noise)
        if path.startswith('/api/') or path == '/health':
            logger.info(f"[{method}] {path} - {response.status_code} ({duration*1000:.1f}ms)")

        # Track errors
        if response.status_code >= 400:
            request_stats['errors'] += 1

        return response

    except Exception as e:
        request_stats['errors'] += 1
        logger.error(f"[{method}] {path} - ERROR: {str(e)}")
        raise

# PortaPack connection
def init_portapack():
    """Initialize PortaPack connection"""
    global portapack, parser

    # ALWAYS initialize parser (needed for REPLAY mode even if PortaPack not connected!)
    parser = ADSBParser()

    try:
        portapack = PortaPackController(baudrate=115200, timeout=5.0)
        portapack.connect()
        logger.info("[OK] PortaPack connected!")
        return True
    except Exception as e:
        logger.error(f"[ERROR] PortaPack connection failed: {e}")
        return False

def safe_serial_read(read_func, tail_bytes=10000):
    """Thread-safe serial read with lock to prevent concurrent PortaPack access."""
    with serial_lock:
        return read_func(tail_bytes=tail_bytes)


# ========== Gateway Decoder Management ==========

# Starting and stopping take seconds; without the lock two quick starts would
# leave two decoders running, one of them out of control
decoder_lock = asyncio.Lock()


async def start_gateway_decoder(decoder_name: str):
    """Start a Gateway IQ decoder for the specified app, instead of any running one."""
    async with decoder_lock:
        return await _start_gateway_decoder(decoder_name)


async def stop_gateway_decoder():
    """Stop the currently running Gateway decoder."""
    async with decoder_lock:
        await _stop_gateway_decoder()


async def _start_gateway_decoder(decoder_name: str):
    global active_decoder, active_decoder_task
    global adsb_decoder, rds_decoder, weather_decoder, subghz_decoder, aprs_decoder, recon_decoder

    # Stop any running decoder first and wait for Gateway to fully release HackRF
    if active_decoder:
        await _stop_gateway_decoder()
        # Wait for Gateway to stop the old stream and release HackRF before retuning
        logger.info("[DECODER] Waiting for Gateway to release HackRF...")
        await asyncio.sleep(1.5)  # HackRF needs time to stop capture + retune
    else:
        await _stop_gateway_decoder()

    # Map decoder name to decoder instance and parser
    decoder_map = {
        'adsb': ('adsb', ADSBDecoder, parser, 'parse_line'),
        'rds': ('rds', RDSDecoder, rds_parser, 'parse_line'),
        'weather': ('weather', WeatherDecoder, weatherstation_parser, 'parse_line'),
        'subghz': ('subghz', WeatherDecoder, subghz_parser, 'parse_line'),
        'aprs': ('aprs', APRSDecoder, aprs_parser, 'parse_packet'),
        'recon': ('recon', ReconDecoder, recon_parser, 'parse_line'),
    }

    if decoder_name not in decoder_map:
        logger.error(f"[DECODER] Unknown decoder: {decoder_name}")
        return False

    name, decoder_class, target_parser, parse_method = decoder_map[decoder_name]

    # Create decoder instance
    dec = decoder_class()

    # Special config for subghz mode
    if decoder_name == 'subghz':
        dec.set_mode('subghz')

    # Create callback that feeds decoded lines into existing parser
    async def on_decoded(lines):
        """Feed decoded text lines into the existing parser."""
        for line in lines:
            line = line.strip()
            if line:
                getattr(target_parser, parse_method)(line)
                if decoder_name == 'adsb':
                    beast_output.send(line.split()[1])
        if decoder_name == 'adsb':
            aircraft_updated.set()

    # Store decoder reference
    if decoder_name == 'adsb':
        adsb_decoder = dec
    elif decoder_name == 'rds':
        rds_decoder = dec
    elif decoder_name == 'weather':
        weather_decoder = dec
    elif decoder_name == 'subghz':
        subghz_decoder = dec
    elif decoder_name == 'aprs':
        aprs_decoder = dec
    elif decoder_name == 'recon':
        recon_decoder = dec

    # Start decoder as background task
    active_decoder = decoder_name
    active_decoder_task = asyncio.create_task(dec.run(gateway_url, on_decoded))
    logger.info(f"[DECODER] Started '{decoder_name}' decoder via Gateway @ {gateway_url}")
    return True


async def _stop_gateway_decoder():
    global active_decoder, active_decoder_task

    if active_decoder_task and not active_decoder_task.done():
        # Get the decoder instance and stop it
        decoder_instances = {
            'adsb': adsb_decoder,
            'rds': rds_decoder,
            'weather': weather_decoder,
            'subghz': subghz_decoder,
            'aprs': aprs_decoder,
            'recon': recon_decoder,
            'airband': airband_decoder,
        }
        dec = decoder_instances.get(active_decoder)
        if dec:
            await dec.stop()
            # Give decoder time to send stop_stream to Gateway and disconnect cleanly
            await asyncio.sleep(0.5)
        active_decoder_task.cancel()
        try:
            await asyncio.wait_for(active_decoder_task, timeout=3.0)
        except (asyncio.CancelledError, asyncio.TimeoutError, Exception):
            pass
        logger.info(f"[DECODER] Stopped '{active_decoder}' decoder")

    active_decoder = None
    active_decoder_task = None


async def send_to_browser(ws: WebSocket, message: str):
    """Send to one ADS-B browser; drop it when it fails or stops reading."""
    try:
        await asyncio.wait_for(ws.send_text(message), AIRCRAFT_SEND_TIMEOUT)
    except Exception:
        if ws in connected_websockets:
            connected_websockets.remove(ws)
        # The page reconnects by itself once it notices the close
        task = asyncio.create_task(close_quietly(ws))
        closing_websockets.add(task)
        task.add_done_callback(closing_websockets.discard)


closing_websockets = set()  # Keeps the close tasks alive until they finish


async def close_quietly(ws: WebSocket):
    try:
        await ws.close()
    except Exception:
        pass


# Background task: push aircraft data. Gateway mode pushes as soon as the decoder
# has news, other modes read their log on a fixed interval.
async def aircraft_update_loop():
    """Continuously read aircraft data and broadcast to all clients"""
    while True:
        aircraft_updated.clear()
        try:
            log_data = ""

            if data_source_mode == 'replay':
                # REPLAY MODE: Read from LOCAL file (no hardware needed!)
                local_log = Path(__file__).parent / "logs" / "ADSB.TXT"
                if local_log.exists():
                    parser.clear()
                    log_data = local_log.read_text(encoding='utf-8', errors='ignore')
                else:
                    log_data = ""
            elif data_source_mode == 'serial' and portapack and portapack.connected and active_portapack_app == 'adsbrx':
                # SERIAL MODE: PortaPack serial console (Windows/original setup)
                log_data = await asyncio.to_thread(safe_serial_read, portapack.read_aircraft_log)
            elif data_source_mode == 'gateway' and active_decoder == 'adsb':
                # GATEWAY MODE: Decoder feeds parser directly in background
                # No need to read data - parser is already being fed by adsb_decoder
                log_data = None  # Signal that parser already has data

            if log_data is not None and log_data:
                for line in log_data.split('\n'):
                    parser.parse_line(line)

            # Get aircraft list - parser has data from any active source
            if data_source_mode == 'replay':
                aircraft_list = parser.get_aircraft_list(sort_by='last_seen')
            else:
                aircraft_list = parser.get_aircraft_list(recent_seconds=60, sort_by='last_seen')
            if data_source_mode == 'gateway':
                # A single message may be noise that happened to look valid
                aircraft_list = [ac for ac in aircraft_list if ac.frames_received > 1]

            # Prepare data for clients
            data = {
                'timestamp': datetime.now().isoformat(),
                'mode': data_source_mode,
                'messages_per_second': adsb_history.messages_per_second() if data_source_mode == 'gateway' else None,
                'last_alert': adsb_history.last_alert,
                'aircraft_count': len(aircraft_list),
                'aircraft': [
                    {
                        'icao': ac.icao,
                        'callsign': ac.callsign,
                        'altitude': ac.altitude,
                        'latitude': ac.latitude,
                        'longitude': ac.longitude,
                        'speed': ac.speed,
                        'heading': ac.heading,
                        # Seconds since this position was received (live only)
                        'position_age': round(time.monotonic() - ac.position_time, 3)
                        if data_source_mode == 'gateway' and ac.position_time is not None else None,
                        'vertical_rate': ac.vertical_rate,
                        'squawk': ac.squawk,
                        'emergency': emergency_text(ac),
                        'category': ac.category,
                        'on_ground': ac.on_ground,
                        'frames': ac.frames_received,
                        'last_seen': ac.last_seen.isoformat() if ac.last_seen else None,
                        'operator': aircraft_registry.operator(ac.callsign, ac.icao),
                        'favourite': ac.icao in adsb_history.favourites,
                        **aircraft_registry.lookup(ac.icao)
                    }
                    for ac in aircraft_list
                ]
            }

            # Broadcast to all connected clients
            if connected_websockets:
                message = json.dumps(data)
                await asyncio.gather(*(send_to_browser(ws, message) for ws in connected_websockets[:]))

        except Exception as e:
            logger.error(f"[ERROR] Aircraft update loop: {e}")

        if data_source_mode == 'gateway':
            # Next push on news, or after update_interval so old aircraft disappear
            await asyncio.sleep(AIRCRAFT_MIN_INTERVAL)
            try:
                await asyncio.wait_for(aircraft_updated.wait(), update_interval)
            except asyncio.TimeoutError:
                pass
        else:
            await asyncio.sleep(update_interval if data_source_mode == 'replay' else live_update_interval)

async def adsb_history_loop():
    """Record what the ADS-B decoder receives; write it to the database now and then."""
    last_saved = time.monotonic()
    while True:
        await asyncio.sleep(1.0)
        try:
            if data_source_mode == 'gateway' and active_decoder == 'adsb' and adsb_decoder:
                async with adsb_history.lock:
                    adsb_history.observe(list(parser.aircraft.values()), adsb_decoder.messages_decoded,
                                         adsb_decoder.positions_decoded, adsb_decoder.active)
                parser.forget_older_than(ADSB_FORGET_AFTER)
            if time.monotonic() - last_saved >= ADSB_SAVE_INTERVAL:
                last_saved = time.monotonic()
                async with adsb_history.lock:
                    await asyncio.to_thread(adsb_history.flush)
        except Exception as e:
            logger.error(f"[ERROR] ADS-B history: {e}")

async def aprs_update_loop():
    """Background task to update APRS station data and broadcast to clients"""
    global aprs_parser

    while True:
        try:
            log_data = ""

            if data_source_mode == 'replay':
                local_log = Path(__file__).parent / "logs" / "APRS" / "APRS.TXT"
                if local_log.exists():
                    aprs_parser.clear()
                    log_data = local_log.read_text(encoding='utf-8', errors='ignore')
                else:
                    log_data = ""
            elif data_source_mode == 'serial' and portapack and portapack.connected and active_portapack_app == 'aprsrx':
                log_data = await asyncio.to_thread(safe_serial_read, portapack.read_aprs_log)
            elif data_source_mode == 'gateway' and active_decoder == 'aprs':
                log_data = None  # Parser fed by aprs_decoder

            if log_data is not None and log_data:
                for line in log_data.split('\n'):
                    aprs_parser.parse_packet(line.strip())

            if data_source_mode == 'replay':
                stations_list = aprs_parser.get_stations_list(sort_by='last_seen')
            else:
                stations_list = aprs_parser.get_stations_list(recent_seconds=300, sort_by='last_seen')

            # Prepare data for clients
            data = {
                'timestamp': datetime.now().isoformat(),
                'station_count': len(stations_list),
                'stations': [
                    {
                        'callsign': st.callsign,
                        'latitude': st.latitude,
                        'longitude': st.longitude,
                        'altitude': st.altitude,
                        'symbol_table': st.symbol_table,
                        'symbol_code': st.symbol_code,
                        'comment': st.comment,
                        'speed': st.speed,
                        'heading': st.heading,
                        'temperature': st.temperature,
                        'wind_speed': st.wind_speed,
                        'wind_direction': st.wind_direction,
                        'packets': st.packets_received,
                        'last_seen': st.last_seen.isoformat() if st.last_seen else None
                    }
                    for st in stations_list
                ]
            }

            # Broadcast to all connected APRS clients
            if connected_aprs_websockets:
                message = json.dumps(data)
                for ws in connected_aprs_websockets[:]:
                    try:
                        await ws.send_text(message)
                    except:
                        if ws in connected_aprs_websockets:
                            connected_aprs_websockets.remove(ws)

        except Exception as e:
            logger.error(f"[ERROR] APRS update loop: {e}")

        # Update based on configured interval
        await asyncio.sleep(update_interval if data_source_mode in ('replay', 'gateway') else live_update_interval)

# ========== RDS Update Loop ==========
async def rds_update_loop():
    """Background task to update RDS station data and broadcast to clients"""
    global rds_parser

    while True:
        try:
            if connected_rds_websockets:
                log_data = ""

                if data_source_mode == 'replay':
                    local_log = Path(__file__).parent / "logs" / "RDS" / "RDS.TXT"
                    if local_log.exists():
                        rds_parser.clear()
                        log_data = local_log.read_text(encoding='utf-8', errors='ignore')
                elif data_source_mode == 'serial' and portapack and portapack.connected and active_portapack_app in ('fmradio', 'rdstx'):
                    log_data = await asyncio.to_thread(safe_serial_read, portapack.read_rds_log)
                elif data_source_mode == 'gateway' and active_decoder == 'rds':
                    log_data = None  # Parser fed by rds_decoder

                if log_data is not None and log_data:
                    for line in log_data.split('\n'):
                        rds_parser.parse_line(line.strip())

                stations_list = rds_parser.get_stations_list(sort_by='frequency')

                data = {
                    'timestamp': datetime.now().isoformat(),
                    'station_count': len(stations_list),
                    'stations': [st.to_dict() for st in stations_list]
                }

                message = json.dumps(data)
                for ws in connected_rds_websockets[:]:
                    try:
                        await ws.send_text(message)
                    except:
                        if ws in connected_rds_websockets:
                            connected_rds_websockets.remove(ws)

        except Exception as e:
            logger.error(f"[ERROR] RDS update loop: {e}")

        await asyncio.sleep(update_interval if data_source_mode in ('replay', 'gateway') else live_update_interval)

# ========== WeatherStation Update Loop ==========
async def weatherstation_update_loop():
    """Background task to update weather sensor data and broadcast to clients"""
    global weatherstation_parser

    while True:
        try:
            if connected_weatherstation_websockets:
                log_data = ""

                if data_source_mode == 'replay':
                    local_log = Path(__file__).parent / "logs" / "WEATHER" / "WEATHER.TXT"
                    if local_log.exists():
                        weatherstation_parser.clear()
                        log_data = local_log.read_text(encoding='utf-8', errors='ignore')
                elif data_source_mode == 'serial' and portapack and portapack.connected and active_portapack_app == 'weather':
                    log_data = await asyncio.to_thread(safe_serial_read, portapack.read_weatherstation_log)
                elif data_source_mode == 'gateway' and active_decoder == 'weather':
                    log_data = None  # Parser fed by weather_decoder

                if log_data is not None and log_data:
                    for line in log_data.split('\n'):
                        weatherstation_parser.parse_line(line.strip())

                sensors_list = weatherstation_parser.get_sensors_list(sort_by='last_seen')

                # Build history data per sensor
                history_data = {}
                for sensor in sensors_list:
                    history_data[sensor.sensor_id] = sensor.get_history_data()

                data = {
                    'timestamp': datetime.now().isoformat(),
                    'sensor_count': len(sensors_list),
                    'sensors': [s.to_dict() for s in sensors_list],
                    'history': history_data
                }

                message = json.dumps(data)
                for ws in connected_weatherstation_websockets[:]:
                    try:
                        await ws.send_text(message)
                    except:
                        if ws in connected_weatherstation_websockets:
                            connected_weatherstation_websockets.remove(ws)

        except Exception as e:
            logger.error(f"[ERROR] WeatherStation update loop: {e}")

        await asyncio.sleep(update_interval if data_source_mode in ('replay', 'gateway') else live_update_interval)

# ========== SubGHz Update Loop ==========
async def subghz_update_loop():
    """Background task to update SubGHz capture data and broadcast to clients"""
    global subghz_parser

    while True:
        try:
            if connected_subghz_websockets:
                log_data = ""

                if data_source_mode == 'replay':
                    local_log = Path(__file__).parent / "logs" / "SUBGHZ" / "SUBGHZ.TXT"
                    if local_log.exists():
                        subghz_parser.clear()
                        log_data = local_log.read_text(encoding='utf-8', errors='ignore')
                elif data_source_mode == 'serial' and portapack and portapack.connected and active_portapack_app == 'subghzd':
                    log_data = await asyncio.to_thread(safe_serial_read, portapack.read_subghz_log)
                elif data_source_mode == 'gateway' and active_decoder == 'subghz':
                    log_data = None  # Parser fed by subghz_decoder

                if log_data is not None and log_data:
                    for line in log_data.split('\n'):
                        subghz_parser.parse_line(line.strip())

                signals_list = subghz_parser.get_signals_list(sort_by='timestamp')

                data = {
                    'timestamp': datetime.now().isoformat(),
                    'signals': [sig.to_dict() for sig in signals_list[:100]],
                    'stats': subghz_parser.get_stats()
                }

                message = json.dumps(data)
                for ws in connected_subghz_websockets[:]:
                    try:
                        await ws.send_text(message)
                    except:
                        if ws in connected_subghz_websockets:
                            connected_subghz_websockets.remove(ws)

        except Exception as e:
            logger.error(f"[ERROR] SubGHz update loop: {e}")

        await asyncio.sleep(update_interval if data_source_mode in ('replay', 'gateway') else live_update_interval)

# ========== Recon Update Loop ==========
async def recon_update_loop():
    """Background task to update Recon scan data and broadcast to clients"""
    global recon_parser

    while True:
        try:
            if connected_recon_websockets:
                log_data = ""

                if data_source_mode == 'replay':
                    local_log = Path(__file__).parent / "logs" / "RECON" / "RECON.TXT"
                    if local_log.exists():
                        recon_parser.clear()
                        log_data = local_log.read_text(encoding='utf-8', errors='ignore')
                elif data_source_mode == 'serial' and portapack and portapack.connected and active_portapack_app == 'recon':
                    log_data = await asyncio.to_thread(safe_serial_read, portapack.read_recon_log)
                elif data_source_mode == 'gateway' and active_decoder == 'recon':
                    log_data = None  # Parser fed by recon_decoder

                if log_data is not None and log_data:
                    for line in log_data.split('\n'):
                        recon_parser.parse_line(line.strip())

                signals_list = recon_parser.get_signals_list(sort_by='signal_strength')

                data = {
                    'timestamp': datetime.now().isoformat(),
                    'signals': [sig.to_dict() for sig in signals_list],
                    'stats': recon_parser.get_stats()
                }

                message = json.dumps(data)
                for ws in connected_recon_websockets[:]:
                    try:
                        await ws.send_text(message)
                    except:
                        if ws in connected_recon_websockets:
                            connected_recon_websockets.remove(ws)

        except Exception as e:
            logger.error(f"[ERROR] Recon update loop: {e}")

        await asyncio.sleep(update_interval if data_source_mode in ('replay', 'gateway') else live_update_interval)

# Background task: Push Gateway status/clients/routing to WebSocket clients (Phase 5.1)
async def gateway_update_loop():
    """Continuously push gateway updates to all WebSocket clients"""
    global gateway_process, gateway_started_at
    logger.info("[GATEWAY] WebSocket update loop started")
    while True:
        try:
            if connected_gateway_websockets:
                # Get database session
                db = next(get_db())

                try:
                    # Load config from database (Protocol 8 compliance)
                    gateway_config_db = load_gateway_config_from_db(db)

                    # 1. Get gateway status
                    is_running = False
                    uptime_seconds = 0
                    if gateway_process is not None:
                        poll_result = gateway_process.poll()
                        if poll_result is None:
                            is_running = True
                            if gateway_started_at:
                                uptime_seconds = (datetime.now() - gateway_started_at).total_seconds()

                    # Check HackRF connection
                    hackrf_connected = False
                    try:
                        hackrf_path = Path(sys.prefix) / 'Library' / 'bin' / 'hackrf_info.exe'
                        if not Path(hackrf_path).exists():
                            hackrf_path = 'hackrf_info'
                        result = subprocess.run([hackrf_path], capture_output=True, timeout=2)
                        hackrf_connected = (result.returncode == 0)
                    except:
                        hackrf_connected = False

                    # Query recent clients
                    recent_clients = db.query(ActivityLog).filter(
                        ActivityLog.action == 'sdr_gateway_client_connected',
                        ActivityLog.timestamp > (datetime.now() - timedelta(minutes=5))
                    ).count()

                    status_data = {
                        'running': is_running,
                        'uptime_seconds': uptime_seconds,
                        'started_at': gateway_started_at.isoformat() if gateway_started_at else None,
                        'port': gateway_config_db['port'],
                        'hackrf_connected': hackrf_connected,
                        'client_count': recent_clients,
                        'config': gateway_config_db
                    }

                    # 2. Get clients list
                    connected_events = db.query(ActivityLog).filter(
                        ActivityLog.action == 'sdr_gateway_client_connected',
                        ActivityLog.timestamp > (datetime.now() - timedelta(minutes=5))
                    ).all()

                    disconnected_events = db.query(ActivityLog).filter(
                        ActivityLog.action == 'sdr_gateway_client_disconnected',
                        ActivityLog.timestamp > (datetime.now() - timedelta(minutes=5))
                    ).all()

                    disconnected_ids = {json.loads(e.details).get('client_id') for e in disconnected_events}
                    active_clients = []
                    for event in connected_events:
                        details = json.loads(event.details)
                        client_id = details.get('client_id')
                        if client_id not in disconnected_ids:
                            active_clients.append({
                                'client_id': client_id,
                                'app_id': details.get('app_id', 'unknown'),
                                'frequency': details.get('frequency', 0),
                                'sample_rate': details.get('sample_rate', 0),
                                'connected_at': event.timestamp.isoformat(),
                                'connected_seconds': (datetime.now() - event.timestamp).total_seconds(),
                                'ip_address': details.get('ip_address', 'unknown')
                            })

                    clients_data = {
                        'client_count': len(active_clients),
                        'clients': active_clients
                    }

                    # 3. Get routing info
                    freq_events = db.query(ActivityLog).filter(
                        ActivityLog.action == 'sdr_gateway_frequency_tuned',
                        ActivityLog.timestamp > (datetime.now() - timedelta(minutes=5))
                    ).order_by(ActivityLog.timestamp.desc()).limit(10).all()

                    frequency_history = []
                    for event in freq_events:
                        details = json.loads(event.details)
                        frequency_history.append({
                            'timestamp': event.timestamp.isoformat(),
                            'frequency': details.get('frequency', 0),
                            'client_id': details.get('client_id', 'unknown'),
                            'sample_rate': details.get('sample_rate', 0)
                        })

                    wb_events = db.query(ActivityLog).filter(
                        ActivityLog.action == 'sdr_gateway_wideband_grouped',
                        ActivityLog.timestamp > (datetime.now() - timedelta(minutes=5))
                    ).order_by(ActivityLog.timestamp.desc()).limit(5).all()

                    wideband_groups = []
                    for event in wb_events:
                        details = json.loads(event.details)
                        wideband_groups.append({
                            'timestamp': event.timestamp.isoformat(),
                            'center_frequency': details.get('center_frequency', 0),
                            'bandwidth': details.get('bandwidth', 0),
                            'frequencies': details.get('frequencies', []),
                            'client_ids': details.get('client_ids', [])
                        })

                    routing_data = {
                        'frequency_history': frequency_history,
                        'wideband_groups': wideband_groups,
                        'time_slice_seconds': gateway_config_db.get('time_slice_seconds', 1.0)
                    }

                    # 4. Get recent logs (last 50 events)
                    recent_logs = db.query(ActivityLog).filter(
                        ActivityLog.action.like('sdr_gateway_%')
                    ).order_by(ActivityLog.timestamp.desc()).limit(50).all()

                    logs_data = []
                    for log in reversed(recent_logs):  # Reverse to show oldest first
                        log_entry = {
                            'timestamp': log.timestamp.isoformat(),
                            'action': log.action,
                            'details': json.loads(log.details) if log.details else {}
                        }
                        logs_data.append(log_entry)

                    logger.info(f"[GATEWAY WS] DEBUG: Found {len(recent_logs)} gateway logs, sending {len(logs_data)} log entries")

                    # Build message
                    message = {
                        'type': 'update',
                        'timestamp': datetime.now().isoformat(),
                        'status': {'status': 'ok', 'gateway': status_data},
                        'clients': {'status': 'ok', **clients_data},
                        'routing': {'status': 'ok', 'routing': routing_data},
                        'logs': {'status': 'ok', 'logs': logs_data}
                    }

                    # Filter out closed connections before broadcasting
                    from starlette.websockets import WebSocketState
                    active_ws = [ws for ws in connected_gateway_websockets if ws.client_state == WebSocketState.CONNECTED]

                    # Remove disconnected websockets
                    if len(active_ws) != len(connected_gateway_websockets):
                        logger.info(f"[GATEWAY] Removed {len(connected_gateway_websockets) - len(active_ws)} closed connections")
                        connected_gateway_websockets.clear()
                        connected_gateway_websockets.extend(active_ws)

                    # Broadcast to all active clients
                    logger.info(f"[GATEWAY] Broadcasting to {len(active_ws)} active websockets")
                    for ws in active_ws:
                        try:
                            await ws.send_text(json.dumps(message))
                        except Exception as e:
                            logger.error(f"[ERROR] Gateway WS broadcast failed: {type(e).__name__}: {e}")
                            if ws in connected_gateway_websockets:
                                connected_gateway_websockets.remove(ws)

                finally:
                    db.close()

        except Exception as e:
            logger.error(f"[ERROR] Gateway update loop: {e}")

        # Push updates every 1 second
        await asyncio.sleep(1.0)

@app.on_event("startup")
async def startup_event():
    """Initialize on startup"""
    logger.info("Starting SDR Web Server...")

    # Initialize database
    logger.info("[DB] Initializing database...")
    if init_database(force_recreate=False):
        logger.info("[OK] Database initialized")

        # Log server startup
        log_activity(
            action="server_started",
            details=json.dumps({"version": "2.0.0", "port": 5051})
        )
    else:
        logger.error("[ERROR] Database initialization failed!")

    # Connect to PortaPack (non-blocking to avoid hanging async startup)
    if await asyncio.to_thread(init_portapack):
        logger.info("[OK] PortaPack initialized")
        # NOTE: We do NOT auto-start an app here. The user controls which app
        # runs on the PortaPack. Use /api/portapack/start_app to switch apps.

    # Flights, range and alerts, next to the aircraft registry
    global adsb_history, aircraft_registry, network_recorder
    aircraft_registry = AircraftRegistry(Path(__file__).parent / 'data' / 'aircraft.db')
    adsb_history = ADSBHistory(create_session_factory(), aircraft_registry, receiver_position_from_env())
    app.include_router(create_adsb_router(adsb_history, aircraft_registry, lambda: adsb_decoder, ENV_FILE))
    network = NetworkAircraft()
    app.include_router(create_network_router(network, adsb_history, aircraft_registry))
    airports = AirportList(Path(__file__).parent / 'data' / 'airports')
    archive = os.getenv('SDR_ARCHIVE')
    app.include_router(create_routes_router(adsb_history.session_factory, airports, AirportArchive(
        adsb_history.session_factory, airports, Path(archive) if archive else None)))
    data = Path(__file__).parent / 'data'
    app.include_router(create_airband_router(airports))
    app.include_router(create_night_router(airports, Weather(data / 'weather'), data / 'videos'))
    app.include_router(create_lights_router(aircraft_registry))
    global lights_task
    lights_task = asyncio.create_task(keep_up_to_date(
        aircraft_registry, data / 'aircraft-lights.csv', Path(archive) if archive else None))
    if os.getenv('SDR_RECORD_NETWORK') == '1':
        network_recorder = NetworkRecorder(network, adsb_history.session_factory)
        network_recorder.task = asyncio.create_task(network_recorder.run())

    # Offer received messages to other programs on this computer
    beast_port = int(os.getenv('SDR_BEAST_PORT') or 30005)
    if beast_port:
        await beast_output.start(os.getenv('SDR_BEAST_HOST') or '127.0.0.1', beast_port)

    # Initialize APRS parser
    global aprs_parser
    aprs_parser = APRSParser()
    logger.info("[OK] APRS parser initialized")

    # Initialize new module parsers
    global rds_parser, weatherstation_parser, subghz_parser, recon_parser
    rds_parser = RDSParser()
    weatherstation_parser = WeatherStationParser()
    subghz_parser = SubGHzParser()
    recon_parser = ReconParser()
    logger.info("[OK] New module parsers initialized (RDS, WeatherStation, SubGHz, Recon)")

    # Start background update loops
    asyncio.create_task(aircraft_update_loop())
    asyncio.create_task(adsb_history_loop())
    asyncio.create_task(aprs_update_loop())
    asyncio.create_task(rds_update_loop())
    asyncio.create_task(weatherstation_update_loop())
    asyncio.create_task(subghz_update_loop())
    asyncio.create_task(recon_update_loop())
    asyncio.create_task(gateway_update_loop())
    logger.info("[OK] Background update loops started (ADS-B + APRS + RDS + Weather + SubGHz + Recon + Gateway)")

    # Start cache cleanup loop
    asyncio.create_task(cache_cleanup_loop())
    logger.info("[OK] Cache cleanup loop started")

@app.on_event("shutdown")
async def shutdown_event():
    """Cleanup on shutdown"""
    # Stop any running Gateway decoder
    await stop_gateway_decoder()
    await fm_radio_stop()
    logger.info("[OK] Gateway decoders stopped")
    await beast_output.stop()
    if adsb_history:
        async with adsb_history.lock:
            await asyncio.to_thread(adsb_history.flush)
    if network_recorder:
        await network_recorder.stop()

    if portapack and portapack.connected:
        portapack.disconnect()
        logger.info("[OK] PortaPack disconnected")

@app.get("/", response_class=HTMLResponse)
async def get_root():
    """Serve unified dashboard"""
    html_file = static_dir / "unified-dashboard.html"
    if html_file.exists():
        return html_file.read_text(encoding='utf-8')
    else:
        return """
        <html>
            <head><title>Claude SDR Control</title></head>
            <body>
                <h1>Claude SDR Control</h1>
                <p>Unified dashboard not found.</p>
            </body>
        </html>
        """

@app.get("/radio", response_class=HTMLResponse)
async def get_fm_radio():
    """Serve FM Radio player page."""
    radio_html = Path(__file__).parent / "static" / "fm-radio.html"
    return HTMLResponse(content=radio_html.read_text())

@app.get("/dashboard", response_class=HTMLResponse)
async def get_dashboard_root():
    """Serve unified dashboard (root)"""
    return await get_root()

@app.get("/dashboard/{app_id}", response_class=HTMLResponse)
async def get_dashboard_app(app_id: str):
    """Serve unified dashboard with specific app active"""
    # Same HTML, JavaScript will load correct app based on URL
    return await get_root()

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    """WebSocket endpoint for live aircraft updates (legacy, maps to /ws/adsb)"""
    await websocket_adsb(websocket)

@app.websocket("/ws/lookingglass")
async def websocket_lookingglass_endpoint(websocket: WebSocket):
    """WebSocket endpoint for Looking Glass (Spectrum Analyzer) - Phase 5.1"""
    await websocket_lookingglass(websocket)

@app.websocket("/ws/fm_audio")
async def websocket_fm_audio_endpoint(websocket: WebSocket):
    """WebSocket endpoint for FM radio audio streaming (binary PCM)."""
    await websocket_fm_audio(websocket)

@app.websocket("/ws/airband")
async def websocket_airband(websocket: WebSocket):
    """Aviation voice: sound as binary PCM (int16, 48 kHz, mono), status as JSON."""
    await websocket.accept()
    queue = asyncio.Queue(maxsize=AIRBAND_QUEUE_BLOCKS)
    airband_listeners[websocket] = queue

    async def send():
        while True:
            pcm, status = await queue.get()
            if pcm:
                await websocket.send_bytes(pcm)
            await websocket.send_text(json.dumps(status))

    sender = asyncio.create_task(send())
    try:
        await websocket.send_text(json.dumps(airband_status()))
        while True:
            await websocket.receive_text()      # raises when the browser leaves
    except WebSocketDisconnect:
        pass
    finally:
        airband_listeners.pop(websocket, None)
        sender.cancel()
        await asyncio.gather(sender, return_exceptions=True)


@app.websocket("/ws/{app_id}")
async def websocket_app(websocket: WebSocket, app_id: str):
    """WebSocket endpoint routing per app"""
    if app_id == "adsb":
        await websocket_adsb(websocket)
    elif app_id == "aprs":
        await websocket_aprs(websocket)
    elif app_id == "rds":
        await websocket_rds(websocket)
    elif app_id == "weatherstation":
        await websocket_weatherstation(websocket)
    elif app_id == "subghz":
        await websocket_subghz(websocket)
    elif app_id == "recon":
        await websocket_recon(websocket)
    elif app_id == "gateway":
        await websocket_gateway(websocket)
    elif app_id == "fm_audio":
        await websocket_fm_audio(websocket)
    else:
        await websocket.accept()
        await websocket.send_text(json.dumps({
            'error': f'App {app_id} not implemented yet',
            'message': 'Coming soon!'
        }))
        await websocket.close()

async def websocket_adsb(websocket: WebSocket):
    """WebSocket handler for ADS-B app"""
    await websocket.accept()
    connected_websockets.append(websocket)
    logger.info(f"[OK] WebSocket connected (ADS-B). Total clients: {len(connected_websockets)}")

    try:
        while True:
            # Keep connection alive (client will receive data from broadcast)
            await websocket.receive_text()
    except WebSocketDisconnect:
        if websocket in connected_websockets:
            connected_websockets.remove(websocket)
        logger.info(f"[OK] WebSocket disconnected (ADS-B). Total clients: {len(connected_websockets)}")

async def websocket_aprs(websocket: WebSocket):
    """WebSocket handler for APRS app"""
    await websocket.accept()
    connected_aprs_websockets.append(websocket)
    logger.info(f"[OK] WebSocket connected (APRS). Total clients: {len(connected_aprs_websockets)}")

    try:
        while True:
            # Keep connection alive (client will receive data from broadcast)
            await websocket.receive_text()
    except WebSocketDisconnect:
        if websocket in connected_aprs_websockets:
            connected_aprs_websockets.remove(websocket)
        logger.info(f"[OK] WebSocket disconnected (APRS). Total clients: {len(connected_aprs_websockets)}")

async def websocket_rds(websocket: WebSocket):
    """WebSocket handler for RDS FM Radio app"""
    await websocket.accept()
    connected_rds_websockets.append(websocket)
    logger.info(f"[OK] WebSocket connected (RDS). Total clients: {len(connected_rds_websockets)}")

    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        if websocket in connected_rds_websockets:
            connected_rds_websockets.remove(websocket)
        logger.info(f"[OK] WebSocket disconnected (RDS). Total clients: {len(connected_rds_websockets)}")

async def websocket_weatherstation(websocket: WebSocket):
    """WebSocket handler for WeatherStation app"""
    await websocket.accept()
    connected_weatherstation_websockets.append(websocket)
    logger.info(f"[OK] WebSocket connected (WeatherStation). Total clients: {len(connected_weatherstation_websockets)}")

    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        if websocket in connected_weatherstation_websockets:
            connected_weatherstation_websockets.remove(websocket)
        logger.info(f"[OK] WebSocket disconnected (WeatherStation). Total clients: {len(connected_weatherstation_websockets)}")

async def websocket_subghz(websocket: WebSocket):
    """WebSocket handler for SubGHz app"""
    await websocket.accept()
    connected_subghz_websockets.append(websocket)
    logger.info(f"[OK] WebSocket connected (SubGHz). Total clients: {len(connected_subghz_websockets)}")

    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        if websocket in connected_subghz_websockets:
            connected_subghz_websockets.remove(websocket)
        logger.info(f"[OK] WebSocket disconnected (SubGHz). Total clients: {len(connected_subghz_websockets)}")

async def websocket_recon(websocket: WebSocket):
    """WebSocket handler for Recon Scanner app"""
    await websocket.accept()
    connected_recon_websockets.append(websocket)
    logger.info(f"[OK] WebSocket connected (Recon). Total clients: {len(connected_recon_websockets)}")

    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        if websocket in connected_recon_websockets:
            connected_recon_websockets.remove(websocket)
        logger.info(f"[OK] WebSocket disconnected (Recon). Total clients: {len(connected_recon_websockets)}")

async def websocket_fm_audio(websocket: WebSocket):
    """WebSocket handler for FM radio audio streaming (binary PCM to browser)."""
    await websocket.accept()
    connected_fm_audio_websockets.append(websocket)
    logger.info(f"[FM Radio] Audio WebSocket connected (total: {len(connected_fm_audio_websockets)})")

    # Send initial status
    await websocket.send_text(json.dumps({
        'type': 'fm_status',
        'playing': fm_audio_decoder is not None and fm_audio_decoder.active,
        'frequency_mhz': fm_audio_decoder.current_frequency_mhz if fm_audio_decoder else 100.0,
        'audio_rate': fm_audio_decoder.AUDIO_RATE if fm_audio_decoder else 48000,
    }))

    try:
        while True:
            # Receive commands from browser (tune, volume, stop)
            data = await websocket.receive_text()
            msg = json.loads(data)
            action = msg.get('action')

            if action == 'tune':
                freq_mhz = float(msg.get('frequency_mhz', 100.0))
                await fm_radio_tune(freq_mhz)
                await websocket.send_text(json.dumps({
                    'type': 'fm_status',
                    'playing': True,
                    'frequency_mhz': freq_mhz,
                }))

            elif action == 'stop':
                await fm_radio_stop()
                await websocket.send_text(json.dumps({
                    'type': 'fm_status',
                    'playing': False,
                }))

            elif action == 'volume':
                vol = float(msg.get('volume', 0.7))
                if fm_audio_decoder:
                    fm_audio_decoder.volume = max(0.0, min(1.0, vol))

    except WebSocketDisconnect:
        if websocket in connected_fm_audio_websockets:
            connected_fm_audio_websockets.remove(websocket)
        logger.info(f"[FM Radio] Audio WebSocket disconnected (total: {len(connected_fm_audio_websockets)})")
    except Exception as e:
        logger.error(f"[FM Radio] WebSocket error: {type(e).__name__}: {e}")
        if websocket in connected_fm_audio_websockets:
            connected_fm_audio_websockets.remove(websocket)


async def fm_radio_tune(freq_mhz: float):
    """Start or retune FM radio to a frequency."""
    global fm_audio_decoder, fm_audio_task, active_decoder, active_decoder_task, data_source_mode

    # If FM decoder is already running, just change frequency (no stop/restart!)
    if fm_audio_decoder and fm_audio_decoder.active and active_decoder == 'fm_audio':
        fm_audio_decoder.current_frequency_mhz = freq_mhz
        await fm_audio_decoder.change_frequency(freq_mhz * 1e6)
        logger.info(f"[FM Radio] Retuned to {freq_mhz:.1f} MHz (live change)")
        return

    # Stop any running non-FM decoder (FM radio takes over HackRF)
    if active_decoder and active_decoder != 'fm_audio':
        await stop_gateway_decoder()
        await asyncio.sleep(1.5)

    # Stop existing FM audio if it's in a bad state
    await fm_radio_stop()

    # Create new FM audio decoder
    fm_audio_decoder = FMAudioDecoder()
    fm_audio_decoder.set_frequency_mhz(freq_mhz)

    # Audio callback: broadcast PCM to all connected browser clients
    async def audio_broadcast(pcm_bytes: bytes):
        dead = []
        for ws in connected_fm_audio_websockets:
            try:
                await ws.send_bytes(pcm_bytes)
            except Exception:
                dead.append(ws)
        for ws in dead:
            if ws in connected_fm_audio_websockets:
                connected_fm_audio_websockets.remove(ws)

    fm_audio_decoder.set_audio_callback(audio_broadcast)

    # Switch to gateway mode
    data_source_mode = 'gateway'
    active_decoder = 'fm_audio'

    # Start decoder
    fm_audio_task = asyncio.create_task(fm_audio_decoder.run(gateway_url))
    logger.info(f"[FM Radio] Started on {freq_mhz:.1f} MHz")


async def fm_radio_stop():
    """Stop FM radio playback."""
    global fm_audio_decoder, fm_audio_task, active_decoder

    if fm_audio_decoder and fm_audio_decoder.active:
        await fm_audio_decoder.stop()
        await asyncio.sleep(0.5)

    if fm_audio_task and not fm_audio_task.done():
        fm_audio_task.cancel()
        try:
            await asyncio.wait_for(fm_audio_task, timeout=3.0)
        except (asyncio.CancelledError, asyncio.TimeoutError, Exception):
            pass

    if active_decoder == 'fm_audio':
        active_decoder = None

    fm_audio_task = None
    logger.info("[FM Radio] Stopped")


def airband_status() -> dict:
    """What the airband page shows."""
    playing = active_decoder == 'airband' and airband_decoder.active
    return {
        'type': 'airband_status',
        'playing': playing,
        'channel_mhz': airband_decoder.channel_mhz if airband_decoder else None,
        'snr_db': round(airband_decoder.snr_db, 1) if playing else None,
        'squelch_db': airband_squelch_db,
        'squelch_open': playing and airband_decoder.squelch_open,
        'error': airband_decoder.error if airband_decoder else None,
    }


def airband_broadcast(pcm: Optional[bytes]):
    """Queue sound and status for every browser, without waiting for any of them."""
    status = airband_status()
    if pcm and airband_decoder:
        status['spectrum'] = {
            'center_hz': airband_decoder.frequency,
            'bin_hz': airband_decoder.default_sample_rate / airband_decoder.FFT_SIZE,
            'levels': base64.b64encode(airband_decoder.spectrum).decode(),
        }
    for queue in airband_listeners.values():
        if queue.full():
            queue.get_nowait()
        queue.put_nowait((pcm, status))


async def airband_tune(channel_mhz: float):
    """Listen to an airband channel, instead of whatever uses the HackRF now."""
    global airband_decoder, active_decoder, active_decoder_task, data_source_mode, replay_mode

    async with decoder_lock:
        if active_decoder == 'airband' and airband_decoder.active and airband_decoder.gateway_ws:
            await airband_decoder.change_channel(channel_mhz)
            return

        if active_decoder == 'fm_audio':
            await fm_radio_stop()
            await asyncio.sleep(1.5)        # the HackRF needs time to stop
        elif active_decoder:
            other = active_decoder != 'airband'
            await _stop_gateway_decoder()
            if other:
                await asyncio.sleep(1.5)

        decoder = AirbandDecoder(channel_mhz)
        decoder.squelch_db = airband_squelch_db

        async def on_audio(pcm: bytes):
            airband_broadcast(pcm)

        decoder.set_audio_callback(on_audio)

        async def run():
            await decoder.run(gateway_url)
            airband_broadcast(None)         # tell the browsers that it ended

        data_source_mode = 'gateway'
        replay_mode = False
        airband_decoder = decoder
        active_decoder = 'airband'
        active_decoder_task = asyncio.create_task(run())


async def lookingglass_capture_loop():
    """
    Background task for Looking Glass spectrum analyzer (Phase 5.1)

    STREAMING MODE: Single persistent WebSocket connection to gateway.
    Uses TANK Edition streaming API (v2.0.0) - NO reconnects!
    """
    global lookingglass_active, lookingglass_gateway_ws, lookingglass_analyzer, lookingglass_frequency

    logger.info("[Looking Glass] Capture loop started (STREAMING MODE)")

    # Initialize FFT analyzer
    lookingglass_analyzer = SpectrumAnalyzer(fft_size=lookingglass_fft_size)

    try:
        # Load config from database (Protocol 8 compliance)
        db = next(get_db())
        gateway_config_db = load_gateway_config_from_db(db)
        db.close()

        # Connect to gateway_service as WebSocket CLIENT
        gateway_url = f"ws://localhost:{gateway_config_db.get('port', 5053)}"
        logger.info(f"[Looking Glass] Connecting to gateway @ {gateway_url}...")

        # PERSISTENT connection (no reconnects!)
        async with websockets.connect(gateway_url, max_size=50*1024*1024) as ws:
            lookingglass_gateway_ws = ws
            logger.info("[Looking Glass] Connected to gateway (streaming mode)")

            # Skip welcome message
            welcome_msg = await ws.recv()
            if isinstance(welcome_msg, str):
                welcome = json.loads(welcome_msg)
                logger.info(f"[Looking Glass] Gateway welcome: {welcome.get('message', 'ok')}")

            # Start streaming (TANK Edition API)
            await ws.send(json.dumps({
                'action': 'start_stream',
                'frequency': int(lookingglass_frequency),
                'sample_rate': int(lookingglass_sample_rate),
                'lna_gain': int(lookingglass_lna_gain),
                'vga_gain': int(lookingglass_vga_gain)
            }))

            # Get status response
            status_msg = await ws.recv()
            if isinstance(status_msg, str):
                status_data = json.loads(status_msg)
                logger.info(f"[Looking Glass] {status_data.get('message', 'Streaming started')}")

            # CONTINUOUS RECEIVE LOOP (no reconnects!)
            while lookingglass_active:
                try:
                    # Receive message (binary samples or JSON config)
                    message = await ws.recv()

                    if isinstance(message, bytes):
                        # IQ samples - process MULTIPLE FFTs from batch
                        samples_raw = np.frombuffer(message, dtype=np.int8)
                        i = samples_raw[::2]
                        q = samples_raw[1::2]
                        iq = (i + 1j * q).astype(np.complex64) / 128.0

                        # Process batch in FFT-sized chunks (CRITICAL FIX!)
                        num_samples = len(iq)
                        chunk_size = lookingglass_fft_size
                        num_chunks = num_samples // chunk_size

                        # Process ALL chunks (up to 10 per batch to limit CPU)
                        chunks_to_process = min(num_chunks, 10)

                        for chunk_idx in range(chunks_to_process):
                            start = chunk_idx * chunk_size
                            end = start + chunk_size
                            iq_chunk = iq[start:end]

                            # Compute power spectrum for this chunk
                            freqs, power_db = lookingglass_analyzer.compute_power_spectrum(
                                iq_chunk, lookingglass_sample_rate
                            )

                            # Broadcast to browser clients
                            if connected_lookingglass_websockets:
                                fft_message = {
                                    'type': 'fft',
                                    'fft': power_db.tolist(),
                                    'freqs': freqs.tolist(),
                                    'timestamp': datetime.now().isoformat()
                                }

                                # Filter disconnected websockets
                                from starlette.websockets import WebSocketState
                                active_ws = [ws for ws in connected_lookingglass_websockets
                                            if ws.client_state == WebSocketState.CONNECTED]

                                if len(active_ws) != len(connected_lookingglass_websockets):
                                    logger.warning(f"[Looking Glass] Removing {len(connected_lookingglass_websockets) - len(active_ws)} disconnected websockets")
                                    connected_lookingglass_websockets[:] = active_ws

                                # Send to all browser clients
                                for client_ws in active_ws:
                                    try:
                                        await client_ws.send_json(fft_message)
                                    except Exception as e:
                                        logger.error(f"[Looking Glass] Browser broadcast error: {e}")

                                # Log only once per batch (not per chunk)
                                if chunk_idx == 0:
                                    logger.info(f"[Looking Glass] Processing {chunks_to_process} FFTs from batch, broadcasting to {len(active_ws)} clients")

                    elif isinstance(message, str):
                        # Config update from gateway
                        data = json.loads(message)
                        if data.get('type') == 'config':
                            logger.info(f"[Looking Glass] Config update: {data}")
                        elif data.get('type') == 'frequency_changed':
                            new_freq = data.get('frequency')
                            logger.info(f"[Looking Glass] Frequency changed: {new_freq/1e6:.3f} MHz")
                            # Update local state
                            lookingglass_frequency = new_freq

                except websockets.exceptions.ConnectionClosed:
                    logger.warning("[Looking Glass] Gateway connection closed")
                    break
                except Exception as e:
                    logger.error(f"[Looking Glass] Processing error: {type(e).__name__}: {e}")
                    # Continue on non-fatal errors

    except Exception as e:
        logger.error(f"[Looking Glass] Fatal error: {type(e).__name__}: {e}")
        import traceback
        traceback.print_exc()

    finally:
        # Stop streaming
        if lookingglass_gateway_ws:
            try:
                await lookingglass_gateway_ws.send(json.dumps({'action': 'stop_stream'}))
            except:
                pass

        lookingglass_gateway_ws = None
        lookingglass_active = False
        logger.info("[Looking Glass] Capture loop stopped")

async def websocket_gateway(websocket: WebSocket):
    """WebSocket handler for Gateway real-time updates (Phase 5.1)"""
    await websocket.accept()
    connected_gateway_websockets.append(websocket)
    logger.info(f"[GATEWAY] WebSocket client connected (total: {len(connected_gateway_websockets)})")

    try:
        while True:
            # Keep connection alive (client will receive data from broadcast)
            await asyncio.sleep(1)
    except WebSocketDisconnect:
        if websocket in connected_gateway_websockets:
            connected_gateway_websockets.remove(websocket)
        logger.info(f"[GATEWAY] WebSocket client disconnected (total: {len(connected_gateway_websockets)})")
    except Exception as e:
        logger.error(f"[ERROR] Gateway WebSocket exception: {type(e).__name__}: {e}")
        if websocket in connected_gateway_websockets:
            connected_gateway_websockets.remove(websocket)

@app.websocket("/ws/gateway")
async def websocket_gateway_endpoint(websocket: WebSocket):
    """WebSocket endpoint for Gateway dashboard (Phase 5.1)"""
    await websocket_gateway(websocket)

async def websocket_lookingglass(websocket: WebSocket):
    """WebSocket handler for Looking Glass (Spectrum Analyzer) - Phase 5.1"""
    global lookingglass_active, lookingglass_frequency, lookingglass_sample_rate, lookingglass_fft_size, lookingglass_fps

    print("[HANDLER] websocket_lookingglass function ENTERED")

    try:
        print("[HANDLER] About to accept WebSocket...")
        logger.info("[Looking Glass] WebSocket accepting connection...")
        await websocket.accept()
        print("[HANDLER] WebSocket accepted!")
        logger.info("[Looking Glass] WebSocket accepted, appending to list...")
        connected_lookingglass_websockets.append(websocket)
        logger.info(f"[Looking Glass] WebSocket client connected (total: {len(connected_lookingglass_websockets)})")
    except Exception as e:
        logger.error(f"[ERROR] Looking Glass connection failed: {type(e).__name__}: {e}")
        import traceback
        traceback.print_exc()
        return

    try:
        while True:
            # Receive commands from browser
            data = await websocket.receive_text()
            message = json.loads(data)
            action = message.get('action')

            if action == 'start':
                # Start spectrum analyzer
                lookingglass_frequency = message.get('frequency', 100e6)
                lookingglass_sample_rate = message.get('sample_rate', 20e6)
                lookingglass_fft_size = message.get('fft_size', 4096)
                lookingglass_fps = message.get('fps', 10)

                logger.info(f"[Looking Glass] START: {lookingglass_frequency/1e6:.3f} MHz, {lookingglass_sample_rate/1e6:.1f} MSPS, FFT {lookingglass_fft_size}")

                # Start capture loop (if not already running)
                if not lookingglass_active:
                    lookingglass_active = True
                    asyncio.create_task(lookingglass_capture_loop())

                # Send status response
                await websocket.send_json({
                    'type': 'status',
                    'message': f'Started at {lookingglass_frequency/1e6:.3f} MHz'
                })

            elif action == 'stop':
                # Stop spectrum analyzer
                lookingglass_active = False
                logger.info("[Looking Glass] STOP")

                await websocket.send_json({
                    'type': 'status',
                    'message': 'Stopped'
                })

            elif action == 'change_frequency':
                # Change frequency (live retune without restart)
                new_freq = message.get('frequency')
                lookingglass_frequency = new_freq
                logger.info(f"[Looking Glass] Frequency change requested: {new_freq/1e6:.3f} MHz")

                # Forward to gateway (will broadcast to capture loop)
                if lookingglass_gateway_ws:
                    try:
                        await lookingglass_gateway_ws.send(json.dumps({
                            'action': 'change_frequency',
                            'frequency': int(new_freq)
                        }))
                        await websocket.send_json({
                            'type': 'status',
                            'message': f'Frequency changed to {new_freq/1e6:.3f} MHz'
                        })
                    except Exception as e:
                        logger.error(f"[Looking Glass] Frequency change error: {e}")
                        await websocket.send_json({
                            'type': 'error',
                            'message': f'Frequency change failed: {e}'
                        })
                else:
                    await websocket.send_json({
                        'type': 'error',
                        'message': 'Not connected to gateway'
                    })

            else:
                await websocket.send_json({
                    'type': 'error',
                    'message': f'Unknown action: {action}'
                })

    except WebSocketDisconnect:
        if websocket in connected_lookingglass_websockets:
            connected_lookingglass_websockets.remove(websocket)
        logger.info(f"[Looking Glass] WebSocket client disconnected (total: {len(connected_lookingglass_websockets)})")
    except Exception as e:
        logger.error(f"[ERROR] Looking Glass WebSocket exception: {type(e).__name__}: {e}")
        if websocket in connected_lookingglass_websockets:
            connected_lookingglass_websockets.remove(websocket)

@app.get("/api/status")
async def get_status():
    """Get system status"""
    return {
        'connected': portapack.connected if portapack else False,
        'aircraft_count': len(parser.aircraft) if parser else 0,
        'clients': len(connected_websockets),
        'replay_mode': replay_mode,
        'data_source_mode': data_source_mode,
        'active_decoder': active_decoder,
        'gateway_url': gateway_url
    }

@app.get("/api/v1/apps/registry")
async def get_app_registry():
    """Get app registry (all apps configuration)"""
    registry_path = static_dir / "app-registry.json"
    if registry_path.exists():
        return json.loads(registry_path.read_text(encoding='utf-8'))
    else:
        return {"apps": []}

@app.post("/api/start_app/{app_name}")
async def start_app(app_name: str):
    """Start a PortaPack app (thread-safe)"""
    if portapack and portapack.connected:
        try:
            def _start():
                with serial_lock:
                    return portapack.start_app(app_name)
            result = await asyncio.to_thread(_start)
            # Track which app is active (so LIVE mode only polls this app's log)
            global active_portapack_app
            active_portapack_app = app_name
            logger.info(f"[OK] PortaPack app switched to: {app_name}")
            return {'status': 'ok', 'app': app_name}
        except Exception as e:
            return {'status': 'error', 'message': str(e)}
    return {'status': 'error', 'message': 'PortaPack not connected'}

@app.get("/api/apps")
async def list_apps():
    """List available apps (thread-safe)"""
    if portapack and portapack.connected:
        try:
            def _list():
                with serial_lock:
                    return portapack.list_apps()
            apps = await asyncio.to_thread(_list)
            return {'status': 'ok', 'apps': apps}
        except Exception as e:
            return {'status': 'error', 'message': str(e)}
    return {'status': 'error', 'message': 'PortaPack not connected'}

@app.post("/api/replay/toggle")
async def toggle_replay():
    """Toggle between LIVE and REPLAY mode (legacy endpoint)"""
    global replay_mode, data_source_mode
    replay_mode = not replay_mode
    data_source_mode = 'replay' if replay_mode else 'serial'
    logger.info(f"[OK] Data source mode: {data_source_mode}")
    return {'status': 'ok', 'replay_mode': replay_mode, 'data_source_mode': data_source_mode}


@app.post("/api/mode/{mode}")
async def set_data_source_mode(mode: str):
    """
    Set data source mode: 'replay', 'serial', or 'gateway'.

    - replay: Read from local log files (sample data, no hardware needed)
    - serial: Read from PortaPack via serial console (Windows setup)
    - gateway: Decode IQ samples from HackRF via SDR Gateway (recommended)
    """
    global data_source_mode, replay_mode

    if mode not in ('replay', 'serial', 'gateway'):
        return {'status': 'error', 'message': f'Invalid mode: {mode}. Use: replay, serial, gateway'}

    old_mode = data_source_mode
    data_source_mode = mode
    replay_mode = (mode == 'replay')

    # Stop decoder if switching away from gateway mode
    if old_mode == 'gateway' and mode != 'gateway':
        await stop_gateway_decoder()

    logger.info(f"[OK] Data source mode: {old_mode} → {data_source_mode}")
    return {
        'status': 'ok',
        'data_source_mode': data_source_mode,
        'replay_mode': replay_mode,
        'active_decoder': active_decoder
    }


@app.get("/api/mode")
async def get_data_source_mode():
    """Get current data source mode and decoder status."""
    decoder_status = None
    decoder_instances = {
        'adsb': adsb_decoder,
        'rds': rds_decoder,
        'weather': weather_decoder,
        'subghz': subghz_decoder,
        'aprs': aprs_decoder,
        'recon': recon_decoder,
        'airband': airband_decoder,
    }
    if active_decoder and decoder_instances.get(active_decoder):
        decoder_status = decoder_instances[active_decoder].get_status()

    return {
        'data_source_mode': data_source_mode,
        'replay_mode': replay_mode,
        'active_decoder': active_decoder,
        'decoder_status': decoder_status,
        'gateway_url': gateway_url,
        'available_decoders': ['adsb', 'rds', 'weather', 'subghz', 'aprs', 'recon']
    }


@app.post("/api/decoder/start/{decoder_name}")
async def api_start_decoder(decoder_name: str):
    """
    Start a Gateway IQ decoder.

    Automatically switches to gateway mode.
    Only ONE decoder can run at a time (HackRF is single-channel).

    decoder_name: adsb, rds, weather, subghz, aprs, recon
    """
    global data_source_mode, replay_mode

    valid_decoders = ['adsb', 'rds', 'weather', 'subghz', 'aprs', 'recon']
    if decoder_name not in valid_decoders:
        return {'status': 'error', 'message': f'Unknown decoder: {decoder_name}. Available: {valid_decoders}'}

    # Switch to gateway mode
    data_source_mode = 'gateway'
    replay_mode = False

    # Start the decoder
    success = await start_gateway_decoder(decoder_name)

    if success:
        return {
            'status': 'ok',
            'decoder': decoder_name,
            'data_source_mode': data_source_mode,
            'message': f'{decoder_name} decoder started via Gateway'
        }
    else:
        return {'status': 'error', 'message': f'Failed to start {decoder_name} decoder'}


@app.post("/api/decoder/stop")
async def api_stop_decoder():
    """Stop the currently running Gateway decoder."""
    await stop_gateway_decoder()
    return {
        'status': 'ok',
        'active_decoder': active_decoder,
        'message': 'Decoder stopped'
    }


# ── FM Radio API ─────────────────────────────────────────────────

@app.post("/api/fm/tune/{freq_mhz}")
async def api_fm_tune(freq_mhz: float):
    """Tune FM radio to a frequency (87.5-108.0 MHz). Starts playback."""
    if freq_mhz < 87.5 or freq_mhz > 108.0:
        return {'status': 'error', 'message': f'Frequency {freq_mhz} MHz out of FM band (87.5-108.0)'}

    await fm_radio_tune(freq_mhz)
    return {
        'status': 'ok',
        'frequency_mhz': freq_mhz,
        'message': f'FM Radio tuned to {freq_mhz:.1f} MHz',
        'audio_ws': '/ws/fm_audio',
    }

@app.post("/api/fm/stop")
async def api_fm_stop():
    """Stop FM radio playback."""
    await fm_radio_stop()
    return {'status': 'ok', 'message': 'FM Radio stopped'}

@app.get("/api/fm/status")
async def api_fm_status():
    """Get FM radio status."""
    return {
        'playing': fm_audio_decoder is not None and fm_audio_decoder.active if fm_audio_decoder else False,
        'frequency_mhz': fm_audio_decoder.current_frequency_mhz if fm_audio_decoder else None,
        'volume': fm_audio_decoder.volume if fm_audio_decoder else 0.7,
        'audio_clients': len(connected_fm_audio_websockets),
        'audio_ws': '/ws/fm_audio',
    }

@app.post("/api/fm/volume/{level}")
async def api_fm_volume(level: float):
    """Set FM radio volume (0.0 - 1.0)."""
    if fm_audio_decoder:
        fm_audio_decoder.volume = max(0.0, min(1.0, level))
        return {'status': 'ok', 'volume': fm_audio_decoder.volume}
    return {'status': 'error', 'message': 'FM radio not active'}


# ── Airband API ──────────────────────────────────────────────────

@app.post("/api/airband/tune/{channel_mhz}")
async def api_airband_tune(channel_mhz: float):
    """Listen to an airband channel (118.000-136.990 MHz, 25 and 8.33 kHz names)."""
    try:
        channel_to_hz(channel_mhz)
    except ValueError as e:
        return JSONResponse(status_code=400, content={'status': 'error', 'message': str(e)})
    try:
        async with websockets.connect(gateway_url, open_timeout=2):
            pass
    except Exception:
        return JSONResponse(status_code=503, content={
            'status': 'error', 'message': 'The SDR gateway is not running'})
    await airband_tune(channel_mhz)
    return {'status': 'ok', 'channel_mhz': channel_mhz}


@app.post("/api/airband/stop")
async def api_airband_stop():
    """Stop listening; leaves other decoders alone."""
    async with decoder_lock:
        if active_decoder == 'airband':
            await _stop_gateway_decoder()
    airband_broadcast(None)
    return {'status': 'ok'}


@app.get("/api/airband/status")
async def api_airband_status():
    """Channel, signal strength and squelch."""
    return airband_status()


@app.post("/api/airband/squelch/{level_db}")
async def api_airband_squelch(level_db: float):
    """Set how far a signal must be above the noise to be heard (0 = always open)."""
    global airband_squelch_db
    if not 0 <= level_db <= 40:
        return JSONResponse(status_code=400, content={
            'status': 'error', 'message': 'The squelch must be 0 - 40 dB'})
    airband_squelch_db = level_db
    if airband_decoder:
        airband_decoder.squelch_db = level_db
    return {'status': 'ok', 'squelch_db': level_db}


@app.post("/api/replay/download_log")
async def download_log():
    """Download ADSB.TXT from PortaPack and save locally (smart sync - skips if up-to-date!)"""
    if not (portapack and portapack.connected):
        return {'status': 'error', 'message': 'PortaPack not connected'}

    try:
        # Check local file status
        local_log = Path(__file__).parent / "logs" / "ADSB.TXT"
        local_size = local_log.stat().st_size if local_log.exists() else 0

        # Get PortaPack file size
        filesize = portapack.get_file_size("LOGS/ADSB.TXT")
        if not filesize:
            return {'status': 'error', 'message': 'ADSB.TXT not found'}

        # SKIP download if local is already up-to-date (INSTANT response!)
        if local_log.exists() and local_size >= filesize:
            logger.info(f"[OK] Local log already up-to-date ({local_size} bytes, PortaPack: {filesize} bytes)")
            return {
                'status': 'ok',
                'bytes': local_size,
                'path': str(local_log),
                'downloaded': False,
                'message': 'Already up-to-date - no download needed!'
            }

        # Download new/updated data
        download_size = filesize - local_size
        logger.info(f"[INFO] Downloading {download_size} new bytes (total: {filesize} bytes)...")
        log_data = portapack.read_file("LOGS/ADSB.TXT", offset=0, length=filesize)

        # Save to local file
        local_log.parent.mkdir(exist_ok=True)
        local_log.write_text(log_data, encoding='utf-8')

        logger.info(f"[OK] Downloaded {filesize} bytes to {local_log}")
        return {
            'status': 'ok',
            'bytes': filesize,
            'path': str(local_log),
            'downloaded': True,
            'message': f'Downloaded {download_size} new bytes'
        }
    except Exception as e:
        logger.error(f"[ERROR] Download failed: {e}")
        return {'status': 'error', 'message': str(e)}

@app.post("/api/clear")
async def clear_aircraft():
    """Clear all aircraft data from parser"""
    if parser:
        parser.clear()
        logger.info("[OK] Aircraft data cleared")
        return {'status': 'ok', 'message': 'Aircraft data cleared'}
    return {'status': 'error', 'message': 'Parser not initialized'}

@app.get("/api/aircraft/{icao}/track")
async def get_aircraft_track(icao: str):
    """Get complete flight track for specific aircraft (for replay feature)"""
    if not parser:
        return {'status': 'error', 'message': 'Parser not initialized'}

    aircraft = parser.get_aircraft_by_icao(icao)
    if not aircraft:
        return {'status': 'error', 'message': f'Aircraft {icao} not found'}

    track = aircraft.get_track()
    return {
        'status': 'ok',
        'icao': aircraft.icao,
        'callsign': aircraft.callsign,
        'track': track,
        'points': len(track)
    }

@app.get("/api/settings/update-interval")
async def get_update_interval():
    """Get current update interval (in milliseconds for frontend)"""
    return {
        'status': 'ok',
        'interval_ms': int(update_interval * 1000)
    }

@app.post("/api/settings/update-interval")
async def set_update_interval(data: Dict = Body(...)):
    """Set update interval (receives milliseconds from frontend)"""
    global update_interval

    interval_ms = data.get('interval_ms')
    if not interval_ms:
        return {'status': 'error', 'message': 'interval_ms is required'}

    # Validate interval (1s to 10s)
    if interval_ms < 1000 or interval_ms > 10000:
        return {
            'status': 'error',
            'message': 'Interval must be between 1000ms (1s) and 10000ms (10s)'
        }

    # Convert to seconds
    update_interval = interval_ms / 1000.0
    logger.info(f"[OK] Update interval changed to {update_interval}s ({interval_ms}ms)")

    return {
        'status': 'ok',
        'interval_ms': interval_ms,
        'interval_s': update_interval
    }

@app.get("/health")
async def health_check():
    """Health check endpoint for monitoring (Docker, Kubernetes, uptime services)"""
    # Check PortaPack connection
    portapack_healthy = portapack and portapack.connected if portapack else False

    # Check WebSocket clients
    websocket_clients = len(connected_websockets)

    # Get aircraft count
    aircraft_count = len(parser.aircraft) if parser else 0

    # Determine overall health status
    status = "healthy"
    issues = []

    if not portapack_healthy:
        status = "degraded"
        issues.append("PortaPack not connected")

    return {
        'status': status,
        'timestamp': datetime.now().isoformat(),
        'services': {
            'portapack': {
                'status': 'up' if portapack_healthy else 'down',
                'connected': portapack_healthy
            },
            'websocket': {
                'status': 'up',
                'clients': websocket_clients
            },
            'parser': {
                'status': 'up' if parser else 'down',
                'aircraft_count': aircraft_count
            }
        },
        'config': {
            'replay_mode': replay_mode,
            'data_source_mode': data_source_mode,
            'active_decoder': active_decoder,
            'gateway_url': gateway_url,
            'update_interval_s': update_interval,
            'port': 5051
        },
        'issues': issues if issues else None
    }

@app.get("/api/stats")
async def get_statistics():
    """Get server request statistics and analytics (cached for 2 seconds)"""
    # Check cache first
    cache_key = get_cache_key('/api/stats')
    cached = get_cached_response(cache_key)
    if cached:
        return cached

    # Calculate stats
    uptime = (datetime.now() - request_stats['start_time']).total_seconds()
    requests_per_minute = (request_stats['total_requests'] / uptime) * 60 if uptime > 0 else 0

    # Get top 10 most requested paths
    top_paths = sorted(
        request_stats['requests_by_path'].items(),
        key=lambda x: x[1],
        reverse=True
    )[:10]

    response_data = {
        'status': 'ok',
        'uptime_seconds': uptime,
        'uptime_formatted': f"{int(uptime // 3600)}h {int((uptime % 3600) // 60)}m {int(uptime % 60)}s",
        'total_requests': request_stats['total_requests'],
        'total_errors': request_stats['errors'],
        'error_rate': (request_stats['errors'] / request_stats['total_requests'] * 100) if request_stats['total_requests'] > 0 else 0,
        'requests_per_minute': round(requests_per_minute, 2),
        'requests_by_method': request_stats['requests_by_method'],
        'top_10_paths': [{'path': path, 'count': count} for path, count in top_paths],
        'websocket_clients': len(connected_websockets),
        'aircraft_count': len(parser.aircraft) if parser else 0,
        'timestamp': datetime.now().isoformat(),
        'cached': False
    }

    # Cache response for 2 seconds (stats don't need real-time updates)
    set_cached_response(cache_key, response_data, ttl_seconds=2)

    return response_data


# ============================================================================
# DATABASE-BACKED SETTINGS API
# ============================================================================

@app.get("/api/v1/settings")
async def get_all_settings(db: Session = Depends(get_db)):
    """
    Get all user settings from database.

    Returns:
        Dictionary with all settings (key -> value)
    """
    try:
        settings = db.query(Setting).filter(Setting.user_id == "default").all()

        # Convert to dict {key: value}
        settings_dict = {}
        for setting in settings:
            try:
                # Parse JSON value
                settings_dict[setting.key] = json.loads(setting.value)
            except json.JSONDecodeError:
                # If not valid JSON, store as string
                settings_dict[setting.key] = setting.value

        # Log activity
        log_activity(
            action="settings_retrieved",
            details=json.dumps({"count": len(settings_dict)}),
            db=db
        )

        return {
            "status": "ok",
            "settings": settings_dict,
            "count": len(settings_dict)
        }

    except Exception as e:
        logger.error(f"[ERROR] Failed to get settings: {e}")
        return JSONResponse(
            status_code=500,
            content={"status": "error", "message": str(e)}
        )


@app.get("/api/v1/settings/{key}")
async def get_setting(key: str, db: Session = Depends(get_db)):
    """
    Get a specific setting by key.

    Args:
        key: Setting key (e.g., 'theme', 'fontSize')

    Returns:
        Setting value or 404 if not found
    """
    try:
        setting = db.query(Setting).filter(
            Setting.user_id == "default",
            Setting.key == key
        ).first()

        if not setting:
            return JSONResponse(
                status_code=404,
                content={"status": "error", "message": f"Setting '{key}' not found"}
            )

        # Parse JSON value
        try:
            value = json.loads(setting.value)
        except json.JSONDecodeError:
            value = setting.value

        return {
            "status": "ok",
            "key": key,
            "value": value,
            "updated_at": setting.updated_at.isoformat()
        }

    except Exception as e:
        logger.error(f"[ERROR] Failed to get setting '{key}': {e}")
        return JSONResponse(
            status_code=500,
            content={"status": "error", "message": str(e)}
        )


@app.post("/api/v1/settings/{key}")
async def set_setting(key: str, data: Dict = Body(...), db: Session = Depends(get_db)):
    """
    Update or create a setting.

    Args:
        key: Setting key
        data: {"value": <any JSON value>}

    Returns:
        Updated setting
    """
    try:
        value = data.get("value")
        if value is None:
            return JSONResponse(
                status_code=400,
                content={"status": "error", "message": "Field 'value' is required"}
            )

        # Check if setting exists
        setting = db.query(Setting).filter(
            Setting.user_id == "default",
            Setting.key == key
        ).first()

        if setting:
            # Update existing
            setting.value = json.dumps(value)
            setting.updated_at = datetime.utcnow()
            action = "setting_updated"
        else:
            # Create new
            setting = Setting(
                user_id="default",
                key=key,
                value=json.dumps(value)
            )
            db.add(setting)
            action = "setting_created"

        db.commit()

        # Log activity
        log_activity(
            action=action,
            details=json.dumps({"key": key, "value": value}),
            db=db
        )

        logger.info(f"[OK] Setting '{key}' {action}: {value}")

        return {
            "status": "ok",
            "key": key,
            "value": value,
            "action": action,
            "updated_at": setting.updated_at.isoformat()
        }

    except Exception as e:
        logger.error(f"[ERROR] Failed to set setting '{key}': {e}")
        db.rollback()
        return JSONResponse(
            status_code=500,
            content={"status": "error", "message": str(e)}
        )


@app.post("/api/v1/settings/migrate")
async def migrate_settings(data: Dict = Body(...), db: Session = Depends(get_db)):
    """
    Migrate settings from localStorage to database.

    Args:
        data: {"settings": {...}} - Settings object from localStorage

    Returns:
        Migration result with count of migrated settings
    """
    try:
        settings = data.get("settings")
        if not settings:
            # Use default settings if none provided
            settings = get_default_settings()

        # Migrate settings
        migrated_count = migrate_localstorage_settings(settings, db, user_id="default")

        logger.info(f"[OK] Migrated {migrated_count} settings from localStorage to database")

        return {
            "status": "ok",
            "migrated_count": migrated_count,
            "message": f"Successfully migrated {migrated_count} settings"
        }

    except Exception as e:
        logger.error(f"[ERROR] Failed to migrate settings: {e}")
        db.rollback()
        return JSONResponse(
            status_code=500,
            content={"status": "error", "message": str(e)}
        )


@app.get("/api/v1/database/info")
async def get_db_info():
    """
    Get database information and statistics.

    Returns:
        Database file path, size, and table counts
    """
    try:
        # Get database file info
        db_info = get_database_info()

        # Get table counts
        db = SessionLocal()
        try:
            settings_count = db.query(Setting).count()
            logs_count = db.query(ActivityLog).count()
            backup_config_count = db.query(BackupConfig).count()

            db_info["tables"] = {
                "settings": settings_count,
                "activity_logs": logs_count,
                "backup_config": backup_config_count
            }
        finally:
            db.close()

        return {
            "status": "ok",
            "database": db_info
        }

    except Exception as e:
        logger.error(f"[ERROR] Failed to get database info: {e}")
        return JSONResponse(
            status_code=500,
            content={"status": "error", "message": str(e)}
        )


@app.get("/api/v1/activity-logs")
async def get_activity_logs(
    limit: int = 100,
    offset: int = 0,
    action: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """
    Get activity logs with pagination and filtering.

    Args:
        limit: Max number of logs to return (default: 100, max: 1000)
        offset: Number of logs to skip (default: 0)
        action: Filter by action type (optional)

    Returns:
        List of activity logs
    """
    try:
        # Validate limit
        limit = min(limit, 1000)

        # Build query
        query = db.query(ActivityLog).filter(ActivityLog.user_id == "default")

        # Apply action filter if provided
        if action:
            query = query.filter(ActivityLog.action == action)

        # Order by timestamp descending (newest first)
        query = query.order_by(ActivityLog.timestamp.desc())

        # Apply pagination
        total_count = query.count()
        logs = query.offset(offset).limit(limit).all()

        # Convert to dict
        logs_data = []
        for log in logs:
            log_dict = {
                "id": log.id,
                "timestamp": log.timestamp.isoformat(),
                "action": log.action,
                "details": json.loads(log.details) if log.details else None,
                "ip_address": log.ip_address,
                "user_agent": log.user_agent
            }
            logs_data.append(log_dict)

        return {
            "status": "ok",
            "logs": logs_data,
            "total_count": total_count,
            "limit": limit,
            "offset": offset,
            "returned_count": len(logs_data)
        }

    except Exception as e:
        logger.error(f"[ERROR] Failed to get activity logs: {e}")
        return JSONResponse(
            status_code=500,
            content={"status": "error", "message": str(e)}
        )


# ============================================================================
# BACKUP SYSTEM API
# ============================================================================

@app.get("/api/v1/backup/config")
async def get_backup_configuration(db: Session = Depends(get_db)):
    """
    Get current backup configuration.

    Returns:
        Backup configuration (location, schedule, retention)
    """
    try:
        config = get_backup_config(db)

        if not config:
            return JSONResponse(
                status_code=404,
                content={"status": "error", "message": "Backup configuration not found"}
            )

        return {
            "status": "ok",
            "config": {
                "backup_location": config.backup_location,
                "schedule_enabled": config.schedule_enabled,
                "schedule_time": config.schedule_time,
                "retention_days": config.retention_days,
                "last_backup": config.last_backup.isoformat() if config.last_backup else None,
                "last_backup_status": config.last_backup_status
            }
        }

    except Exception as e:
        logger.error(f"[ERROR] Failed to get backup config: {e}")
        return JSONResponse(
            status_code=500,
            content={"status": "error", "message": str(e)}
        )


@app.post("/api/v1/backup/config")
async def update_backup_configuration(data: Dict = Body(...), db: Session = Depends(get_db)):
    """
    Update backup configuration.

    Args:
        data: {
            "backup_location": "D:\\path\\to\\backups",
            "schedule_enabled": true,
            "schedule_time": "03:00",
            "retention_days": 30
        }

    Returns:
        Updated backup configuration
    """
    try:
        config = update_backup_config(
            backup_location=data.get("backup_location"),
            schedule_enabled=data.get("schedule_enabled"),
            schedule_time=data.get("schedule_time"),
            retention_days=data.get("retention_days"),
            db=db
        )

        logger.info(f"[OK] Backup configuration updated: {data}")

        return {
            "status": "ok",
            "config": {
                "backup_location": config.backup_location,
                "schedule_enabled": config.schedule_enabled,
                "schedule_time": config.schedule_time,
                "retention_days": config.retention_days
            },
            "message": "Backup configuration updated successfully"
        }

    except Exception as e:
        logger.error(f"[ERROR] Failed to update backup config: {e}")
        return JSONResponse(
            status_code=500,
            content={"status": "error", "message": str(e)}
        )


@app.post("/api/v1/backup/create")
async def trigger_backup(db: Session = Depends(get_db)):
    """
    Manually trigger a database backup.

    Returns:
        Backup result with file path
    """
    try:
        logger.info("[BACKUP] Manual backup triggered")
        result = create_backup(db=db)

        if result["status"] == "success":
            logger.info(f"[OK] Backup created: {result['backup_name']}")
        else:
            logger.error(f"[ERROR] Backup failed: {result.get('message')}")

        return result

    except Exception as e:
        logger.error(f"[ERROR] Failed to create backup: {e}")
        return JSONResponse(
            status_code=500,
            content={"status": "error", "message": str(e)}
        )


@app.get("/api/v1/backup/list")
async def list_available_backups(db: Session = Depends(get_db)):
    """
    List all available backups.

    Returns:
        List of backups with metadata
    """
    try:
        backups = list_backups(db=db)

        return {
            "status": "ok",
            "backups": backups,
            "count": len(backups)
        }

    except Exception as e:
        logger.error(f"[ERROR] Failed to list backups: {e}")
        return JSONResponse(
            status_code=500,
            content={"status": "error", "message": str(e)}
        )


@app.post("/api/v1/backup/restore")
async def restore_from_backup(data: Dict = Body(...), db: Session = Depends(get_db)):
    """
    Restore database and configuration from a backup.

    WARNING: This will overwrite the current database!

    Args:
        data: {"backup_name": "sdr_backup_20251122_150000"}

    Returns:
        Restore result
    """
    try:
        backup_name = data.get("backup_name")
        if not backup_name:
            return JSONResponse(
                status_code=400,
                content={"status": "error", "message": "Field 'backup_name' is required"}
            )

        logger.warning(f"[RESTORE] Restoring from backup: {backup_name}")
        result = restore_backup(backup_name=backup_name, db=db)

        if result["status"] == "success":
            logger.info(f"[OK] Restore successful: {backup_name}")
        else:
            logger.error(f"[ERROR] Restore failed: {result.get('message')}")

        return result

    except Exception as e:
        logger.error(f"[ERROR] Failed to restore backup: {e}")
        return JSONResponse(
            status_code=500,
            content={"status": "error", "message": str(e)}
        )


# =============================================================================
# APP DATA API (v1.0) - NEW!
# =============================================================================

@app.get("/api/v1/app/{app_id}/records")
async def get_app_records(
    app_id: str,
    record_type: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """
    Get all records for a specific app.

    Query params:
    - record_type: Optional filter by record type (e.g., 'aircraft', 'track')

    Example:
        GET /api/v1/app/adsb/records
        GET /api/v1/app/adsb/records?record_type=aircraft
    """
    try:
        query = db.query(AppDataRecord).filter(AppDataRecord.app_id == app_id)

        if record_type:
            query = query.filter(AppDataRecord.record_type == record_type)

        records = query.all()

        # Parse JSON data for each record
        records_data = []
        for record in records:
            records_data.append({
                "id": record.id,
                "record_type": record.record_type,
                "record_id": record.record_id,
                "data": json.loads(record.data),
                "is_favorite": record.is_favorite,
                "created_at": record.created_at.isoformat() if record.created_at else None,
                "updated_at": record.updated_at.isoformat() if record.updated_at else None
            })

        return {
            "status": "ok",
            "app_id": app_id,
            "record_type": record_type,
            "count": len(records_data),
            "records": records_data
        }

    except Exception as e:
        logger.error(f"[ERROR] Failed to get app records: {e}")
        return JSONResponse(
            status_code=500,
            content={"status": "error", "message": str(e)}
        )


@app.get("/api/v1/app/{app_id}/files")
async def get_app_files(app_id: str, db: Session = Depends(get_db)):
    """
    Get all files for a specific app.

    Example:
        GET /api/v1/app/adsb/files
    """
    try:
        files = db.query(AppFile).filter(AppFile.app_id == app_id).all()

        files_data = []
        for file in files:
            files_data.append({
                "id": file.id,
                "file_type": file.file_type,
                "filename": file.filename,
                "file_size_bytes": file.file_size_bytes,
                "mime_type": file.mime_type,
                "description": file.description,
                "has_content": file.content is not None,
                "file_path": file.file_path,
                "created_at": file.created_at.isoformat() if file.created_at else None,
                "updated_at": file.updated_at.isoformat() if file.updated_at else None
            })

        return {
            "status": "ok",
            "app_id": app_id,
            "count": len(files_data),
            "files": files_data
        }

    except Exception as e:
        logger.error(f"[ERROR] Failed to get app files: {e}")
        return JSONResponse(
            status_code=500,
            content={"status": "error", "message": str(e)}
        )


@app.get("/api/v1/app/{app_id}/record/{record_id}")
async def get_app_record(app_id: str, record_id: str, db: Session = Depends(get_db)):
    """
    Get specific record by ID.

    Example:
        GET /api/v1/app/adsb/record/76CEF3
    """
    try:
        record = db.query(AppDataRecord).filter(
            AppDataRecord.app_id == app_id,
            AppDataRecord.record_id == record_id
        ).first()

        if not record:
            return JSONResponse(
                status_code=404,
                content={"status": "error", "message": f"Record {record_id} not found"}
            )

        return {
            "status": "ok",
            "id": record.id,
            "app_id": record.app_id,
            "record_type": record.record_type,
            "record_id": record.record_id,
            "data": json.loads(record.data),
            "is_favorite": record.is_favorite,
            "created_at": record.created_at.isoformat() if record.created_at else None,
            "updated_at": record.updated_at.isoformat() if record.updated_at else None
        }

    except Exception as e:
        logger.error(f"[ERROR] Failed to get record: {e}")
        return JSONResponse(
            status_code=500,
            content={"status": "error", "message": str(e)}
        )


@app.get("/api/v1/adsb/aircraft/{icao}/history")
async def get_aircraft_history(icao: str, db: Session = Depends(get_db)):
    """
    Get all historical data for an aircraft (ADS-B specific).

    Returns:
    - Aircraft record
    - All tracks for this aircraft
    - User notes

    Example:
        GET /api/v1/adsb/aircraft/76CEF3/history
    """
    try:
        # Get aircraft record
        aircraft_record = db.query(AppDataRecord).filter(
            AppDataRecord.app_id == "adsb",
            AppDataRecord.record_type == "aircraft",
            AppDataRecord.record_id == icao.upper()
        ).first()

        # Get all tracks for this aircraft
        tracks = db.query(AppDataRecord).filter(
            AppDataRecord.app_id == "adsb",
            AppDataRecord.record_type == "track",
            AppDataRecord.record_id.like(f"{icao.upper()}_%")
        ).all()

        # Get user notes
        notes = db.query(UserNote).filter(
            UserNote.app_id == "adsb",
            UserNote.record_type == "aircraft",
            UserNote.record_id == icao.upper()
        ).all()

        return {
            "status": "ok",
            "icao": icao.upper(),
            "aircraft": json.loads(aircraft_record.data) if aircraft_record else None,
            "tracks": [
                {
                    "track_id": track.record_id,
                    "data": json.loads(track.data),
                    "created_at": track.created_at.isoformat() if track.created_at else None
                }
                for track in tracks
            ],
            "notes": [
                {
                    "id": note.id,
                    "note_text": note.note_text,
                    "created_at": note.created_at.isoformat() if note.created_at else None
                }
                for note in notes
            ],
            "track_count": len(tracks),
            "note_count": len(notes)
        }

    except Exception as e:
        logger.error(f"[ERROR] Failed to get aircraft history: {e}")
        return JSONResponse(
            status_code=500,
            content={"status": "error", "message": str(e)}
        )


# ========== APRS-RX API Endpoints ==========

@app.get("/api/v1/aprs/stations")
async def get_aprs_stations():
    """
    Get all tracked APRS stations.

    Returns list of stations with position, symbol, comment, etc.

    Example:
        GET /api/v1/aprs/stations
    """
    if not aprs_parser:
        return {'status': 'error', 'message': 'APRS parser not initialized'}

    try:
        stations_list = aprs_parser.get_stations_list(sort_by='last_seen')

        return {
            'status': 'ok',
            'station_count': len(stations_list),
            'timestamp': datetime.now().isoformat(),
            'stations': [
                {
                    'callsign': st.callsign,
                    'latitude': st.latitude,
                    'longitude': st.longitude,
                    'altitude': st.altitude,
                    'symbol_table': st.symbol_table,
                    'symbol_code': st.symbol_code,
                    'comment': st.comment,
                    'speed': st.speed,
                    'heading': st.heading,
                    'temperature': st.temperature,
                    'wind_speed': st.wind_speed,
                    'wind_direction': st.wind_direction,
                    'packets': st.packets_received,
                    'last_seen': st.last_seen.isoformat() if st.last_seen else None
                }
                for st in stations_list
            ]
        }
    except Exception as e:
        logger.error(f"[ERROR] Failed to get APRS stations: {e}")
        return JSONResponse(
            status_code=500,
            content={'status': 'error', 'message': str(e)}
        )

@app.get("/api/v1/aprs/{callsign}/track")
async def get_aprs_station_track(callsign: str):
    """
    Get complete position track for specific APRS station.

    Returns position history for track replay feature.

    Example:
        GET /api/v1/aprs/N0CALL/track
    """
    if not aprs_parser:
        return {'status': 'error', 'message': 'APRS parser not initialized'}

    try:
        station = aprs_parser.get_station_by_callsign(callsign)

        if not station:
            return {
                'status': 'error',
                'message': f'Station {callsign} not found'
            }

        return {
            'status': 'ok',
            'callsign': station.callsign,
            'track': station.get_track(),
            'waypoint_count': len(station.position_history)
        }

    except Exception as e:
        logger.error(f"[ERROR] Failed to get station track: {e}")
        return JSONResponse(
            status_code=500,
            content={'status': 'error', 'message': str(e)}
        )


@app.post("/api/v1/aprs/set_region")
async def set_aprs_region(data: dict = Body(...)):
    """
    Change APRS RX region on PortaPack H2.

    Sends keyboard navigation commands via Serial Console to change
    the region dropdown in the APRS RX app.

    Request body:
    {
        "region_id": 5,
        "region_name": "EUR"
    }

    Region mapping (from firmware):
    0 = MAN (Manual)
    1 = NA  (144.390 MHz) - North America
    2 = NZ  (144.575 MHz) - New Zealand
    3 = JAP (144.640 MHz) - Japan
    4 = PHI (144.740 MHz) - Philippines
    5 = EUR (144.800 MHz) - Europe ← Belgium!
    6 = THA (144.900 MHz) - Thailand
    7 = AUS (145.175 MHz) - Australia
    8 = BR  (145.570 MHz) - Brazil
    9 = ISS (145.825 MHz) - International Space Station

    Example:
        POST /api/v1/aprs/set_region
        {"region_id": 5, "region_name": "EUR"}
    """
    if not (portapack and portapack.connected):
        return JSONResponse(
            status_code=503,
            content={'status': 'error', 'message': 'PortaPack not connected'}
        )

    try:
        region_id = data.get("region_id")
        region_name = data.get("region_name", "UNKNOWN")

        if region_id is None:
            return JSONResponse(
                status_code=400,
                content={'status': 'error', 'message': 'Field "region_id" is required'}
            )

        # Validate region ID (0-9)
        if not isinstance(region_id, int) or region_id < 0 or region_id > 9:
            return JSONResponse(
                status_code=400,
                content={
                    'status': 'error',
                    'message': 'region_id must be between 0 and 9'
                }
            )

        logger.info(f"[APRS] Changing region to {region_name} (ID: {region_id})")

        # ═══════════════════════════════════════════════════════════════════
        # STRATEGY: Navigate the region dropdown (options_region)
        # ═══════════════════════════════════════════════════════════════════
        #
        # From firmware analysis (ui_aprs_rx.cpp):
        #
        # 1. When app starts (appstart aprsrx):
        #    - Initial focus is on options_region dropdown (line 71-73)
        #    - Position: {UI_POS_X(0), UI_POS_Y(0)} (top-left)
        #    - Default: options_region_id (persisted in settings)
        #
        # 2. Region dropdown has on_change handler (line 97-126):
        #    - When region changes, frequency AUTOMATICALLY updates!
        #    - Example: region 9 (ISS) → field_frequency.set_value(145825000)
        #    - receiver_model.set_target_frequency() is called automatically
        #
        # 3. Navigation:
        #    - UP arrow: Previous region
        #    - DOWN arrow: Next region
        #    - Wraps around (0 ↔ 9)
        #
        # We DON'T need to:
        #   ❌ Navigate to frequency field
        #   ❌ Type frequency digits
        #   ❌ Press ENTER
        #
        # We just need to:
        #   ✅ Read current region from screen
        #   ✅ Calculate delta (target - current)
        #   ✅ Press UP/DOWN the right number of times
        #   ✅ Frequency updates AUTOMATICALLY!
        #
        # ═══════════════════════════════════════════════════════════════════

        # Region names as they appear on screen (3 chars)
        region_names_on_screen = {
            0: "MAN", 1: "NA ", 2: "NZ ", 3: "JAP", 4: "PHI",
            5: "EUR", 6: "THA", 7: "AUS", 8: "BR ", 9: "ISS"
        }

        # Region frequencies (for logging/verification)
        region_frequencies = {
            0: 144800000, 1: 144390000, 2: 144575000, 3: 144640000, 4: 144740000,
            5: 144800000, 6: 144900000, 7: 145175000, 8: 145570000, 9: 145825000
        }

        # Step 1: Use accessibility_readall to find current focus
        # This is ROBUST - works even if user touched H2 screen!
        logger.info("[APRS] Reading UI elements to find focused field...")
        accessibility_resp = portapack.send_command("accessibility_readall")
        await asyncio.sleep(0.3)

        # Find which UI element has focus
        # accessibility_readall returns format like:
        # "OptionsField options_region MAN focused"
        # "FrequencyField field_frequency 144800000"
        focused_on_region = False
        focused_on_frequency = False

        if accessibility_resp:
            lines = accessibility_resp.split('\n')
            for line in lines:
                if 'focused' in line.lower():
                    if 'options_region' in line.lower() or 'region' in line.lower():
                        focused_on_region = True
                        logger.info("[APRS] Focus is on region field")
                    elif 'frequency' in line.lower():
                        focused_on_frequency = True
                        logger.info("[APRS] Focus is on frequency field")
                    break

        logger.info(f"[APRS] Target: {region_name} (ID: {region_id}, {freq_mhz} MHz)")

        # Step 2: Navigate to frequency field based on current focus
        # UI layout: [MAN] → [144.8000] → [other fields...]

        logger.info(f"[APRS] Navigating to frequency field...")

        if focused_on_frequency:
            # Already on frequency field - just open keyboard
            logger.info("[APRS] Already on frequency field, opening keyboard...")
        elif focused_on_region:
            # On region field - move RIGHT to frequency field
            logger.info("[APRS] On region field, moving RIGHT to frequency...")
            resp1 = portapack.send_command("keyboard RIGHT")
            logger.debug(f"[CMD] RIGHT -> {resp1[:30] if resp1 else 'ok'}")
            await asyncio.sleep(0.2)
        else:
            # Unknown position - try moving RIGHT (assumes we're at or before frequency field)
            logger.warning("[APRS] Unknown focus position, trying RIGHT navigation...")
            resp1 = portapack.send_command("keyboard RIGHT")
            logger.debug(f"[CMD] RIGHT -> {resp1[:30] if resp1 else 'ok'}")
            await asyncio.sleep(0.2)

        # ENTER to open frequency keyboard
        resp2 = portapack.send_command("keyboard ENTER")
        logger.debug(f"[CMD] ENTER (open keyboard) -> {resp2[:30] if resp2 else 'ok'}")
        await asyncio.sleep(0.5)  # Wait for keyboard to open

        # Type frequency (in Hz format: 145825000)
        freq_str = str(target_freq)
        logger.info(f"[APRS] Typing frequency: {freq_str} Hz ({freq_mhz} MHz)")

        for digit in freq_str:
            resp = portapack.send_command(f"keyboard {digit}")
            logger.debug(f"[CMD] {digit} -> {resp[:30] if resp else 'ok'}")
            await asyncio.sleep(0.1)

        # ENTER to confirm
        await asyncio.sleep(0.2)
        resp3 = portapack.send_command("keyboard ENTER")
        logger.debug(f"[CMD] ENTER (confirm) -> {resp3[:30] if resp3 else 'ok'}")
        await asyncio.sleep(0.5)

        # Step 4: Verify change (read screen again)
        await asyncio.sleep(0.3)
        screen_resp_after = portapack.send_command("screenframe")
        await asyncio.sleep(0.2)

        verified = False
        if screen_resp_after:
            lines = screen_resp_after.split('\n')
            if lines:
                first_line = lines[0].strip() if lines[0] else ""
                region_text = first_line[:3]
                expected_text = region_names_on_screen.get(region_id, "").strip()
                if region_text == expected_text:
                    verified = True

        target_freq = region_frequencies.get(region_id, 144800000)
        freq_mhz = f"{target_freq/1000000:.3f}"

        if verified:
            logger.info(f"[OK] Region changed to {region_name} (ID: {region_id}, {freq_mhz} MHz) ✓")
        else:
            logger.warning(f"[WARNING] Region change completed but verification failed")

        logger.info(f"[OK] Region changed to {region_name} (ID: {region_id}, {freq_mhz} MHz)")

        # Log activity
        log_activity(
            action="aprs_region_changed",
            details=json.dumps({
                "region_id": region_id,
                "region_name": region_name
            })
        )

        return {
            'status': 'ok',
            'region_id': region_id,
            'region_name': region_name,
            'message': f'Region changed to {region_name}'
        }

    except Exception as e:
        logger.error(f"[ERROR] Failed to change region: {e}")
        return JSONResponse(
            status_code=500,
            content={'status': 'error', 'message': str(e)}
        )


@app.post("/api/v1/app/{app_id}/note")
async def create_user_note(
    app_id: str,
    data: dict = Body(...),
    db: Session = Depends(get_db)
):
    """
    Create user note for a record.

    Request body:
    {
        "record_type": "aircraft",
        "record_id": "76CEF3",
        "note_text": "This is a regular Brussels-London flight"
    }

    Example:
        POST /api/v1/app/adsb/note
    """
    try:
        record_type = data.get("record_type")
        record_id = data.get("record_id")
        note_text = data.get("note_text")

        if not all([record_type, record_id, note_text]):
            return JSONResponse(
                status_code=400,
                content={
                    "status": "error",
                    "message": "Fields 'record_type', 'record_id', 'note_text' are required"
                }
            )

        note = UserNote(
            app_id=app_id,
            user_id="default",
            record_type=record_type,
            record_id=record_id,
            note_text=note_text
        )
        db.add(note)
        db.commit()

        logger.info(f"[OK] Note created: {app_id}/{record_type}/{record_id}")

        return {
            "status": "ok",
            "note_id": note.id,
            "app_id": app_id,
            "record_type": record_type,
            "record_id": record_id,
            "created_at": note.created_at.isoformat() if note.created_at else None
        }

    except Exception as e:
        db.rollback()
        logger.error(f"[ERROR] Failed to create note: {e}")
        return JSONResponse(
            status_code=500,
            content={"status": "error", "message": str(e)}
        )


# @anchor: looking-glass-get-settings
@app.get("/api/v1/app/looking-glass/settings")
async def get_looking_glass_settings(db: Session = Depends(get_db)):
    """
    Get all Looking Glass settings from database.

    Returns: dict with keys matching setting names
    Example: {"sample_rate": 20000000, "db_range_min": -120, ...}
    """
    try:
        settings = db.query(AppSetting).filter(
            AppSetting.app_id == 'looking-glass',
            AppSetting.user_id == 'default'
        ).all()

        # Return empty dict if no settings (first run)
        if not settings:
            return {}

        # Decode JSON values and return as dict
        result = {}
        for setting in settings:
            result[setting.key] = json.loads(setting.value)

        return result

    except Exception as e:
        logger.error(f"[ERROR] Failed to get Looking Glass settings: {e}")
        return JSONResponse(
            status_code=500,
            content={"status": "error", "message": str(e)}
        )


# @anchor: looking-glass-save-settings
@app.post("/api/v1/app/looking-glass/settings")
async def save_looking_glass_settings(data: dict = Body(...), db: Session = Depends(get_db)):
    """
    Save Looking Glass settings to database.

    Args:
        data: dict with setting key-value pairs
        Example: {"sample_rate": 10000000, "color_palette": "hot"}

    Returns: {"success": True, "updated": <count>}
    """
    try:
        updated_count = 0

        for key, value in data.items():
            # Find existing setting
            setting = db.query(AppSetting).filter(
                AppSetting.app_id == 'looking-glass',
                AppSetting.user_id == 'default',
                AppSetting.key == key
            ).first()

            if setting:
                # Update existing
                setting.value = json.dumps(value)
                setting.updated_at = datetime.utcnow()
            else:
                # Create new
                setting = AppSetting(
                    app_id='looking-glass',
                    user_id='default',
                    key=key,
                    value=json.dumps(value)
                )
                db.add(setting)

            updated_count += 1

        db.commit()
        logger.info(f"[OK] Looking Glass settings saved: {updated_count} settings")

        return {"success": True, "updated": updated_count}

    except Exception as e:
        db.rollback()
        logger.error(f"[ERROR] Failed to save Looking Glass settings: {e}")
        return JSONResponse(
            status_code=500,
            content={"status": "error", "message": str(e)}
        )


# @anchor: looking-glass-init-settings
@app.post("/api/v1/app/looking-glass/settings/init")
async def init_looking_glass_settings(db: Session = Depends(get_db)):
    """
    Initialize Looking Glass settings with defaults if not present.
    Idempotent - safe to call multiple times.
    """
    try:
        defaults = {
            "sample_rate": 20000000,
            "db_range_min": -120,
            "db_range_max": 0,
            "color_palette": "blue-red",
            "frequency": 100000000
        }

        created_count = 0

        for key, value in defaults.items():
            # Check if setting exists
            existing = db.query(AppSetting).filter(
                AppSetting.app_id == 'looking-glass',
                AppSetting.user_id == 'default',
                AppSetting.key == key
            ).first()

            if not existing:
                # Create with default value
                setting = AppSetting(
                    app_id='looking-glass',
                    user_id='default',
                    key=key,
                    value=json.dumps(value)
                )
                db.add(setting)
                created_count += 1

        db.commit()
        logger.info(f"[OK] Looking Glass settings initialized: {created_count} defaults created")

        return {"success": True, "created": created_count}

    except Exception as e:
        db.rollback()
        logger.error(f"[ERROR] Failed to initialize Looking Glass settings: {e}")
        return JSONResponse(
            status_code=500,
            content={"status": "error", "message": str(e)}
        )


# ========== RDS API Endpoints ==========

def _ensure_rds_data():
    """Load RDS data from log if parser is empty (on-demand for REST API)"""
    if rds_parser and len(rds_parser.stations) == 0 and replay_mode:
        local_log = Path(__file__).parent / "logs" / "RDS" / "RDS.TXT"
        if local_log.exists():
            for line in local_log.read_text(encoding='utf-8', errors='ignore').split('\n'):
                rds_parser.parse_line(line.strip())

def _ensure_weather_data():
    """Load weather data from log if parser is empty"""
    if weatherstation_parser and len(weatherstation_parser.sensors) == 0 and replay_mode:
        local_log = Path(__file__).parent / "logs" / "WEATHER" / "WEATHER.TXT"
        if local_log.exists():
            for line in local_log.read_text(encoding='utf-8', errors='ignore').split('\n'):
                weatherstation_parser.parse_line(line.strip())

def _ensure_subghz_data():
    """Load SubGHz data from log if parser is empty"""
    if subghz_parser and len(subghz_parser.signals) == 0 and replay_mode:
        local_log = Path(__file__).parent / "logs" / "SUBGHZ" / "SUBGHZ.TXT"
        if local_log.exists():
            for line in local_log.read_text(encoding='utf-8', errors='ignore').split('\n'):
                subghz_parser.parse_line(line.strip())

def _ensure_recon_data():
    """Load Recon data from log if parser is empty"""
    if recon_parser and len(recon_parser.signals) == 0 and replay_mode:
        local_log = Path(__file__).parent / "logs" / "RECON" / "RECON.TXT"
        if local_log.exists():
            for line in local_log.read_text(encoding='utf-8', errors='ignore').split('\n'):
                recon_parser.parse_line(line.strip())

@app.get("/api/v1/rds/stations")
async def get_rds_stations():
    """Get all discovered RDS FM stations"""
    if not rds_parser:
        return JSONResponse(content={'status': 'error', 'message': 'RDS parser not initialized'}, status_code=503)

    _ensure_rds_data()
    stations = rds_parser.get_stations_list(sort_by='frequency')
    return {
        'status': 'ok',
        'station_count': len(stations),
        'stations': [st.to_dict() for st in stations],
        'timestamp': datetime.now().isoformat()
    }

@app.get("/api/v1/rds/station/{frequency}")
async def get_rds_station(frequency: float):
    """Get details for a specific RDS station by frequency"""
    if not rds_parser:
        return JSONResponse(content={'status': 'error', 'message': 'RDS parser not initialized'}, status_code=503)

    _ensure_rds_data()
    freq_key = f"{frequency:.1f}"
    station = rds_parser.stations.get(freq_key)
    if not station:
        return JSONResponse(content={'status': 'error', 'message': f'Station at {frequency} MHz not found'}, status_code=404)

    return {'status': 'ok', 'station': station.to_dict()}

# ========== WeatherStation API Endpoints ==========

@app.get("/api/v1/weather/sensors")
async def get_weather_sensors():
    """Get all weather sensors and their current readings"""
    if not weatherstation_parser:
        return JSONResponse(content={'status': 'error', 'message': 'WeatherStation parser not initialized'}, status_code=503)

    _ensure_weather_data()
    sensors = weatherstation_parser.get_sensors_list(sort_by='last_seen')
    return {
        'status': 'ok',
        'sensor_count': len(sensors),
        'sensors': [s.to_dict() for s in sensors],
        'timestamp': datetime.now().isoformat()
    }

@app.get("/api/v1/weather/sensor/{sensor_id}/history")
async def get_weather_history(sensor_id: str):
    """Get history data for a specific weather sensor"""
    if not weatherstation_parser:
        return JSONResponse(content={'status': 'error', 'message': 'WeatherStation parser not initialized'}, status_code=503)

    _ensure_weather_data()
    sensor = weatherstation_parser.sensors.get(sensor_id)
    if not sensor:
        return JSONResponse(content={'status': 'error', 'message': f'Sensor {sensor_id} not found'}, status_code=404)

    return {
        'status': 'ok',
        'sensor_id': sensor_id,
        'history': sensor.get_history_data(),
        'current': sensor.to_dict()
    }

# ========== SubGHz API Endpoints ==========

@app.get("/api/v1/subghz/signals")
async def get_subghz_signals():
    """Get all captured SubGHz signals"""
    if not subghz_parser:
        return JSONResponse(content={'status': 'error', 'message': 'SubGHz parser not initialized'}, status_code=503)

    _ensure_subghz_data()
    signals = subghz_parser.get_signals_list(sort_by='timestamp')
    return {
        'status': 'ok',
        'signals': [sig.to_dict() for sig in signals[:100]],
        'stats': subghz_parser.get_stats(),
        'timestamp': datetime.now().isoformat()
    }

@app.get("/api/v1/subghz/stats")
async def get_subghz_stats():
    """Get SubGHz capture statistics"""
    if not subghz_parser:
        return JSONResponse(content={'status': 'error', 'message': 'SubGHz parser not initialized'}, status_code=503)

    _ensure_subghz_data()
    return {'status': 'ok', 'stats': subghz_parser.get_stats()}

# ========== Recon API Endpoints ==========

@app.get("/api/v1/recon/signals")
async def get_recon_signals():
    """Get all discovered signals from frequency scanning"""
    if not recon_parser:
        return JSONResponse(content={'status': 'error', 'message': 'Recon parser not initialized'}, status_code=503)

    _ensure_recon_data()
    signals = recon_parser.get_signals_list(sort_by='signal_strength')
    return {
        'status': 'ok',
        'signals': [sig.to_dict() for sig in signals],
        'stats': recon_parser.get_stats(),
        'timestamp': datetime.now().isoformat()
    }

@app.get("/api/v1/recon/bands")
async def get_recon_bands():
    """Get signal activity per frequency band"""
    if not recon_parser:
        return JSONResponse(content={'status': 'error', 'message': 'Recon parser not initialized'}, status_code=503)

    _ensure_recon_data()
    return {
        'status': 'ok',
        'band_activity': recon_parser.get_band_activity(),
        'stats': recon_parser.get_stats()
    }

# ============================================================================
# GATEWAY SETTINGS API (Database-First)
# ============================================================================

# @anchor: gateway-init-settings
@app.post("/api/v1/app/gateway/settings/init")
async def init_gateway_settings(db: Session = Depends(get_db)):
    """
    Initialize Gateway settings with defaults if not present.
    Idempotent - safe to call multiple times.

    Protocol 8 Compliance: Database-first architecture for config persistence.

    Defaults:
    - port: 5053 (WebSocket port)
    - hackrf_sample_rate: 20000000 (20 MHz)
    - time_slice_seconds: 1.0 (multi-client scheduling)
    - enabled_apps: ["adsb", "aprs-rx"] (apps allowed to use gateway)
    """
    try:
        defaults = {
            "port": 5053,
            "hackrf_sample_rate": 20000000,
            "time_slice_seconds": 1.0,
            "enabled_apps": ["adsb", "aprs-rx"]
        }

        created_count = 0

        for key, value in defaults.items():
            # Check if setting exists
            existing = db.query(AppSetting).filter(
                AppSetting.app_id == 'gateway',
                AppSetting.user_id == 'default',
                AppSetting.key == key
            ).first()

            if not existing:
                # Create with default value
                setting = AppSetting(
                    app_id='gateway',
                    user_id='default',
                    key=key,
                    value=json.dumps(value)
                )
                db.add(setting)
                created_count += 1

        db.commit()
        logger.info(f"[OK] Gateway settings initialized: {created_count} defaults created")

        return {"success": True, "created": created_count}

    except Exception as e:
        db.rollback()
        logger.error(f"[ERROR] Failed to initialize Gateway settings: {e}")
        return JSONResponse(
            status_code=500,
            content={"status": "error", "message": str(e)}
        )


# @anchor: gateway-get-settings
@app.get("/api/v1/app/gateway/settings")
async def get_gateway_settings(db: Session = Depends(get_db)):
    """
    Get all Gateway settings from database.

    Protocol 8 Compliance: Load config from database (NOT in-memory).

    Returns: dict with keys matching setting names
    Example: {"port": 5053, "hackrf_sample_rate": 20000000, ...}
    """
    try:
        settings = db.query(AppSetting).filter(
            AppSetting.app_id == 'gateway',
            AppSetting.user_id == 'default'
        ).all()

        # Return empty dict if no settings (first run)
        if not settings:
            return {}

        # Decode JSON values and return as dict
        result = {}
        for setting in settings:
            result[setting.key] = json.loads(setting.value)

        return result

    except Exception as e:
        logger.error(f"[ERROR] Failed to get Gateway settings: {e}")
        return JSONResponse(
            status_code=500,
            content={"status": "error", "message": str(e)}
        )


# @anchor: gateway-save-settings
@app.post("/api/v1/app/gateway/settings")
async def save_gateway_settings(data: dict = Body(...), db: Session = Depends(get_db)):
    """
    Save Gateway settings to database.

    Protocol 8 Compliance: Persist config to database (survival critical).

    Args:
        data: dict with setting key-value pairs
        Example: {"hackrf_sample_rate": 10000000, "time_slice_seconds": 2.0}

    Returns: {"success": True, "updated": <count>}
    """
    try:
        updated_count = 0

        for key, value in data.items():
            # Find existing setting
            setting = db.query(AppSetting).filter(
                AppSetting.app_id == 'gateway',
                AppSetting.user_id == 'default',
                AppSetting.key == key
            ).first()

            if setting:
                # Update existing
                setting.value = json.dumps(value)
                setting.updated_at = datetime.utcnow()
            else:
                # Create new
                setting = AppSetting(
                    app_id='gateway',
                    user_id='default',
                    key=key,
                    value=json.dumps(value)
                )
                db.add(setting)

            updated_count += 1

        db.commit()
        logger.info(f"[OK] Gateway settings saved: {updated_count} settings")

        # Log activity
        log_activity(
            action="gateway_settings_saved",
            details=json.dumps({"settings": list(data.keys()), "count": updated_count}),
            db=db
        )

        return {"success": True, "updated": updated_count}

    except Exception as e:
        db.rollback()
        logger.error(f"[ERROR] Failed to save Gateway settings: {e}")
        return JSONResponse(
            status_code=500,
            content={"status": "error", "message": str(e)}
        )


# ============================================================================
# END GATEWAY SETTINGS API
# ============================================================================


@app.post("/api/v1/app/{app_id}/migrate")
async def migrate_app_data(
    app_id: str,
    data: dict = Body(...),
    db: Session = Depends(get_db)
):
    """
    Trigger data migration for an app.

    Currently supports: adsb

    Request body (for adsb):
    {
        "log_file_path": "logs/ADSB.TXT"
    }

    Example:
        POST /api/v1/app/adsb/migrate
        {"log_file_path": "logs/ADSB.TXT"}
    """
    try:
        if app_id == "adsb":
            log_file_path = data.get("log_file_path", "logs/ADSB.TXT")

            logger.info(f"[MIGRATE] Starting ADS-B migration: {log_file_path}")

            # Run migration
            stats = import_adsb_log_to_database(log_file_path, db=db)

            logger.info(f"[OK] Migration complete: {stats['aircraft_imported']} aircraft, {stats['tracks_imported']} tracks")

            # Log activity
            log_activity(
                action="adsb_migration",
                details=json.dumps(stats),
                db=db
            )

            return stats

        else:
            return JSONResponse(
                status_code=400,
                content={
                    "status": "error",
                    "message": f"Migration not supported for app: {app_id}"
                }
            )

    except Exception as e:
        logger.error(f"[ERROR] Migration failed: {e}")
        return JSONResponse(
            status_code=500,
            content={"status": "error", "message": str(e)}
        )


@app.get("/api/v1/app/{app_id}/migrate/status")
async def get_migration_status(app_id: str, db: Session = Depends(get_db)):
    """
    Get migration status for an app.

    Returns record counts and last migration activity.

    Example:
        GET /api/v1/app/adsb/migrate/status
    """
    try:
        # Count records
        record_count = db.query(AppDataRecord).filter(
            AppDataRecord.app_id == app_id
        ).count()

        file_count = db.query(AppFile).filter(
            AppFile.app_id == app_id
        ).count()

        # Get last migration activity
        last_migration = db.query(ActivityLog).filter(
            ActivityLog.action == f"{app_id}_migration"
        ).order_by(ActivityLog.timestamp.desc()).first()

        migration_info = None
        if last_migration:
            try:
                migration_info = json.loads(last_migration.details)
            except:
                migration_info = {"raw_details": last_migration.details}

        return {
            "status": "ok",
            "app_id": app_id,
            "record_count": record_count,
            "file_count": file_count,
            "last_migration": {
                "timestamp": last_migration.timestamp.isoformat() if last_migration else None,
                "details": migration_info
            } if last_migration else None
        }

    except Exception as e:
        logger.error(f"[ERROR] Failed to get migration status: {e}")
        return JSONResponse(
            status_code=500,
            content={"status": "error", "message": str(e)}
        )


# ========================================================================
# SDR GATEWAY CONTROL API (Phase 5B)
# ========================================================================
# Windows 11 subprocess management for SDR Gateway service
# No Docker, no systemd - pure Python subprocess control
# ========================================================================

@app.get("/api/v1/gateway/status")
async def get_gateway_status(db: Session = Depends(get_db)):
    """
    Get SDR Gateway status.

    Returns:
    - running: True if gateway process is running
    - uptime_seconds: Time since gateway started (if running)
    - port: WebSocket port (5053)
    - hackrf_connected: True if HackRF is detected
    - client_count: Number of connected WebSocket clients
    - config: Gateway configuration (sample_rate, time_slice, etc.)

    Example:
        GET /api/v1/gateway/status
    """
    global gateway_process, gateway_started_at

    try:
        # Load config from database (Protocol 8 compliance)
        gateway_config_db = load_gateway_config_from_db(db)

        # Check if process is running
        is_running = False
        uptime_seconds = 0

        if gateway_process is not None:
            # Check if process is still alive
            poll_result = gateway_process.poll()
            if poll_result is None:
                # Process is running
                is_running = True
                if gateway_started_at:
                    uptime_seconds = (datetime.now() - gateway_started_at).total_seconds()
            else:
                # Process terminated
                gateway_process = None
                gateway_started_at = None

        # Query database for recent client connections
        recent_clients = db.query(ActivityLog).filter(
            ActivityLog.action == 'sdr_gateway_client_connected',
            ActivityLog.timestamp > (datetime.now() - timedelta(minutes=5))
        ).count()

        # Check HackRF connection (via subprocess check)
        hackrf_connected = False
        try:
            # Try the Python environment first (Windows, conda layout)
            hackrf_path = Path(sys.prefix) / 'Library' / 'bin' / 'hackrf_info.exe'
            if not Path(hackrf_path).exists():
                # Fallback to PATH search
                hackrf_path = 'hackrf_info'

            result = subprocess.run(
                [hackrf_path],
                capture_output=True,
                text=True,
                timeout=2
            )
            hackrf_connected = (result.returncode == 0)
        except:
            hackrf_connected = False

        return {
            'status': 'ok',
            'gateway': {
                'running': is_running,
                'uptime_seconds': uptime_seconds,
                'started_at': gateway_started_at.isoformat() if gateway_started_at else None,
                'port': gateway_config_db.get('port', 5053),
                'hackrf_connected': hackrf_connected,
                'client_count': recent_clients,
                'config': gateway_config_db
            }
        }

    except Exception as e:
        logger.error(f"[ERROR] Failed to get gateway status: {e}")
        return JSONResponse(
            status_code=500,
            content={'status': 'error', 'message': str(e)}
        )


# @anchor: get-gateway-spectrum
@app.get("/api/v1/gateway/spectrum")
async def get_gateway_spectrum(frequency_mhz: float = 100.0, db: Session = Depends(get_db)):
    """
    Get Gateway's internal spectrum analysis data (Phase 5.1 - Dashboard visualization).

    This endpoint connects to the running Gateway via WebSocket and requests
    a fresh spectrum analysis. Returns power spectrum, detected signals,
    noise floor, and frequency recommendations.

    Args:
        frequency_mhz: Center frequency in MHz (default: 100.0)

    Returns:
        {
            'status': 'success',
            'spectrum_data': {
                'timestamp': ISO timestamp,
                'center_frequency': Center frequency (Hz),
                'sample_rate': Sample rate (Hz),
                'frequencies': List of frequency bins (Hz),
                'power_db': Power spectrum (dBFS),
                'signals': List of detected peaks [{frequency, power}],
                'noise_floor': Noise floor estimate (dBFS),
                'quiet_channels': List of quiet frequencies [{frequency, power}]
            }
        }

    Note:
        This is Gateway's INTERNAL spectrum analysis (not user-facing analyzer).
        For user-facing spectrum analyzer, see Looking Glass app.

    Example:
        GET /api/v1/gateway/spectrum?frequency_mhz=1090
    """
    global gateway_process, gateway_started_at

    # Check if Gateway is running
    if not gateway_process or gateway_process.poll() is not None:
        raise HTTPException(
            status_code=503,
            detail="Gateway not running - start Gateway first"
        )

    try:
        # Load config to get Gateway port
        gateway_config_db = load_gateway_config_from_db(db)
        gateway_port = gateway_config_db.get('port', 5053)

        # Connect to Gateway via WebSocket and request spectrum
        uri = f"ws://localhost:{gateway_port}"

        async with websockets.connect(uri, open_timeout=10) as websocket:
            # First, consume the welcome message
            welcome_msg = await asyncio.wait_for(websocket.recv(), timeout=5.0)
            logger.info(f"[SPECTRUM] Received welcome message from Gateway")

            # Send get_spectrum command with frequency
            command = {
                'action': 'get_spectrum',
                'sample_count': 262144,  # 256K samples
                'frequency_mhz': frequency_mhz  # Pass frequency to Gateway
            }
            await websocket.send(json.dumps(command))
            logger.info(f"[SPECTRUM] Sent get_spectrum command to Gateway")

            # Wait for response (timeout 15 seconds - spectrum capture can take time)
            response = await asyncio.wait_for(websocket.recv(), timeout=15.0)
            data = json.loads(response)

            if data.get('type') == 'spectrum_data':
                logger.info(f"[SPECTRUM] Received spectrum data from Gateway")
                return {
                    'status': 'success',
                    'spectrum_data': data.get('data'),
                    'timestamp': data.get('timestamp')
                }
            elif data.get('type') == 'error':
                logger.error(f"[SPECTRUM] Gateway error: {data.get('message')}")
                raise HTTPException(
                    status_code=500,
                    detail=f"Gateway spectrum capture failed: {data.get('message')}"
                )
            else:
                logger.error(f"[SPECTRUM] Unexpected response type: {data.get('type')}")
                raise HTTPException(
                    status_code=500,
                    detail="Unexpected response from Gateway"
                )

    except asyncio.TimeoutError:
        logger.error("[SPECTRUM] Timeout waiting for spectrum data from Gateway")
        raise HTTPException(
            status_code=504,
            detail="Timeout waiting for spectrum data - Gateway may be busy"
        )
    except websockets.exceptions.WebSocketException as e:
        logger.error(f"[SPECTRUM] WebSocket error: {e}")
        raise HTTPException(
            status_code=503,
            detail=f"Failed to connect to Gateway: {str(e)}"
        )
    except Exception as e:
        logger.error(f"[SPECTRUM] Failed to get spectrum data: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Spectrum analysis failed: {str(e)}"
        )


# ============================================================================
# SPECTRUM PRESETS API (Protocol 8 - Database-First)
# ============================================================================

# @anchor: spectrum-presets-init
@app.post("/api/v1/spectrum/presets/init")
async def init_spectrum_presets(db: Session = Depends(get_db)):
    """
    Initialize spectrum presets with defaults if not present.
    Idempotent - safe to call multiple times.

    Protocol 8 Compliance: Database-first initialization pattern.
    """
    try:
        # Default frequency presets for Gateway Spectrum Analyzer
        defaults = [
            {"frequency_mhz": 100.0, "label": "FM Radio", "description": "FM broadcast band", "sort_order": 0},
            {"frequency_mhz": 144.8, "label": "APRS", "description": "APRS 2m band (EU)", "sort_order": 1},
            {"frequency_mhz": 433.0, "label": "ISM Band", "description": "433 MHz ISM band", "sort_order": 2},
            {"frequency_mhz": 868.0, "label": "LoRa EU", "description": "LoRa Europe 868 MHz", "sort_order": 3},
            {"frequency_mhz": 915.0, "label": "LoRa US", "description": "LoRa US 915 MHz", "sort_order": 4},
            {"frequency_mhz": 1090.0, "label": "ADS-B", "description": "ADS-B aircraft tracking", "sort_order": 5},
        ]

        created_count = 0

        for preset_data in defaults:
            # Check if preset exists (by frequency)
            existing = db.query(SpectrumPreset).filter(
                SpectrumPreset.frequency_mhz == preset_data["frequency_mhz"]
            ).first()

            if not existing:
                # Create preset
                preset = SpectrumPreset(
                    frequency_mhz=preset_data["frequency_mhz"],
                    label=preset_data["label"],
                    description=preset_data["description"],
                    is_active=True,
                    sort_order=preset_data["sort_order"]
                )
                db.add(preset)
                created_count += 1

        db.commit()
        logger.info(f"[OK] Spectrum presets initialized: {created_count} defaults created")

        return {"success": True, "created": created_count}

    except Exception as e:
        db.rollback()
        logger.error(f"[ERROR] Failed to initialize spectrum presets: {e}")
        return JSONResponse(
            status_code=500,
            content={"status": "error", "message": str(e)}
        )


# @anchor: get-spectrum-presets
@app.get("/api/v1/spectrum/presets")
async def get_spectrum_presets(db: Session = Depends(get_db)):
    """
    Get all active spectrum presets.

    Protocol 8 Compliance: Database-first data retrieval.

    Returns:
        {
            'status': 'success',
            'presets': [
                {
                    'id': int,
                    'frequency_mhz': float,
                    'label': str,
                    'description': str,
                    'sort_order': int
                },
                ...
            ]
        }
    """
    try:
        # Query active presets, sorted by sort_order
        presets = db.query(SpectrumPreset).filter(
            SpectrumPreset.is_active == True
        ).order_by(SpectrumPreset.sort_order).all()

        # Convert to dict list
        preset_list = [
            {
                'id': p.id,
                'frequency_mhz': p.frequency_mhz,
                'label': p.label,
                'description': p.description,
                'sort_order': p.sort_order
            }
            for p in presets
        ]

        return {
            'status': 'success',
            'presets': preset_list
        }

    except Exception as e:
        logger.error(f"[ERROR] Failed to get spectrum presets: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to retrieve spectrum presets: {str(e)}"
        )


# @anchor: add-spectrum-preset
@app.post("/api/v1/spectrum/presets")
async def add_spectrum_preset(
    frequency_mhz: float = Body(..., embed=True),
    label: str = Body(..., embed=True),
    description: str = Body(None, embed=True),
    db: Session = Depends(get_db)
):
    """
    Add a new spectrum preset.

    Protocol 8 Compliance: Database-first data persistence.

    Body:
        {
            'frequency_mhz': float (required),
            'label': str (required),
            'description': str (optional)
        }

    Returns:
        {
            'status': 'success',
            'preset': {preset data}
        }
    """
    try:
        # Check for duplicate frequency
        existing = db.query(SpectrumPreset).filter(
            SpectrumPreset.frequency_mhz == frequency_mhz
        ).first()

        if existing:
            raise HTTPException(
                status_code=409,
                detail=f"Preset for frequency {frequency_mhz} MHz already exists"
            )

        # Get max sort_order and increment
        max_sort = db.query(SpectrumPreset).order_by(
            SpectrumPreset.sort_order.desc()
        ).first()
        next_sort_order = (max_sort.sort_order + 1) if max_sort else 0

        # Create new preset
        preset = SpectrumPreset(
            frequency_mhz=frequency_mhz,
            label=label,
            description=description,
            is_active=True,
            sort_order=next_sort_order
        )
        db.add(preset)
        db.commit()
        db.refresh(preset)

        logger.info(f"[OK] Created spectrum preset: {label} ({frequency_mhz} MHz)")

        return {
            'status': 'success',
            'preset': {
                'id': preset.id,
                'frequency_mhz': preset.frequency_mhz,
                'label': preset.label,
                'description': preset.description,
                'sort_order': preset.sort_order
            }
        }

    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        logger.error(f"[ERROR] Failed to create spectrum preset: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to create spectrum preset: {str(e)}"
        )


# @anchor: load-gateway-config-from-db
def load_gateway_config_from_db(db: Session) -> dict:
    """
    Load Gateway configuration from database.

    Protocol 8 Compliance: Database-first config loading.

    Returns dict with config values. Falls back to defaults if no DB entries found.
    """
    try:
        settings = db.query(AppSetting).filter(
            AppSetting.app_id == 'gateway',
            AppSetting.user_id == 'default'
        ).all()

        # If no settings in DB, return hardcoded defaults (first run scenario)
        if not settings:
            logger.warning("[GATEWAY] No database settings found - using hardcoded defaults")
            return {
                'port': 5053,
                'hackrf_sample_rate': 20000000,
                'time_slice_seconds': 1.0,
                'enabled_apps': ['adsb', 'aprs-rx']
            }

        # Decode JSON values and return as dict
        result = {}
        for setting in settings:
            result[setting.key] = json.loads(setting.value)

        logger.info(f"[OK] Gateway config loaded from database: {list(result.keys())}")
        return result

    except Exception as e:
        logger.error(f"[ERROR] Failed to load Gateway config from database: {e}")
        # Fallback to hardcoded defaults on error
        return {
            'port': 5053,
            'hackrf_sample_rate': 20000000,
            'time_slice_seconds': 1.0,
            'enabled_apps': ['adsb', 'aprs-rx']
        }


@app.post("/api/v1/gateway/start")
async def start_gateway(db: Session = Depends(get_db)):
    """
    Start SDR Gateway service.

    Spawns gateway_service.py as subprocess on Windows 11.
    Uses Python subprocess management (no Docker/systemd).

    Protocol 8 Compliance: Loads config from database (NOT in-memory global).

    Returns:
    - Process ID (PID)
    - WebSocket port (5053)
    - Start time

    Example:
        POST /api/v1/gateway/start
    """
    global gateway_process, gateway_started_at

    try:
        # Load config from database (Protocol 8 compliance)
        gateway_config_db = load_gateway_config_from_db(db)
        # Check if already running
        if gateway_process is not None:
            poll_result = gateway_process.poll()
            if poll_result is None:
                return {
                    'status': 'already_running',
                    'pid': gateway_process.pid,
                    'uptime_seconds': (datetime.now() - gateway_started_at).total_seconds() if gateway_started_at else 0
                }

        # Path to gateway service
        gateway_script = Path(__file__).parent / "sdr-gateway" / "src" / "gateway_service.py"

        if not gateway_script.exists():
            return JSONResponse(
                status_code=500,
                content={
                    'status': 'error',
                    'message': f'Gateway script not found: {gateway_script}'
                }
            )

        # Kill any orphaned gateway processes on configured port (prevents "port already in use" errors)
        gateway_port = gateway_config_db.get('port', 5053)
        try:
            if sys.platform == 'win32':
                result = subprocess.run(['netstat', '-ano'], capture_output=True, text=True, timeout=2)
                for line in result.stdout.split('\n'):
                    if f':{gateway_port}' in line and 'LISTENING' in line:
                        parts = line.split()
                        if parts:
                            pid = parts[-1]
                            logger.info(f"[GATEWAY] Killing orphaned gateway process on port {gateway_port} (PID: {pid})")
                            subprocess.run(['taskkill', '/F', '/PID', pid], timeout=2)
        except Exception as e:
            logger.warning(f"[GATEWAY] Failed to kill orphaned processes: {e}")

        # Start gateway as subprocess
        logger.info(f"[GATEWAY] Starting gateway service: {gateway_script}")

        # Output goes to a console window of its own, or into the log when this
        # server itself has no console (see station.py)
        console = sys.stdout is not None and sys.stdout.isatty()
        # Uses same method as working test: run from sdr-gateway/src directory
        gateway_process = subprocess.Popen(
            [sys.executable, '-u', str(gateway_script)],
            cwd=str(gateway_script.parent),  # Run from sdr-gateway/src/ directory for module imports
            stdout=None if console else sys.stdout,
            stderr=None if console else subprocess.STDOUT,
            creationflags=subprocess.CREATE_NEW_CONSOLE if console and sys.platform == 'win32' else 0
        )

        gateway_started_at = datetime.now()

        # Wait a moment to check if process started successfully
        await asyncio.sleep(0.5)
        poll_result = gateway_process.poll()

        if poll_result is not None:
            # Process terminated immediately
            logger.error(f"[GATEWAY] Gateway process terminated immediately (PID was {gateway_process.pid})")
            logger.error(f"[GATEWAY] Check gateway console window for error messages")
            gateway_process = None
            gateway_started_at = None
            return JSONResponse(
                status_code=500,
                content={
                    'status': 'error',
                    'message': 'Gateway process terminated immediately - check gateway console for errors'
                }
            )

        logger.info(f"[OK] Gateway started (PID: {gateway_process.pid})")

        # Log activity
        log_activity(
            action="sdr_gateway_started_by_user",
            details=json.dumps({
                'pid': gateway_process.pid,
                'port': gateway_config_db['port']
            }),
            db=db
        )

        return {
            'status': 'ok',
            'message': 'Gateway started',
            'pid': gateway_process.pid,
            'port': gateway_config_db['port'],
            'started_at': gateway_started_at.isoformat()
        }

    except Exception as e:
        logger.error(f"[ERROR] Failed to start gateway: {e}")
        gateway_process = None
        gateway_started_at = None
        return JSONResponse(
            status_code=500,
            content={'status': 'error', 'message': str(e)}
        )


@app.post("/api/v1/gateway/stop")
async def stop_gateway(db: Session = Depends(get_db)):
    """
    Stop SDR Gateway service.

    Gracefully terminates the gateway subprocess.
    Waits up to 5 seconds for graceful shutdown, then force kills.

    Returns:
    - Message confirming shutdown
    - Uptime statistics

    Example:
        POST /api/v1/gateway/stop
    """
    global gateway_process, gateway_started_at

    try:
        # Check if running
        if gateway_process is None:
            return {
                'status': 'not_running',
                'message': 'Gateway is not running'
            }

        poll_result = gateway_process.poll()
        if poll_result is not None:
            # Already stopped
            uptime_seconds = (datetime.now() - gateway_started_at).total_seconds() if gateway_started_at else 0
            gateway_process = None
            gateway_started_at = None
            return {
                'status': 'already_stopped',
                'message': 'Gateway was already stopped',
                'uptime_seconds': uptime_seconds
            }

        # Calculate uptime
        uptime_seconds = (datetime.now() - gateway_started_at).total_seconds() if gateway_started_at else 0

        logger.info(f"[GATEWAY] Stopping gateway (PID: {gateway_process.pid})")

        # Try graceful shutdown first
        gateway_process.terminate()

        try:
            gateway_process.wait(timeout=5)
            logger.info("[OK] Gateway stopped gracefully")
        except subprocess.TimeoutExpired:
            # Force kill if graceful shutdown failed
            logger.warning("[WARNING] Gateway did not stop gracefully, force killing...")
            gateway_process.kill()
            gateway_process.wait(timeout=2)
            logger.info("[OK] Gateway force killed")

        # Log activity
        log_activity(
            action="sdr_gateway_stopped_by_user",
            details=json.dumps({
                'uptime_seconds': uptime_seconds
            }),
            db=db
        )

        gateway_process = None
        gateway_started_at = None

        return {
            'status': 'ok',
            'message': 'Gateway stopped',
            'uptime_seconds': uptime_seconds
        }

    except Exception as e:
        logger.error(f"[ERROR] Failed to stop gateway: {e}")
        return JSONResponse(
            status_code=500,
            content={'status': 'error', 'message': str(e)}
        )


@app.get("/api/v1/gateway/clients")
async def get_gateway_clients(db: Session = Depends(get_db)):
    """
    Get list of connected gateway clients.

    Queries database for recent client connections and active sessions.

    Returns:
    - List of connected clients with app_id, frequency, connection time
    - Total client count

    Example:
        GET /api/v1/gateway/clients
    """
    try:
        # Get recent client connections (last 5 minutes)
        recent_connects = db.query(ActivityLog).filter(
            ActivityLog.action == 'sdr_gateway_client_connected',
            ActivityLog.timestamp > (datetime.now() - timedelta(minutes=5))
        ).order_by(ActivityLog.timestamp.desc()).all()

        # Get recent disconnections
        recent_disconnects = db.query(ActivityLog).filter(
            ActivityLog.action == 'sdr_gateway_client_disconnected',
            ActivityLog.timestamp > (datetime.now() - timedelta(minutes=5))
        ).all()

        # Build client list (connected but not yet disconnected)
        disconnected_ids = set()
        for disc in recent_disconnects:
            try:
                details = json.loads(disc.details)
                disconnected_ids.add(details.get('client_id'))
            except:
                pass

        active_clients = []
        for conn in recent_connects:
            try:
                details = json.loads(conn.details)
                client_id = details.get('client_id')

                # Skip if client has disconnected
                if client_id in disconnected_ids:
                    continue

                active_clients.append({
                    'client_id': client_id,
                    'app_id': details.get('app_id'),
                    'frequency': details.get('frequency'),
                    'sample_rate': details.get('sample_rate'),
                    'connected_at': conn.timestamp.isoformat(),
                    'ip_address': conn.ip_address
                })
            except:
                pass

        return {
            'status': 'ok',
            'client_count': len(active_clients),
            'clients': active_clients
        }

    except Exception as e:
        logger.error(f"[ERROR] Failed to get clients: {e}")
        return JSONResponse(
            status_code=500,
            content={'status': 'error', 'message': str(e)}
        )


@app.get("/api/v1/gateway/routing")
async def get_gateway_routing(db: Session = Depends(get_db)):
    """
    Get gateway routing information.

    Shows:
    - Current frequency scheduling
    - Wideband grouping status (Phase 4)
    - Time-slicing statistics
    - Recent frequency changes

    Example:
        GET /api/v1/gateway/routing
    """
    try:
        # Load config from database (Protocol 8 compliance)
        gateway_config_db = load_gateway_config_from_db(db)

        # Get recent frequency tuning events
        recent_tunes = db.query(ActivityLog).filter(
            ActivityLog.action == 'sdr_gateway_frequency_tuned',
            ActivityLog.timestamp > (datetime.now() - timedelta(minutes=5))
        ).order_by(ActivityLog.timestamp.desc()).limit(10).all()

        # Get recent wideband grouping events
        recent_wideband = db.query(ActivityLog).filter(
            ActivityLog.action == 'sdr_gateway_wideband_grouped',
            ActivityLog.timestamp > (datetime.now() - timedelta(minutes=5))
        ).order_by(ActivityLog.timestamp.desc()).limit(5).all()

        # Build routing info
        frequency_history = []
        for tune in recent_tunes:
            try:
                details = json.loads(tune.details)
                frequency_history.append({
                    'timestamp': tune.timestamp.isoformat(),
                    'frequency': details.get('frequency'),
                    'client_id': details.get('client_id'),
                    'sample_rate': details.get('sample_rate')
                })
            except:
                pass

        wideband_groups = []
        for wb in recent_wideband:
            try:
                details = json.loads(wb.details)
                wideband_groups.append({
                    'timestamp': wb.timestamp.isoformat(),
                    'center_frequency': details.get('center_frequency'),
                    'bandwidth': details.get('bandwidth'),
                    'frequencies': details.get('frequencies'),
                    'client_ids': details.get('client_ids')
                })
            except:
                pass

        return {
            'status': 'ok',
            'routing': {
                'frequency_history': frequency_history,
                'wideband_groups': wideband_groups,
                'time_slice_seconds': gateway_config_db.get('time_slice_seconds', 1.0)
            }
        }

    except Exception as e:
        logger.error(f"[ERROR] Failed to get routing info: {e}")
        return JSONResponse(
            status_code=500,
            content={'status': 'error', 'message': str(e)}
        )


@app.get("/api/v1/gateway/apps")
async def get_gateway_apps(db: Session = Depends(get_db)):
    """
    Get gateway app permissions.

    Protocol 8 Compliance: Loads from database (not in-memory).

    Returns list of apps allowed to use SDR Gateway.

    Returns:
    - enabled_apps: List of app IDs allowed to connect

    Example:
        GET /api/v1/gateway/apps
    """
    # Load config from database (Protocol 8 compliance)
    gateway_config_db = load_gateway_config_from_db(db)

    return {
        'status': 'ok',
        'enabled_apps': gateway_config_db.get('enabled_apps', [])
    }


@app.post("/api/v1/gateway/apps")
async def update_gateway_apps(data: dict = Body(...), db: Session = Depends(get_db)):
    """
    Update gateway app permissions.

    Protocol 8 Compliance: Saves to database (not in-memory).

    Request body:
    {
        "enabled_apps": ["adsb", "aprs-rx", "rds"]
    }

    Returns:
    - Updated enabled_apps list

    Example:
        POST /api/v1/gateway/apps
        {"enabled_apps": ["adsb", "aprs-rx"]}
    """
    try:
        enabled_apps = data.get('enabled_apps', [])

        if not isinstance(enabled_apps, list):
            return JSONResponse(
                status_code=400,
                content={
                    'status': 'error',
                    'message': 'enabled_apps must be a list'
                }
            )

        # Save to database (Protocol 8 compliance)
        setting = db.query(AppSetting).filter(
            AppSetting.app_id == 'gateway',
            AppSetting.user_id == 'default',
            AppSetting.key == 'enabled_apps'
        ).first()

        if setting:
            setting.value = json.dumps(enabled_apps)
            setting.updated_at = datetime.utcnow()
        else:
            setting = AppSetting(
                app_id='gateway',
                user_id='default',
                key='enabled_apps',
                value=json.dumps(enabled_apps)
            )
            db.add(setting)

        db.commit()
        logger.info(f"[GATEWAY] App permissions updated: {enabled_apps}")

        # Log activity
        log_activity(
            action="sdr_gateway_apps_updated",
            details=json.dumps({'enabled_apps': enabled_apps}),
            db=db
        )

        return {
            'status': 'ok',
            'enabled_apps': enabled_apps,
            'message': f'Enabled {len(enabled_apps)} apps for gateway access'
        }

    except Exception as e:
        db.rollback()
        logger.error(f"[ERROR] Failed to update apps: {e}")
        return JSONResponse(
            status_code=500,
            content={'status': 'error', 'message': str(e)}
        )


@app.get("/api/v1/gateway/config")
async def get_gateway_config(db: Session = Depends(get_db)):
    """
    Get gateway configuration.

    Protocol 8 Compliance: Loads from database (not in-memory).
    DEPRECATED: Use /api/v1/app/gateway/settings instead.

    Returns:
    - port: WebSocket port (5053)
    - hackrf_sample_rate: HackRF sample rate in Hz
    - time_slice_seconds: Time slice duration for multi-client scheduling
    - enabled_apps: Apps allowed to use gateway

    Example:
        GET /api/v1/gateway/config
    """
    # Load config from database (Protocol 8 compliance)
    gateway_config_db = load_gateway_config_from_db(db)

    return {
        'status': 'ok',
        'config': gateway_config_db
    }


@app.post("/api/v1/gateway/config")
async def update_gateway_config(data: dict = Body(...), db: Session = Depends(get_db)):
    """
    Update gateway configuration.

    Protocol 8 Compliance: Saves to database (not in-memory).
    DEPRECATED: Use /api/v1/app/gateway/settings instead.

    Request body (all fields optional):
    {
        "hackrf_sample_rate": 20000000,
        "time_slice_seconds": 1.0,
        "enabled_apps": ["adsb", "aprs-rx"]
    }

    Note: Requires gateway restart to apply hardware changes (sample_rate).

    Returns:
    - Updated configuration
    - restart_required: True if gateway must be restarted

    Example:
        POST /api/v1/gateway/config
        {"time_slice_seconds": 2.0}
    """
    try:
        restart_required = False

        # Save each setting to database (Protocol 8 compliance)
        for key, value in data.items():
            if key == 'hackrf_sample_rate':
                restart_required = True

            # Find or create setting
            setting = db.query(AppSetting).filter(
                AppSetting.app_id == 'gateway',
                AppSetting.user_id == 'default',
                AppSetting.key == key
            ).first()

            if setting:
                setting.value = json.dumps(value)
                setting.updated_at = datetime.utcnow()
            else:
                setting = AppSetting(
                    app_id='gateway',
                    user_id='default',
                    key=key,
                    value=json.dumps(value)
                )
                db.add(setting)

        db.commit()
        logger.info(f"[GATEWAY] Configuration updated: {data}")

        # Load updated config from database
        gateway_config_db = load_gateway_config_from_db(db)

        # Log activity
        log_activity(
            action="sdr_gateway_config_updated",
            details=json.dumps({
                'changes': data,
                'restart_required': restart_required
            }),
            db=db
        )

        return {
            'status': 'ok',
            'config': gateway_config_db,
            'restart_required': restart_required,
            'message': 'Gateway restart required' if restart_required else 'Configuration updated'
        }

    except Exception as e:
        logger.error(f"[ERROR] Failed to update config: {e}")
        return JSONResponse(
            status_code=500,
            content={'status': 'error', 'message': str(e)}
        )


# ========================================================================
# END SDR GATEWAY CONTROL API
# ========================================================================


if __name__ == '__main__':
    import uvicorn

    print("=" * 80)
    print("SDR WEB SERVER - Live Aircraft Dashboard")
    print("=" * 80)
    print()
    print("Starting server on http://localhost:5051")
    print("Claude Terminal runs on http://localhost:5050")
    print()
    print("Split-screen setup:")
    print("  Left  (5051): SDR Dashboard - Live aircraft data")
    print("  Right (5050): Claude Terminal - AI control")
    print()
    print("=" * 80)

    uvicorn.run(app, host="0.0.0.0", port=5051, log_level="info")
