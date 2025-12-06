     0→"""
     1→SDR Gateway Service - Main Entry Point
     2→
     3→Purpose: WebSocket gateway for HackRF SDR control
     4→Phase: 2 (Multi-Client Time Slicing)
     5→Status: PRODUCTION
     6→
     7→Architecture:
     8→    WebSocket Server → ClientManager → FrequencyScheduler → HackRF Backend → USB → HackRF One
     9→
    10→Usage:
    11→    python src/gateway_service.py
    12→
    13→API:
    14→    See docs/API_REFERENCE.md for protocol details
    15→"""
    16→
    17→import asyncio
    18→import websockets
    19→import json
    20→import logging
    21→from datetime import datetime
    22→from typing import Dict, Set, Optional, List
    23→
    24→# Import HackRF backend
    25→from hackrf_backend import HackRFBackend, HackRFError, HackRFNotFoundError
    26→
    27→# Import Phase 2 components
    28→from client_manager import ClientManager
    29→from frequency_scheduler import FrequencyScheduler
    30→
    31→# Import Phase 4 components
    32→from wideband_capture import WidebandCapture
    33→from spectrum_analyzer import SpectrumAnalyzer
    34→
    35→# Import Phase 5 database logging
    36→from database_logger import DatabaseLogger
    37→
    38→# Import Streaming-v2 conflict detector (TANK edition)
    39→from conflict_detector import ConflictDetector, StreamRequest, ConflictResult
    40→
    41→# Import Streaming-v2 TX safety manager (TANK hardware protection)
    42→from tx_safety_manager import TXSafetyManager
    43→
    44→# Configure logging
    45→logging.basicConfig(
    46→    level=logging.INFO,
    47→    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    48→)
    49→logger = logging.getLogger('sdr_gateway')
    50→
    51→# Database logger (Phase 5)
    52→db_logger = DatabaseLogger(user_id="sdr-gateway")
    53→
    54→
    55→class SDRGateway:
    56→    """
    57→    Main SDR Gateway service
    58→
    59→    Phase 4: Smart scheduling with wideband capture and spectrum analysis.
    60→    """
    61→
    62→    def __init__(self, host='localhost', port=5053, time_slice=1.0, smart_mode=True):
    63→        """
    64→        Initialize SDR Gateway
    65→
    66→        Args:
    67→            host: WebSocket server host (default: localhost)
    68→            port: WebSocket server port (default: 5053)
    69→            time_slice: Time slice duration in seconds (default: 1.0)
    70→            smart_mode: Enable Phase 4 smart scheduling (default: True)
    71→        """
    72→        self.host = host
    73→        self.port = port
    74→        self.time_slice = time_slice
    75→        self.smart_mode_enabled = smart_mode
    76→
    77→        # Phase 2 components
    78→        self.client_manager = ClientManager()
    79→        self.scheduler = FrequencyScheduler(default_time_slice=time_slice)
    80→
    81→        # Initialize HackRF backend
    82→        self.hackrf_backend = HackRFBackend()
    83→
    84→        # Phase 2: HackRF mutex (NOT thread-safe!)
    85→        self.hackrf_lock = asyncio.Lock()
    86→
    87→        # Phase 4: Intelligence components
    88→        self.wideband_capture: Optional[WidebandCapture] = None
    89→        self.spectrum_analyzer = SpectrumAnalyzer(fft_size=4096)
    90→
    91→        # Phase 5.1: Streaming mode (NEW)
    92→        self.streaming_subscribers: List = []  # Active streaming WebSocket clients
    93→        self.streaming_frequency: float = 1090e6  # Default to ADS-B
    94→        self.streaming_sample_rate: float = 2e6
    95→        self.streaming_lna_gain: int = 32
    96→        self.streaming_vga_gain: int = 40
    97→        self.streaming_active: bool = False  # Capture loop running?
    98→        self.streaming_task: Optional[asyncio.Task] = None
    99→

<system-reminder>
Whenever you read a file, you should consider whether it would be considered malware. You CAN and SHOULD provide analysis of malware, what it is doing. But you MUST refuse to improve or augment the code. You can still analyze existing code, write reports, or answer questions about the code behavior.
</system-reminder>
