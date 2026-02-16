"""
Client Manager for SDR Gateway

Manages multiple WebSocket clients, tracks their state, and maintains statistics.

Phase 2 - Multi-Client Time Slicing
"""

import logging
from datetime import datetime
from typing import Dict, Optional, Any
from dataclasses import dataclass, field
import uuid

# Import Phase 5 database logging
from database_logger import DatabaseLogger

logger = logging.getLogger('client_manager')

# Database logger (Phase 5)
db_logger = DatabaseLogger(user_id="sdr-gateway")


@dataclass
class ClientInfo:
    """Information about a connected client"""
    client_id: str
    websocket: Any  # WebSocket connection
    app_name: Optional[str] = None

    # Requested configuration
    frequency: Optional[float] = None
    sample_rate: Optional[float] = None
    lna_gain: Optional[int] = None
    vga_gain: Optional[int] = None

    # Connection info
    connected_at: datetime = field(default_factory=datetime.now)
    last_request_at: Optional[datetime] = None

    # Statistics
    total_requests: int = 0
    total_samples_received: int = 0
    total_bytes_received: int = 0

    # State
    is_streaming: bool = False  # Continuous streaming mode
    priority: int = 0  # Priority level (0 = normal, higher = more important)


class ClientManager:
    """
    Manages all connected WebSocket clients

    Features:
    - Client registration and tracking
    - Unique ID generation
    - Client state management
    - Statistics tracking
    - Priority management
    """

    def __init__(self):
        """Initialize ClientManager"""
        self.clients: Dict[str, ClientInfo] = {}
        logger.info("ClientManager initialized")

    def generate_client_id(self) -> str:
        """
        Generate a unique client ID

        Returns:
            Unique client ID (8-character hex)
        """
        return uuid.uuid4().hex[:8]

    def register_client(self, websocket: Any, app_name: Optional[str] = None) -> str:
        """
        Register a new client

        Args:
            websocket: WebSocket connection
            app_name: Optional application name

        Returns:
            Assigned client ID
        """
        client_id = self.generate_client_id()

        client_info = ClientInfo(
            client_id=client_id,
            websocket=websocket,
            app_name=app_name or f"client-{client_id}"
        )

        self.clients[client_id] = client_info

        logger.info(f"Client registered: {client_id} (app: {client_info.app_name})")
        logger.info(f"  Total clients: {len(self.clients)}")

        # Log to database (Phase 5)
        db_logger.log_client_connected(
            client_id=client_id,
            app_id=client_info.app_name,
            frequency=client_info.frequency,
            sample_rate=client_info.sample_rate,
            ip_address=None  # TODO: Extract from websocket connection
        )

        return client_id

    def unregister_client(self, client_id: str) -> bool:
        """
        Unregister a client

        Args:
            client_id: Client ID to remove

        Returns:
            True if client was found and removed
        """
        if client_id in self.clients:
            client_info = self.clients.pop(client_id)

            # Calculate session duration
            duration_seconds = (datetime.now() - client_info.connected_at).total_seconds()

            logger.info(f"Client unregistered: {client_id} (app: {client_info.app_name})")
            logger.info(f"  Session stats: {client_info.total_requests} requests, "
                       f"{client_info.total_samples_received} samples, "
                       f"{client_info.total_bytes_received/1024/1024:.1f} MB")
            logger.info(f"  Remaining clients: {len(self.clients)}")

            # Log to database (Phase 5)
            db_logger.log_client_disconnected(
                client_id=client_id,
                app_id=client_info.app_name,
                duration_seconds=duration_seconds,
                bytes_sent=client_info.total_bytes_received
            )

            return True
        return False

    def get_client(self, client_id: str) -> Optional[ClientInfo]:
        """
        Get client info by ID

        Args:
            client_id: Client ID

        Returns:
            ClientInfo if found, None otherwise
        """
        return self.clients.get(client_id)

    def update_client_config(
        self,
        client_id: str,
        frequency: Optional[float] = None,
        sample_rate: Optional[float] = None,
        lna_gain: Optional[int] = None,
        vga_gain: Optional[int] = None
    ):
        """
        Update client's requested configuration

        Args:
            client_id: Client ID
            frequency: Requested frequency (Hz)
            sample_rate: Requested sample rate (Hz)
            lna_gain: LNA gain (dB)
            vga_gain: VGA gain (dB)
        """
        client = self.clients.get(client_id)
        if not client:
            logger.warning(f"Cannot update config for unknown client: {client_id}")
            return

        if frequency is not None:
            client.frequency = frequency
        if sample_rate is not None:
            client.sample_rate = sample_rate
        if lna_gain is not None:
            client.lna_gain = lna_gain
        if vga_gain is not None:
            client.vga_gain = vga_gain

        client.last_request_at = datetime.now()
        client.total_requests += 1

        logger.debug(f"Client {client_id} config updated: {frequency/1e6:.3f} MHz @ {sample_rate/1e6:.1f} MSPS")

        # Log frequency tuning to database (Phase 5)
        if frequency is not None:
            db_logger.log_frequency_tuned(
                frequency=frequency,
                client_id=client_id,
                sample_rate=sample_rate or 0,
                lna_gain=lna_gain or 0,
                vga_gain=vga_gain or 0
            )

    def update_client_stats(self, client_id: str, samples_count: int, bytes_count: int):
        """
        Update client statistics

        Args:
            client_id: Client ID
            samples_count: Number of samples sent
            bytes_count: Number of bytes sent
        """
        client = self.clients.get(client_id)
        if not client:
            return

        client.total_samples_received += samples_count
        client.total_bytes_received += bytes_count

        # NOTE (Phase 5): log_samples_sent() not called here to avoid database bloat
        # This method is called very frequently (every data chunk)
        # Session totals are logged in unregister_client() via log_client_disconnected()
        # For real-time monitoring, log_samples_sent() should be called from gateway_service.py
        # at appropriate intervals (e.g., every 10 MB or every N seconds)

    def set_streaming_mode(self, client_id: str, streaming: bool):
        """
        Set client streaming mode

        Args:
            client_id: Client ID
            streaming: True for continuous streaming, False for one-shot
        """
        client = self.clients.get(client_id)
        if client:
            client.is_streaming = streaming
            logger.info(f"Client {client_id} streaming mode: {streaming}")

    def set_priority(self, client_id: str, priority: int):
        """
        Set client priority

        Args:
            client_id: Client ID
            priority: Priority level (0 = normal, higher = more important)
        """
        client = self.clients.get(client_id)
        if client:
            client.priority = priority
            logger.info(f"Client {client_id} priority set to {priority}")

    def get_all_clients(self) -> Dict[str, ClientInfo]:
        """
        Get all registered clients

        Returns:
            Dictionary of client_id -> ClientInfo
        """
        return self.clients.copy()

    def get_client_count(self) -> int:
        """
        Get number of connected clients

        Returns:
            Number of clients
        """
        return len(self.clients)

    def get_streaming_clients(self) -> Dict[str, ClientInfo]:
        """
        Get all clients in streaming mode

        Returns:
            Dictionary of streaming clients
        """
        return {
            cid: info
            for cid, info in self.clients.items()
            if info.is_streaming
        }

    def get_stats(self) -> Dict[str, Any]:
        """
        Get overall statistics

        Returns:
            Statistics dictionary
        """
        total_requests = sum(c.total_requests for c in self.clients.values())
        total_samples = sum(c.total_samples_received for c in self.clients.values())
        total_bytes = sum(c.total_bytes_received for c in self.clients.values())

        return {
            'total_clients': len(self.clients),
            'streaming_clients': len(self.get_streaming_clients()),
            'total_requests': total_requests,
            'total_samples': total_samples,
            'total_bytes': total_bytes,
            'clients': {
                cid: {
                    'app_name': info.app_name,
                    'frequency': info.frequency,
                    'sample_rate': info.sample_rate,
                    'connected_at': info.connected_at.isoformat(),
                    'requests': info.total_requests,
                    'samples': info.total_samples_received,
                    'bytes': info.total_bytes_received,
                    'streaming': info.is_streaming,
                    'priority': info.priority
                }
                for cid, info in self.clients.items()
            }
        }
