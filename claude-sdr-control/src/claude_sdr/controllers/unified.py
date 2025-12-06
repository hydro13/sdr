"""
Unified SDR Controller - Backend-agnostic facade

Provides a consistent API across all SDR backends (PortaPack, SDR#, etc.)
"""

from typing import Optional, Dict, List
from ..types import SDRBackend, SDRStatus, Modulation
from .portapack import PortaPackController


class UnifiedSDRController:
    """
    Unified SDR control interface - backend-agnostic.

    Usage:
        sdr = UnifiedSDRController(backend=SDRBackend.PORTAPACK, port='COM3')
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
        self.backend = backend
        self.connection_params = connection_params or {}
        self._controller = None

        # Initialize backend-specific controller
        if backend == SDRBackend.PORTAPACK:
            port = self.connection_params.get('port', 'COM3')
            baudrate = self.connection_params.get('baudrate', 9600)
            timeout = self.connection_params.get('timeout', 2.0)
            self._controller = PortaPackController(port, baudrate, timeout)
        else:
            raise NotImplementedError(f"Backend {backend.value} not yet implemented (Phase 3+)")

    def connect(self) -> bool:
        """
        Establish connection to SDR.

        Returns:
            True if successful

        Raises:
            ConnectionError: If connection fails
        """
        if self._controller:
            return self._controller.connect()
        return False

    def disconnect(self) -> None:
        """Close connection to SDR."""
        if self._controller:
            self._controller.disconnect()

    def set_frequency(self, freq_hz: float) -> bool:
        """
        Set center frequency.

        Args:
            freq_hz: Frequency in Hz (e.g., 433.92e6 for 433.92 MHz)

        Returns:
            True if successful

        Example:
            sdr.set_frequency(433.92e6)  # 433.92 MHz

        Note:
            For PortaPack, this starts rx_freq app and inputs frequency.
            Implementation varies by backend.
        """
        if self.backend == SDRBackend.PORTAPACK:
            # Start frequency receiver app
            self._controller.start_app("rx_freq")
            # Send frequency as text (MHz format for PortaPack)
            freq_mhz = freq_hz / 1e6
            freq_str = f"{freq_mhz:.6f}".replace('.', '')  # Remove decimal for input
            return self._controller.send_keyboard_input(freq_str)
        else:
            raise NotImplementedError(f"set_frequency not implemented for {self.backend.value}")

    def get_frequency(self) -> float:
        """
        Get current center frequency.

        Returns:
            Frequency in Hz

        Note:
            Implementation requires parsing screen/widgets (Phase 2)
        """
        if self.backend == SDRBackend.PORTAPACK:
            widgets = self._controller.read_widgets()
            # Look for frequency display widget
            for widget in widgets:
                if widget['type'] == 'TextField' and widget['focused']:
                    try:
                        # Parse frequency from content
                        freq_str = widget['content'].replace('.', '')
                        return float(freq_str) * 1e3  # Assume kHz input
                    except ValueError:
                        pass
            return 0.0  # Unknown
        else:
            raise NotImplementedError(f"get_frequency not implemented for {self.backend.value}")

    def set_modulation(self, mode: Modulation) -> bool:
        """
        Set modulation/demodulation mode.

        Args:
            mode: Modulation type (AM, FM, etc.)

        Returns:
            True if successful

        Note:
            PortaPack apps are mode-specific. Different apps for different modes.
        """
        if self.backend == SDRBackend.PORTAPACK:
            # Map modulation to PortaPack app
            app_map = {
                Modulation.FM: "rx_freq",
                Modulation.NFM: "rx_freq",
                Modulation.AM: "rx_am",
                # Add more mappings as we discover PortaPack apps
            }
            app = app_map.get(mode)
            if app:
                return self._controller.start_app(app)
            return False
        else:
            raise NotImplementedError(f"set_modulation not implemented for {self.backend.value}")

    def get_status(self) -> SDRStatus:
        """
        Get current SDR status.

        Returns:
            SDRStatus object with current state

        Note:
            Partially implemented - requires screen parsing for full status
        """
        if self.backend == SDRBackend.PORTAPACK:
            widgets = self._controller.read_widgets()

            # Try to extract current frequency
            freq = self.get_frequency()

            # Try to determine current app (as proxy for modulation)
            current_app = None
            for widget in widgets:
                if 'rx_freq' in widget['content'].lower():
                    current_app = 'rx_freq'
                    break

            return SDRStatus(
                frequency=freq,
                current_app=current_app,
                # Other fields require more sophisticated parsing
            )
        else:
            raise NotImplementedError(f"get_status not implemented for {self.backend.value}")

    def list_apps(self) -> List[Dict]:
        """
        List available apps (PortaPack specific).

        Returns:
            List of available apps with metadata
        """
        if self.backend == SDRBackend.PORTAPACK:
            return self._controller.list_apps()
        else:
            raise NotImplementedError(f"list_apps not available for {self.backend.value}")

    def start_app(self, app_name: str) -> bool:
        """
        Start an app (PortaPack specific).

        Args:
            app_name: Short name of app to start

        Returns:
            True if successful
        """
        if self.backend == SDRBackend.PORTAPACK:
            return self._controller.start_app(app_name)
        else:
            raise NotImplementedError(f"start_app not available for {self.backend.value}")

    def send_keyboard(self, text: str) -> bool:
        """
        Send keyboard input (PortaPack specific).

        Args:
            text: Text to send

        Returns:
            True if successful
        """
        if self.backend == SDRBackend.PORTAPACK:
            return self._controller.send_keyboard_input(text)
        else:
            raise NotImplementedError(f"send_keyboard not available for {self.backend.value}")

    def __enter__(self):
        """Context manager entry"""
        self.connect()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit"""
        self.disconnect()
        return False
