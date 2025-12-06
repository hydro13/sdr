     1→"""
     2→SDR Gateway Service - Main Entry Point
     3→
     4→Purpose: WebSocket gateway for HackRF SDR control
     5→Phase: 2 (Multi-Client Time Slicing)
     6→Status: PRODUCTION
     7→
     8→Architecture:
     9→    WebSocket Server → ClientManager → FrequencyScheduler → HackRF Backend → USB → HackRF One
    10→
    11→Usage:
    12→    python src/gateway_service.py
    13→
    14→API:
    15→    See docs/API_REFERENCE.md for protocol details
    16→"""
    17→
    18→import asyncio
    19→import websockets
    20→import json
    21→import logging
    22→from datetime import datetime
    23→from typing import Dict, Set, Optional, List
    24→
    25→# Import HackRF backend
    26→from hackrf_backend import HackRFBackend, HackRFError, HackRFNotFoundError
    27→
    28→# Import Phase 2 components
    29→from client_manager import ClientManager
    30→from frequency_scheduler import FrequencyScheduler
    31→
    32→# Import Phase 4 components
    33→from wideband_capture import WidebandCapture
    34→from spectrum_analyzer import SpectrumAnalyzer
    35→
    36→# Import Phase 5 database logging
    37→from database_logger import DatabaseLogger
    38→
    39→# Configure logging
    40→logging.basicConfig(
    41→    level=logging.INFO,
    42→    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    43→)
    44→logger = logging.getLogger('sdr_gateway')
    45→
    46→# Database logger (Phase 5)
    47→db_logger = DatabaseLogger(user_id="sdr-gateway")
    48→
    49→
    50→class SDRGateway:
    51→    """
    52→    Main SDR Gateway service
    53→
    54→    Phase 4: Smart scheduling with wideband capture and spectrum analysis.
    55→    """
    56→
    57→    def __init__(self, host='localhost', port=5053, time_slice=1.0, smart_mode=True):
    58→        """
    59→        Initialize SDR Gateway
    60→
    61→        Args:
    62→            host: WebSocket server host (default: localhost)
    63→            port: WebSocket server port (default: 5053)
    64→            time_slice: Time slice duration in seconds (default: 1.0)
    65→            smart_mode: Enable Phase 4 smart scheduling (default: True)
    66→        """
    67→        self.host = host
    68→        self.port = port
    69→        self.time_slice = time_slice
    70→        self.smart_mode_enabled = smart_mode
    71→
    72→        # Phase 2 components
    73→        self.client_manager = ClientManager()
    74→        self.scheduler = FrequencyScheduler(default_time_slice=time_slice)
    75→
    76→        # Initialize HackRF backend
    77→        self.hackrf_backend = HackRFBackend()
    78→
    79→        # Phase 2: HackRF mutex (NOT thread-safe!)
    80→        self.hackrf_lock = asyncio.Lock()
    81→
    82→        # Phase 4: Intelligence components
    83→        self.wideband_capture: Optional[WidebandCapture] = None
    84→        self.spectrum_analyzer = SpectrumAnalyzer(fft_size=4096)
    85→
    86→        # Background tasks
    87→        self.scheduler_task: Optional[asyncio.Task] = None
    88→
    89→        # Statistics
    90→        self.started_at = None
    91→        self.total_clients_served = 0
    92→        self.total_samples_sent = 0
    93→        self.wideband_mode_active = False
    94→        self.wideband_saves = 0  # Count of retunes saved by wideband mode
    95→
    96→        logger.info(f"SDR Gateway initialized (Phase 4 - Smart Scheduling)")
    97→        logger.info(f"  Listen: {host}:{port}")
    98→        logger.info(f"  Time slice: {time_slice}s")
    99→        logger.info(f"  Smart mode: {'enabled' if smart_mode else 'disabled'}")
   100→
   101→    async def start(self):
   102→        """
   103→        Start the SDR Gateway service
   104→
   105→        This starts:
   106→        1. HackRF backend connection
   107→        2. Scheduler background task (Phase 2)
   108→        3. WebSocket server
   109→        """
   110→        logger.info("Starting SDR Gateway (Phase 2)...")
   111→
   112→        # Connect to HackRF hardware
   113→        hackrf_serial = None
   114→        try:
   115→            await self.hackrf_backend.connect()
   116→            logger.info("✅ HackRF hardware ready")
   117→            # Get HackRF serial number if available
   118→            if hasattr(self.hackrf_backend, 'hackrf') and self.hackrf_backend.hackrf:
   119→                hackrf_serial = getattr(self.hackrf_backend.hackrf, 'serial', None)
   120→        except HackRFNotFoundError:
   121→            logger.warning("⚠️  No HackRF device found - gateway will run in limited mode")
   122→            logger.warning("   Install HackRF drivers and connect hardware to enable SDR functionality")
   123→        except HackRFError as e:
   124→            logger.warning(f"⚠️  HackRF initialization failed: {e}")
   125→            logger.warning("   Gateway will run in limited mode")
   126→
   127→        self.started_at = datetime.now()
   128→
   129→        # Phase 5: Log gateway started event
   130→        db_logger.log_started(
   131→            hackrf_serial=hackrf_serial,
   132→            version="4.0.0",
   133→            port=self.port
   134→        )
   135→
   136→        # Start scheduler background task (Phase 2)
   137→        # Note: Currently disabled - will enable after implementing streaming mode
   138→        # self.scheduler_task = asyncio.create_task(self.scheduler_loop())
   139→        # logger.info("✅ Scheduler task started")
   140→
   141→        # Start WebSocket server (increase max_size for large IQ sample frames)
   142→        async with websockets.serve(self.handler, self.host, self.port, max_size=20*1024*1024):
   143→            logger.info(f"✅ SDR Gateway listening on ws://{self.host}:{self.port}")
   144→            logger.info("Waiting for clients...")
   145→            await asyncio.Future()  # Run forever
   146→
   147→    async def handler(self, websocket):
   148→        """
   149→        Handle individual WebSocket client connection (Phase 2)
   150→
   151→        Args:
   152→            websocket: WebSocket connection
   153→        """
   154→        client_addr = websocket.remote_address
   155→
   156→        # Register client with ClientManager (Phase 2)
   157→        client_id = self.client_manager.register_client(websocket)
   158→        self.total_clients_served += 1
   159→
   160→        logger.info(f"Client {client_id} connected from {client_addr}")
   161→
   162→        try:
   163→            # Send welcome message
   164→            await websocket.send(json.dumps({
   165→                'type': 'welcome',
   166→                'message': 'Connected to SDR Gateway',
   167→                'server_time': datetime.now().isoformat(),
   168→                'phase': 4,
   169→                'client_id': client_id,
   170→                'time_slice': self.time_slice,
   171→                'smart_mode': self.smart_mode_enabled,
   172→                'status': 'ready'
   173→            }))
   174→
   175→            # Message loop
   176→            async for message in websocket:
   177→                try:
   178→                    # Parse JSON command
   179→                    command = json.loads(message)
   180→                    logger.debug(f"Client {client_id} command: {command.get('action')}")
   181→
   182→                    # Route to handler
   183→                    await self.process_command(websocket, client_id, command)
   184→
   185→                except json.JSONDecodeError:
   186→                    await self.send_error(websocket, 'INVALID_JSON', 'Message is not valid JSON')
   187→                except Exception as e:
   188→                    logger.error(f"Error processing command: {e}")
   189→                    await self.send_error(websocket, 'PROCESSING_ERROR', str(e))
   190→
   191→        except websockets.ConnectionClosed:
   192→            logger.info(f"Client {client_id} disconnected")
   193→        except Exception as e:
   194→            logger.error(f"Client {client_id} error: {e}")
   195→        finally:
   196→            # Unregister client from ClientManager (Phase 2)
   197→            self.client_manager.unregister_client(client_id)
   198→
   199→            # Remove from scheduler if present
   200→            self.scheduler.remove_client(client_id)
   201→
   202→            logger.info(f"Client {client_id} cleanup complete")
   203→
   204→    async def register_streaming_subscriber(self, websocket, client_id: str):
        """
        Register a WebSocket client as streaming subscriber (Phase 5.1)

        Args:
            websocket: WebSocket connection
            client_id: Client identifier
        """
        subscriber_info = {
            'websocket': websocket,
            'client_id': client_id,
            'registered_at': datetime.now()
        }
        self.streaming_subscribers.append(subscriber_info)

        logger.info(f"[STREAMING] Subscriber {client_id} registered (total: {len(self.streaming_subscribers)})")

        # Send current stream config
        await websocket.send(json.dumps({
            'type': 'stream_config',
            'frequency': self.streaming_frequency,
            'sample_rate': self.streaming_sample_rate,
            'lna_gain': self.streaming_lna_gain,
            'vga_gain': self.streaming_vga_gain,
            'streaming_active': self.streaming_active
        }))

    async def unregister_streaming_subscriber(self, client_id: str):
        """
        Remove client from streaming subscribers (Phase 5.1)

        Args:
            client_id: Client identifier to remove
        """
        self.streaming_subscribers = [
            sub for sub in self.streaming_subscribers
            if sub['client_id'] != client_id
        ]

        logger.info(f"[STREAMING] Subscriber {client_id} removed (remaining: {len(self.streaming_subscribers)})")

        # Stop streaming if no more subscribers
        if len(self.streaming_subscribers) == 0 and self.streaming_active:
            logger.info("[STREAMING] No more subscribers - stopping stream")
            self.streaming_active = False

    async def continuous_capture_loop(self):
        """
        Continuous sample capture and broadcast loop (Phase 5.1)

        This eliminates the HackRF freeze bug by:
        - Starting RX once at beginning
        - Reading samples continuously (no stop/start cycles)
        - Broadcasting to all subscribers
        - Stopping RX once at end

        Runs as background task while streaming_active is True.
        """
        logger.info("[STREAMING] Starting continuous capture loop")

        # Acquire HackRF lock for entire streaming session
        async with self.hackrf_lock:
            try:
                # Configure HackRF once
                await self.hackrf_backend.set_frequency(self.streaming_frequency)
                await self.hackrf_backend.set_sample_rate(self.streaming_sample_rate)
                await self.hackrf_backend.set_gains(self.streaming_lna_gain, self.streaming_vga_gain)

                logger.info(f"[STREAMING] Configured: {self.streaming_frequency/1e6:.3f} MHz @ {self.streaming_sample_rate/1e6} MSPS")

                # Main capture loop - runs until streaming_active = False
                batch_count = 0
                while self.streaming_active:
                    try:
                        # Check if we have subscribers
                        if len(self.streaming_subscribers) == 0:
                            logger.warning("[STREAMING] No subscribers - pausing capture")
                            await asyncio.sleep(0.5)
                            continue

                        # Capture samples (0.5 second batch)
                        num_samples = int(self.streaming_sample_rate // 2)
                        samples = await self.hackrf_backend.read_samples(num_samples)

                        batch_count += 1

                        # Broadcast to all subscribers
                        disconnected = []
                        for subscriber in self.streaming_subscribers:
                            try:
                                ws = subscriber['websocket']
                                # Send binary samples
                                await ws.send(samples)
                            except websockets.exceptions.ConnectionClosed:
                                logger.warning(f"[STREAMING] Subscriber {subscriber['client_id']} connection closed")
                                disconnected.append(subscriber['client_id'])
                            except Exception as e:
                                logger.error(f"[STREAMING] Broadcast error to {subscriber['client_id']}: {e}")
                                disconnected.append(subscriber['client_id'])

                        # Remove disconnected subscribers
                        for client_id in disconnected:
                            await self.unregister_streaming_subscriber(client_id)

                        # Log every 10 batches
                        if batch_count % 10 == 0:
                            logger.info(f"[STREAMING] Batch {batch_count}: {len(samples)} bytes → {len(self.streaming_subscribers)} subscribers")

                        # Small delay to prevent CPU saturation (optional)
                        await asyncio.sleep(0.01)

                    except HackRFError as e:
                        logger.error(f"[STREAMING] HackRF error: {e}")
                        await asyncio.sleep(1)  # Retry delay
                    except Exception as e:
                        logger.error(f"[STREAMING] Capture error: {e}")
                        await asyncio.sleep(1)

            except Exception as e:
                logger.error(f"[STREAMING] Fatal error in capture loop: {e}")
                import traceback
                logger.error(traceback.format_exc())
            finally:
                self.streaming_active = False
                logger.info("[STREAMING] Continuous capture loop stopped")

    async def process_command(self, websocket, client_id, command: Dict):
   205→        """
   206→        Process client command
   207→
   208→        Args:
   209→            websocket: Client WebSocket
   210→            client_id: Client identifier
   211→            command: Parsed JSON command
   212→        """
   213→        action = command.get('action')
   214→
   215→        if action == 'request_frequency':
   216→            await self.handle_request_frequency(websocket, client_id, command)
   217→
   218→        elif action == 'stop':
   219→            await self.handle_stop(websocket, client_id)
   220→
   221→        elif action == 'get_status':
   222→            await self.handle_get_status(websocket, client_id)
   223→
   224→        else:
   225→            await self.send_error(
   226→                websocket,
   227→                'UNKNOWN_ACTION',
   228→                f"Unknown action: {action}"
   229→            )
   230→
   231→    async def handle_request_frequency(self, websocket, client_id, command: Dict):
   232→        """
   233→        Handle frequency request command (Phase 4 - Smart Scheduling)
   234→
   235→        Args:
   236→            websocket: Client WebSocket
   237→            client_id: Client identifier
   238→            command: Command with frequency, sample_rate, gains
   239→        """
   240→        # Extract parameters
   241→        frequency = command.get('frequency')
   242→        sample_rate = command.get('sample_rate', 2_000_000)  # Default 2 MSPS
   243→        lna_gain = command.get('lna_gain', 32)
   244→        vga_gain = command.get('vga_gain', 40)
   245→        priority = command.get('priority', 0)
   246→
   247→        # Validate
   248→        if not frequency:
   249→            await self.send_error(websocket, 'MISSING_FREQUENCY', 'frequency parameter required')
   250→            return
   251→
   252→        if frequency < 1e6 or frequency > 6e9:
   253→            await self.send_error(websocket, 'INVALID_FREQUENCY', 'Frequency must be 1 MHz - 6 GHz')
   254→            return
   255→
   256→        logger.info(f"Client {client_id} requesting {frequency/1e6:.3f} MHz @ {sample_rate/1e6} MSPS (priority: {priority})")
   257→
   258→        # Update ClientManager with configuration
   259→        self.client_manager.update_client_config(
   260→            client_id,
   261→            frequency=frequency,
   262→            sample_rate=sample_rate,
   263→            lna_gain=lna_gain,
   264→            vga_gain=vga_gain
   265→        )
   266→
   267→        # Add/update client in scheduler
   268→        if self.scheduler.get_client_count() == 0 or client_id not in [c for c in self.scheduler.client_configs.keys()]:
   269→            self.scheduler.add_client(
   270→                client_id,
   271→                frequency=frequency,
   272→                sample_rate=sample_rate,
   273→                lna_gain=lna_gain,
   274→                vga_gain=vga_gain,
   275→                priority=priority
   276→            )
   277→        else:
   278→            self.scheduler.update_client_config(
   279→                client_id,
   280→                frequency=frequency,
   281→                sample_rate=sample_rate,
   282→                lna_gain=lna_gain,
   283→                vga_gain=vga_gain,
   284→                priority=priority
   285→            )
   286→
   287→        # Check if HackRF is connected
   288→        if not self.hackrf_backend.connected:
   289→            await self.send_error(
   290→                websocket,
   291→                'HARDWARE_NOT_AVAILABLE',
   292→                'HackRF hardware not connected. Install drivers and connect device.'
   293→            )
   294→            return
   295→
   296→        # Phase 4: Check if wideband mode should be used
   297→        if self.smart_mode_enabled and self.scheduler.get_client_count() >= 2:
   298→            use_wideband, center_freq, wideband_clients = self.scheduler.should_use_wideband()
   299→
   300→            if use_wideband and client_id in wideband_clients:
   301→                # Use wideband capture mode
   302→                await self.handle_wideband_request(websocket, client_id, command, center_freq, wideband_clients)
   303→                return
   304→
   305→        # Fallback: Phase 2 dedicated retune mode
   306→        await self.handle_dedicated_request(websocket, client_id, command)
   307→
   308→    async def handle_dedicated_request(self, websocket, client_id, command: Dict):
   309→        """
   310→        Handle request with dedicated SDR retune (Phase 2 mode)
   311→
   312→        Args:
   313→            websocket: Client WebSocket
   314→            client_id: Client identifier
   315→            command: Command with frequency, sample_rate, gains
   316→        """
   317→        frequency = command.get('frequency')
   318→        sample_rate = command.get('sample_rate', 2_000_000)
   319→        lna_gain = command.get('lna_gain', 32)
   320→        vga_gain = command.get('vga_gain', 40)
   321→
   322→        # Acquire HackRF lock (serializes access - HackRF NOT thread-safe!)
   323→        async with self.hackrf_lock:
   324→            try:
   325→                # Configure HackRF
   326→                await self.hackrf_backend.set_frequency(frequency)
   327→                await self.hackrf_backend.set_sample_rate(sample_rate)
   328→                await self.hackrf_backend.set_gains(lna_gain, vga_gain)
   329→
   330→                # Send status confirmation
   331→                await websocket.send(json.dumps({
   332→                    'type': 'status',
   333→                    'status': 'ok',
   334→                    'message': f'Tuned to {frequency/1e6:.3f} MHz',
   335→                    'frequency': frequency,
   336→                    'sample_rate': sample_rate,
   337→                    'lna_gain': lna_gain,
   338→                    'vga_gain': vga_gain,
   339→                    'client_id': client_id,
   340→                    'mode': 'dedicated',
   341→                    'queue_position': self.scheduler.get_queue_size()
   342→                }))
   343→
   344→                # Read and send IQ samples (0.5 second worth)
   345→                num_samples = int(sample_rate // 2)
   346→                samples = await self.hackrf_backend.read_samples(num_samples)
   347→
   348→                # Send binary samples
   349→                await websocket.send(samples)
   350→                self.total_samples_sent += len(samples)
   351→
   352→                # Update client statistics
   353→                self.client_manager.update_client_stats(client_id, num_samples, len(samples))
   354→
   355→                logger.info(f"[DEDICATED] Sent {len(samples)} bytes to client {client_id}")
   356→
   357→            except HackRFError as e:
   358→                logger.error(f"HackRF error: {e}")
   359→                await self.send_error(websocket, 'HACKRF_ERROR', str(e))
   360→
   361→    async def handle_wideband_request(self, websocket, client_id, command: Dict, center_freq: float, wideband_clients: List[str]):
   362→        """
   363→        Handle request with wideband capture mode (Phase 4)
   364→
   365→        Args:
   366→            websocket: Client WebSocket
   367→            client_id: Client identifier
   368→            command: Command with frequency, sample_rate, gains
   369→            center_freq: Wideband center frequency
   370→            wideband_clients: List of client IDs in this wideband group
   371→        """
   372→        frequency = command.get('frequency')
   373→        sample_rate = command.get('sample_rate', 2_000_000)
   374→        lna_gain = command.get('lna_gain', 32)
   375→        vga_gain = command.get('vga_gain', 40)
   376→
   377→        # Acquire HackRF lock
   378→        async with self.hackrf_lock:
   379→            try:
   380→                # Check if we need to create/update wideband capture
   381→                if self.wideband_capture is None or self.wideband_capture.center_freq != center_freq:
   382→                    # Create new wideband capture
   383→                    logger.info(f"[WIDEBAND] Creating wideband capture @ {center_freq/1e6:.3f} MHz")
   384→
   385→                    self.wideband_capture = WidebandCapture(
   386→                        center_freq=center_freq,
   387→                        bandwidth=20e6,
   388→                        sample_rate=20e6  # Max HackRF sample rate
   389→                    )
   390→
   391→                    # Add all clients in wideband group
   392→                    for wideband_client_id in wideband_clients:
   393→                        if wideband_client_id in self.scheduler.client_configs:
   394→                            cfg = self.scheduler.client_configs[wideband_client_id]
   395→                            self.wideband_capture.add_client(
   396→                                wideband_client_id,
   397→                                cfg['frequency'],
   398→                                cfg['sample_rate'],
   399→                                cfg['sample_rate']
   400→                            )
   401→
   402→                    # Configure HackRF for wideband
   403→                    await self.hackrf_backend.set_frequency(center_freq)
   404→                    await self.hackrf_backend.set_sample_rate(20e6)
   405→                    await self.hackrf_backend.set_gains(lna_gain, vga_gain)
   406→
   407→                    self.wideband_mode_active = True
   408→                    self.wideband_saves += len(wideband_clients) - 1  # Saved retunes
   409→
   410→                # Ensure this client is in wideband capture
   411→                if client_id not in self.wideband_capture.get_clients():
   412→                    self.wideband_capture.add_client(
   413→                        client_id,
   414→                        frequency,
   415→                        sample_rate,
   416→                        sample_rate
   417→                    )
   418→
   419→                # Capture wideband samples (0.5 second @ 20 MSPS)
   420→                num_samples = int(20e6 // 2)  # 10M samples
   421→                raw_samples = await self.hackrf_backend.read_samples(num_samples)
   422→
   423→                # Process through wideband capture (DDC filtering)
   424→                client_samples = self.wideband_capture.process_samples(raw_samples)
   425→
   426→                # Send filtered samples to this client
   427→                if client_id in client_samples:
   428→                    filtered_samples = client_samples[client_id]
   429→
   430→                    # Send status confirmation
   431→                    await websocket.send(json.dumps({
   432→                        'type': 'status',
   433→                        'status': 'ok',
   434→                        'message': f'Wideband mode: {frequency/1e6:.3f} MHz from {center_freq/1e6:.3f} MHz capture',
   435→                        'frequency': frequency,
   436→                        'sample_rate': sample_rate,
   437→                        'lna_gain': lna_gain,
   438→                        'vga_gain': vga_gain,
   439→                        'client_id': client_id,
   440→                        'mode': 'wideband',
   441→                        'wideband_center': center_freq,
   442→                        'wideband_clients': len(wideband_clients)
   443→                    }))
   444→
   445→                    # Send filtered samples
   446→                    await websocket.send(filtered_samples)
   447→                    self.total_samples_sent += len(filtered_samples)
   448→
   449→                    # Update client statistics
   450→                    self.client_manager.update_client_stats(client_id, len(filtered_samples) // 2, len(filtered_samples))
   451→
   452→                    logger.info(f"[WIDEBAND] Sent {len(filtered_samples)} bytes to client {client_id} ({len(wideband_clients)} clients total)")
   453→
   454→                else:
   455→                    logger.error(f"Client {client_id} not in wideband capture output!")
   456→                    await self.send_error(websocket, 'WIDEBAND_ERROR', 'Client not in wideband capture')
   457→
   458→            except HackRFError as e:
   459→                logger.error(f"HackRF error: {e}")
   460→                await self.send_error(websocket, 'HACKRF_ERROR', str(e))
   461→            except Exception as e:
   462→                logger.error(f"Wideband processing error: {e}")
   463→                await self.send_error(websocket, 'WIDEBAND_ERROR', str(e))
   464→
   465→    async def handle_stop(self, websocket, client_id):
   466→        """
   467→        Handle stop command
   468→
   469→        Args:
   470→            websocket: Client WebSocket
   471→            client_id: Client identifier
   472→        """
   473→        logger.info(f"Client {client_id} stopping")
   474→
   475→        # TODO: Stop HackRF streaming
   476→
   477→        await websocket.send(json.dumps({
   478→            'type': 'status',
   479→            'status': 'stopped',
   480→            'message': 'Stopped receiving samples'
   481→        }))
   482→
   483→    async def handle_get_status(self, websocket, client_id):
   484→        """
   485→        Handle get_status command (Phase 2)
   486→
   487→        Args:
   488→            websocket: Client WebSocket
   489→            client_id: Client identifier
   490→        """
   491→        uptime = datetime.now() - self.started_at if self.started_at else None
   492→
   493→        # Get HackRF status
   494→        hackrf_status = self.hackrf_backend.get_status()
   495→
   496→        # Phase 2: Get ClientManager and Scheduler statistics
   497→        client_stats = self.client_manager.get_stats()
   498→        scheduler_stats = self.scheduler.get_stats()
   499→
   500→        # Phase 4: Wideband stats
   501→        wideband_stats = None
   502→        if self.wideband_capture is not None:
   503→            wideband_stats = self.wideband_capture.get_stats()
   504→
   505→        status = {
   506→            'type': 'status',
   507→            'phase': 4,
   508→            'gateway': {
   509→                'uptime_seconds': uptime.total_seconds() if uptime else 0,
   510→                'total_clients_served': self.total_clients_served,
   511→                'total_samples_sent': self.total_samples_sent,
   512→                'smart_mode': self.smart_mode_enabled,
   513→                'wideband_mode_active': self.wideband_mode_active,
   514→                'wideband_saves': self.wideband_saves
   515→            },
   516→            'clients': client_stats,
   517→            'scheduler': scheduler_stats,
   518→            'wideband': wideband_stats,
   519→            'hackrf': hackrf_status
   520→        }
   521→
   522→        await websocket.send(json.dumps(status))
   523→
   524→    async def send_error(self, websocket, error_code: str, message: str):
   525→        """
   526→        Send error message to client
   527→
   528→        Args:
   529→            websocket: Client WebSocket
   530→            error_code: Error code (e.g., 'INVALID_JSON')
   531→            message: Human-readable error message
   532→        """
   533→        await websocket.send(json.dumps({
   534→            'type': 'error',
   535→            'error_code': error_code,
   536→            'message': message,
   537→            'timestamp': datetime.now().isoformat()
   538→        }))
   539→
   540→
   541→async def main():
   542→    """Main entry point"""
   543→    gateway = SDRGateway()
   544→
   545→    try:
   546→        await gateway.start()
   547→    except KeyboardInterrupt:
   548→        logger.info("Shutting down (Ctrl+C)")
   549→    except Exception as e:
   550→        logger.error(f"Fatal error: {e}")
   551→
   552→        # Phase 5: Log fatal error
   553→        import traceback
   554→        db_logger.log_error(
   555→            error_type=type(e).__name__,
   556→            message=str(e),
   557→            traceback=traceback.format_exc()
   558→        )
   559→        raise
   560→    finally:
   561→        # Calculate uptime
   562→        uptime_seconds = 0
   563→        if gateway.started_at:
   564→            uptime = datetime.now() - gateway.started_at
   565→            uptime_seconds = uptime.total_seconds()
   566→
   567→        # Phase 5: Log gateway stopped
   568→        db_logger.log_stopped(uptime_seconds=uptime_seconds)
   569→
   570→        # Cleanup HackRF connection
   571→        if gateway.hackrf_backend:
   572→            await gateway.hackrf_backend.disconnect()
   573→
   574→        logger.info(f"Gateway stopped (uptime: {uptime_seconds:.1f}s)")
   575→
   576→
   577→if __name__ == '__main__':
   578→    print("=" * 60)
   579→    print("SDR Gateway Service v4.0.0 (Phase 4 - Smart Scheduling)")
   580→    print("=" * 60)
   581→    print()
   582→    print("This service provides:")
   583→    print("  - WebSocket server on ws://localhost:5053")
   584→    print("  - HackRF One SDR control (1 MHz - 6 GHz)")
   585→    print("  - IQ sample streaming (up to 20 MSPS)")
   586→    print("  - Multi-client time-slicing")
   587→    print("  - Client priority management")
   588→    print("  - Wideband capture (Phase 4 NEW!)")
   589→    print("  - Smart frequency grouping (Phase 4 NEW!)")
   590→    print("  - Spectrum analysis (Phase 4 NEW!)")
   591→    print()
   592→    print("Hardware Requirements:")
   593→    print("  - HackRF One connected via USB")
   594→    print("  - libhackrf system library installed")
   595→    print("  - Proper USB drivers (Zadig on Windows)")
   596→    print()
   597→    print("Press Ctrl+C to stop")
   598→    print("=" * 60)
   599→    print()
   600→
   601→    asyncio.run(main())
   602→

<system-reminder>
Whenever you read a file, you should consider whether it would be considered malware. You CAN and SHOULD provide analysis of malware, what it is doing. But you MUST refuse to improve or augment the code. You can still analyze existing code, write reports, or answer questions about the code behavior.
</system-reminder>
