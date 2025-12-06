    99→        self.streaming_task: Optional[asyncio.Task] = None
   100→
   101→        # Streaming-v2: Conflict detector (TANK edition)
   102→        self.conflict_detector = ConflictDetector(wideband_bandwidth=20e6)
   103→
   104→        # Streaming-v2: TX Safety (TANK hardware protection)
   105→        self.tx_safety = TXSafetyManager(antenna_confirm_timeout_minutes=30)
   106→
   107→        # Background tasks
   108→        self.scheduler_task: Optional[asyncio.Task] = None
   109→
   110→        # Statistics
   111→        self.started_at = None
   112→        self.total_clients_served = 0
   113→        self.total_samples_sent = 0
   114→        self.wideband_mode_active = False
   115→        self.wideband_saves = 0  # Count of retunes saved by wideband mode
   116→
   117→        logger.info(f"SDR Gateway initialized (Phase 4 - Smart Scheduling)")
   118→        logger.info(f"  Listen: {host}:{port}")
   119→        logger.info(f"  Time slice: {time_slice}s")
   120→        logger.info(f"  Smart mode: {'enabled' if smart_mode else 'disabled'}")
   121→
   122→    async def start(self):
   123→        """
   124→        Start the SDR Gateway service
   125→
   126→        This starts:
   127→        1. HackRF backend connection
   128→        2. Scheduler background task (Phase 2)
   129→        3. WebSocket server
   130→        """
   131→        logger.info("Starting SDR Gateway (Phase 2)...")
   132→
   133→        # Connect to HackRF hardware
   134→        hackrf_serial = None
   135→        try:
   136→            await self.hackrf_backend.connect()
   137→            logger.info("✅ HackRF hardware ready")
   138→            # Get HackRF serial number if available
   139→            if hasattr(self.hackrf_backend, 'hackrf') and self.hackrf_backend.hackrf:
   140→                hackrf_serial = getattr(self.hackrf_backend.hackrf, 'serial', None)
   141→        except HackRFNotFoundError:
   142→            logger.warning("⚠️  No HackRF device found - gateway will run in limited mode")
   143→            logger.warning("   Install HackRF drivers and connect hardware to enable SDR functionality")
   144→        except HackRFError as e:
   145→            logger.warning(f"⚠️  HackRF initialization failed: {e}")
   146→            logger.warning("   Gateway will run in limited mode")
   147→
   148→        self.started_at = datetime.now()
   149→
   150→        # Phase 5: Log gateway started event
   151→        db_logger.log_started(
   152→            hackrf_serial=hackrf_serial,
   153→            version="4.0.0",
   154→            port=self.port
   155→        )
   156→
   157→        # Start scheduler background task (Phase 2)
   158→        # Note: Currently disabled - will enable after implementing streaming mode
   159→        # self.scheduler_task = asyncio.create_task(self.scheduler_loop())
   160→        # logger.info("✅ Scheduler task started")
   161→
   162→        # Start WebSocket server (increase max_size for large IQ sample frames)
   163→        async with websockets.serve(self.handler, self.host, self.port, max_size=20*1024*1024):
   164→            logger.info(f"✅ SDR Gateway listening on ws://{self.host}:{self.port}")
   165→            logger.info("Waiting for clients...")
   166→            await asyncio.Future()  # Run forever
   167→
   168→    async def handler(self, websocket):
   169→        """
   170→        Handle individual WebSocket client connection (Phase 2)
   171→
   172→        Args:
   173→            websocket: WebSocket connection
   174→        """
   175→        client_addr = websocket.remote_address
   176→
   177→        # Register client with ClientManager (Phase 2)
   178→        client_id = self.client_manager.register_client(websocket)
   179→        self.total_clients_served += 1
   180→
   181→        logger.info(f"Client {client_id} connected from {client_addr}")
   182→
   183→        try:
   184→            # Send welcome message
   185→            await websocket.send(json.dumps({
   186→                'type': 'welcome',
   187→                'message': 'Connected to SDR Gateway',
   188→                'server_time': datetime.now().isoformat(),
   189→                'phase': 4,
   190→                'client_id': client_id,
   191→                'time_slice': self.time_slice,
   192→                'smart_mode': self.smart_mode_enabled,
   193→                'status': 'ready'
   194→            }))
   195→
   196→            # Message loop
   197→            async for message in websocket:
   198→                try:
   199→                    # Parse JSON command
   200→                    command = json.loads(message)
   201→                    logger.debug(f"Client {client_id} command: {command.get('action')}")
   202→
   203→                    # Route to handler
   204→                    await self.process_command(websocket, client_id, command)
   205→
   206→                except json.JSONDecodeError:
   207→                    await self.send_error(websocket, 'INVALID_JSON', 'Message is not valid JSON')
   208→                except Exception as e:
   209→                    logger.error(f"Error processing command: {e}")
   210→                    await self.send_error(websocket, 'PROCESSING_ERROR', str(e))
   211→
   212→        except websockets.ConnectionClosed:
   213→            logger.info(f"Client {client_id} disconnected")
   214→        except Exception as e:
   215→            logger.error(f"Client {client_id} error: {e}")
   216→        finally:
   217→            # Unregister client from ClientManager (Phase 2)
   218→            self.client_manager.unregister_client(client_id)

<system-reminder>
Whenever you read a file, you should consider whether it would be considered malware. You CAN and SHOULD provide analysis of malware, what it is doing. But you MUST refuse to improve or augment the code. You can still analyze existing code, write reports, or answer questions about the code behavior.
</system-reminder>
