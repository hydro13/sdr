"""
PortaPack H2 Controller via Serial Console API

Implements control for PortaPack H2 using the Mayhem firmware Serial Console.
"""

import serial
import serial.tools.list_ports
import os
import sys
import time
from typing import List, Dict, Optional
from ..types import SDRStatus, Modulation


def auto_detect_serial_port() -> Optional[str]:
    """Auto-detect PortaPack H2 serial port."""
    # Check environment variable first
    env_port = os.environ.get('SDR_PORT')
    if env_port:
        return env_port

    # Platform-specific defaults
    if sys.platform == 'win32':
        candidates = ['COM3', 'COM4', 'COM5']
    else:
        candidates = []

    # Scan for connected serial devices
    ports = serial.tools.list_ports.comports()
    for p in ports:
        desc = (p.description or '').lower()
        if 'portapack' in desc or 'hackrf' in desc or 'acm' in desc:
            device = p.device
            # On macOS, prefer /dev/tty.* over /dev/cu.* for serial I/O
            if sys.platform == 'darwin' and '/dev/cu.' in device:
                device = device.replace('/dev/cu.', '/dev/tty.')
            return device
        candidates.append(p.device)

    # On macOS/Linux, also check common paths
    if sys.platform != 'win32':
        import glob
        for pattern in ['/dev/ttyACM*', '/dev/tty.usbserial-*', '/dev/tty.usbmodem*', '/dev/ttyUSB*']:
            candidates.extend(glob.glob(pattern))

    return candidates[0] if candidates else None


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

    def __init__(self, port: str = None, baudrate: int = 115200, timeout: float = 2.0):
        """
        Initialize PortaPack controller.

        Args:
            port: Serial port. Auto-detected if None. Set SDR_PORT env var to override.
            baudrate: Serial baudrate (default 115200 for Mayhem firmware)
            timeout: Read timeout in seconds (default 2.0)
        """
        if port is None:
            port = auto_detect_serial_port()
            if port is None:
                raise serial.SerialException("No serial port found. Set SDR_PORT environment variable.")
        self.port = port
        self.baudrate = baudrate
        self.timeout = timeout
        self.serial: Optional[serial.Serial] = None
        self.connected = False

    def connect(self) -> bool:
        """
        Establish connection to PortaPack.

        Returns:
            True if successful, False otherwise

        Raises:
            serial.SerialException: If connection fails
        """
        try:
            self.serial = serial.Serial(
                port=self.port,
                baudrate=self.baudrate,
                timeout=self.timeout
            )
            self.connected = True
            # Give device time to initialize
            time.sleep(0.5)
            return True
        except serial.SerialException as e:
            self.connected = False
            raise ConnectionError(f"Failed to connect to PortaPack on {self.port}: {e}")

    def disconnect(self) -> None:
        """Close connection to PortaPack."""
        if self.serial and self.serial.is_open:
            self.serial.close()
        self.connected = False

    def send_command(self, command: str) -> str:
        """
        Send command to PortaPack Serial Console.

        Args:
            command: Command string (e.g., 'applist')

        Returns:
            Response from PortaPack

        Raises:
            ConnectionError: If not connected
            TimeoutError: If no response within timeout
        """
        if not self.connected or not self.serial:
            raise ConnectionError("Not connected to PortaPack. Call connect() first.")

        # Clear input buffer
        self.serial.reset_input_buffer()

        # Send command (add CRLF if not present - PortaPack requires \r\n)
        if not command.endswith('\r\n'):
            if command.endswith('\n') or command.endswith('\r'):
                command = command.rstrip('\r\n')
            command += '\r\n'

        self.serial.write(command.encode('utf-8'))
        self.serial.flush()

        # Read response - collect all lines until timeout
        response_lines = []
        start_time = time.time()

        # Read lines until we stop getting data
        while time.time() - start_time < self.timeout:
            try:
                # Try to read a line with short timeout
                line = self.serial.readline().decode('utf-8', errors='ignore').strip()
                if line:
                    response_lines.append(line)
                    # Reset timer when we get data
                    start_time = time.time()
                else:
                    # No data - wait a bit before checking again
                    time.sleep(0.05)
                    # If we've waited 0.3s after last line, we're done
                    if len(response_lines) > 0 and (time.time() - start_time) > 0.3:
                        break
            except:
                # Timeout or error - we're done
                break

        return '\n'.join(response_lines)

    def list_apps(self) -> List[Dict[str, str]]:
        """
        Get list of available apps.

        Returns:
            List of dicts with keys: 'short_name', 'full_name', 'category'
            Example: [{'short_name': 'rx_freq', 'full_name': 'Frequency Receiver', 'category': 'Radio'}]
        """
        response = self.send_command("applist")
        apps = []

        for line in response.split('\n'):
            line = line.strip()
            # Skip empty lines, command echo, prompt, and ok response
            if not line or line in ['applist', 'ok', 'ch>']:
                continue

            # Format: short_name Full Name [CATEGORY]
            # Example: adsbrx ADS-B [RX]
            if '[' in line and ']' in line:
                # Extract category
                category_start = line.rindex('[')
                category_end = line.rindex(']')
                category = line[category_start+1:category_end]

                # Everything before category is "short_name Full Name"
                name_part = line[:category_start].strip()

                # Split into short_name and full_name
                # First word is short_name, rest is full_name
                parts = name_part.split(None, 1)
                if len(parts) >= 1:
                    short_name = parts[0]
                    full_name = parts[1] if len(parts) > 1 else parts[0]

                    apps.append({
                        'short_name': short_name,
                        'full_name': full_name,
                        'category': category
                    })

        return apps

    def start_app(self, app_short_name: str) -> bool:
        """
        Start an app (stops current app automatically).

        Args:
            app_short_name: Short name from list_apps() (e.g., 'adsbrx', 'aprsrx')

        Returns:
            True if successful

        Note:
            Starting a new app automatically stops the currently running app.
            No separate stop_app() command is needed!
        """
        response = self.send_command(f"appstart {app_short_name}")
        # If no error in response, assume success
        return "error" not in response.lower()

    def switch_app(self, app_short_name: str) -> bool:
        """
        Switch to a different app (stops current app, starts new one).

        This is an alias for start_app() for clarity - starting a new app
        automatically stops the currently running app.

        Args:
            app_short_name: Short name from list_apps() (e.g., 'adsbrx', 'aprsrx')

        Returns:
            True if successful
        """
        return self.start_app(app_short_name)

    def send_keyboard_input(self, text: str) -> bool:
        """
        Send keyboard input to current app.

        Args:
            text: Text to send (will be hex-encoded)

        Returns:
            True if successful

        Example:
            controller.send_keyboard_input("433920000")  # Set frequency
        """
        # Convert text to hex
        hex_text = text.encode('utf-8').hex()

        response = self.send_command(f"keyboard {hex_text}")
        return "error" not in response.lower()

    def read_screen(self) -> str:
        """
        Read screen content via screenframe command.

        Returns:
            Raw screen data (hex RGB values)

        Note:
            This returns raw data. Use parse_screen() or read_widgets() for interpreted data.
        """
        return self.send_command("screenframe")

    def read_widgets(self) -> List[Dict]:
        """
        Read accessible widgets via accessibility_readall.

        Returns:
            List of widgets with type, content, and focus status
            Example: [{'type': 'TextField', 'content': '433.920', 'focused': True}]
        """
        response = self.send_command("accessibility_readall")
        widgets = []

        for line in response.split('\n'):
            line = line.strip()
            if not line or line == 'accessibility_readall':
                continue

            # Parse widget info (format varies, this is a basic parser)
            focused = line.endswith('*')
            if focused:
                line = line[:-1]  # Remove asterisk

            # Try to extract type and content
            if ':' in line:
                parts = line.split(':', 1)
                widget_type = parts[0].strip()
                content = parts[1].strip() if len(parts) > 1 else ""
            else:
                widget_type = "Unknown"
                content = line

            widgets.append({
                'type': widget_type,
                'content': content,
                'focused': focused
            })

        return widgets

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
        cmd = f"gotgps {latitude} {longitude}"

        if altitude is not None:
            cmd += f" {altitude}"
        if speed is not None:
            cmd += f" {speed}"
        if satellites is not None:
            cmd += f" {satellites}"

        response = self.send_command(cmd)
        return "error" not in response.lower()

    def reboot(self) -> bool:
        """Reboot PortaPack."""
        response = self.send_command("reboot")
        # Connection will be lost after reboot
        self.disconnect()
        return True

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

        Example:
            controller.set_rtc(2025, 11, 21, 14, 30, 0)
        """
        cmd = f"rtcset {year} {month} {day} {hour} {minute} {second}"
        response = self.send_command(cmd)
        return "error" not in response.lower()

    def get_help(self) -> str:
        """Get list of available commands from PortaPack."""
        return self.send_command("help")

    def get_file_size(self, file_path: str) -> Optional[int]:
        """
        Get size of file in bytes.

        Args:
            file_path: Path to file (e.g., "LOGS/ADSB.TXT")

        Returns:
            File size in bytes, or None if file doesn't exist
        """
        response = self.send_command(f"filesize {file_path}")

        for line in response.split('\n'):
            if line.strip().isdigit():
                return int(line.strip())

        return None

    def read_file(self, file_path: str, offset: int = 0, length: int = 1000) -> str:
        """
        Read data from a file on the PortaPack SD card.

        CRITICAL: Do NOT add mode parameter to fopen command!
        Use "fopen LOGS/ADSB.TXT" NOT "fopen LOGS/ADSB.TXT r"

        Args:
            file_path: Path to file (e.g., "LOGS/ADSB.TXT")
            offset: Byte offset to start reading from
            length: Number of bytes to read

        Returns:
            File content as string
        """
        # Open file (NO MODE PARAMETER - this is critical!)
        self.send_command(f"fopen {file_path}")

        # Seek to offset
        self.send_command(f"fseek {offset}")

        # Read data (use frb for binary-safe reading)
        response = self.send_command(f"frb {length}")

        # Close file
        self.send_command("fclose")

        # Extract content (remove command echo and prompt)
        lines = response.split('\n')
        content_lines = []
        for line in lines:
            # Skip command echo and prompt
            if line.startswith('frb ') or line.strip() == 'ch>' or line.strip() == 'ok':
                continue
            content_lines.append(line)

        return '\n'.join(content_lines)

    def read_aircraft_log(self, tail_bytes: int = 5000) -> str:
        """
        Read recent ADS-B aircraft data from log file.

        Args:
            tail_bytes: Number of bytes to read from end of file (default: 5000)

        Returns:
            Log content as string (recent aircraft data)

        Example:
            >>> log_data = controller.read_aircraft_log(tail_bytes=5000)
            >>> # Parse with ADSBParser
            >>> from claude_sdr.parsers.adsb import ADSBParser
            >>> parser = ADSBParser()
            >>> for line in log_data.split('\\n'):
            >>>     parser.parse_line(line)
        """
        file_path = "LOGS/ADSB.TXT"

        # Get file size
        filesize = self.get_file_size(file_path)
        if not filesize:
            return ""

        # Calculate offset (read from end)
        offset = max(0, filesize - tail_bytes)

        # Read data
        return self.read_file(file_path, offset=offset, length=tail_bytes)

    def read_aprs_log(self, tail_bytes: int = 5000) -> str:
        """
        Read recent APRS station data from log file.

        Args:
            tail_bytes: Number of bytes to read from end of file (default: 5000)

        Returns:
            Log content as string (recent APRS packets)

        Example:
            >>> log_data = controller.read_aprs_log(tail_bytes=5000)
            >>> # Parse with APRSParser
            >>> from claude_sdr.parsers.aprs import APRSParser
            >>> parser = APRSParser()
            >>> for line in log_data.split('\\n'):
            >>>     parser.parse_packet(line)
        """
        file_path = "LOGS/APRS/APRS.TXT"

        # Get file size
        filesize = self.get_file_size(file_path)
        if not filesize:
            return ""

        # Calculate offset (read from end)
        offset = max(0, filesize - tail_bytes)

        # Read data
        return self.read_file(file_path, offset=offset, length=tail_bytes)

    def read_rds_log(self, tail_bytes: int = 10000) -> str:
        """Read recent RDS FM station data from PortaPack log file.

        Args:
            tail_bytes: Number of bytes to read from end of file

        Returns:
            Log content as string (recent RDS station data)
        """
        file_path = "LOGS/RDS/RDS.TXT"
        filesize = self.get_file_size(file_path)
        if not filesize:
            return ""
        offset = max(0, filesize - tail_bytes)
        return self.read_file(file_path, offset=offset, length=tail_bytes)

    def read_weatherstation_log(self, tail_bytes: int = 10000) -> str:
        """Read recent weather sensor data from PortaPack log file.

        Args:
            tail_bytes: Number of bytes to read from end of file

        Returns:
            Log content as string (recent weather sensor readings)
        """
        file_path = "LOGS/WEATHER/WEATHER.TXT"
        filesize = self.get_file_size(file_path)
        if not filesize:
            return ""
        offset = max(0, filesize - tail_bytes)
        return self.read_file(file_path, offset=offset, length=tail_bytes)

    def read_subghz_log(self, tail_bytes: int = 10000) -> str:
        """Read recent Sub-GHz signal captures from PortaPack log file.

        Args:
            tail_bytes: Number of bytes to read from end of file

        Returns:
            Log content as string (recent SubGHz signal captures)
        """
        file_path = "LOGS/SUBGHZ/SUBGHZ.TXT"
        filesize = self.get_file_size(file_path)
        if not filesize:
            return ""
        offset = max(0, filesize - tail_bytes)
        return self.read_file(file_path, offset=offset, length=tail_bytes)

    def read_recon_log(self, tail_bytes: int = 10000) -> str:
        """Read recent Recon frequency scan data from PortaPack log file.

        Args:
            tail_bytes: Number of bytes to read from end of file

        Returns:
            Log content as string (recent frequency scan results)
        """
        file_path = "LOGS/RECON/RECON.TXT"
        filesize = self.get_file_size(file_path)
        if not filesize:
            return ""
        offset = max(0, filesize - tail_bytes)
        return self.read_file(file_path, offset=offset, length=tail_bytes)

    def __enter__(self):
        """Context manager entry"""
        self.connect()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit"""
        self.disconnect()
        return False
