# Python API Design Specification

**Project**: Claude SDR Control
**Version**: 1.0.0 (Draft)
**Last Updated**: 2025-11-21

## Overview

Dit document specificeert de Python API voor SDR control. De API is ontworpen om:
- **Unified interface** - Consistent across multiple SDR platforms
- **Claude Code friendly** - Easy to call from Bash tools
- **Extensible** - Easy to add new backends
- **Type-safe** - Python type hints throughout
- **Well-documented** - Docstrings + examples

---

## Architecture

```
┌────────────────────────────────────────────────┐
│  Claude Code (Bash Tool Wrapper)               │
├────────────────────────────────────────────────┤
│  CLI Interface (sdr_control.py)                │  ← Entry point
├────────────────────────────────────────────────┤
│  UnifiedSDRController (Facade)                 │  ← Main API
├────────────────────────────────────────────────┤
│  Backend Implementations                       │
│  ├─ PortaPackController                        │
│  ├─ SDRSharpController                         │
│  ├─ SDRConsoleController                       │
│  └─ HackRFController                           │
├────────────────────────────────────────────────┤
│  Communication Layers                          │
│  ├─ SerialConnection                           │
│  ├─ NetworkConnection                          │
│  └─ USBConnection                              │
└────────────────────────────────────────────────┘
```

---

## Core Classes

### 1. `UnifiedSDRController`

**Purpose**: Main API facade, backend-agnostic interface

```python
from typing import Optional, List, Dict
from enum import Enum

class Modulation(Enum):
    """Supported modulation types"""
    AM = "AM"
    FM = "FM"
    NFM = "NFM"  # Narrow FM
    WFM = "WFM"  # Wide FM
    USB = "USB"
    LSB = "LSB"
    CW = "CW"
    RAW = "RAW"  # Raw IQ

class SDRBackend(Enum):
    """Supported SDR backends"""
    PORTAPACK = "portapack"
    SDRSHARP = "sdrsharp"
    SDRCONSOLE = "sdrconsole"
    HACKRF = "hackrf"
    GNURADIO = "gnuradio"

class SDRStatus:
    """Current SDR state"""
    frequency: float          # Hz
    modulation: Modulation
    gain_lna: Optional[int]   # dB
    gain_vga: Optional[int]   # dB
    signal_strength: Optional[float]  # dBm
    squelch_enabled: bool
    squelch_threshold: Optional[int]
    recording: bool
    current_app: Optional[str]

class UnifiedSDRController:
    """
    Unified SDR control interface.

    Usage:
        sdr = UnifiedSDRController(backend=SDRBackend.PORTAPACK)
        sdr.connect()
        sdr.set_frequency(433.92e6)
        status = sdr.get_status()
        sdr.disconnect()
    """

    def __init__(
        self,
        backend: SDRBackend,
        connection_params: Optional[Dict] = None
    ):
        """
        Initialize SDR controller.

        Args:
            backend: Which SDR backend to use
            connection_params: Backend-specific parameters
                Examples:
                    {'port': 'COM3'}  # PortaPack
                    {'host': 'localhost', 'port': 3382}  # SDR# Net Remote
        """
        pass

    def connect(self) -> bool:
        """
        Establish connection to SDR.

        Returns:
            True if successful, False otherwise

        Raises:
            ConnectionError: If connection fails
        """
        pass

    def disconnect(self) -> None:
        """Close connection to SDR."""
        pass

    def set_frequency(self, freq_hz: float) -> bool:
        """
        Set center frequency.

        Args:
            freq_hz: Frequency in Hz (e.g., 433.92e6 for 433.92 MHz)

        Returns:
            True if successful

        Example:
            sdr.set_frequency(433.92e6)  # 433.92 MHz
        """
        pass

    def get_frequency(self) -> float:
        """
        Get current center frequency.

        Returns:
            Frequency in Hz
        """
        pass

    def set_modulation(self, mode: Modulation) -> bool:
        """
        Set modulation/demodulation mode.

        Args:
            mode: Modulation type (AM, FM, etc.)

        Returns:
            True if successful
        """
        pass

    def set_gain(
        self,
        lna: Optional[int] = None,
        vga: Optional[int] = None
    ) -> bool:
        """
        Set gain values.

        Args:
            lna: LNA gain in dB (0-40, steps of 8)
            vga: VGA gain in dB (0-62, steps of 2)

        Returns:
            True if successful

        Note:
            Not all backends support both gain types.
        """
        pass

    def get_status(self) -> SDRStatus:
        """
        Get current SDR status.

        Returns:
            SDRStatus object with current state
        """
        pass

    def get_signal_strength(self) -> Optional[float]:
        """
        Get current signal strength.

        Returns:
            Signal strength in dBm, or None if unavailable
        """
        pass

    def scan_range(
        self,
        start_hz: float,
        stop_hz: float,
        step_hz: float = 100e3,
        threshold_dbm: float = -50.0
    ) -> List[Dict]:
        """
        Scan frequency range for active signals.

        Args:
            start_hz: Start frequency (Hz)
            stop_hz: Stop frequency (Hz)
            step_hz: Step size (Hz), default 100 kHz
            threshold_dbm: Signal threshold (dBm), default -50 dBm

        Returns:
            List of detected signals:
            [
                {'frequency': 433.92e6, 'strength': -45.2},
                {'frequency': 434.05e6, 'strength': -38.1},
                ...
            ]
        """
        pass
```

---

### 2. `PortaPackController`

**Purpose**: PortaPack-specific implementation

```python
class PortaPackController:
    """
    PortaPack H2 controller via Serial Console API.

    Implements:
        - App management (applist, appstart)
        - Keyboard input (keyboard command)
        - Screen reading (accessibility_readall)
        - GPS injection (gotgps)
        - System control (reboot, rtcset)
    """

    def __init__(self, port: str = 'COM3', baudrate: int = 9600):
        """
        Initialize PortaPack controller.

        Args:
            port: Serial port (e.g., 'COM3' on Windows, '/dev/ttyUSB0' on Linux)
            baudrate: Serial baudrate (default 9600)
        """
        pass

    def send_command(self, command: str) -> str:
        """
        Send command to PortaPack Serial Console.

        Args:
            command: Command string (e.g., 'applist')

        Returns:
            Response from PortaPack

        Raises:
            TimeoutError: If no response within timeout
        """
        pass

    def list_apps(self) -> List[Dict]:
        """
        Get list of available apps.

        Returns:
            [
                {
                    'short_name': 'rx_freq',
                    'full_name': 'Frequency Receiver',
                    'category': 'Radio'
                },
                ...
            ]
        """
        pass

    def start_app(self, app_short_name: str) -> bool:
        """
        Start an app.

        Args:
            app_short_name: Short name from list_apps()

        Returns:
            True if successful
        """
        pass

    def send_keyboard_input(self, text: str) -> bool:
        """
        Send keyboard input to current app.

        Args:
            text: Text to send (will be hex-encoded)

        Returns:
            True if successful

        Example:
            controller.send_keyboard_input("433920000")
        """
        pass

    def read_screen(self) -> str:
        """
        Read screen content via screenframe command.

        Returns:
            Raw screen data (hex RGB values)

        Note:
            This returns raw data. Use parse_screen() to interpret.
        """
        pass

    def read_widgets(self) -> List[Dict]:
        """
        Read accessible widgets via accessibility_readall.

        Returns:
            [
                {
                    'type': 'TextField',
                    'content': '433.920',
                    'focused': True
                },
                {
                    'type': 'Button',
                    'content': 'Start',
                    'focused': False
                },
                ...
            ]
        """
        pass

    def inject_gps(
        self,
        latitude: float,
        longitude: float,
        altitude: Optional[float] = None,
        speed: Optional[float] = None,
        satellites: Optional[int] = None
    ) -> bool:
        """
        Inject GPS coordinates.

        Args:
            latitude: Latitude (decimal degrees)
            longitude: Longitude (decimal degrees)
            altitude: Altitude (meters)
            speed: Speed (m/s)
            satellites: Number of satellites in use

        Returns:
            True if successful

        Example:
            controller.inject_gps(52.3676, 4.9041, 10)  # Amsterdam
        """
        pass

    def reboot(self) -> bool:
        """Reboot PortaPack."""
        pass

    def set_rtc(
        self,
        year: int,
        month: int,
        day: int,
        hour: int,
        minute: int,
        second: int
    ) -> bool:
        """
        Set real-time clock.

        Args:
            year, month, day, hour, minute, second: Date/time components

        Returns:
            True if successful
        """
        pass
```

---

### 3. `SDRSharpController`

**Purpose**: SDR# (SDR Sharp) control via Net Remote plugin

```python
class SDRSharpController:
    """
    SDR# controller via Net Remote plugin (JSON API).

    Supports:
        - Network (TCP) or Serial connection
        - Get/Set operations
        - All major SDR# parameters
    """

    def __init__(
        self,
        connection_type: str = 'network',
        host: str = 'localhost',
        port: int = 3382
    ):
        """
        Initialize SDR# controller.

        Args:
            connection_type: 'network' or 'serial'
            host: Hostname (network mode)
            port: Port number (network mode) or COM port (serial mode)
        """
        pass

    def send_command(
        self,
        command: str,
        method: str,
        value: Optional[any] = None
    ) -> Dict:
        """
        Send JSON command to SDR#.

        Args:
            command: 'Get' or 'Set'
            method: Parameter name (e.g., 'Frequency')
            value: Value (for Set commands)

        Returns:
            Response dict

        Example:
            controller.send_command('Set', 'Frequency', 433920000)
        """
        pass

    def set_audio_gain(self, gain: int) -> bool:
        """Set audio gain (0-100)."""
        pass

    def set_filter_bandwidth(self, bandwidth_hz: int) -> bool:
        """Set filter bandwidth in Hz."""
        pass

    def set_squelch(self, enabled: bool, threshold: Optional[int] = None) -> bool:
        """Enable/disable squelch and set threshold."""
        pass

    def start_recording(self, filename: Optional[str] = None) -> bool:
        """Start recording."""
        pass

    def stop_recording(self) -> bool:
        """Stop recording."""
        pass

    def set_fm_stereo(self, enabled: bool) -> bool:
        """Enable/disable FM stereo."""
        pass
```

---

### 4. `SDRConsoleController`

**Purpose**: SDR Console control via CAT protocol

```python
class SDRConsoleController:
    """
    SDR Console controller via CAT (Kenwood TS-2000 protocol).

    Features:
        - Multi-receiver support (6 receivers)
        - Frequency and mode control
        - Signal meter reading
    """

    def __init__(self, port: str = 'COM10', baudrate: int = 57600):
        """
        Initialize SDR Console CAT controller.

        Args:
            port: Virtual COM port
            baudrate: Baudrate (default 57600)
        """
        pass

    def send_cat_command(self, command: str) -> str:
        """
        Send CAT command.

        Args:
            command: CAT command (e.g., 'FA00433920000;')

        Returns:
            Response string
        """
        pass

    def set_frequency_receiver(self, receiver: int, freq_hz: float) -> bool:
        """
        Set frequency for specific receiver.

        Args:
            receiver: Receiver number (1-6)
            freq_hz: Frequency in Hz

        Returns:
            True if successful
        """
        pass

    def set_mode_cat(self, mode: int) -> bool:
        """
        Set modulation mode (CAT protocol).

        Args:
            mode: Mode number (1=LSB, 2=USB, 3=CW, 4=FM, 5=AM, ...)

        Returns:
            True if successful
        """
        pass

    def get_signal_meter(self) -> int:
        """
        Read signal meter.

        Returns:
            S-meter value (0-9, or higher for dB over S9)
        """
        pass
```

---

### 5. `HackRFController`

**Purpose**: Direct HackRF hardware control (via pyhackrf2)

```python
class HackRFController:
    """
    Direct HackRF One control via pyhackrf2.

    Low-level access for:
        - Receive/transmit IQ samples
        - Frequency sweeps
        - Gain control
        - Custom signal processing
    """

    def __init__(self):
        """Initialize HackRF controller."""
        pass

    def open(self) -> bool:
        """Open HackRF device."""
        pass

    def close(self) -> None:
        """Close HackRF device."""
        pass

    def receive_samples(self, num_samples: int) -> np.ndarray:
        """
        Receive IQ samples.

        Args:
            num_samples: Number of IQ samples to receive

        Returns:
            NumPy array of complex IQ samples
        """
        pass

    def transmit_samples(self, iq_samples: np.ndarray) -> bool:
        """
        Transmit IQ samples.

        Args:
            iq_samples: Complex IQ samples to transmit

        Returns:
            True if successful

        Warning:
            Ensure you have proper licensing for transmission!
        """
        pass

    def sweep(
        self,
        start_freq: float,
        stop_freq: float,
        bin_width: float,
        callback: Callable
    ) -> None:
        """
        Perform frequency sweep (spectrum analyzer).

        Args:
            start_freq: Start frequency (Hz)
            stop_freq: Stop frequency (Hz)
            bin_width: FFT bin width (Hz)
            callback: Function called for each sweep result
                      callback(freq_hz, power_dbm)
        """
        pass

    def set_sample_rate(self, rate_hz: float) -> bool:
        """Set sample rate (2-20 MHz)."""
        pass

    def set_baseband_filter(self, bandwidth_hz: float) -> bool:
        """Set baseband filter bandwidth."""
        pass

    def enable_bias_tee(self, enabled: bool) -> bool:
        """Enable/disable bias tee (antenna power)."""
        pass
```

---

## CLI Interface

**File**: `sdr_control.py`

```python
#!/usr/bin/env python3
"""
CLI interface for SDR control.

Usage examples:
    # Set frequency
    python sdr_control.py --backend portapack set-freq 433.92

    # Get status
    python sdr_control.py --backend sdrsharp get-status

    # Scan range
    python sdr_control.py --backend hackrf scan 400 500 --step 0.1

    # Set mode
    python sdr_control.py --backend portapack set-mode NFM
"""

import click
from claude_sdr import UnifiedSDRController, SDRBackend, Modulation

@click.group()
@click.option('--backend', type=click.Choice(['portapack', 'sdrsharp', 'sdrconsole', 'hackrf']))
@click.option('--port', default='COM3', help='Serial port or network port')
@click.option('--host', default='localhost', help='Network host (for TCP connections)')
@click.pass_context
def cli(ctx, backend, port, host):
    """Claude SDR Control CLI"""
    ctx.ensure_object(dict)
    ctx.obj['backend'] = SDRBackend(backend)
    ctx.obj['port'] = port
    ctx.obj['host'] = host

@cli.command()
@click.argument('frequency', type=float)
@click.pass_context
def set_freq(ctx, frequency):
    """Set frequency (MHz)"""
    sdr = UnifiedSDRController(
        backend=ctx.obj['backend'],
        connection_params={'port': ctx.obj['port'], 'host': ctx.obj['host']}
    )
    sdr.connect()
    freq_hz = frequency * 1e6
    success = sdr.set_frequency(freq_hz)
    if success:
        click.echo(f"✓ Frequency set to {frequency} MHz")
    else:
        click.echo(f"✗ Failed to set frequency", err=True)
    sdr.disconnect()

@cli.command()
@click.pass_context
def get_status(ctx):
    """Get current SDR status"""
    sdr = UnifiedSDRController(
        backend=ctx.obj['backend'],
        connection_params={'port': ctx.obj['port']}
    )
    sdr.connect()
    status = sdr.get_status()
    click.echo(f"Frequency: {status.frequency/1e6:.3f} MHz")
    click.echo(f"Modulation: {status.modulation.value}")
    if status.signal_strength:
        click.echo(f"Signal: {status.signal_strength:.1f} dBm")
    sdr.disconnect()

@cli.command()
@click.argument('start', type=float)
@click.argument('stop', type=float)
@click.option('--step', default=0.1, help='Step size (MHz)')
@click.option('--threshold', default=-50.0, help='Signal threshold (dBm)')
@click.pass_context
def scan(ctx, start, stop, step, threshold):
    """Scan frequency range (start and stop in MHz)"""
    sdr = UnifiedSDRController(
        backend=ctx.obj['backend'],
        connection_params={'port': ctx.obj['port']}
    )
    sdr.connect()
    results = sdr.scan_range(
        start * 1e6,
        stop * 1e6,
        step * 1e6,
        threshold
    )
    click.echo(f"Found {len(results)} signals:")
    for signal in results:
        click.echo(f"  {signal['frequency']/1e6:.3f} MHz @ {signal['strength']:.1f} dBm")
    sdr.disconnect()

if __name__ == '__main__':
    cli()
```

---

## Usage Examples

### Example 1: Basic Frequency Control

```python
from claude_sdr import UnifiedSDRController, SDRBackend

# Initialize
sdr = UnifiedSDRController(
    backend=SDRBackend.PORTAPACK,
    connection_params={'port': 'COM3'}
)

# Connect
sdr.connect()

# Set frequency to 433.92 MHz
sdr.set_frequency(433.92e6)

# Get current status
status = sdr.get_status()
print(f"Frequency: {status.frequency/1e6} MHz")
print(f"Signal: {status.signal_strength} dBm")

# Disconnect
sdr.disconnect()
```

### Example 2: Spectrum Scanning

```python
# Scan 430-440 MHz for active signals
results = sdr.scan_range(
    start_hz=430e6,
    stop_hz=440e6,
    step_hz=100e3,  # 100 kHz steps
    threshold_dbm=-50
)

print(f"Found {len(results)} active signals:")
for sig in results:
    print(f"  {sig['frequency']/1e6:.3f} MHz @ {sig['strength']:.1f} dBm")
```

### Example 3: Claude Code Integration

```bash
# From Claude Code Bash tool:
python sdr_control.py --backend portapack set-freq 433.92
python sdr_control.py --backend portapack get-status
```

---

## Error Handling

### Exception Hierarchy

```python
class SDRException(Exception):
    """Base exception for SDR operations"""
    pass

class ConnectionError(SDRException):
    """Connection failed"""
    pass

class CommandError(SDRException):
    """Command execution failed"""
    pass

class TimeoutError(SDRException):
    """Operation timed out"""
    pass

class UnsupportedOperationError(SDRException):
    """Operation not supported by this backend"""
    pass
```

### Example

```python
from claude_sdr import UnifiedSDRController, ConnectionError, TimeoutError

try:
    sdr = UnifiedSDRController(backend=SDRBackend.PORTAPACK)
    sdr.connect()
    sdr.set_frequency(433.92e6)
except ConnectionError as e:
    print(f"Failed to connect: {e}")
except TimeoutError as e:
    print(f"Command timed out: {e}")
except Exception as e:
    print(f"Unexpected error: {e}")
finally:
    sdr.disconnect()
```

---

## Testing

### Unit Tests

```python
import unittest
from claude_sdr import UnifiedSDRController, SDRBackend

class TestPortaPackController(unittest.TestCase):
    def setUp(self):
        self.sdr = UnifiedSDRController(
            backend=SDRBackend.PORTAPACK,
            connection_params={'port': 'COM3'}
        )
        self.sdr.connect()

    def tearDown(self):
        self.sdr.disconnect()

    def test_set_frequency(self):
        result = self.sdr.set_frequency(433.92e6)
        self.assertTrue(result)

        freq = self.sdr.get_frequency()
        self.assertAlmostEqual(freq, 433.92e6, delta=1000)

    def test_scan_range(self):
        results = self.sdr.scan_range(430e6, 435e6, 1e6, -50)
        self.assertIsInstance(results, list)
        for sig in results:
            self.assertIn('frequency', sig)
            self.assertIn('strength', sig)
```

---

**Document Status**: ✅ Complete
**Next Document**: [Project README](../README.md)
**Implementation**: Ready to begin
