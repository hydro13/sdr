"""HTTP API of the aircraft page: antenna, range, history, alerts and registry."""

import asyncio
import logging
import os
from pathlib import Path
from typing import Callable, Optional
from urllib.parse import urlsplit

from dotenv import set_key
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field

from .adsb_history import ADSBHistory
from .aircraft_registry import AircraftRegistry

logger = logging.getLogger(__name__)


class Receiver(BaseModel):
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)


class SetupName(BaseModel):
    name: str = Field(min_length=1, max_length=100)


class AlertSettings(BaseModel):
    emergency: bool
    favourite: bool
    military: bool
    nearby: bool
    nearby_km: float = Field(gt=0, le=500)
    nearby_ft: int = Field(gt=0, le=60000)


def same_origin(request: Request):
    """
    Refuse other websites. The server allows them for its general API, but
    these answers reveal where the antenna, and so the user, is.
    """
    origin = request.headers.get('origin')
    if origin and urlsplit(origin).netloc != request.headers.get('host'):
        raise HTTPException(403, 'Only available to the dashboard itself')


def create_adsb_router(history: ADSBHistory, registry: AircraftRegistry,
                       get_decoder: Callable, env_file: Path) -> APIRouter:
    """get_decoder returns the ADS-B decoder in use, or None."""
    router = APIRouter(prefix='/api/adsb', dependencies=[Depends(same_origin)])

    async def change(method, *args):
        async with history.lock:
            return await asyncio.to_thread(method, *args)

    @router.get('/config')
    async def get_config():
        receiver = history.receiver
        return {
            'receiver': receiver and {'lat': receiver[0], 'lon': receiver[1]},
            'alerts': history.alert_settings,
            'registry': registry.status(),
        }

    @router.post('/receiver')
    async def set_receiver(receiver: Receiver):
        """Store the antenna position in the local .env file and use it right away."""
        position = (round(receiver.lat, 5), round(receiver.lon, 5))
        for key, value in zip(('SDR_RECEIVER_LAT', 'SDR_RECEIVER_LON'), position):
            set_key(env_file, key, str(value), quote_mode='never')
            os.environ[key] = str(value)
        await change(history.set_receiver, position)
        decoder = get_decoder()
        if decoder:
            decoder.receiver_position = position
            if decoder.positions:
                decoder.positions.receiver = position
        return {'status': 'ok'}

    @router.get('/trails')
    async def get_trails():
        return history.trails()

    @router.get('/setups')
    def get_setups():
        return history.setups()

    @router.post('/setups')
    async def start_setup(setup: SetupName):
        # Measurements so far belong to the old setup
        await change(history.flush)
        return {'id': await change(history.start_setup, setup.name)}

    @router.post('/setups/{setup_id}')
    async def rename_setup(setup_id: int, setup: SetupName):
        if not await change(history.rename_setup, setup_id, setup.name):
            raise HTTPException(404, 'Unknown setup')
        return {'status': 'ok'}

    @router.get('/flights')
    def get_flights(search: str = Query('', max_length=50), before: Optional[int] = None,
                    limit: int = Query(50, ge=1, le=200)):
        return history.flights(search.strip(), before, limit)

    @router.get('/flights/{flight_id}')
    def get_flight(flight_id: int):
        flight = history.flight(flight_id)
        if flight is None:
            raise HTTPException(404, 'Unknown flight')
        return flight

    @router.get('/statistics')
    def get_statistics(since: float = Query(ge=0), bucket: int = Query(3600, ge=3600, le=86400),
                       offset: int = Query(0, ge=-50400, le=50400)):
        since = max(since, history.clock() - 400 * bucket)
        return history.statistics(since, bucket, offset)

    @router.get('/alerts')
    def get_alerts(limit: int = Query(50, ge=1, le=200)):
        return history.alerts(limit)

    @router.post('/alerts/settings')
    async def set_alerts(settings: AlertSettings):
        await change(history.set_alert_settings, settings.model_dump())
        return {'status': 'ok'}

    @router.post('/favourites/{icao}')
    async def set_favourite(icao: str, on: bool):
        icao = icao.upper()
        if len(icao) != 6 or any(char not in '0123456789ABCDEF' for char in icao):
            raise HTTPException(422, 'Not an ICAO address')
        await change(history.set_favourite, icao, on)
        return {'status': 'ok'}

    @router.post('/registry/update')
    async def update_registry():
        """Download the aircraft lists. Progress is in registry.updating of /config."""
        if registry.status()['updating']:
            return {'status': 'ok'}
        try:
            await asyncio.to_thread(registry.update)
        except Exception as e:
            logger.error(f"[adsb] Registry update failed: {e}")
            raise HTTPException(502, 'Could not download the aircraft lists') from e
        return {'status': 'ok', **registry.status()}

    return router
