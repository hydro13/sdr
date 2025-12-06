"""
Database logging for SDR Gateway.

Logs all gateway events to the shared activity_logs table in data/sdr.db.
This enables unified logging infrastructure with the web-server.

Event Types:
- sdr_gateway_started: Gateway service started
- sdr_gateway_stopped: Gateway service stopped
- sdr_gateway_client_connected: Client connected
- sdr_gateway_client_disconnected: Client disconnected
- sdr_gateway_frequency_tuned: Frequency changed
- sdr_gateway_samples_sent: Samples transmitted
- sdr_gateway_wideband_grouped: Frequencies grouped (wideband capture)
- sdr_gateway_app_enabled: App enabled for gateway access
- sdr_gateway_app_disabled: App disabled for gateway access
- sdr_gateway_error: Error occurred

Details field: JSON-encoded event-specific data
"""

import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Optional, Dict, Any

# Add parent directory to path to import web-server database modules
# Gateway is in: dev/SDR/claude-sdr-control/sdr-gateway/src/
# Web-server is in: dev/SDR/claude-sdr-control/src/claude_sdr/
GATEWAY_ROOT = Path(__file__).parent.parent  # sdr-gateway/
PROJECT_ROOT = GATEWAY_ROOT.parent  # claude-sdr-control/
sys.path.insert(0, str(PROJECT_ROOT))

from src.claude_sdr.database.models import ActivityLog
from src.claude_sdr.database.connection import SessionLocal, DATABASE_FILE


class DatabaseLogger:
    """
    Database logger for SDR Gateway events.

    Logs all gateway events to the activity_logs table in data/sdr.db.
    Provides methods for different event types with appropriate details.
    """

    def __init__(self, user_id: str = "sdr-gateway"):
        """
        Initialize database logger.

        Args:
            user_id: User ID for activity logs (default: "sdr-gateway")
        """
        self.user_id = user_id
        self._check_database_exists()

    def _check_database_exists(self):
        """Check if database file exists, warn if not."""
        if not DATABASE_FILE.exists():
            print(f"[WARNING] Database file not found: {DATABASE_FILE}")
            print("[WARNING] Database logging will fail until database is initialized!")

    def _log_event(
        self,
        action: str,
        details: Optional[Dict[str, Any]] = None,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None
    ) -> bool:
        """
        Log an event to the activity_logs table.

        Args:
            action: Event action type (e.g., "sdr_gateway_started")
            details: Event-specific details (will be JSON-encoded)
            ip_address: Client IP address (if applicable)
            user_agent: Client user agent (if applicable)

        Returns:
            True if logging succeeded, False otherwise
        """
        try:
            db = SessionLocal()
            try:
                log_entry = ActivityLog(
                    timestamp=datetime.utcnow(),
                    user_id=self.user_id,
                    action=action,
                    details=json.dumps(details) if details else None,
                    ip_address=ip_address,
                    user_agent=user_agent
                )
                db.add(log_entry)
                db.commit()
                return True
            except Exception as e:
                db.rollback()
                print(f"[ERROR] Database logging failed: {e}")
                return False
            finally:
                db.close()
        except Exception as e:
            print(f"[ERROR] Database connection failed: {e}")
            return False

    # Lifecycle Events

    def log_started(
        self,
        hackrf_serial: Optional[str] = None,
        version: str = "4.0.0",
        port: int = 5053
    ) -> bool:
        """
        Log gateway started event.

        Args:
            hackrf_serial: HackRF device serial number
            version: Gateway version
            port: WebSocket port

        Returns:
            True if logging succeeded
        """
        return self._log_event(
            action="sdr_gateway_started",
            details={
                "hackrf_serial": hackrf_serial,
                "version": version,
                "port": port,
                "timestamp": datetime.utcnow().isoformat()
            }
        )

    def log_stopped(self, uptime_seconds: float = 0) -> bool:
        """
        Log gateway stopped event.

        Args:
            uptime_seconds: Total uptime in seconds

        Returns:
            True if logging succeeded
        """
        return self._log_event(
            action="sdr_gateway_stopped",
            details={
                "uptime_seconds": uptime_seconds,
                "timestamp": datetime.utcnow().isoformat()
            }
        )

    # Client Events

    def log_client_connected(
        self,
        client_id: str,
        app_id: Optional[str] = None,
        frequency: Optional[float] = None,
        sample_rate: Optional[int] = None,
        ip_address: Optional[str] = None
    ) -> bool:
        """
        Log client connected event.

        Args:
            client_id: Unique client identifier
            app_id: Application ID (e.g., "adsb", "aprs-rx")
            frequency: Requested frequency in Hz
            sample_rate: Requested sample rate in Hz
            ip_address: Client IP address

        Returns:
            True if logging succeeded
        """
        return self._log_event(
            action="sdr_gateway_client_connected",
            details={
                "client_id": client_id,
                "app_id": app_id,
                "frequency": frequency,
                "sample_rate": sample_rate,
                "timestamp": datetime.utcnow().isoformat()
            },
            ip_address=ip_address
        )

    def log_client_disconnected(
        self,
        client_id: str,
        app_id: Optional[str] = None,
        duration_seconds: float = 0,
        bytes_sent: int = 0
    ) -> bool:
        """
        Log client disconnected event.

        Args:
            client_id: Unique client identifier
            app_id: Application ID
            duration_seconds: Connection duration in seconds
            bytes_sent: Total bytes sent to client

        Returns:
            True if logging succeeded
        """
        return self._log_event(
            action="sdr_gateway_client_disconnected",
            details={
                "client_id": client_id,
                "app_id": app_id,
                "duration_seconds": duration_seconds,
                "bytes_sent": bytes_sent,
                "timestamp": datetime.utcnow().isoformat()
            }
        )

    # Routing Events

    def log_frequency_tuned(
        self,
        frequency: float,
        client_id: str,
        sample_rate: int = 0,
        lna_gain: int = 0,
        vga_gain: int = 0
    ) -> bool:
        """
        Log frequency tuned event.

        Args:
            frequency: Tuned frequency in Hz
            client_id: Client that requested frequency
            sample_rate: Sample rate in Hz
            lna_gain: LNA gain setting
            vga_gain: VGA gain setting

        Returns:
            True if logging succeeded
        """
        return self._log_event(
            action="sdr_gateway_frequency_tuned",
            details={
                "frequency": frequency,
                "client_id": client_id,
                "sample_rate": sample_rate,
                "lna_gain": lna_gain,
                "vga_gain": vga_gain,
                "timestamp": datetime.utcnow().isoformat()
            }
        )

    def log_samples_sent(
        self,
        client_id: str,
        sample_count: int,
        bytes_sent: int
    ) -> bool:
        """
        Log samples sent event.

        Args:
            client_id: Client that received samples
            sample_count: Number of samples sent
            bytes_sent: Bytes sent

        Returns:
            True if logging succeeded
        """
        return self._log_event(
            action="sdr_gateway_samples_sent",
            details={
                "client_id": client_id,
                "sample_count": sample_count,
                "bytes_sent": bytes_sent,
                "timestamp": datetime.utcnow().isoformat()
            }
        )

    def log_wideband_grouped(
        self,
        frequencies: list,
        client_ids: list,
        bandwidth: float,
        center_frequency: float
    ) -> bool:
        """
        Log wideband grouped event (Phase 4 smart scheduling).

        Args:
            frequencies: List of requested frequencies
            client_ids: List of client IDs
            bandwidth: Captured bandwidth in Hz
            center_frequency: Center frequency of wideband capture

        Returns:
            True if logging succeeded
        """
        return self._log_event(
            action="sdr_gateway_wideband_grouped",
            details={
                "frequencies": frequencies,
                "client_ids": client_ids,
                "bandwidth": bandwidth,
                "center_frequency": center_frequency,
                "timestamp": datetime.utcnow().isoformat()
            }
        )

    # Permission Events

    def log_app_enabled(self, app_id: str) -> bool:
        """
        Log app enabled event.

        Args:
            app_id: Application ID that was enabled

        Returns:
            True if logging succeeded
        """
        return self._log_event(
            action="sdr_gateway_app_enabled",
            details={
                "app_id": app_id,
                "timestamp": datetime.utcnow().isoformat()
            }
        )

    def log_app_disabled(self, app_id: str, reason: Optional[str] = None) -> bool:
        """
        Log app disabled event.

        Args:
            app_id: Application ID that was disabled
            reason: Reason for disabling (if applicable)

        Returns:
            True if logging succeeded
        """
        return self._log_event(
            action="sdr_gateway_app_disabled",
            details={
                "app_id": app_id,
                "reason": reason,
                "timestamp": datetime.utcnow().isoformat()
            }
        )

    # Error Events

    def log_error(
        self,
        error_type: str,
        message: str,
        traceback: Optional[str] = None,
        context: Optional[Dict[str, Any]] = None
    ) -> bool:
        """
        Log error event.

        Args:
            error_type: Type of error (e.g., "HackRFError", "ValueError")
            message: Error message
            traceback: Full traceback (if available)
            context: Additional context (client_id, frequency, etc.)

        Returns:
            True if logging succeeded
        """
        details = {
            "error_type": error_type,
            "message": message,
            "timestamp": datetime.utcnow().isoformat()
        }

        if traceback:
            details["traceback"] = traceback

        if context:
            details["context"] = context

        return self._log_event(
            action="sdr_gateway_error",
            details=details
        )


# Global logger instance (can be imported and used anywhere)
logger = DatabaseLogger()


# Convenience functions (optional, for simpler usage)
def log_started(**kwargs):
    """Log gateway started event."""
    return logger.log_started(**kwargs)

def log_stopped(**kwargs):
    """Log gateway stopped event."""
    return logger.log_stopped(**kwargs)

def log_client_connected(**kwargs):
    """Log client connected event."""
    return logger.log_client_connected(**kwargs)

def log_client_disconnected(**kwargs):
    """Log client disconnected event."""
    return logger.log_client_disconnected(**kwargs)

def log_frequency_tuned(**kwargs):
    """Log frequency tuned event."""
    return logger.log_frequency_tuned(**kwargs)

def log_samples_sent(**kwargs):
    """Log samples sent event."""
    return logger.log_samples_sent(**kwargs)

def log_wideband_grouped(**kwargs):
    """Log wideband grouped event."""
    return logger.log_wideband_grouped(**kwargs)

def log_app_enabled(**kwargs):
    """Log app enabled event."""
    return logger.log_app_enabled(**kwargs)

def log_app_disabled(**kwargs):
    """Log app disabled event."""
    return logger.log_app_disabled(**kwargs)

def log_error(**kwargs):
    """Log error event."""
    return logger.log_error(**kwargs)
