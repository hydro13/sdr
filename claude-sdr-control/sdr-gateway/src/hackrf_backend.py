"""
HackRF Backend - Hardware Abstraction Layer

Purpose: Python wrapper for HackRF One SDR control via pyhackrf2
Phase: 1 (MVP - Single HackRF)
Status: COMPLETE

This module provides a clean interface to HackRF hardware:
- Device connection/disconnection
- Frequency tuning (1 MHz - 6 GHz)
- Sample rate configuration (up to 20 MSPS)
- Gain control (LNA + VGA)
- IQ sample streaming

Architecture:
    This class wraps pyhackrf2 and handles:
    - Error handling (device not found, library missing, etc.)
    - Resource management (ensure device cleanup)
    - Parameter validation (frequency/gain ranges)
    - Sample buffering and conversion

Usage:
    backend = HackRFBackend()
    await backend.connect()
    await backend.set_frequency(1090e6)  # 1090 MHz
    samples = await backend.read_samples(1000000)  # 1M samples
    await backend.disconnect()
"""

import ctypes
import logging
import os
import queue
import sys
import time
from pathlib import Path
import numpy as np
from typing import Optional, Dict, Any
import asyncio

# Configure logging
logger = logging.getLogger('hackrf_backend')


def find_windows_library() -> Optional[Path]:
    """Find the HackRF DLL in the Python environment (conda layout) or on PATH."""
    folders = [Path(sys.prefix) / 'Library' / 'bin']
    folders += [Path(p) for p in os.environ.get('PATH', '').split(os.pathsep) if p]
    for folder in folders:
        for name in ('hackrf-0.dll', 'hackrf.dll', 'libhackrf.dll'):
            if (folder / name).is_file():
                return folder / name
    return None


def import_hackrf():
    """
    Import the HackRF class from pyhackrf2.

    pyhackrf2 always loads 'libhackrf.so.0', a name that only exists on Linux.
    On Windows, point that one load at the DLL while the module is imported.
    """
    library = find_windows_library() if sys.platform == 'win32' else None
    if library is None:
        from pyhackrf2 import HackRF
        return HackRF

    original = ctypes.CDLL

    def load(name, *args, **kwargs):
        if name == 'libhackrf.so.0':
            name = str(library)
        return original(name, *args, **kwargs)

    ctypes.CDLL = load
    try:
        with os.add_dll_directory(str(library.parent)):
            from pyhackrf2 import HackRF
    finally:
        ctypes.CDLL = original
    return HackRF


def close_device(device):
    """
    Close a pyhackrf2 device exactly once.

    pyhackrf2 forgets to mark the device as closed and closes it again when the
    object is destroyed. libhackrf has freed the device by then, which can crash.
    """
    device.close()
    device._device_opened = False


class HackRFError(Exception):
    """Base exception for HackRF-related errors"""
    pass


class HackRFNotFoundError(HackRFError):
    """Raised when no HackRF device is found"""
    pass


class HackRFBackend:
    """
    HackRF One hardware abstraction layer

    Manages a single HackRF device for SDR operations.
    """

    STREAM_BUFFER_SECONDS = 1.0   # unread samples kept before the oldest are dropped
    STREAM_TIMEOUT = 3.0          # s without samples before the device counts as lost
    FIRST_SAMPLES_TIMEOUT = 1.0   # s for the first ones, normally there within 0.1 s
    START_ATTEMPTS = 3

    def __init__(self):
        """Initialize HackRF backend (does not connect yet)"""
        self.device = None
        self.connected = False

        # Current configuration
        self.current_frequency = None
        self.current_sample_rate = None
        self.current_lna_gain = None
        self.current_vga_gain = None

        # Continuous reception, see start_stream()
        self._stream_queue = None
        self._stream_rest = bytearray()
        self._stream_callback = None
        self._stream_begun = False
        self.stream_bytes_dropped = 0

        # Device info
        self.serial_number = None
        self.firmware_version = None

        # Check if pyhackrf2 is available
        self.pyhackrf_available = False
        try:
            global HackRF
            HackRF = import_hackrf()
            self.pyhackrf_available = True
            logger.info("pyhackrf2 library loaded successfully")
        except ImportError as e:
            logger.warning(f"pyhackrf2 not available: {e}")
            logger.warning("HackRF hardware will not be accessible")
        except Exception as e:
            logger.warning(f"Error loading pyhackrf2: {e}")

        logger.info("HackRF backend initialized")

    async def connect(self) -> bool:
        """
        Connect to HackRF device

        Returns:
            bool: True if connected successfully

        Raises:
            HackRFNotFoundError: If no device found
            HackRFError: If connection fails
        """
        if not self.pyhackrf_available:
            raise HackRFError(
                "pyhackrf2 library not available. "
                "Install libhackrf system library and run: pip install pyhackrf2"
            )

        if self.connected:
            logger.warning("Already connected to HackRF")
            return True

        try:
            logger.info("Connecting to HackRF...")

            # Open device (this is blocking, run in executor for async)
            loop = asyncio.get_event_loop()
            self.device = await loop.run_in_executor(None, HackRF)

            # Get device info
            self.serial_number = await loop.run_in_executor(
                None,
                self.device.get_serial_no
            )

            # Firmware version not directly available in pyhackrf2
            self.firmware_version = "unknown"

            self.connected = True

            logger.info(f"✅ Connected to HackRF")
            logger.info(f"  Serial: {self.serial_number}")
            logger.info(f"  Firmware: {self.firmware_version}")

            return True

        except FileNotFoundError:
            raise HackRFNotFoundError(
                "No HackRF device found. "
                "Check USB connection and driver installation."
            )
        except Exception as e:
            logger.error(f"Failed to connect to HackRF: {e}")
            raise HackRFError(f"Connection failed: {e}")

    async def disconnect(self):
        """
        Disconnect from HackRF device

        Ensures proper cleanup of resources.
        """
        if not self.connected:
            logger.debug("Not connected, nothing to disconnect")
            return

        try:
            if self.device:
                logger.info("Disconnecting from HackRF...")

                # Close device (blocking operation)
                loop = asyncio.get_event_loop()
                await loop.run_in_executor(None, close_device, self.device)

                self.device = None
                self.connected = False

                logger.info("✅ Disconnected from HackRF")
        except Exception as e:
            logger.error(f"Error during disconnect: {e}")
            # Still mark as disconnected to avoid stuck state
            self.connected = False
            self.device = None

    async def set_frequency(self, frequency: float):
        """
        Set center frequency

        Args:
            frequency: Frequency in Hz (1 MHz - 6 GHz)

        Raises:
            HackRFError: If not connected or invalid frequency
        """
        self._check_connected()

        # Validate frequency range
        if frequency < 1e6 or frequency > 6e9:
            raise HackRFError(
                f"Frequency {frequency/1e6:.3f} MHz out of range. "
                f"Valid range: 1 MHz - 6000 MHz"
            )

        try:
            logger.info(f"Setting frequency to {frequency/1e6:.3f} MHz")

            # Set frequency (property in pyhackrf2)
            loop = asyncio.get_event_loop()
            await loop.run_in_executor(
                None,
                setattr,
                self.device,
                'center_freq',
                int(frequency)
            )

            self.current_frequency = frequency
            logger.debug(f"✅ Frequency set to {frequency/1e6:.3f} MHz")

        except Exception as e:
            logger.error(f"Failed to set frequency: {e}")
            raise HackRFError(f"Set frequency failed: {e}")

    async def set_sample_rate(self, sample_rate: float):
        """
        Set sample rate

        Args:
            sample_rate: Sample rate in Hz (2 MHz - 20 MHz typical)

        Raises:
            HackRFError: If not connected or invalid sample rate
        """
        self._check_connected()

        # Validate sample rate (HackRF supports up to 20 MSPS)
        if sample_rate < 1e6 or sample_rate > 20e6:
            raise HackRFError(
                f"Sample rate {sample_rate/1e6:.1f} MSPS out of range. "
                f"Valid range: 1 - 20 MSPS"
            )

        try:
            logger.info(f"Setting sample rate to {sample_rate/1e6:.1f} MSPS")

            # Set sample rate (property in pyhackrf2)
            loop = asyncio.get_event_loop()
            await loop.run_in_executor(
                None,
                setattr,
                self.device,
                'sample_rate',
                int(sample_rate)
            )

            self.current_sample_rate = sample_rate
            logger.debug(f"✅ Sample rate set to {sample_rate/1e6:.1f} MSPS")

        except Exception as e:
            logger.error(f"Failed to set sample rate: {e}")
            raise HackRFError(f"Set sample rate failed: {e}")

    async def set_gains(self, lna_gain: int = 32, vga_gain: int = 40):
        """
        Set LNA and VGA gains

        Args:
            lna_gain: LNA gain in dB (0-40 dB in 8 dB steps)
            vga_gain: VGA gain in dB (0-62 dB in 2 dB steps)

        Raises:
            HackRFError: If not connected or invalid gains
        """
        self._check_connected()

        # Validate and snap to valid LNA gain values (0, 8, 16, 24, 32, 40)
        valid_lna = [0, 8, 16, 24, 32, 40]
        if lna_gain not in valid_lna:
            # Snap to nearest valid value
            lna_gain = min(valid_lna, key=lambda x: abs(x - lna_gain))
            logger.warning(f"LNA gain adjusted to nearest valid value: {lna_gain} dB")

        # Validate VGA gain (0-62 in 2 dB steps)
        if vga_gain < 0 or vga_gain > 62:
            raise HackRFError(f"VGA gain {vga_gain} out of range (0-62 dB)")

        # Snap to 2 dB steps
        vga_gain = (vga_gain // 2) * 2

        try:
            logger.info(f"Setting gains: LNA={lna_gain} dB, VGA={vga_gain} dB")

            loop = asyncio.get_event_loop()

            # Set LNA gain (property in pyhackrf2)
            await loop.run_in_executor(
                None,
                setattr,
                self.device,
                'lna_gain',
                lna_gain
            )

            # Set VGA gain (property in pyhackrf2)
            await loop.run_in_executor(
                None,
                setattr,
                self.device,
                'vga_gain',
                vga_gain
            )

            self.current_lna_gain = lna_gain
            self.current_vga_gain = vga_gain

            logger.debug(f"✅ Gains set: LNA={lna_gain} dB, VGA={vga_gain} dB")

        except Exception as e:
            logger.error(f"Failed to set gains: {e}")
            raise HackRFError(f"Set gains failed: {e}")

    async def read_samples(self, num_samples: int) -> bytes:
        """
        Read IQ samples from HackRF

        Args:
            num_samples: Number of IQ samples to read

        Returns:
            bytes: Raw IQ samples in int8 format (I,Q,I,Q,...)

        Raises:
            HackRFError: If not connected or read fails
        """
        self._check_connected()

        if self.current_frequency is None:
            raise HackRFError("Frequency not set. Call set_frequency() first.")

        if self.current_sample_rate is None:
            raise HackRFError("Sample rate not set. Call set_sample_rate() first.")

        try:
            logger.debug(f"Reading {num_samples} samples...")

            loop = asyncio.get_event_loop()

            # read_samples() handles start_rx/stop_rx internally in pyhackrf2
            await loop.run_in_executor(None, self.device.read_samples, num_samples)

            # read_samples() returns complex floats with a wrong offset. The
            # untouched int8 data that clients expect stays in device.buffer.
            samples_bytes = bytes(self.device.buffer)

            logger.debug(f"✅ Read {len(samples_bytes)} bytes ({len(samples_bytes)//2} IQ samples)")

            return samples_bytes

        except Exception as e:
            logger.error(f"Failed to read samples: {e}")
            raise HackRFError(f"Read samples failed: {e}")

    async def start_stream(self):
        """
        Start receiving without interruption; fetch the samples with read_stream().

        read_samples() stops and restarts the receiver on every call, and
        everything transmitted in between is missed.
        """
        self._check_connected()
        if self.current_frequency is None or self.current_sample_rate is None:
            raise HackRFError("Set the frequency and sample rate first.")

        pending = queue.Queue()
        max_bytes = 2 * self.current_sample_rate * self.STREAM_BUFFER_SECONDS

        def on_samples(data) -> bool:
            # Runs in libhackrf's USB thread, which must never wait
            while pending.qsize() * len(data) >= max_bytes:
                try:
                    self.stream_bytes_dropped += len(pending.get_nowait())
                except queue.Empty:
                    break
            pending.put(data)
            return False      # keep receiving

        self._stream_queue = pending
        self._stream_rest = bytearray()
        self._stream_callback = on_samples
        self._stream_begun = False
        self.stream_bytes_dropped = 0
        self.device.sample_count_limit = 0      # no limit
        try:
            await asyncio.get_running_loop().run_in_executor(
                None, self.device.start_rx, on_samples)
        except Exception as e:
            self._stream_queue = None
            raise HackRFError(f"Start streaming failed: {e}")

    async def read_stream(self, num_samples: int) -> bytes:
        """
        Wait for the next num_samples samples of the running stream.

        Returns raw int8 IQ data (I,Q,I,Q,...), like read_samples().
        """
        if self._stream_queue is None:
            raise HackRFError("Not streaming. Call start_stream() first.")
        loop = asyncio.get_running_loop()
        if not self._stream_begun:
            await loop.run_in_executor(None, self._await_first_samples)
            self._stream_begun = True
        return await loop.run_in_executor(None, self._collect, 2 * num_samples)

    def _await_first_samples(self):
        """
        Switch reception off and on again when nothing comes in.

        When an earlier program was ended while it received, the HackRF often
        stays silent the first time it is started after that.
        """
        for attempt in range(1, self.START_ATTEMPTS + 1):
            deadline = time.monotonic() + self.FIRST_SAMPLES_TIMEOUT
            while time.monotonic() < deadline:
                if not self._stream_queue.empty():
                    return
                time.sleep(0.01)
            if attempt < self.START_ATTEMPTS:
                logger.warning("No samples after starting, trying again")
                try:
                    self.device.stop_rx()
                    self.device.start_rx(self._stream_callback)
                except Exception as e:
                    raise HackRFError(f"Start streaming failed: {e}")

    def _collect(self, num_bytes: int) -> bytes:
        rest = self._stream_rest
        while len(rest) < num_bytes:
            try:
                rest += self._stream_queue.get(timeout=self.STREAM_TIMEOUT)
            except queue.Empty:
                raise HackRFError("The HackRF stopped sending samples")
        block = bytes(rest[:num_bytes])
        del rest[:num_bytes]
        return block

    async def stop_stream(self):
        """Stop the stream started by start_stream()."""
        if self._stream_queue is None:
            return
        self._stream_queue = None
        if self.device:
            try:
                await asyncio.get_running_loop().run_in_executor(None, self.device.stop_rx)
            except Exception as e:
                raise HackRFError(f"Stop streaming failed: {e}")

    def get_status(self) -> Dict[str, Any]:
        """
        Get current HackRF status

        Returns:
            dict: Status information including:
                - connected: bool
                - serial: str or None
                - firmware: str or None
                - frequency: float or None
                - sample_rate: float or None
                - lna_gain: int or None
                - vga_gain: int or None
        """
        return {
            'connected': self.connected,
            'serial': self.serial_number,
            'firmware': self.firmware_version,
            'frequency': self.current_frequency,
            'sample_rate': self.current_sample_rate,
            'lna_gain': self.current_lna_gain,
            'vga_gain': self.current_vga_gain
        }

    def _check_connected(self):
        """
        Internal helper: Ensure device is connected

        Raises:
            HackRFError: If not connected
        """
        if not self.connected or self.device is None:
            raise HackRFError("Not connected to HackRF. Call connect() first.")

    def __del__(self):
        """Cleanup on object destruction"""
        if self.connected and self.device:
            try:
                close_device(self.device)
            except Exception:
                pass


# Example usage
async def main():
    """Example usage of HackRF backend"""
    backend = HackRFBackend()

    try:
        # Connect
        await backend.connect()

        # Configure for ADS-B (1090 MHz)
        await backend.set_frequency(1090e6)
        await backend.set_sample_rate(2e6)
        await backend.set_gains(lna_gain=32, vga_gain=40)

        # Read samples (0.5 second worth)
        samples = await backend.read_samples(1_000_000)  # 2 MSPS * 0.5 sec

        # Print stats
        status = backend.get_status()
        print(f"\n📊 HackRF Status:")
        print(f"  Serial: {status['serial']}")
        print(f"  Frequency: {status['frequency']/1e6:.3f} MHz")
        print(f"  Sample rate: {status['sample_rate']/1e6:.1f} MSPS")
        print(f"  Gains: LNA={status['lna_gain']} dB, VGA={status['vga_gain']} dB")
        print(f"  Samples read: {len(samples)} bytes")

    except HackRFNotFoundError:
        print("❌ No HackRF device found")
        print("   Check USB connection and driver installation")
    except HackRFError as e:
        print(f"❌ HackRF error: {e}")
    finally:
        await backend.disconnect()


if __name__ == '__main__':
    # Test the backend
    print("=" * 60)
    print("HackRF Backend - Test Mode")
    print("=" * 60)
    print()

    asyncio.run(main())
