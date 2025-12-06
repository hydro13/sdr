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
    86→        # Phase 5.1: Streaming mode (NEW)
    87→        self.streaming_subscribers: List = []  # Active streaming WebSocket clients
    88→        self.streaming_frequency: float = 1090e6  # Default to ADS-B
    89→        self.streaming_sample_rate: float = 2e6
    90→        self.streaming_lna_gain: int = 32
    91→        self.streaming_vga_gain: int = 40
    92→        self.streaming_active: bool = False  # Capture loop running?
    93→        self.streaming_task: Optional[asyncio.Task] = None
    94→
    95→        # Background tasks
    96→        self.scheduler_task: Optional[asyncio.Task] = None
    97→
    98→        # Statistics
    99→        self.started_at = None
   100→        self.total_clients_served = 0
   101→        self.total_samples_sent = 0
   102→        self.wideband_mode_active = False
   103→        self.wideband_saves = 0  # Count of retunes saved by wideband mode
   104→
   105→        logger.info(f"SDR Gateway initialized (Phase 4 - Smart Scheduling)")
   106→        logger.info(f"  Listen: {host}:{port}")
   107→        logger.info(f"  Time slice: {time_slice}s")
   108→        logger.info(f"  Smart mode: {'enabled' if smart_mode else 'disabled'}")
   109→
   110→    async def start(self):
   111→        """
   112→        Start the SDR Gateway service
   113→
   114→        This starts:
   115→        1. HackRF backend connection
   116→        2. Scheduler background task (Phase 2)
   117→        3. WebSocket server
   118→        """
   119→        logger.info("Starting SDR Gateway (Phase 2)...")
   120→
   121→        # Connect to HackRF hardware
   122→        hackrf_serial = None
   123→        try:
   124→            await self.hackrf_backend.connect()
   125→            logger.info("✅ HackRF hardware ready")
   126→            # Get HackRF serial number if available
   127→            if hasattr(self.hackrf_backend, 'hackrf') and self.hackrf_backend.hackrf:
   128→                hackrf_serial = getattr(self.hackrf_backend.hackrf, 'serial', None)
   129→        except HackRFNotFoundError:
   130→            logger.warning("⚠️  No HackRF device found - gateway will run in limited mode")
   131→            logger.warning("   Install HackRF drivers and connect hardware to enable SDR functionality")
   132→        except HackRFError as e:
   133→            logger.warning(f"⚠️  HackRF initialization failed: {e}")
   134→            logger.warning("   Gateway will run in limited mode")
   135→
   136→        self.started_at = datetime.now()
   137→
   138→        # Phase 5: Log gateway started event
   139→        db_logger.log_started(
   140→            hackrf_serial=hackrf_serial,
   141→            version="4.0.0",
   142→            port=self.port
   143→        )
   144→
   145→        # Start scheduler background task (Phase 2)
   146→        # Note: Currently disabled - will enable after implementing streaming mode
   147→        # self.scheduler_task = asyncio.create_task(self.scheduler_loop())
   148→        # logger.info("✅ Scheduler task started")
   149→
   150→        # Start WebSocket server (increase max_size for large IQ sample frames)
   151→        async with websockets.serve(self.handler, self.host, self.port, max_size=20*1024*1024):
   152→            logger.info(f"✅ SDR Gateway listening on ws://{self.host}:{self.port}")
   153→            logger.info("Waiting for clients...")
   154→            await asyncio.Future()  # Run forever
   155→
   156→    async def handler(self, websocket):
   157→        """
   158→        Handle individual WebSocket client connection (Phase 2)
   159→
   160→        Args:
   161→            websocket: WebSocket connection
   162→        """
   163→        client_addr = websocket.remote_address
   164→
   165→        # Register client with ClientManager (Phase 2)
   166→        client_id = self.client_manager.register_client(websocket)
   167→        self.total_clients_served += 1
   168→
   169→        logger.info(f"Client {client_id} connected from {client_addr}")
   170→
   171→        try:
   172→            # Send welcome message
   173→            await websocket.send(json.dumps({
   174→                'type': 'welcome',
   175→                'message': 'Connected to SDR Gateway',
   176→                'server_time': datetime.now().isoformat(),
   177→                'phase': 4,
   178→                'client_id': client_id,
   179→                'time_slice': self.time_slice,
   180→                'smart_mode': self.smart_mode_enabled,
   181→                'status': 'ready'
   182→            }))
   183→
   184→            # Message loop
   185→            async for message in websocket:
   186→                try:
   187→                    # Parse JSON command
   188→                    command = json.loads(message)
   189→                    logger.debug(f"Client {client_id} command: {command.get('action')}")
   190→
   191→                    # Route to handler
   192→                    await self.process_command(websocket, client_id, command)
   193→
   194→                except json.JSONDecodeError:
   195→                    await self.send_error(websocket, 'INVALID_JSON', 'Message is not valid JSON')
   196→                except Exception as e:
   197→                    logger.error(f"Error processing command: {e}")
   198→                    await self.send_error(websocket, 'PROCESSING_ERROR', str(e))
   199→
   200→        except websockets.ConnectionClosed:
   201→            logger.info(f"Client {client_id} disconnected")
   202→        except Exception as e:
   203→            logger.error(f"Client {client_id} error: {e}")
   204→        finally:
   205→            # Unregister client from ClientManager (Phase 2)
   206→            self.client_manager.unregister_client(client_id)
   207→
   208→            # Remove from scheduler if present
   209→            self.scheduler.remove_client(client_id)
   210→
   211→            logger.info(f"Client {client_id} cleanup complete")
   212→
   213→    async def register_streaming_subscriber(self, websocket, client_id: str):
   214→        """
   215→        Register a WebSocket client as streaming subscriber (Phase 5.1)
   216→
   217→        Args:
   218→            websocket: WebSocket connection
   219→            client_id: Client identifier
   220→        """
   221→        subscriber_info = {
   222→            'websocket': websocket,
   223→            'client_id': client_id,
   224→            'registered_at': datetime.now()
   225→        }
   226→        self.streaming_subscribers.append(subscriber_info)
   227→
   228→        logger.info(f"[STREAMING] Subscriber {client_id} registered (total: {len(self.streaming_subscribers)})")
   229→
   230→        # Send current stream config
   231→        await websocket.send(json.dumps({
   232→            'type': 'stream_config',
   233→            'frequency': self.streaming_frequency,
   234→            'sample_rate': self.streaming_sample_rate,
   235→            'lna_gain': self.streaming_lna_gain,
   236→            'vga_gain': self.streaming_vga_gain,
   237→            'streaming_active': self.streaming_active
   238→        }))
   239→
   240→    async def unregister_streaming_subscriber(self, client_id: str):
   241→        """
   242→        Remove client from streaming subscribers (Phase 5.1)
   243→
   244→        Args:
   245→            client_id: Client identifier to remove
   246→        """
   247→        self.streaming_subscribers = [
   248→            sub for sub in self.streaming_subscribers
   249→            if sub['client_id'] != client_id
   250→        ]
   251→
   252→        logger.info(f"[STREAMING] Subscriber {client_id} removed (remaining: {len(self.streaming_subscribers)})")
   253→
   254→        # Stop streaming if no more subscribers
   255→        if len(self.streaming_subscribers) == 0 and self.streaming_active:
   256→            logger.info("[STREAMING] No more subscribers - stopping stream")
   257→            self.streaming_active = False
   258→
   259→    async def continuous_capture_loop(self):
   260→        """
   261→        Continuous sample capture and broadcast loop (Phase 5.1)
   262→
   263→        This eliminates the HackRF freeze bug by:
   264→        - Starting RX once at beginning
   265→        - Reading samples continuously (no stop/start cycles)
   266→        - Broadcasting to all subscribers
   267→        - Stopping RX once at end
   268→
   269→        Runs as background task while streaming_active is True.
   270→        """
   271→        logger.info("[STREAMING] Starting continuous capture loop")
   272→
   273→        # Acquire HackRF lock for entire streaming session
   274→        async with self.hackrf_lock:
   275→            try:
   276→                # Configure HackRF once
   277→                await self.hackrf_backend.set_frequency(self.streaming_frequency)
   278→                await self.hackrf_backend.set_sample_rate(self.streaming_sample_rate)
   279→                await self.hackrf_backend.set_gains(self.streaming_lna_gain, self.streaming_vga_gain)
   280→
   281→                logger.info(f"[STREAMING] Configured: {self.streaming_frequency/1e6:.3f} MHz @ {self.streaming_sample_rate/1e6} MSPS")
   282→
   283→                # Main capture loop - runs until streaming_active = False
   284→                batch_count = 0
   285→                while self.streaming_active:
   286→                    try:
   287→                        # Check if we have subscribers
   288→                        if len(self.streaming_subscribers) == 0:
   289→                            logger.warning("[STREAMING] No subscribers - pausing capture")
   290→                            await asyncio.sleep(0.5)
   291→                            continue
   292→
   293→                        # Capture samples (0.5 second batch)
   294→                        num_samples = int(self.streaming_sample_rate // 2)
   295→                        samples = await self.hackrf_backend.read_samples(num_samples)
   296→
   297→                        batch_count += 1
   298→
   299→                        # Broadcast to all subscribers
   300→                        disconnected = []
   301→                        for subscriber in self.streaming_subscribers:
   302→                            try:
   303→                                ws = subscriber['websocket']
   304→                                # Send binary samples
   305→                                await ws.send(samples)
   306→                            except websockets.exceptions.ConnectionClosed:
   307→                                logger.warning(f"[STREAMING] Subscriber {subscriber['client_id']} connection closed")
   308→                                disconnected.append(subscriber['client_id'])
   309→                            except Exception as e:
   310→                                logger.error(f"[STREAMING] Broadcast error to {subscriber['client_id']}: {e}")
   311→                                disconnected.append(subscriber['client_id'])
   312→
   313→                        # Remove disconnected subscribers
   314→                        for client_id in disconnected:
   315→                            await self.unregister_streaming_subscriber(client_id)
   316→
   317→                        # Log every 10 batches
   318→                        if batch_count % 10 == 0:
   319→                            logger.info(f"[STREAMING] Batch {batch_count}: {len(samples)} bytes → {len(self.streaming_subscribers)} subscribers")
   320→
   321→                        # Small delay to prevent CPU saturation (optional)
   322→                        await asyncio.sleep(0.01)
   323→
   324→                    except HackRFError as e:
   325→                        logger.error(f"[STREAMING] HackRF error: {e}")
   326→                        await asyncio.sleep(1)  # Retry delay
   327→                    except Exception as e:
   328→                        logger.error(f"[STREAMING] Capture error: {e}")
   329→                        await asyncio.sleep(1)
   330→
   331→            except Exception as e:
   332→                logger.error(f"[STREAMING] Fatal error in capture loop: {e}")
   333→                import traceback
   334→                logger.error(traceback.format_exc())
   335→            finally:
   336→                self.streaming_active = False
   337→                logger.info("[STREAMING] Continuous capture loop stopped")
   338→
   339→    async def process_command(self, websocket, client_id, command: Dict):
   340→        """
   341→        Process client command
   342→
   343→        Args:
   344→            websocket: Client WebSocket
   345→            client_id: Client identifier
   346→            command: Parsed JSON command
   347→        """
   348→        action = command.get('action')
   349→
   350→        # Phase 5.1: Streaming mode commands (NEW)
   351→        if action == 'start_stream':
   352→            await self.handle_start_stream(websocket, client_id, command)
   353→
   354→        elif action == 'stop_stream':
   355→            await self.handle_stop_stream(websocket, client_id)
   356→
   357→        elif action == 'change_frequency':
   358→            await self.handle_change_frequency(websocket, client_id, command)
   359→
   360→        # Existing Phase 2-4 commands (backward compatible)
   361→        elif action == 'request_frequency':
   362→            await self.handle_request_frequency(websocket, client_id, command)
   363→
   364→        elif action == 'stop':
   365→            await self.handle_stop(websocket, client_id)
   366→
   367→        elif action == 'get_status':
   368→            await self.handle_get_status(websocket, client_id)
   369→
   370→        else:
   371→            await self.send_error(
   372→                websocket,
   373→                'UNKNOWN_ACTION',
   374→                f"Unknown action: {action}"
   375→            )
   376→
   377→    async def handle_request_frequency(self, websocket, client_id, command: Dict):
   378→        """
   379→        Handle frequency request command (Phase 4 - Smart Scheduling)
   380→
   381→        Args:
   382→            websocket: Client WebSocket
   383→            client_id: Client identifier
   384→            command: Command with frequency, sample_rate, gains
   385→        """
   386→        # Extract parameters
   387→        frequency = command.get('frequency')
   388→        sample_rate = command.get('sample_rate', 2_000_000)  # Default 2 MSPS
   389→        lna_gain = command.get('lna_gain', 32)
   390→        vga_gain = command.get('vga_gain', 40)
   391→        priority = command.get('priority', 0)
   392→
   393→        # Validate
   394→        if not frequency:
   395→            await self.send_error(websocket, 'MISSING_FREQUENCY', 'frequency parameter required')
   396→            return
   397→
   398→        if frequency < 1e6 or frequency > 6e9:
   399→            await self.send_error(websocket, 'INVALID_FREQUENCY', 'Frequency must be 1 MHz - 6 GHz')
   400→            return
   401→
   402→        logger.info(f"Client {client_id} requesting {frequency/1e6:.3f} MHz @ {sample_rate/1e6} MSPS (priority: {priority})")
   403→
   404→        # Update ClientManager with configuration
   405→        self.client_manager.update_client_config(
   406→            client_id,
   407→            frequency=frequency,
   408→            sample_rate=sample_rate,
   409→            lna_gain=lna_gain,
   410→            vga_gain=vga_gain
   411→        )
   412→
   413→        # Add/update client in scheduler
   414→        if self.scheduler.get_client_count() == 0 or client_id not in [c for c in self.scheduler.client_configs.keys()]:
   415→            self.scheduler.add_client(
   416→                client_id,
   417→                frequency=frequency,
   418→                sample_rate=sample_rate,
   419→                lna_gain=lna_gain,
   420→                vga_gain=vga_gain,
   421→                priority=priority
   422→            )
   423→        else:
   424→            self.scheduler.update_client_config(
   425→                client_id,
   426→                frequency=frequency,
   427→                sample_rate=sample_rate,
   428→                lna_gain=lna_gain,
   429→                vga_gain=vga_gain,
   430→                priority=priority
   431→            )
   432→
   433→        # Check if HackRF is connected
   434→        if not self.hackrf_backend.connected:
   435→            await self.send_error(
   436→                websocket,
   437→                'HARDWARE_NOT_AVAILABLE',
   438→                'HackRF hardware not connected. Install drivers and connect device.'
   439→            )
   440→            return
   441→
   442→        # Phase 4: Check if wideband mode should be used
   443→        if self.smart_mode_enabled and self.scheduler.get_client_count() >= 2:
   444→            use_wideband, center_freq, wideband_clients = self.scheduler.should_use_wideband()
   445→
   446→            if use_wideband and client_id in wideband_clients:
   447→                # Use wideband capture mode
   448→                await self.handle_wideband_request(websocket, client_id, command, center_freq, wideband_clients)
   449→                return
   450→
   451→        # Fallback: Phase 2 dedicated retune mode
   452→        await self.handle_dedicated_request(websocket, client_id, command)
   453→
   454→    async def handle_dedicated_request(self, websocket, client_id, command: Dict):
   455→        """
   456→        Handle request with dedicated SDR retune (Phase 2 mode)
   457→
   458→        Args:
   459→            websocket: Client WebSocket
   460→            client_id: Client identifier
   461→            command: Command with frequency, sample_rate, gains
   462→        """
   463→        frequency = command.get('frequency')
   464→        sample_rate = command.get('sample_rate', 2_000_000)
   465→        lna_gain = command.get('lna_gain', 32)
   466→        vga_gain = command.get('vga_gain', 40)
   467→
   468→        # Acquire HackRF lock (serializes access - HackRF NOT thread-safe!)
   469→        async with self.hackrf_lock:
   470→            try:
   471→                # Configure HackRF
   472→                await self.hackrf_backend.set_frequency(frequency)
   473→                await self.hackrf_backend.set_sample_rate(sample_rate)
   474→                await self.hackrf_backend.set_gains(lna_gain, vga_gain)
   475→
   476→                # Send status confirmation
   477→                await websocket.send(json.dumps({
   478→                    'type': 'status',
   479→                    'status': 'ok',
   480→                    'message': f'Tuned to {frequency/1e6:.3f} MHz',
   481→                    'frequency': frequency,
   482→                    'sample_rate': sample_rate,
   483→                    'lna_gain': lna_gain,
   484→                    'vga_gain': vga_gain,
   485→                    'client_id': client_id,
   486→                    'mode': 'dedicated',
   487→                    'queue_position': self.scheduler.get_queue_size()
   488→                }))
   489→
   490→                # Read and send IQ samples (0.5 second worth)
   491→                num_samples = int(sample_rate // 2)
   492→                samples = await self.hackrf_backend.read_samples(num_samples)
   493→
   494→                # Send binary samples
   495→                await websocket.send(samples)
   496→                self.total_samples_sent += len(samples)
   497→
   498→                # Update client statistics
   499→                self.client_manager.update_client_stats(client_id, num_samples, len(samples))
   500→
   501→                logger.info(f"[DEDICATED] Sent {len(samples)} bytes to client {client_id}")
   502→
   503→            except HackRFError as e:
   504→                logger.error(f"HackRF error: {e}")
   505→                await self.send_error(websocket, 'HACKRF_ERROR', str(e))
   506→
   507→    async def handle_wideband_request(self, websocket, client_id, command: Dict, center_freq: float, wideband_clients: List[str]):
   508→        """
   509→        Handle request with wideband capture mode (Phase 4)
   510→
   511→        Args:
   512→            websocket: Client WebSocket
   513→            client_id: Client identifier
   514→            command: Command with frequency, sample_rate, gains
   515→            center_freq: Wideband center frequency
   516→            wideband_clients: List of client IDs in this wideband group
   517→        """
   518→        frequency = command.get('frequency')
   519→        sample_rate = command.get('sample_rate', 2_000_000)
   520→        lna_gain = command.get('lna_gain', 32)
   521→        vga_gain = command.get('vga_gain', 40)
   522→
   523→        # Acquire HackRF lock
   524→        async with self.hackrf_lock:
   525→            try:
   526→                # Check if we need to create/update wideband capture
   527→                if self.wideband_capture is None or self.wideband_capture.center_freq != center_freq:
   528→                    # Create new wideband capture
   529→                    logger.info(f"[WIDEBAND] Creating wideband capture @ {center_freq/1e6:.3f} MHz")
   530→
   531→                    self.wideband_capture = WidebandCapture(
   532→                        center_freq=center_freq,
   533→                        bandwidth=20e6,
   534→                        sample_rate=20e6  # Max HackRF sample rate
   535→                    )
   536→
   537→                    # Add all clients in wideband group
   538→                    for wideband_client_id in wideband_clients:
   539→                        if wideband_client_id in self.scheduler.client_configs:
   540→                            cfg = self.scheduler.client_configs[wideband_client_id]
   541→                            self.wideband_capture.add_client(
   542→                                wideband_client_id,
   543→                                cfg['frequency'],
   544→                                cfg['sample_rate'],
   545→                                cfg['sample_rate']
   546→                            )
   547→
   548→                    # Configure HackRF for wideband
   549→                    await self.hackrf_backend.set_frequency(center_freq)
   550→                    await self.hackrf_backend.set_sample_rate(20e6)
   551→                    await self.hackrf_backend.set_gains(lna_gain, vga_gain)
   552→
   553→                    self.wideband_mode_active = True
   554→                    self.wideband_saves += len(wideband_clients) - 1  # Saved retunes
   555→
   556→                # Ensure this client is in wideband capture
   557→                if client_id not in self.wideband_capture.get_clients():
   558→                    self.wideband_capture.add_client(
   559→                        client_id,
   560→                        frequency,
   561→                        sample_rate,
   562→                        sample_rate
   563→                    )
   564→
   565→                # Capture wideband samples (0.5 second @ 20 MSPS)
   566→                num_samples = int(20e6 // 2)  # 10M samples
   567→                raw_samples = await self.hackrf_backend.read_samples(num_samples)
   568→
   569→                # Process through wideband capture (DDC filtering)
   570→                client_samples = self.wideband_capture.process_samples(raw_samples)
   571→
   572→                # Send filtered samples to this client
   573→                if client_id in client_samples:
   574→                    filtered_samples = client_samples[client_id]
   575→
   576→                    # Send status confirmation
   577→                    await websocket.send(json.dumps({
   578→                        'type': 'status',
   579→                        'status': 'ok',
   580→                        'message': f'Wideband mode: {frequency/1e6:.3f} MHz from {center_freq/1e6:.3f} MHz capture',
   581→                        'frequency': frequency,
   582→                        'sample_rate': sample_rate,
   583→                        'lna_gain': lna_gain,
   584→                        'vga_gain': vga_gain,
   585→                        'client_id': client_id,
   586→                        'mode': 'wideband',
   587→                        'wideband_center': center_freq,
   588→                        'wideband_clients': len(wideband_clients)
   589→                    }))
   590→
   591→                    # Send filtered samples
   592→                    await websocket.send(filtered_samples)
   593→                    self.total_samples_sent += len(filtered_samples)
   594→
   595→                    # Update client statistics
   596→                    self.client_manager.update_client_stats(client_id, len(filtered_samples) // 2, len(filtered_samples))
   597→
   598→                    logger.info(f"[WIDEBAND] Sent {len(filtered_samples)} bytes to client {client_id} ({len(wideband_clients)} clients total)")
   599→
   600→                else:
   601→                    logger.error(f"Client {client_id} not in wideband capture output!")
   602→                    await self.send_error(websocket, 'WIDEBAND_ERROR', 'Client not in wideband capture')
   603→
   604→            except HackRFError as e:
   605→                logger.error(f"HackRF error: {e}")
   606→                await self.send_error(websocket, 'HACKRF_ERROR', str(e))
   607→            except Exception as e:
   608→                logger.error(f"Wideband processing error: {e}")
   609→                await self.send_error(websocket, 'WIDEBAND_ERROR', str(e))
   610→
   611→    async def handle_start_stream(self, websocket, client_id, command: Dict):
   612→        """
   613→        Handle start_stream command (Phase 5.1 - Streaming Mode)
   614→
   615→        Registers client as subscriber and starts continuous capture loop if needed.
   616→
   617→        Args:
   618→            websocket: Client WebSocket
   619→            client_id: Client identifier
   620→            command: Command with optional frequency, sample_rate, gains
   621→        """
   622→        # Extract parameters (optional - use current streaming config if not provided)
   623→        frequency = command.get('frequency', self.streaming_frequency)
   624→        sample_rate = command.get('sample_rate', self.streaming_sample_rate)
   625→        lna_gain = command.get('lna_gain', self.streaming_lna_gain)
   626→        vga_gain = command.get('vga_gain', self.streaming_vga_gain)
   627→
   628→        # Validate frequency
   629→        if frequency < 1e6 or frequency > 6e9:
   630→            await self.send_error(websocket, 'INVALID_FREQUENCY', 'Frequency must be 1 MHz - 6 GHz')
   631→            return
   632→
   633→        # Check if HackRF is connected
   634→        if not self.hackrf_backend.connected:
   635→            await self.send_error(
   636→                websocket,
   637→                'HARDWARE_NOT_AVAILABLE',
   638→                'HackRF hardware not connected. Install drivers and connect device.'
   639→            )
   640→            return
   641→
   642→        logger.info(f"[STREAMING] Client {client_id} requesting stream @ {frequency/1e6:.3f} MHz")
   643→
   644→        # Register as subscriber
   645→        await self.register_streaming_subscriber(websocket, client_id)
   646→
   647→        # Update streaming config if parameters changed
   648→        config_changed = (
   649→            frequency != self.streaming_frequency or
   650→            sample_rate != self.streaming_sample_rate or
   651→            lna_gain != self.streaming_lna_gain or
   652→            vga_gain != self.streaming_vga_gain
   653→        )
   654→
   655→        if config_changed and self.streaming_active:
   656→            # Can't change config while streaming - would require restart
   657→            logger.warning(f"[STREAMING] Config change requested while streaming - keeping current config")
   658→        elif not self.streaming_active:
   659→            # Apply new config before starting
   660→            self.streaming_frequency = frequency
   661→            self.streaming_sample_rate = sample_rate
   662→            self.streaming_lna_gain = lna_gain
   663→            self.streaming_vga_gain = vga_gain
   664→
   665→        # Start capture loop if not already running
   666→        if not self.streaming_active:
   667→            self.streaming_active = True
   668→            self.streaming_task = asyncio.create_task(self.continuous_capture_loop())
   669→            logger.info(f"[STREAMING] Capture loop started")
   670→
   671→        # Send confirmation
   672→        await websocket.send(json.dumps({
   673→            'type': 'status',
   674→            'status': 'ok',
   675→            'message': f'Streaming started at {frequency/1e6:.3f} MHz',
   676→            'mode': 'streaming',
   677→            'frequency': self.streaming_frequency,
   678→            'sample_rate': self.streaming_sample_rate,
   679→            'lna_gain': self.streaming_lna_gain,
   680→            'vga_gain': self.streaming_vga_gain,
   681→            'subscribers': len(self.streaming_subscribers)
   682→        }))
   683→
   684→    async def handle_stop_stream(self, websocket, client_id):
   685→        """
   686→        Handle stop_stream command (Phase 5.1)
   687→
   688→        Unregisters client from streaming subscribers.
   689→
   690→        Args:
   691→            websocket: Client WebSocket
   692→            client_id: Client identifier
   693→        """
   694→        logger.info(f"[STREAMING] Client {client_id} stopping stream")
   695→
   696→        await self.unregister_streaming_subscriber(client_id)
   697→
   698→        await websocket.send(json.dumps({
   699→            'type': 'status',
   700→            'status': 'stopped',
   701→            'message': 'Streaming stopped',
   702→            'remaining_subscribers': len(self.streaming_subscribers)
   703→        }))
   704→
   705→    async def handle_change_frequency(self, websocket, client_id, command: Dict):
   706→        """
   707→        Handle change_frequency command (Phase 5.1)
   708→
   709→        Changes streaming frequency (requires stream restart).
   710→
   711→        Args:
   712→            websocket: Client WebSocket
   713→            client_id: Client identifier
   714→            command: Command with new frequency
   715→        """
   716→        frequency = command.get('frequency')
   717→
   718→        if not frequency:
   719→            await self.send_error(websocket, 'MISSING_FREQUENCY', 'frequency parameter required')
   720→            return
   721→
   722→        if frequency < 1e6 or frequency > 6e9:
   723→            await self.send_error(websocket, 'INVALID_FREQUENCY', 'Frequency must be 1 MHz - 6 GHz')
   724→            return
   725→
   726→        logger.info(f"[STREAMING] Frequency change requested: {frequency/1e6:.3f} MHz")
   727→
   728→        # Stop current stream
   729→        if self.streaming_active:
   730→            self.streaming_active = False
   731→            if self.streaming_task:
   732→                await self.streaming_task  # Wait for loop to stop
   733→
   734→        # Update frequency
   735→        self.streaming_frequency = frequency
   736→
   737→        # Restart stream if we have subscribers
   738→        if len(self.streaming_subscribers) > 0:
   739→            self.streaming_active = True
   740→            self.streaming_task = asyncio.create_task(self.continuous_capture_loop())
   741→            logger.info(f"[STREAMING] Stream restarted at {frequency/1e6:.3f} MHz")
   742→
   743→        # Notify all subscribers of frequency change
   744→        for subscriber in self.streaming_subscribers:
   745→            try:
   746→                await subscriber['websocket'].send(json.dumps({
   747→                    'type': 'frequency_changed',
   748→                    'frequency': frequency
   749→                }))
   750→            except Exception as e:
   751→                logger.error(f"[STREAMING] Error notifying subscriber: {e}")
   752→
   753→        await websocket.send(json.dumps({
   754→            'type': 'status',
   755→            'status': 'ok',
   756→            'message': f'Frequency changed to {frequency/1e6:.3f} MHz',
   757→            'frequency': frequency
   758→        }))
   759→
   760→    async def handle_stop(self, websocket, client_id):
   761→        """
   762→        Handle stop command (backward compatible)
   763→
   764→        Args:
   765→            websocket: Client WebSocket
   766→            client_id: Client identifier
   767→        """
   768→        logger.info(f"Client {client_id} stopping")
   769→
   770→        # Try to unregister from streaming if subscribed
   771→        await self.unregister_streaming_subscriber(client_id)
   772→
   773→        await websocket.send(json.dumps({
   774→            'type': 'status',
   775→            'status': 'stopped',
   776→            'message': 'Stopped receiving samples'
   777→        }))
   778→
   779→    async def handle_get_status(self, websocket, client_id):
   780→        """
   781→        Handle get_status command (Phase 2)
   782→
   783→        Args:
   784→            websocket: Client WebSocket
   785→            client_id: Client identifier
   786→        """
   787→        uptime = datetime.now() - self.started_at if self.started_at else None
   788→
   789→        # Get HackRF status
   790→        hackrf_status = self.hackrf_backend.get_status()
   791→
   792→        # Phase 2: Get ClientManager and Scheduler statistics
   793→        client_stats = self.client_manager.get_stats()
   794→        scheduler_stats = self.scheduler.get_stats()
   795→
   796→        # Phase 4: Wideband stats
   797→        wideband_stats = None
   798→        if self.wideband_capture is not None:
   799→            wideband_stats = self.wideband_capture.get_stats()
   800→
   801→        status = {
   802→            'type': 'status',
   803→            'phase': 4,
   804→            'gateway': {
   805→                'uptime_seconds': uptime.total_seconds() if uptime else 0,
   806→                'total_clients_served': self.total_clients_served,
   807→                'total_samples_sent': self.total_samples_sent,
   808→                'smart_mode': self.smart_mode_enabled,
   809→                'wideband_mode_active': self.wideband_mode_active,
   810→                'wideband_saves': self.wideband_saves
   811→            },
   812→            'clients': client_stats,
   813→            'scheduler': scheduler_stats,
   814→            'wideband': wideband_stats,
   815→            'hackrf': hackrf_status
   816→        }
   817→
   818→        await websocket.send(json.dumps(status))
   819→
   820→    async def send_error(self, websocket, error_code: str, message: str):
   821→        """
   822→        Send error message to client
   823→
   824→        Args:
   825→            websocket: Client WebSocket
   826→            error_code: Error code (e.g., 'INVALID_JSON')
   827→            message: Human-readable error message
   828→        """
   829→        await websocket.send(json.dumps({
   830→            'type': 'error',
   831→            'error_code': error_code,
   832→            'message': message,
   833→            'timestamp': datetime.now().isoformat()
   834→        }))
   835→
   836→
   837→async def main():
   838→    """Main entry point"""
   839→    gateway = SDRGateway()
   840→
   841→    try:
   842→        await gateway.start()
   843→    except KeyboardInterrupt:
   844→        logger.info("Shutting down (Ctrl+C)")
   845→    except Exception as e:
   846→        logger.error(f"Fatal error: {e}")
   847→
   848→        # Phase 5: Log fatal error
   849→        import traceback
   850→        db_logger.log_error(
   851→            error_type=type(e).__name__,
   852→            message=str(e),
   853→            traceback=traceback.format_exc()
   854→        )
   855→        raise
   856→    finally:
   857→        # Calculate uptime
   858→        uptime_seconds = 0
   859→        if gateway.started_at:
   860→            uptime = datetime.now() - gateway.started_at
   861→            uptime_seconds = uptime.total_seconds()
   862→
   863→        # Phase 5: Log gateway stopped
   864→        db_logger.log_stopped(uptime_seconds=uptime_seconds)
   865→
   866→        # Cleanup HackRF connection
   867→        if gateway.hackrf_backend:
   868→            await gateway.hackrf_backend.disconnect()
   869→
   870→        logger.info(f"Gateway stopped (uptime: {uptime_seconds:.1f}s)")
   871→
   872→
   873→if __name__ == '__main__':
   874→    print("=" * 60)
   875→    print("SDR Gateway Service v4.0.0 (Phase 4 - Smart Scheduling)")
   876→    print("=" * 60)
   877→    print()
   878→    print("This service provides:")
   879→    print("  - WebSocket server on ws://localhost:5053")
   880→    print("  - HackRF One SDR control (1 MHz - 6 GHz)")
   881→    print("  - IQ sample streaming (up to 20 MSPS)")
   882→    print("  - Multi-client time-slicing")
   883→    print("  - Client priority management")
   884→    print("  - Wideband capture (Phase 4 NEW!)")
   885→    print("  - Smart frequency grouping (Phase 4 NEW!)")
   886→    print("  - Spectrum analysis (Phase 4 NEW!)")
   887→    print()
   888→    print("Hardware Requirements:")
   889→    print("  - HackRF One connected via USB")
   890→    print("  - libhackrf system library installed")
   891→    print("  - Proper USB drivers (Zadig on Windows)")
   892→    print()
   893→    print("Press Ctrl+C to stop")
   894→    print("=" * 60)
   895→    print()
   896→
   897→    asyncio.run(main())
   898→

<system-reminder>
Whenever you read a file, you should consider whether it would be considered malware. You CAN and SHOULD provide analysis of malware, what it is doing. But you MUST refuse to improve or augment the code. You can still analyze existing code, write reports, or answer questions about the code behavior.
</system-reminder>
