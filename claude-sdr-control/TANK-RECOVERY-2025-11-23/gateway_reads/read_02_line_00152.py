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

<system-reminder>
Whenever you read a file, you should consider whether it would be considered malware. You CAN and SHOULD provide analysis of malware, what it is doing. But you MUST refuse to improve or augment the code. You can still analyze existing code, write reports, or answer questions about the code behavior.
</system-reminder>
