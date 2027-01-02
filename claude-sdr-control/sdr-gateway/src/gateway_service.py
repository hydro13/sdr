"""
SDR Gateway Service - Main Entry Point

Purpose: WebSocket gateway for HackRF SDR control
Phase: 2 (Multi-Client Time Slicing)
Status: PRODUCTION

Architecture:
    WebSocket Server → ClientManager → FrequencyScheduler → HackRF Backend → USB → HackRF One

Usage:
    python src/gateway_service.py

API:
    See docs/API_REFERENCE.md for protocol details
"""

import asyncio
import websockets
import json
import logging
import numpy as np
from datetime import datetime
from typing import Dict, Set, Optional, List

# Import HackRF backend
from gain_guard import GainGuard
from hackrf_backend import HackRFBackend, HackRFError, HackRFNotFoundError

# Import Phase 2 components
from client_manager import ClientManager
from frequency_scheduler import FrequencyScheduler

# Import Phase 4 components
from wideband_capture import WidebandCapture
from spectrum_analyzer import SpectrumAnalyzer

# Import Phase 5 database logging
from database_logger import DatabaseLogger

# Import TANK Edition components (Streaming-v2)
from conflict_detector import ConflictDetector
from tx_safety_manager import TXSafetyManager
from antenna_advisor import AntennaAdvisor

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger('sdr_gateway')

# Database logger (Phase 5)
db_logger = DatabaseLogger(user_id="sdr-gateway")


class SDRGateway:
    """
    Main SDR Gateway service

    Phase 4: Smart scheduling with wideband capture and spectrum analysis.
    """

    DEFAULT_BATCH_SAMPLES = 1_000_000

    def __init__(self, host='localhost', port=5053, time_slice=1.0, smart_mode=True):
        """
        Initialize SDR Gateway

        Args:
            host: WebSocket server host (default: localhost)
            port: WebSocket server port (default: 5053)
            time_slice: Time slice duration in seconds (default: 1.0)
            smart_mode: Enable Phase 4 smart scheduling (default: True)
        """
        self.host = host
        self.port = port
        self.time_slice = time_slice
        self.smart_mode_enabled = smart_mode

        # Phase 2 components
        self.client_manager = ClientManager()
        self.scheduler = FrequencyScheduler(default_time_slice=time_slice)

        # Initialize HackRF backend
        self.hackrf_backend = HackRFBackend()

        # Phase 2: HackRF mutex (NOT thread-safe!)
        self.hackrf_lock = asyncio.Lock()

        # Phase 4: Intelligence components
        self.wideband_capture: Optional[WidebandCapture] = None
        self.spectrum_analyzer = SpectrumAnalyzer(fft_size=4096)

        # TANK Edition: Conflict detection, TX safety, antenna advisor
        self.conflict_detector = ConflictDetector()
        self.tx_safety = TXSafetyManager()  # Uses default 30 min timeout
        self.antenna_advisor = AntennaAdvisor()

        # Phase 5.1: Streaming Mode state
        self.streaming_frequency = 100e6  # Default 100 MHz
        self.streaming_sample_rate = 20e6  # Default 20 MHz
        self.streaming_lna_gain = 16
        self.streaming_vga_gain = 20
        self.streaming_mode = 'iq_samples'  # Default: Looking Glass mode ('iq_samples' or 'spectrum_analysis')
        self.streaming_batch_samples = self.DEFAULT_BATCH_SAMPLES
        self.gain_guard: Optional[GainGuard] = None    # of the running stream
        self.streaming_active = False
        self.streaming_subscribers = []  # List of {websocket, client_id}
        self.streaming_task: Optional[asyncio.Task] = None

        # Background tasks
        self.scheduler_task: Optional[asyncio.Task] = None

        # Statistics
        self.started_at = None
        self.total_clients_served = 0
        self.total_samples_sent = 0
        self.wideband_mode_active = False
        self.wideband_saves = 0  # Count of retunes saved by wideband mode

        # Phase 5.1: Spectrum analysis data (for dashboard visualization)
        self.last_spectrum_data: Optional[Dict] = None

        logger.info(f"SDR Gateway initialized (Phase 4 - Smart Scheduling)")
        logger.info(f"  Listen: {host}:{port}")
        logger.info(f"  Time slice: {time_slice}s")
        logger.info(f"  Smart mode: {'enabled' if smart_mode else 'disabled'}")

    async def start(self):
        """
        Start the SDR Gateway service

        This starts:
        1. HackRF backend connection
        2. Scheduler background task (Phase 2)
        3. WebSocket server
        """
        logger.info("Starting SDR Gateway (Phase 2)...")

        # Connect to HackRF hardware
        hackrf_serial = None
        try:
            await self.hackrf_backend.connect()
            logger.info("✅ HackRF hardware ready")
            # Get HackRF serial number if available
            if hasattr(self.hackrf_backend, 'hackrf') and self.hackrf_backend.hackrf:
                hackrf_serial = getattr(self.hackrf_backend.hackrf, 'serial', None)
        except HackRFNotFoundError:
            logger.warning("⚠️  No HackRF device found - gateway will run in limited mode")
            logger.warning("   Install HackRF drivers and connect hardware to enable SDR functionality")
        except HackRFError as e:
            logger.warning(f"⚠️  HackRF initialization failed: {e}")
            logger.warning("   Gateway will run in limited mode")

        self.started_at = datetime.now()

        # Phase 5: Log gateway started event
        db_logger.log_started(
            hackrf_serial=hackrf_serial,
            version="4.0.0",
            port=self.port
        )

        # Start scheduler background task (Phase 2)
        # Note: Currently disabled - will enable after implementing streaming mode
        # self.scheduler_task = asyncio.create_task(self.scheduler_loop())
        # logger.info("✅ Scheduler task started")

        # Start WebSocket server (increase max_size for large IQ sample frames).
        # IQ noise does not compress; trying to costs most of a CPU core.
        async with websockets.serve(self.handler, self.host, self.port,
                                    max_size=20*1024*1024, compression=None):
            logger.info(f"✅ SDR Gateway listening on ws://{self.host}:{self.port}")
            logger.info("Waiting for clients...")
            await asyncio.Future()  # Run forever

    async def handler(self, websocket):
        """
        Handle individual WebSocket client connection (Phase 2)

        Args:
            websocket: WebSocket connection
        """
        client_addr = websocket.remote_address

        # Register client with ClientManager (Phase 2)
        client_id = self.client_manager.register_client(websocket)
        self.total_clients_served += 1

        logger.info(f"Client {client_id} connected from {client_addr}")

        try:
            # Send welcome message
            await websocket.send(json.dumps({
                'type': 'welcome',
                'message': 'Connected to SDR Gateway',
                'server_time': datetime.now().isoformat(),
                'phase': 4,
                'client_id': client_id,
                'time_slice': self.time_slice,
                'smart_mode': self.smart_mode_enabled,
                'status': 'ready'
            }))

            # Message loop
            async for message in websocket:
                try:
                    # Parse JSON command
                    command = json.loads(message)
                    logger.debug(f"Client {client_id} command: {command.get('action')}")

                    # Route to handler
                    await self.process_command(websocket, client_id, command)

                except json.JSONDecodeError:
                    await self.send_error(websocket, 'INVALID_JSON', 'Message is not valid JSON')
                except Exception as e:
                    logger.error(f"Error processing command: {e}")
                    await self.send_error(websocket, 'PROCESSING_ERROR', str(e))

        except websockets.ConnectionClosed:
            logger.info(f"Client {client_id} disconnected")
        except Exception as e:
            logger.error(f"Client {client_id} error: {e}")
        finally:
            # Unregister client from ClientManager (Phase 2)
            self.client_manager.unregister_client(client_id)

            # Remove from scheduler if present
            self.scheduler.remove_client(client_id)

            logger.info(f"Client {client_id} cleanup complete")

    async def process_command(self, websocket, client_id, command: Dict):
        """
        Process client command

        Args:
            websocket: Client WebSocket
            client_id: Client identifier
            command: Parsed JSON command
        """
        action = command.get('action')

        if action == 'request_frequency':
            await self.handle_request_frequency(websocket, client_id, command)

        elif action == 'stop':
            await self.handle_stop(websocket, client_id)

        elif action == 'get_status':
            await self.handle_get_status(websocket, client_id)

        # Phase 5.1: Streaming Mode commands
        elif action == 'start_stream':
            await self.handle_start_stream(websocket, client_id, command)

        elif action == 'stop_stream':
            await self.handle_stop_stream(websocket, client_id)

        elif action == 'change_frequency':
            await self.handle_change_frequency(websocket, client_id, command)

        # TANK Edition: TX Safety Manager commands
        elif action == 'unlock_admin_tx':
            await self.handle_unlock_admin_tx(websocket, client_id, command)

        elif action == 'confirm_antenna':
            await self.handle_confirm_antenna(websocket, client_id, command)

        elif action == 'request_tx':
            await self.handle_request_tx(websocket, client_id, command)

        elif action == 'revoke_tx_locks':
            await self.handle_revoke_tx_locks(websocket, client_id, command)

        # TANK Edition: Antenna Advisor commands
        elif action == 'get_antenna_list':
            await self.handle_get_antenna_list(websocket, client_id)

        elif action == 'get_antenna_recommendation':
            await self.handle_get_antenna_recommendation(websocket, client_id, command)

        elif action == 'get_multi_app_recommendations':
            await self.handle_get_multi_app_recommendations(websocket, client_id, command)

        elif action == 'update_antenna_inventory':
            await self.handle_update_antenna_inventory(websocket, client_id, command)

        elif action == 'calculate_telescopic_length':
            await self.handle_calculate_telescopic_length(websocket, client_id, command)

        elif action == 'calculate_multi_app_telescopic_compromise':
            await self.handle_calculate_multi_app_telescopic_compromise(websocket, client_id, command)

        # Phase 5.1: Spectrum Analysis (Dashboard)
        elif action == 'get_spectrum':
            await self.handle_get_spectrum(websocket, client_id, command)

        else:
            await self.send_error(
                websocket,
                'UNKNOWN_ACTION',
                f"Unknown action: {action}"
            )

    async def handle_request_frequency(self, websocket, client_id, command: Dict):
        """
        Handle frequency request command (Phase 4 - Smart Scheduling)

        Args:
            websocket: Client WebSocket
            client_id: Client identifier
            command: Command with frequency, sample_rate, gains
        """
        # Extract parameters
        frequency = command.get('frequency')
        sample_rate = command.get('sample_rate', 2_000_000)  # Default 2 MSPS
        lna_gain = command.get('lna_gain', 32)
        vga_gain = command.get('vga_gain', 40)
        priority = command.get('priority', 0)

        # Validate
        if not frequency:
            await self.send_error(websocket, 'MISSING_FREQUENCY', 'frequency parameter required')
            return

        if frequency < 1e6 or frequency > 6e9:
            await self.send_error(websocket, 'INVALID_FREQUENCY', 'Frequency must be 1 MHz - 6 GHz')
            return

        logger.info(f"Client {client_id} requesting {frequency/1e6:.3f} MHz @ {sample_rate/1e6} MSPS (priority: {priority})")

        # Update ClientManager with configuration
        self.client_manager.update_client_config(
            client_id,
            frequency=frequency,
            sample_rate=sample_rate,
            lna_gain=lna_gain,
            vga_gain=vga_gain
        )

        # Add/update client in scheduler
        if self.scheduler.get_client_count() == 0 or client_id not in [c for c in self.scheduler.client_configs.keys()]:
            self.scheduler.add_client(
                client_id,
                frequency=frequency,
                sample_rate=sample_rate,
                lna_gain=lna_gain,
                vga_gain=vga_gain,
                priority=priority
            )
        else:
            self.scheduler.update_client_config(
                client_id,
                frequency=frequency,
                sample_rate=sample_rate,
                lna_gain=lna_gain,
                vga_gain=vga_gain,
                priority=priority
            )

        # Check if HackRF is connected
        if not self.hackrf_backend.connected:
            await self.send_error(
                websocket,
                'HARDWARE_NOT_AVAILABLE',
                'HackRF hardware not connected. Install drivers and connect device.'
            )
            return

        # Phase 4: Check if wideband mode should be used
        if self.smart_mode_enabled and self.scheduler.get_client_count() >= 2:
            use_wideband, center_freq, wideband_clients = self.scheduler.should_use_wideband()

            if use_wideband and client_id in wideband_clients:
                # Use wideband capture mode
                await self.handle_wideband_request(websocket, client_id, command, center_freq, wideband_clients)
                return

        # Fallback: Phase 2 dedicated retune mode
        await self.handle_dedicated_request(websocket, client_id, command)

    async def handle_dedicated_request(self, websocket, client_id, command: Dict):
        """
        Handle request with dedicated SDR retune (Phase 2 mode)

        Args:
            websocket: Client WebSocket
            client_id: Client identifier
            command: Command with frequency, sample_rate, gains
        """
        frequency = command.get('frequency')
        sample_rate = command.get('sample_rate', 2_000_000)
        lna_gain = command.get('lna_gain', 32)
        vga_gain = command.get('vga_gain', 40)

        # Acquire HackRF lock (serializes access - HackRF NOT thread-safe!)
        async with self.hackrf_lock:
            try:
                # Configure HackRF
                await self.hackrf_backend.set_frequency(frequency)
                await self.hackrf_backend.set_sample_rate(sample_rate)
                await self.hackrf_backend.set_gains(lna_gain, vga_gain)

                # Send status confirmation
                await websocket.send(json.dumps({
                    'type': 'status',
                    'status': 'ok',
                    'message': f'Tuned to {frequency/1e6:.3f} MHz',
                    'frequency': frequency,
                    'sample_rate': sample_rate,
                    'lna_gain': lna_gain,
                    'vga_gain': vga_gain,
                    'client_id': client_id,
                    'mode': 'dedicated',
                    'queue_position': self.scheduler.get_queue_size()
                }))

                # Read and send IQ samples (0.5 second worth)
                num_samples = int(sample_rate // 2)
                samples = await self.hackrf_backend.read_samples(num_samples)

                # Send binary samples
                await websocket.send(samples)
                self.total_samples_sent += len(samples)

                # Update client statistics
                self.client_manager.update_client_stats(client_id, num_samples, len(samples))

                logger.info(f"[DEDICATED] Sent {len(samples)} bytes to client {client_id}")

            except HackRFError as e:
                logger.error(f"HackRF error: {e}")
                await self.send_error(websocket, 'HACKRF_ERROR', str(e))

    async def handle_wideband_request(self, websocket, client_id, command: Dict, center_freq: float, wideband_clients: List[str]):
        """
        Handle request with wideband capture mode (Phase 4)

        Args:
            websocket: Client WebSocket
            client_id: Client identifier
            command: Command with frequency, sample_rate, gains
            center_freq: Wideband center frequency
            wideband_clients: List of client IDs in this wideband group
        """
        frequency = command.get('frequency')
        sample_rate = command.get('sample_rate', 2_000_000)
        lna_gain = command.get('lna_gain', 32)
        vga_gain = command.get('vga_gain', 40)

        # Acquire HackRF lock
        async with self.hackrf_lock:
            try:
                # Check if we need to create/update wideband capture
                if self.wideband_capture is None or self.wideband_capture.center_freq != center_freq:
                    # Create new wideband capture
                    logger.info(f"[WIDEBAND] Creating wideband capture @ {center_freq/1e6:.3f} MHz")

                    self.wideband_capture = WidebandCapture(
                        center_freq=center_freq,
                        bandwidth=20e6,
                        sample_rate=20e6  # Max HackRF sample rate
                    )

                    # Add all clients in wideband group
                    for wideband_client_id in wideband_clients:
                        if wideband_client_id in self.scheduler.client_configs:
                            cfg = self.scheduler.client_configs[wideband_client_id]
                            self.wideband_capture.add_client(
                                wideband_client_id,
                                cfg['frequency'],
                                cfg['sample_rate'],
                                cfg['sample_rate']
                            )

                    # Configure HackRF for wideband
                    await self.hackrf_backend.set_frequency(center_freq)
                    await self.hackrf_backend.set_sample_rate(20e6)
                    await self.hackrf_backend.set_gains(lna_gain, vga_gain)

                    self.wideband_mode_active = True
                    self.wideband_saves += len(wideband_clients) - 1  # Saved retunes

                # Ensure this client is in wideband capture
                if client_id not in self.wideband_capture.get_clients():
                    self.wideband_capture.add_client(
                        client_id,
                        frequency,
                        sample_rate,
                        sample_rate
                    )

                # Capture wideband samples (0.5 second @ 20 MSPS)
                num_samples = int(20e6 // 2)  # 10M samples
                raw_samples = await self.hackrf_backend.read_samples(num_samples)

                # Process through wideband capture (DDC filtering)
                client_samples = self.wideband_capture.process_samples(raw_samples)

                # Send filtered samples to this client
                if client_id in client_samples:
                    filtered_samples = client_samples[client_id]

                    # Send status confirmation
                    await websocket.send(json.dumps({
                        'type': 'status',
                        'status': 'ok',
                        'message': f'Wideband mode: {frequency/1e6:.3f} MHz from {center_freq/1e6:.3f} MHz capture',
                        'frequency': frequency,
                        'sample_rate': sample_rate,
                        'lna_gain': lna_gain,
                        'vga_gain': vga_gain,
                        'client_id': client_id,
                        'mode': 'wideband',
                        'wideband_center': center_freq,
                        'wideband_clients': len(wideband_clients)
                    }))

                    # Send filtered samples
                    await websocket.send(filtered_samples)
                    self.total_samples_sent += len(filtered_samples)

                    # Update client statistics
                    self.client_manager.update_client_stats(client_id, len(filtered_samples) // 2, len(filtered_samples))

                    logger.info(f"[WIDEBAND] Sent {len(filtered_samples)} bytes to client {client_id} ({len(wideband_clients)} clients total)")

                else:
                    logger.error(f"Client {client_id} not in wideband capture output!")
                    await self.send_error(websocket, 'WIDEBAND_ERROR', 'Client not in wideband capture')

            except HackRFError as e:
                logger.error(f"HackRF error: {e}")
                await self.send_error(websocket, 'HACKRF_ERROR', str(e))
            except Exception as e:
                logger.error(f"Wideband processing error: {e}")
                await self.send_error(websocket, 'WIDEBAND_ERROR', str(e))

    async def handle_stop(self, websocket, client_id):
        """
        Handle stop command (backward compatible)

        Args:
            websocket: Client WebSocket
            client_id: Client identifier
        """
        logger.info(f"Client {client_id} stopping")

        # Try to unregister from streaming if subscribed
        await self.unregister_streaming_subscriber(client_id)

        await websocket.send(json.dumps({
            'type': 'status',
            'status': 'stopped',
            'message': 'Stopped receiving samples'
        }))

    async def handle_get_status(self, websocket, client_id):
        """
        Handle get_status command (Phase 2)

        Args:
            websocket: Client WebSocket
            client_id: Client identifier
        """
        uptime = datetime.now() - self.started_at if self.started_at else None

        # Get HackRF status
        hackrf_status = self.hackrf_backend.get_status()

        # Phase 2: Get ClientManager and Scheduler statistics
        client_stats = self.client_manager.get_stats()
        scheduler_stats = self.scheduler.get_stats()

        # Phase 4: Wideband stats
        wideband_stats = None
        if self.wideband_capture is not None:
            wideband_stats = self.wideband_capture.get_stats()

        status = {
            'type': 'status',
            'phase': 4,
            'gateway': {
                'uptime_seconds': uptime.total_seconds() if uptime else 0,
                'total_clients_served': self.total_clients_served,
                'total_samples_sent': self.total_samples_sent,
                'smart_mode': self.smart_mode_enabled,
                'wideband_mode_active': self.wideband_mode_active,
                'wideband_saves': self.wideband_saves
            },
            'clients': client_stats,
            'scheduler': scheduler_stats,
            'wideband': wideband_stats,
            'hackrf': hackrf_status
        }

        await websocket.send(json.dumps(status))

    # =================================================================
    # PHASE 5.1: Streaming Mode Handlers
    # =================================================================

    async def handle_start_stream(self, websocket, client_id, command: Dict):
        """
        Handle start_stream command (Phase 5.1 - Streaming Mode)

        Registers client as subscriber and starts continuous capture loop if needed.

        Args:
            websocket: Client WebSocket
            client_id: Client identifier
            command: Command with optional frequency, sample_rate, gains and
                batch_samples (samples per message; smaller means less delay)
        """
        # Extract parameters (optional - use current streaming config if not provided)
        frequency = command.get('frequency', self.streaming_frequency)
        sample_rate = command.get('sample_rate', self.streaming_sample_rate)
        lna_gain = command.get('lna_gain', self.streaming_lna_gain)
        vga_gain = command.get('vga_gain', self.streaming_vga_gain)
        mode = command.get('mode', 'iq_samples')  # Default: Looking Glass mode
        batch_samples = command.get('batch_samples', self.DEFAULT_BATCH_SAMPLES)

        # Validate frequency
        if frequency < 1e6 or frequency > 6e9:
            await self.send_error(websocket, 'INVALID_FREQUENCY', 'Frequency must be 1 MHz - 6 GHz')
            return

        if not isinstance(batch_samples, int) or not 4096 <= batch_samples <= 8_000_000:
            await self.send_error(websocket, 'INVALID_BATCH_SIZE', 'batch_samples must be 4096 - 8000000')
            return

        # Validate mode
        if mode not in ['iq_samples', 'spectrum_analysis']:
            await self.send_error(websocket, 'INVALID_MODE', f'Invalid mode: {mode}. Use iq_samples or spectrum_analysis')
            return

        # Check if HackRF is connected
        if not self.hackrf_backend.connected:
            await self.send_error(
                websocket,
                'HARDWARE_NOT_AVAILABLE',
                'HackRF hardware not connected. Install drivers and connect device.'
            )
            return

        logger.info(f"[STREAMING] Client {client_id} requesting stream @ {frequency/1e6:.3f} MHz")

        # TANK Edition: Check for conflicts before allowing subscription
        if self.streaming_active and frequency != self.streaming_frequency:
            # Different frequency requested while streaming
            from conflict_detector import StreamRequest

            request = StreamRequest(
                app_id=client_id,
                frequency=frequency,
                sample_rate=sample_rate,
                lna_gain=lna_gain,
                vga_gain=vga_gain,
                priority=5
            )

            active_apps = [sub['client_id'] for sub in self.streaming_subscribers]

            conflict_result = self.conflict_detector.check_request(
                request=request,
                active_frequency=self.streaming_frequency,
                active_apps=active_apps,
                streaming_active=self.streaming_active
            )

            if not conflict_result.can_serve:
                await self.send_error(websocket, 'STREAM_CONFLICT', conflict_result.reason)
                await websocket.send(json.dumps({
                    'type': 'conflict_info',
                    'conflict_type': conflict_result.conflict_type,
                    'reason': conflict_result.reason,
                    'resolution': conflict_result.resolution,
                    'alternatives': conflict_result.alternatives
                }))
                return

        # Register as subscriber
        await self.register_streaming_subscriber(websocket, client_id)

        # Update streaming config if parameters changed
        config_changed = (
            frequency != self.streaming_frequency or
            sample_rate != self.streaming_sample_rate or
            lna_gain != self.streaming_lna_gain or
            vga_gain != self.streaming_vga_gain
        )

        if config_changed and self.streaming_active:
            # Can't change config while streaming - would require restart
            logger.warning(f"[STREAMING] Config change requested while streaming - keeping current config")
        elif not self.streaming_active:
            # Apply new config before starting
            self.streaming_frequency = frequency
            self.streaming_sample_rate = sample_rate
            self.streaming_lna_gain = lna_gain
            self.streaming_vga_gain = vga_gain
            self.streaming_mode = mode  # Store streaming mode
            self.streaming_batch_samples = batch_samples

        # Start capture loop if not already running
        if not self.streaming_active:
            self.gain_guard = None
            self.streaming_active = True
            self.streaming_task = asyncio.create_task(self.continuous_capture_loop())
            logger.info(f"[STREAMING] Capture loop started")

        # Send confirmation
        await websocket.send(json.dumps({
            'type': 'status',
            'status': 'ok',
            'message': f'Streaming started at {frequency/1e6:.3f} MHz ({mode} mode)',
            'mode': mode,
            'frequency': self.streaming_frequency,
            'sample_rate': self.streaming_sample_rate,
            'lna_gain': self.streaming_lna_gain,
            'vga_gain': self.streaming_vga_gain,
            **self.gain_state(),
            'subscribers': len(self.streaming_subscribers)
        }))

    async def handle_stop_stream(self, websocket, client_id):
        """
        Handle stop_stream command (Phase 5.1)

        Unregisters client from streaming subscribers.

        Args:
            websocket: Client WebSocket
            client_id: Client identifier
        """
        logger.info(f"[STREAMING] Client {client_id} stopping stream")

        await self.unregister_streaming_subscriber(client_id)

        await websocket.send(json.dumps({
            'type': 'status',
            'status': 'stopped',
            'message': 'Streaming stopped',
            'remaining_subscribers': len(self.streaming_subscribers)
        }))

    async def handle_change_frequency(self, websocket, client_id, command: Dict):
        """
        Handle change_frequency command (Phase 5.1)

        Changes streaming frequency (requires stream restart).

        Args:
            websocket: Client WebSocket
            client_id: Client identifier
            command: Command with new frequency
        """
        frequency = command.get('frequency')

        if not frequency:
            await self.send_error(websocket, 'MISSING_FREQUENCY', 'frequency parameter required')
            return

        if frequency < 1e6 or frequency > 6e9:
            await self.send_error(websocket, 'INVALID_FREQUENCY', 'Frequency must be 1 MHz - 6 GHz')
            return

        logger.info(f"[STREAMING] Frequency change requested: {frequency/1e6:.3f} MHz")

        # Stop current stream
        if self.streaming_active:
            self.streaming_active = False
            if self.streaming_task:
                await self.streaming_task  # Wait for loop to stop

        # Update frequency
        self.streaming_frequency = frequency

        # Restart stream if we have subscribers
        if len(self.streaming_subscribers) > 0:
            self.streaming_active = True
            self.streaming_task = asyncio.create_task(self.continuous_capture_loop())
            logger.info(f"[STREAMING] Stream restarted at {frequency/1e6:.3f} MHz")

        # Notify all subscribers of frequency change
        for subscriber in self.streaming_subscribers:
            try:
                await subscriber['websocket'].send(json.dumps({
                    'type': 'frequency_changed',
                    'frequency': frequency
                }))
            except Exception as e:
                logger.error(f"[STREAMING] Error notifying subscriber: {e}")

        await websocket.send(json.dumps({
            'type': 'status',
            'status': 'ok',
            'message': f'Frequency changed to {frequency/1e6:.3f} MHz',
            'frequency': frequency
        }))

    # =================================================================
    # TANK EDITION: TX Safety Manager Handlers
    # =================================================================

    async def handle_unlock_admin_tx(self, websocket, client_id, command: Dict):
        """
        Unlock admin TX lock with password (Lock #1)

        Args:
            websocket: Client WebSocket
            client_id: Client identifier
            command: Command with admin_password
        """
        admin_password = command.get('admin_password')

        if not admin_password:
            await self.send_error(websocket, 'MISSING_PASSWORD', 'admin_password parameter required')
            return

        success = self.tx_safety.unlock_admin(admin_password)

        if success:
            await websocket.send(json.dumps({
                'type': 'tx_admin_unlocked',
                'message': 'Admin TX lock released',
                'locked': False,
                'client_id': client_id
            }))
        else:
            await self.send_error(websocket, 'INVALID_PASSWORD', 'Incorrect admin password')

    async def handle_confirm_antenna(self, websocket, client_id, command: Dict):
        """
        Confirm antenna connection with safety text (Lock #2)

        Args:
            websocket: Client WebSocket
            client_id: Client identifier
            command: Command with confirmation_text
        """
        confirmation_text = command.get('confirmation_text')

        if not confirmation_text:
            await self.send_error(websocket, 'MISSING_CONFIRMATION', 'confirmation_text parameter required')
            return

        success = self.tx_safety.confirm_antenna(confirmation_text)

        if success:
            await websocket.send(json.dumps({
                'type': 'antenna_confirmed',
                'message': 'Antenna confirmed (Lock #2 released)',
                'locked': False,
                'confirmation_text': confirmation_text,
                'client_id': client_id
            }))
        else:
            await self.send_error(websocket, 'INCORRECT_CONFIRMATION',
                                f'Expected: "{self.tx_safety.REQUIRED_CONFIRMATION_TEXT}"')

    async def handle_request_tx(self, websocket, client_id, command: Dict):
        """
        Request TX permission for specific frequency (Lock #3)

        Args:
            websocket: Client WebSocket
            client_id: Client identifier
            command: Command with frequency, duration
        """
        frequency = command.get('frequency')
        duration = command.get('duration', 300)  # Default 5 minutes

        if not frequency:
            await self.send_error(websocket, 'MISSING_FREQUENCY', 'frequency parameter required')
            return

        # Check all locks
        can_tx, locks_status = self.tx_safety.request_tx(client_id, frequency, duration)

        if can_tx:
            await websocket.send(json.dumps({
                'type': 'tx_granted',
                'message': f'TX permission granted for {frequency/1e6:.3f} MHz',
                'frequency': frequency,
                'duration': duration,
                'expires_at': locks_status['expires_at'].isoformat() if locks_status.get('expires_at') else None,
                'client_id': client_id
            }))
        else:
            # TX denied - send lock status
            await websocket.send(json.dumps({
                'type': 'tx_denied',
                'message': 'TX permission denied - check locks',
                'locks': locks_status,
                'client_id': client_id
            }))

    async def handle_revoke_tx_locks(self, websocket, client_id, command: Dict):
        """
        Emergency revoke all TX locks

        Args:
            websocket: Client WebSocket
            client_id: Client identifier
            command: Command (no parameters)
        """
        self.tx_safety.revoke_all()

        await websocket.send(json.dumps({
            'type': 'tx_locks_revoked',
            'message': 'All TX locks revoked (EMERGENCY STOP)',
            'client_id': client_id
        }))

    # =================================================================
    # TANK EDITION: Antenna Advisor Handlers
    # =================================================================

    async def handle_get_antenna_list(self, websocket, client_id):
        """
        Get list of all antennas

        Args:
            websocket: Client WebSocket
            client_id: Client identifier
        """
        antennas = self.antenna_advisor.get_antenna_list()

        await websocket.send(json.dumps({
            'type': 'antenna_list',
            'antennas': antennas,
            'count': len(antennas),
            'client_id': client_id
        }))

    async def handle_get_antenna_recommendation(self, websocket, client_id, command: Dict):
        """
        Get antenna recommendation for single frequency

        Args:
            websocket: Client WebSocket
            client_id: Client identifier
            command: Command with frequency, app_id, app_requirements
        """
        frequency = command.get('frequency')
        app_id = command.get('app_id', 'unknown')
        app_requirements = command.get('app_requirements', {})

        if not frequency:
            await self.send_error(websocket, 'MISSING_FREQUENCY', 'frequency parameter required')
            return

        recommendations = self.antenna_advisor.recommend_antenna(
            frequency=frequency,
            app_id=app_id,
            app_requirements=app_requirements
        )

        await websocket.send(json.dumps({
            'type': 'antenna_recommendation',
            'recommendations': recommendations,
            'count': len(recommendations),
            'query': {
                'frequency_mhz': frequency / 1e6,
                'app_id': app_id
            },
            'client_id': client_id
        }))

    async def handle_get_multi_app_recommendations(self, websocket, client_id, command: Dict):
        """
        Get antenna recommendations for multiple apps

        Args:
            websocket: Client WebSocket
            client_id: Client identifier
            command: Command with frequency_requests
        """
        frequency_requests = command.get('frequency_requests')

        if not frequency_requests:
            await self.send_error(websocket, 'MISSING_REQUESTS', 'frequency_requests parameter required')
            return

        result = self.antenna_advisor.recommend_multi_app(frequency_requests)

        await websocket.send(json.dumps({
            'type': 'multi_app_antenna_recommendations',
            'strategy': result['strategy'],
            'reasoning': result['reasoning'],
            'recommendations': result['recommendations'],
            'client_id': client_id
        }))

    async def handle_update_antenna_inventory(self, websocket, client_id, command: Dict):
        """
        Update user antenna inventory (owned, rating, notes)

        Args:
            websocket: Client WebSocket
            client_id: Client identifier
            command: Command with antenna_id, owned, rating, notes
        """
        antenna_id = command.get('antenna_id')
        owned = command.get('owned')
        rating = command.get('rating')
        notes = command.get('notes')

        if not antenna_id:
            await self.send_error(websocket, 'MISSING_ANTENNA_ID', 'antenna_id parameter required')
            return

        self.antenna_advisor.update_user_inventory(
            antenna_id=antenna_id,
            owned=owned,
            rating=rating,
            notes=notes
        )

        await websocket.send(json.dumps({
            'type': 'antenna_inventory_updated',
            'antenna_id': antenna_id,
            'owned': owned,
            'rating': rating,
            'notes': notes,
            'message': f'Antenna inventory updated: {antenna_id}',
            'client_id': client_id
        }))

    async def handle_calculate_telescopic_length(self, websocket, client_id, command: Dict):
        """
        Calculate optimal telescopic antenna length

        Args:
            websocket: Client WebSocket
            client_id: Client identifier
            command: Command with frequency
        """
        frequency = command.get('frequency')

        if not frequency:
            await self.send_error(websocket, 'MISSING_FREQUENCY', 'frequency parameter required')
            return

        result = self.antenna_advisor.calculate_telescopic_length(frequency)

        await websocket.send(json.dumps({
            'type': 'telescopic_length',
            'frequency_mhz': frequency / 1e6,
            'wavelength_cm': result['wavelength_cm'],
            'quarter_wave_cm': result['quarter_wave_cm'],
            'optimal_length_cm': result['optimal_length_cm'],
            'instruction': result['instruction'],
            'client_id': client_id
        }))

    async def handle_calculate_multi_app_telescopic_compromise(self, websocket, client_id, command: Dict):
        """
        Calculate compromise telescopic length for multiple apps

        Args:
            websocket: Client WebSocket
            client_id: Client identifier
            command: Command with frequency_requests, antenna_id
        """
        frequency_requests = command.get('frequency_requests')
        antenna_id = command.get('antenna_id', 'hackrf-ant500')

        if not frequency_requests:
            await self.send_error(websocket, 'MISSING_REQUESTS', 'frequency_requests parameter required')
            return

        result = self.antenna_advisor.calculate_multi_app_compromise(
            frequency_requests=frequency_requests,
            antenna_id=antenna_id
        )

        await websocket.send(json.dumps({
            'type': 'multi_app_telescopic_compromise',
            'strategy': result['strategy'],
            'apps': result['apps'],
            'compromise_length_cm': result.get('compromise_length_cm'),
            'instruction': result.get('instruction'),
            'note': result.get('note'),
            'reasoning': result.get('reasoning'),
            'trade_offs': result.get('trade_offs', []),
            'warnings': result.get('warnings', []),
            'client_id': client_id
        }))

    # =================================================================
    # PHASE 5.1: Streaming Mode Helper Functions
    # =================================================================

    def gain_state(self) -> Dict:
        """How much the gain is lowered because of strong signals."""
        guard = self.gain_guard if self.streaming_active else None
        return {
            'lowered_db': guard.lowered_db if guard else 0,
            'overloaded': guard.overloaded if guard else False,
        }

    async def register_streaming_subscriber(self, websocket, client_id):
        """Register client as streaming subscriber"""
        self.streaming_subscribers.append({
            'websocket': websocket,
            'client_id': client_id
        })
        logger.info(f"[STREAMING] Subscriber {client_id} registered (total: {len(self.streaming_subscribers)})")

    async def unregister_streaming_subscriber(self, client_id):
        """Unregister client from streaming subscribers"""
        self.streaming_subscribers = [
            sub for sub in self.streaming_subscribers
            if sub['client_id'] != client_id
        ]
        logger.info(f"[STREAMING] Subscriber removed (remaining: {len(self.streaming_subscribers)})")

        # Auto-stop streaming when no subscribers remain
        if len(self.streaming_subscribers) == 0 and self.streaming_active:
            logger.info(f"[STREAMING] No more subscribers - stopping stream")
            self.streaming_active = False
            # Task will stop naturally when loop checks streaming_active

    async def continuous_capture_loop(self):
        """
        Continuous capture loop for streaming mode (Phase 5.1)

        Captures samples continuously and broadcasts to all subscribers.
        Runs until streaming_active becomes False or error occurs.
        """
        logger.info(f"[STREAMING] Continuous capture loop starting")
        logger.info(f"[STREAMING] Configured: {self.streaming_frequency/1e6:.3f} MHz @ {self.streaming_sample_rate/1e6:.1f} MSPS")

        batch_count = 0
        num_samples = self.streaming_batch_samples
        log_every = max(1, round(10 * self.streaming_sample_rate / num_samples))  # ~10 s

        try:
            async with self.hackrf_lock:
                # Configure HackRF (these are ASYNC methods - await directly!)
                await self.hackrf_backend.set_frequency(self.streaming_frequency)
                await self.hackrf_backend.set_sample_rate(self.streaming_sample_rate)
                await self.hackrf_backend.set_gains(self.streaming_lna_gain, self.streaming_vga_gain)

                guard = self.gain_guard = GainGuard(
                    self.streaming_lna_gain, self.streaming_vga_gain, self.streaming_sample_rate)
                logger.info(f"[STREAMING] HackRF configured - starting continuous capture")

                # The receiver stays on, so nothing is missed between batches
                await self.hackrf_backend.start_stream()
                try:
                    while self.streaming_active:
                        batch_count += 1

                        samples = await self.hackrf_backend.read_stream(num_samples)

                        notice = None
                        if guard.check(samples):
                            await self.hackrf_backend.set_gains(*guard.gains())
                            notice = json.dumps({'type': 'gain', **self.gain_state()})
                            logger.info(f"[STREAMING] Gain lowered by {guard.lowered_db} dB"
                                        f"{', still too strong' if guard.overloaded else ''}")

                        # @anchor: gateway-streaming-mode-branching
                        # Mode-specific processing
                        if self.streaming_mode == 'iq_samples':
                            # Looking Glass mode: Send raw IQ samples (bytes)
                            message_data = samples

                        elif self.streaming_mode == 'spectrum_analysis':
                            # Gateway Spectrum mode: Compute FFT and send spectrum data (JSON)

                            # Convert bytes to complex numpy array
                            samples_raw = np.frombuffer(samples, dtype=np.int8)
                            i_samples = samples_raw[::2]  # Even indices = I
                            q_samples = samples_raw[1::2]  # Odd indices = Q
                            iq_complex = (i_samples + 1j * q_samples).astype(np.complex64) / 128.0

                            # Compute power spectrum
                            freqs, power_db = self.spectrum_analyzer.compute_power_spectrum(
                                iq_samples=iq_complex,
                                sample_rate=self.streaming_sample_rate,
                                apply_window=True
                            )

                            # Detect signals
                            signals = self.spectrum_analyzer.detect_signals(
                                power_db=power_db,
                                threshold_db=-60,
                                min_distance=10
                            )

                            # Estimate noise floor
                            noise_floor = self.spectrum_analyzer.estimate_noise_floor(
                                power_db=power_db,
                                method='median'
                            )

                            # Build JSON message
                            message_data = json.dumps({
                                'type': 'spectrum_data',
                                'center_frequency': self.streaming_frequency,
                                'sample_rate': self.streaming_sample_rate,
                                'frequencies': freqs.tolist(),
                                'power_db': power_db.tolist(),
                                'signals': [
                                    {'frequency': freq, 'power': pwr}
                                    for _, freq, pwr in signals
                                ],
                                'noise_floor': float(noise_floor)
                            })

                        # Broadcast to all subscribers
                        disconnected = []
                        for subscriber in self.streaming_subscribers:
                            try:
                                if notice:
                                    await subscriber['websocket'].send(notice)
                                await subscriber['websocket'].send(message_data)
                            except Exception as e:
                                logger.error(f"[STREAMING] Error sending to {subscriber['client_id']}: {e}")
                                disconnected.append(subscriber['client_id'])

                        # Remove disconnected subscribers
                        for client_id in disconnected:
                            await self.unregister_streaming_subscriber(client_id)

                        if batch_count % log_every == 0:
                            logger.info(f"[STREAMING] Batch {batch_count}: {len(samples)} bytes -> {len(self.streaming_subscribers)} subscribers, "
                                        f"{self.hackrf_backend.stream_bytes_dropped} bytes dropped")
                finally:
                    await self.hackrf_backend.stop_stream()

                logger.info(f"[STREAMING] Continuous capture loop stopped (batches: {batch_count})")

        except Exception as e:
            logger.error(f"[STREAMING] Capture loop error: {e}")
            self.streaming_active = False

        # Cleanup
        self.streaming_task = None

    # =================================================================
    # PHASE 5.1: Spectrum Analysis (Dashboard Visualization)
    # =================================================================

    # @anchor: gateway-spectrum-capture
    async def capture_spectrum_sample(self, sample_count: int = 262144, frequency_hz: float = None) -> bool:
        """
        Capture spectrum sample for analysis (for dashboard visualization)

        Called on-demand to analyze current spectrum conditions.
        Results available via get_spectrum_data().

        Args:
            sample_count: Number of IQ samples to capture (default: 256K)

        Returns:
            True if capture successful, False otherwise

        Note:
            This is Gateway's INTERNAL spectrum analysis (not user-facing analyzer).
            For user-facing spectrum analyzer, see Looking Glass app.
        """
        # Debug: Log connection state
        logger.info(f"[SPECTRUM] Connection check: started_at={self.started_at is not None}, "
                   f"hackrf_backend={self.hackrf_backend is not None}, "
                   f"hackrf_connected={self.hackrf_backend.connected if self.hackrf_backend else 'N/A'}")

        if not self.started_at or not self.hackrf_backend or not self.hackrf_backend.connected:
            logger.warning("[SPECTRUM] Cannot capture - Gateway not running or HackRF not connected")
            logger.warning(f"[SPECTRUM] State: started={self.started_at is not None}, "
                          f"backend_exists={self.hackrf_backend is not None}, "
                          f"hackrf_connected={self.hackrf_backend.connected if self.hackrf_backend else False}")
            return False

        try:
            async with self.hackrf_lock:
                # Get current HackRF configuration (use defaults if not set)
                hackrf_status = self.hackrf_backend.get_status()

                # Use provided frequency if given, otherwise use HackRF current frequency or default
                if frequency_hz is not None:
                    center_freq = frequency_hz
                    logger.info(f"[SPECTRUM] Using requested frequency: {center_freq/1e6:.3f} MHz")
                else:
                    center_freq = hackrf_status.get('frequency') or 100e6
                    logger.info(f"[SPECTRUM] Using HackRF current frequency: {center_freq/1e6:.3f} MHz")

                sample_rate = hackrf_status.get('sample_rate') or 20e6

                # Configure HackRF before capturing
                await self.hackrf_backend.set_frequency(center_freq)
                await self.hackrf_backend.set_sample_rate(sample_rate)

                # Capture wideband sample
                logger.info(f"[SPECTRUM] Capturing {sample_count} samples at {center_freq/1e6:.3f} MHz")
                iq_samples = await self.hackrf_backend.read_samples(sample_count)

                if iq_samples is None or len(iq_samples) == 0:
                    logger.warning("[SPECTRUM] Empty samples received")
                    return False

                # Convert bytes to complex numpy array
                # HackRF returns int8 I/Q pairs: [I, Q, I, Q, ...]
                samples_raw = np.frombuffer(iq_samples, dtype=np.int8)
                i_samples = samples_raw[::2]  # Even indices = I
                q_samples = samples_raw[1::2]  # Odd indices = Q
                iq_complex = (i_samples + 1j * q_samples).astype(np.complex64) / 128.0

                if iq_complex is None or len(iq_complex) == 0:
                    logger.warning("[SPECTRUM] Empty complex samples after conversion")
                    return False

                # Compute power spectrum
                freqs, power_db = self.spectrum_analyzer.compute_power_spectrum(
                    iq_samples=iq_complex,
                    sample_rate=sample_rate,
                    apply_window=True
                )

                # Detect signals
                signals = self.spectrum_analyzer.detect_signals(
                    power_db=power_db,
                    threshold_db=-60,
                    min_distance=10
                )

                # Estimate noise floor
                noise_floor = self.spectrum_analyzer.estimate_noise_floor(
                    power_db=power_db,
                    method='median'
                )

                # Find quiet frequencies (for recommendations)
                quiet_channels = self.spectrum_analyzer.find_quiet_frequencies(
                    power_db=power_db,
                    freqs=freqs,
                    num_channels=5,
                    channel_width=2e6
                )

                # Store results (convert numpy arrays to lists for JSON serialization)
                self.last_spectrum_data = {
                    'timestamp': datetime.now().isoformat(),
                    'center_frequency': center_freq,
                    'sample_rate': sample_rate,
                    'frequencies': freqs.tolist(),
                    'power_db': power_db.tolist(),
                    'signals': [
                        {'frequency': freq, 'power': pwr}
                        for _, freq, pwr in signals
                    ],
                    'noise_floor': float(noise_floor),
                    'quiet_channels': [
                        {'frequency': freq, 'power': pwr}
                        for freq, pwr in quiet_channels
                    ],
                    'sample_count': sample_count
                }

                logger.info(f"[SPECTRUM] Analysis complete: {len(signals)} signals detected, noise floor {noise_floor:.1f} dBFS")
                return True

        except Exception as e:
            logger.error(f"[SPECTRUM] Capture failed: {e}")
            return False

    # @anchor: gateway-get-spectrum-data
    def get_spectrum_data(self) -> Optional[Dict]:
        """
        Get latest spectrum analysis data

        Returns:
            Dictionary with spectrum data or None if not available

        Data structure:
            {
                'timestamp': ISO timestamp,
                'center_frequency': Center frequency (Hz),
                'sample_rate': Sample rate (Hz),
                'frequencies': List of frequency bins (Hz),
                'power_db': Power spectrum (dBFS),
                'signals': List of detected peaks [{frequency, power}],
                'noise_floor': Noise floor estimate (dBFS),
                'quiet_channels': List of quiet frequencies [{frequency, power}],
                'sample_count': Number of samples analyzed
            }
        """
        return self.last_spectrum_data

    # @anchor: gateway-handle-get-spectrum
    async def handle_get_spectrum(self, websocket, client_id, command: Dict):
        """
        Handle get_spectrum command (Phase 5.1 - Dashboard visualization)

        Captures fresh spectrum analysis and returns results.

        Args:
            websocket: Client WebSocket
            client_id: Client identifier
            command: Command dictionary (may contain 'sample_count' and 'frequency_mhz')

        Response:
            {
                'type': 'spectrum_data',
                'data': {spectrum analysis results},
                'timestamp': ISO timestamp
            }
        """
        sample_count = command.get('sample_count', 262144)  # Default 256K samples
        frequency_mhz = command.get('frequency_mhz', 100.0)  # Default 100 MHz
        frequency_hz = int(frequency_mhz * 1e6)  # Convert MHz to Hz

        logger.info(f"[SPECTRUM] Client {client_id} requested spectrum analysis at {frequency_mhz} MHz")

        # Capture fresh spectrum sample with requested frequency
        success = await self.capture_spectrum_sample(sample_count=sample_count, frequency_hz=frequency_hz)

        if success:
            spectrum_data = self.get_spectrum_data()
            await websocket.send(json.dumps({
                'type': 'spectrum_data',
                'data': spectrum_data,
                'timestamp': datetime.now().isoformat()
            }))
            logger.info(f"[SPECTRUM] Sent spectrum data to client {client_id}")
        else:
            await self.send_error(
                websocket,
                'SPECTRUM_CAPTURE_FAILED',
                'Failed to capture spectrum data - Gateway may not be running or HackRF unavailable'
            )

    # =================================================================
    # Error Handler
    # =================================================================

    async def send_error(self, websocket, error_code: str, message: str):
        """
        Send error message to client

        Args:
            websocket: Client WebSocket
            error_code: Error code (e.g., 'INVALID_JSON')
            message: Human-readable error message
        """
        await websocket.send(json.dumps({
            'type': 'error',
            'error_code': error_code,
            'message': message,
            'timestamp': datetime.now().isoformat()
        }))


async def main():
    """Main entry point"""
    gateway = SDRGateway()

    try:
        await gateway.start()
    except KeyboardInterrupt:
        logger.info("Shutting down (Ctrl+C)")
    except Exception as e:
        logger.error(f"Fatal error: {e}")

        # Phase 5: Log fatal error
        import traceback
        db_logger.log_error(
            error_type=type(e).__name__,
            message=str(e),
            traceback=traceback.format_exc()
        )
        raise
    finally:
        # Calculate uptime
        uptime_seconds = 0
        if gateway.started_at:
            uptime = datetime.now() - gateway.started_at
            uptime_seconds = uptime.total_seconds()

        # Phase 5: Log gateway stopped
        db_logger.log_stopped(uptime_seconds=uptime_seconds)

        # Cleanup HackRF connection
        if gateway.hackrf_backend:
            await gateway.hackrf_backend.disconnect()

        logger.info(f"Gateway stopped (uptime: {uptime_seconds:.1f}s)")


if __name__ == '__main__':
    print("=" * 60)
    print("SDR Gateway Service v4.0.0 (Phase 4 - Smart Scheduling)")
    print("=" * 60)
    print()
    print("This service provides:")
    print("  - WebSocket server on ws://localhost:5053")
    print("  - HackRF One SDR control (1 MHz - 6 GHz)")
    print("  - IQ sample streaming (up to 20 MSPS)")
    print("  - Multi-client time-slicing")
    print("  - Client priority management")
    print("  - Wideband capture (Phase 4 NEW!)")
    print("  - Smart frequency grouping (Phase 4 NEW!)")
    print("  - Spectrum analysis (Phase 4 NEW!)")
    print()
    print("Hardware Requirements:")
    print("  - HackRF One connected via USB")
    print("  - libhackrf system library installed")
    print("  - Proper USB drivers (Zadig on Windows)")
    print()
    print("Press Ctrl+C to stop")
    print("=" * 60)
    print()

    asyncio.run(main())
