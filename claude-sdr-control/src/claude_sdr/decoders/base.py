"""
Base Decoder - Gateway WebSocket client for IQ sample decoding.

All decoders inherit from this class and implement decode_iq().
The base class handles:
- WebSocket connection to SDR Gateway
- IQ sample reception and conversion
- Start/stop lifecycle
- Error recovery
"""

import asyncio
import json
import logging
from datetime import datetime
from typing import Optional, Callable, Any

import numpy as np

try:
    import websockets
except ImportError:
    websockets = None

logger = logging.getLogger(__name__)


class BaseDecoder:
    """Base class for all IQ decoders that connect to the SDR Gateway."""

    # Override in subclass
    name: str = "base"
    default_frequency: float = 100e6      # Hz
    default_sample_rate: float = 2e6      # Hz
    default_lna_gain: int = 32            # dB (0-40)
    default_vga_gain: int = 40            # dB (0-62)
    batch_samples: int = 1_000_000        # samples per message from the gateway

    def __init__(self):
        self.active: bool = False
        self.gateway_ws = None
        self.frequency: float = self.default_frequency
        self.sample_rate: float = self.default_sample_rate
        self.lna_gain: int = self.default_lna_gain
        self.vga_gain: int = self.default_vga_gain
        self.batches_processed: int = 0
        self.total_samples: int = 0
        self.started_at: Optional[datetime] = None
        self.error: Optional[str] = None      # why the gateway refused the stream
        self.lowered_db: int = 0              # gain that the gateway took away, see gain_guard.py
        self.overloaded: bool = False         # too strong, even with the lowest gain
        self._decode_callback: Optional[Callable] = None

    def iq_from_bytes(self, raw_bytes: bytes) -> np.ndarray:
        """Convert raw int8 IQ bytes from Gateway to complex64 numpy array."""
        samples_raw = np.frombuffer(raw_bytes, dtype=np.int8)
        i = samples_raw[::2].astype(np.float32)
        q = samples_raw[1::2].astype(np.float32)
        return (i + 1j * q) / 128.0

    async def decode_iq(self, iq_samples: np.ndarray) -> list:
        """
        Decode IQ samples into text lines for existing parsers.

        Override in subclass. Returns list of strings (one per decoded item).
        Each string should be in the format expected by the corresponding parser.

        Args:
            iq_samples: Complex64 numpy array of IQ samples

        Returns:
            List of decoded text lines (format depends on decoder type)
        """
        return []

    async def run(self, gateway_url: str = "ws://localhost:5053",
                  on_decoded: Optional[Callable] = None):
        """
        Main decode loop - connects to Gateway and processes IQ stream.

        Args:
            gateway_url: WebSocket URL of SDR Gateway
            on_decoded: Callback(lines: list[str]) called with decoded text lines
        """
        if websockets is None:
            logger.error(f"[{self.name}] websockets library not available")
            return

        self.active = True
        self._decode_callback = on_decoded
        self.started_at = datetime.now()
        self.batches_processed = 0
        self.total_samples = 0
        self.error = None

        logger.info(f"[{self.name}] Decoder starting: {self.frequency/1e6:.3f} MHz, "
                     f"{self.sample_rate/1e6:.1f} MSPS")

        try:
            async with websockets.connect(gateway_url, max_size=50*1024*1024) as ws:
                self.gateway_ws = ws
                logger.info(f"[{self.name}] Connected to Gateway @ {gateway_url}")

                # Receive welcome message
                welcome_msg = await ws.recv()
                if isinstance(welcome_msg, str):
                    welcome = json.loads(welcome_msg)
                    logger.info(f"[{self.name}] Gateway: {welcome.get('message', 'ok')}")

                # Start streaming
                await ws.send(json.dumps({
                    'action': 'start_stream',
                    'frequency': int(self.frequency),
                    'sample_rate': int(self.sample_rate),
                    'lna_gain': int(self.lna_gain),
                    'vga_gain': int(self.vga_gain),
                    'batch_samples': self.batch_samples
                }))

                # Receive status confirmation and verify frequency
                status_msg = await ws.recv()
                if isinstance(status_msg, str):
                    status_data = json.loads(status_msg)
                    msg = status_data.get('message', '')
                    logger.info(f"[{self.name}] {msg}")

                    # Check for errors or conflicts
                    if 'error' in (status_data.get('status'), status_data.get('type')):
                        logger.error(f"[{self.name}] Gateway error: {msg}")
                        self.error = msg
                        self.active = False
                        return

                    # Verify the confirmed frequency matches what we requested
                    confirmed_freq = status_data.get('frequency')
                    if confirmed_freq and abs(confirmed_freq - self.frequency) > 1e3:
                        logger.warning(f"[{self.name}] Frequency mismatch! "
                                       f"Requested {self.frequency/1e6:.3f} MHz, "
                                       f"Gateway confirmed {confirmed_freq/1e6:.3f} MHz")

                    self._set_gain_state(status_data)

                    # The gateway keeps its own rate if it was already streaming
                    self.sample_rate = status_data.get('sample_rate', self.sample_rate)

                # Small delay to let HackRF settle after frequency change
                await asyncio.sleep(0.2)

                log_every = max(1, round(10 * self.sample_rate / self.batch_samples))  # ~10 s

                # Continuous receive loop
                while self.active:
                    try:
                        message = await asyncio.wait_for(ws.recv(), timeout=10.0)

                        if isinstance(message, bytes):
                            # IQ samples from Gateway
                            iq = self.iq_from_bytes(message)
                            self.batches_processed += 1
                            self.total_samples += len(iq)

                            # Decode
                            decoded_lines = await self.decode_iq(iq)

                            # Callback with decoded data
                            if decoded_lines and self._decode_callback:
                                await self._decode_callback(decoded_lines)

                            if self.batches_processed % log_every == 0:
                                logger.info(f"[{self.name}] Batch {self.batches_processed}: "
                                            f"{self.total_samples/1e6:.1f}M samples processed")

                        elif isinstance(message, str):
                            data = json.loads(message)
                            if data.get('type') == 'gain':
                                self._set_gain_state(data)
                            elif data.get('type') == 'frequency_changed':
                                self._set_gain_state({})
                                self.frequency = data.get('frequency', self.frequency)
                                logger.info(f"[{self.name}] Frequency changed: "
                                            f"{self.frequency/1e6:.3f} MHz")
                                self.on_frequency_changed(self.frequency)

                    except asyncio.TimeoutError:
                        continue
                    except websockets.exceptions.ConnectionClosed:
                        logger.warning(f"[{self.name}] Gateway connection closed")
                        break
                    except Exception as e:
                        logger.error(f"[{self.name}] Processing error: {type(e).__name__}: {e}")

        except Exception as e:
            logger.error(f"[{self.name}] Fatal: {type(e).__name__}: {e}")

        finally:
            if self.gateway_ws:
                try:
                    await self.gateway_ws.send(json.dumps({'action': 'stop_stream'}))
                except:
                    pass
            self.gateway_ws = None
            self.active = False
            logger.info(f"[{self.name}] Decoder stopped "
                        f"(batches: {self.batches_processed}, "
                        f"samples: {self.total_samples/1e6:.1f}M)")

    def _set_gain_state(self, state: dict):
        self.lowered_db = state.get('lowered_db', 0)
        self.overloaded = state.get('overloaded', False)

    def on_frequency_changed(self, frequency: float):
        """Called once the gateway sends samples of a new frequency."""

    async def stop(self):
        """Stop the decoder."""
        logger.info(f"[{self.name}] Stop requested")
        self.active = False

    async def change_frequency(self, new_freq: float):
        """Change the tuned frequency during streaming."""
        if self.gateway_ws and self.active:
            await self.gateway_ws.send(json.dumps({
                'action': 'change_frequency',
                'frequency': int(new_freq)
            }))
            self.frequency = new_freq
            logger.info(f"[{self.name}] Frequency change requested: {new_freq/1e6:.3f} MHz")

    def get_status(self) -> dict:
        """Get decoder status for API."""
        return {
            'name': self.name,
            'active': self.active,
            'frequency_mhz': self.frequency / 1e6,
            'sample_rate_msps': self.sample_rate / 1e6,
            'batches_processed': self.batches_processed,
            'total_samples': self.total_samples,
            'started_at': self.started_at.isoformat() if self.started_at else None,
            'connected': self.gateway_ws is not None
        }
