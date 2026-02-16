"""
PortaPack H2 Serial Service

Centralized service for managing exclusive SDR port access.
All web apps connect to this service instead of directly to the SDR device.

Architecture:
    Web App 1 ↘
    Web App 2 → PortaPack Service (port 5052) → SDR Device (exclusive!)
    Web App 3 ↗

Why This Is Needed:
- Only ONE program can access the SDR port at a time
- Multiple web apps need to send commands
- This service queues commands and manages access
- Prevents "device not recognized" errors

Usage:
    # Start service:
    python portapack_service.py

    # Apps connect via WebSocket:
    ws://localhost:5052/portapack

    # Send command:
    ws.send(json.dumps({"command": "appstart aprsrx"}))

    # Receive response:
    {"status": "ok", "response": "..."}
"""

import asyncio
import json
import logging
import os
import time
from pathlib import Path
from typing import Optional, Dict, Any
import serial
import serial.tools.list_ports
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import JSONResponse
import uvicorn

# Logging setup
logging.basicConfig(
    level=logging.INFO,
    format='%(levelname)s:%(name)s:%(message)s'
)
logger = logging.getLogger(__name__)

# PortaPack serial settings
PORTAPACK_BAUDRATE = 115200
PORTAPACK_TIMEOUT = 5.0  # Read timeout (matches working webserver: 5.0 not 2.0!)
INACTIVITY_TIMEOUT = 0.3  # Time to wait after last line before considering response complete


class PortaPackService:
    """
    Centralized PortaPack H2 serial communication service.

    Manages exclusive SDR port access and provides WebSocket API for apps.
    """

    def __init__(self, port: str = None):
        self.port = port or os.getenv('SDR_PORT', '/dev/ttyACM0')
        self.serial_conn: Optional[serial.Serial] = None
        self.command_lock = asyncio.Lock()  # Prevent concurrent commands
        self.connected_clients: list[WebSocket] = []

        # State tracking
        self.current_app: Optional[str] = None
        self.screen_cache: Optional[str] = None
        self.ui_state: Dict[str, Any] = {}

        # APRS region mapping (from ui_aprs_rx.cpp)
        self.aprs_regions = {
            0: {"name": "MAN", "freq": 144800000},
            1: {"name": "NA", "freq": 144390000},
            2: {"name": "NZ", "freq": 144575000},
            3: {"name": "JAP", "freq": 144640000},
            4: {"name": "PHI", "freq": 144740000},
            5: {"name": "EUR", "freq": 144800000},
            6: {"name": "THA", "freq": 144900000},
            7: {"name": "AUS", "freq": 145175000},
            8: {"name": "BR", "freq": 145570000},
            9: {"name": "ISS", "freq": 145825000},
        }

    async def connect(self) -> bool:
        """Connect to PortaPack H2 via serial."""
        try:
            logger.info(f"[CONNECT] Opening {self.port}...")
            self.serial_conn = serial.Serial(
                port=self.port,
                baudrate=PORTAPACK_BAUDRATE,
                timeout=PORTAPACK_TIMEOUT
                # NO write_timeout - blocking writes work fine
            )

            # Flush buffers
            self.serial_conn.reset_input_buffer()
            self.serial_conn.reset_output_buffer()

            # Test connection with version command
            response = await self.send_command("version")

            if response:
                logger.info(f"[OK] Connected to PortaPack H2: {response[:50]}")
                return True
            else:
                logger.error("[ERROR] No response from PortaPack")
                return False

        except Exception as e:
            logger.error(f"[ERROR] Failed to connect: {e}")
            return False

    async def disconnect(self):
        """Disconnect from PortaPack H2."""
        if self.serial_conn and self.serial_conn.is_open:
            self.serial_conn.close()
            logger.info("[DISCONNECT] Closed serial connection")

    async def send_command(self, command: str, timeout: float = None, fast: bool = False) -> str:
        """
        Send command to PortaPack H2 (thread-safe).

        Uses the WORKING pattern from PortaPackController:
        - Blocking serial I/O (no async)
        - Timer reset on data reception
        - Inactivity timeout (0.3s after last line)

        Args:
            command: Command string (e.g., "appstart aprsrx")
            timeout: Response timeout in seconds (default: PORTAPACK_TIMEOUT)
            fast: Use 0.1s serial timeout for button/keyboard commands

        Returns:
            Response string from PortaPack
        """
        if timeout is None:
            timeout = PORTAPACK_TIMEOUT

        async with self.command_lock:  # Only one command at a time!
            # Save and set serial timeout
            original_timeout = self.serial_conn.timeout if self.serial_conn else None
            if fast and self.serial_conn:
                self.serial_conn.timeout = 0.1  # 100ms for fast commands

            try:
                if not self.serial_conn or not self.serial_conn.is_open:
                    return "ERROR: Not connected to PortaPack"

                # Clear input buffer
                self.serial_conn.reset_input_buffer()

                # Add CRLF if not present (PortaPack requires \r\n)
                if not command.endswith('\r\n'):
                    if command.endswith('\n') or command.endswith('\r'):
                        command = command.rstrip('\r\n')
                    command += '\r\n'

                # Send command
                self.serial_conn.write(command.encode('utf-8'))
                self.serial_conn.flush()

                logger.debug(f"[TX] {command.strip()}")

                # Read response - WORKING PATTERN from PortaPackController
                response_lines = []
                start_time = time.time()

                while time.time() - start_time < timeout:
                    try:
                        line = self.serial_conn.readline().decode('utf-8', errors='ignore').strip()
                        if line:
                            response_lines.append(line)
                            # RESET timer when we get data (this is the KEY!)
                            start_time = time.time()
                        else:
                            # No data - wait a bit
                            time.sleep(0.05)
                            # If we've waited INACTIVITY_TIMEOUT after last line, we're done
                            if len(response_lines) > 0 and (time.time() - start_time) > INACTIVITY_TIMEOUT:
                                break
                    except:
                        # Timeout or error - we're done
                        break

                response = '\n'.join(response_lines)
                logger.debug(f"[RX] {response[:100]}")

                return response

            except Exception as e:
                logger.error(f"[ERROR] Command failed: {e}")
                return f"ERROR: {e}"

            finally:
                # Restore original serial timeout
                if original_timeout is not None and self.serial_conn:
                    self.serial_conn.timeout = original_timeout

    # ═══════════════════════════════════════════════════════════
    # HIGH-LEVEL API METHODS
    # ═══════════════════════════════════════════════════════════

    async def start_app(self, app_name: str) -> Dict[str, Any]:
        """
        Start an app on PortaPack H2.

        Args:
            app_name: App identifier (e.g., "aprsrx", "adsbrx")

        Returns:
            {"status": "ok", "app": app_name, "response": "..."}
        """
        logger.info(f"[START_APP] Starting app: {app_name}")
        response = await self.send_command(f"appstart {app_name}")

        if "error" in response.lower():
            return {"status": "error", "app": app_name, "message": response}

        self.current_app = app_name
        # Small delay to let H2 fully start the app
        await asyncio.sleep(0.5)
        return {"status": "ok", "app": app_name, "response": response}

    async def stop_app(self) -> Dict[str, Any]:
        """
        Stop current app on PortaPack H2.

        Returns:
            {"status": "ok", "previous_app": "..."}
        """
        logger.info(f"[STOP_APP] Stopping current app: {self.current_app}")
        response = await self.send_command("appstop")

        previous_app = self.current_app
        self.current_app = None

        return {"status": "ok", "previous_app": previous_app, "response": response}

    async def read_log_file(self, path: str, offset: int = 0, size: int = 10000) -> Dict[str, Any]:
        """
        Read log file from PortaPack H2 SD card.

        Args:
            path: File path on H2 (e.g., "LOGS/ADSB.TXT")
            offset: Byte offset to start reading
            size: Number of bytes to read

        Returns:
            {"status": "ok", "path": "...", "content": "...", "bytes_read": 123}
        """
        logger.info(f"[READ_LOG] Reading {path} (offset={offset}, size={size})")
        command = f"fread {path} {offset} {size}"
        response = await self.send_command(command, timeout=10.0)

        if "error" in response.lower() or "not found" in response.lower():
            return {"status": "error", "path": path, "message": response}

        # Parse response - remove command echo and "ch>" prompt
        lines = response.split('\n')
        content_lines = []

        for line in lines:
            # Skip command echo, prompt, empty lines
            if line.strip() and not line.startswith('fread') and 'ch>' not in line.lower():
                content_lines.append(line)

        content = '\n'.join(content_lines)
        bytes_read = len(content.encode('utf-8'))

        logger.info(f"[READ_LOG] Read {bytes_read} bytes from {path}")

        return {
            "status": "ok",
            "path": path,
            "content": content,
            "bytes_read": bytes_read,
            "offset": offset,
            "requested_size": size
        }

    async def get_screen_text(self) -> Dict[str, Any]:
        """
        Get current screen content as text.

        Returns:
            {"status": "ok", "screen": "...", "lines": [...]}
        """
        logger.debug("[SCREEN] Reading screen text...")
        response = await self.send_command("screenframe")

        if "error" in response.lower():
            return {"status": "error", "message": response}

        # Parse screenframe response
        lines = response.split('\n')
        screen_lines = []

        for line in lines:
            # Skip command echo and prompt
            if line.strip() and not line.startswith('screenframe') and 'ch>' not in line.lower():
                screen_lines.append(line)

        screen_text = '\n'.join(screen_lines)
        self.screen_cache = screen_text

        return {
            "status": "ok",
            "screen": screen_text,
            "lines": screen_lines,
            "line_count": len(screen_lines)
        }

    async def get_ui_state(self) -> Dict[str, Any]:
        """
        Get current UI state with focused element info.

        Returns:
            {
                "status": "ok",
                "focused_element": "options_region",
                "elements": [
                    {"name": "options_region", "value": "EUR", "focused": True},
                    {"name": "field_frequency", "value": "144800000", "focused": False}
                ]
            }
        """
        logger.debug("[UI_STATE] Reading UI state...")
        response = await self.send_command("accessibility_readall")

        if "error" in response.lower():
            return {"status": "error", "message": response}

        # Parse accessibility_readall response
        lines = response.split('\n')
        elements = []
        focused_element = None

        for line in lines:
            line = line.strip()
            # Skip command echo, prompt, empty lines
            if not line or line.startswith('accessibility') or 'ch>' in line.lower():
                continue

            # Parse element lines (format varies, we'll capture what we can)
            # Example: "options_region: EUR [FOCUSED]"
            # Example: "field_frequency: 144800000"

            if ':' in line:
                parts = line.split(':', 1)
                element_name = parts[0].strip()
                value_part = parts[1].strip() if len(parts) > 1 else ""

                is_focused = '[FOCUSED]' in value_part or '[focused]' in value_part.lower()
                value = value_part.replace('[FOCUSED]', '').replace('[focused]', '').strip()

                element = {
                    "name": element_name,
                    "value": value,
                    "focused": is_focused
                }

                elements.append(element)

                if is_focused:
                    focused_element = element_name

        self.ui_state = {
            "focused_element": focused_element,
            "elements": elements
        }

        return {
            "status": "ok",
            "focused_element": focused_element,
            "elements": elements,
            "element_count": len(elements)
        }

    async def navigate_ui(self, direction: str, count: int = 1) -> Dict[str, Any]:
        """
        Navigate UI with arrow keys.

        Args:
            direction: "UP", "DOWN", "LEFT", "RIGHT", "ENTER", "ESC", "TAB"
            count: Number of times to press key

        Returns:
            {"status": "ok", "direction": "UP", "count": 1}
        """
        direction = direction.upper()
        logger.debug(f"[NAVIGATE] {direction} x{count}")

        valid_keys = ["UP", "DOWN", "LEFT", "RIGHT", "ENTER", "ESC", "TAB"]
        if direction not in valid_keys:
            return {"status": "error", "message": f"Invalid direction: {direction}"}

        # Send keyboard commands
        for i in range(count):
            await self.send_command(f"keyboard {direction}")
            # Delay between keypresses to prevent H2 buffer overflow
            await asyncio.sleep(0.3)  # Increased from 0.1 to 0.3

        return {"status": "ok", "direction": direction, "count": count}

    async def set_aprs_region(self, region_id: int) -> Dict[str, Any]:
        """
        Change APRS region using smart navigation.

        Args:
            region_id: Region ID (0-9)

        Returns:
            {
                "status": "ok",
                "region_id": 9,
                "region_name": "ISS",
                "frequency": 145825000
            }
        """
        logger.info(f"[APRS_REGION] Setting region to {region_id}")

        # Validate region ID
        if region_id not in self.aprs_regions:
            return {"status": "error", "message": f"Invalid region ID: {region_id} (must be 0-9)"}

        target_region = self.aprs_regions[region_id]

        # Strategy:
        # 1. Make sure APRS app is running
        if self.current_app != "aprsrx":
            logger.info("[APRS_REGION] Starting APRS app first...")
            await self.start_app("aprsrx")
            await asyncio.sleep(2.0)  # Wait for app to load (increased from 1.0)

        # 2. Get current UI state to find current region
        ui_state = await self.get_ui_state()

        if ui_state["status"] != "ok":
            return {"status": "error", "message": "Failed to read UI state"}

        # 3. Find current region value
        current_region_id = None
        for element in ui_state.get("elements", []):
            if "region" in element["name"].lower():
                # Try to match region name to ID
                region_name = element["value"]
                for rid, rdata in self.aprs_regions.items():
                    if rdata["name"] == region_name:
                        current_region_id = rid
                        break
                break

        if current_region_id is None:
            # Default to region 0 if we can't determine current
            current_region_id = 0
            logger.warning("[APRS_REGION] Could not determine current region, assuming MAN (0)")

        # 4. Calculate navigation delta
        delta = region_id - current_region_id

        logger.info(f"[APRS_REGION] Current: {current_region_id}, Target: {region_id}, Delta: {delta}")

        # 5. Navigate to target region
        if delta > 0:
            # Navigate DOWN
            await self.navigate_ui("DOWN", count=delta)
        elif delta < 0:
            # Navigate UP (wraps around at 0 ↔ 9)
            await self.navigate_ui("UP", count=abs(delta))

        # 6. Delay for UI to update and H2 to process
        await asyncio.sleep(0.5)  # Increased from 0.3

        # 7. Verify change by reading screen
        screen = await self.get_screen_text()
        logger.debug(f"[APRS_REGION] Screen after change: {screen.get('screen', '')[:200]}")

        return {
            "status": "ok",
            "region_id": region_id,
            "region_name": target_region["name"],
            "frequency": target_region["freq"],
            "previous_region_id": current_region_id
        }

    async def handle_error(self, error: Exception) -> bool:
        """
        Handle errors and attempt recovery.

        Args:
            error: Exception that occurred

        Returns:
            True if recovered, False if unrecoverable
        """
        logger.error(f"[ERROR_RECOVERY] Handling error: {error}")

        # Check if connection is still alive
        if self.serial_conn and self.serial_conn.is_open:
            try:
                # Test with version command
                response = await self.send_command("version", timeout=2.0)
                if response and "error" not in response.lower():
                    logger.info("[ERROR_RECOVERY] Connection still alive, recovered")
                    return True
            except Exception as e:
                logger.error(f"[ERROR_RECOVERY] Connection test failed: {e}")

        # Try to reconnect
        logger.info("[ERROR_RECOVERY] Attempting reconnect...")
        try:
            await self.disconnect()
            await asyncio.sleep(1.0)
            connected = await self.connect()

            if connected:
                logger.info("[ERROR_RECOVERY] Reconnected successfully")
                # Restore app state if we had one
                if self.current_app:
                    logger.info(f"[ERROR_RECOVERY] Restarting app: {self.current_app}")
                    await self.start_app(self.current_app)
                return True
            else:
                logger.error("[ERROR_RECOVERY] Reconnect failed")
                return False

        except Exception as e:
            logger.error(f"[ERROR_RECOVERY] Recovery failed: {e}")
            return False

    async def handle_client(self, websocket: WebSocket):
        """Handle WebSocket client connection with high-level API."""
        await websocket.accept()
        self.connected_clients.append(websocket)
        client_id = id(websocket)

        logger.info(f"[CLIENT] Connected: {client_id}")

        try:
            while True:
                # Receive request from client
                data = await websocket.receive_text()
                request = json.loads(data)

                action = request.get("action", "")
                logger.info(f"[CLIENT {client_id}] Action: {action}")

                result = None

                # Route to appropriate high-level method
                if action == "start_app":
                    result = await self.start_app(request.get("app_name", ""))

                elif action == "stop_app":
                    result = await self.stop_app()

                elif action == "read_log":
                    result = await self.read_log_file(
                        path=request.get("path", ""),
                        offset=request.get("offset", 0),
                        size=request.get("size", 10000)
                    )

                elif action == "get_screen":
                    result = await self.get_screen_text()

                elif action == "get_ui_state":
                    result = await self.get_ui_state()

                elif action == "navigate":
                    result = await self.navigate_ui(
                        direction=request.get("direction", ""),
                        count=request.get("count", 1)
                    )

                elif action == "set_aprs_region":
                    result = await self.set_aprs_region(request.get("region_id", 0))

                elif action == "raw_command":
                    # Fallback for raw commands (backward compatibility)
                    command = request.get("command", "")

                    # Fast mode for button/keyboard/touch commands
                    # Uses 0.1s serial timeout instead of 5s
                    cmd_lower = command.lower().split()[0] if command else ""
                    fast = cmd_lower in ["button", "keyboard", "touch"]

                    response = await self.send_command(command, fast=fast)
                    result = {
                        "status": "ok" if "error" not in response.lower() else "error",
                        "command": command,
                        "response": response
                    }

                else:
                    result = {
                        "status": "error",
                        "message": f"Unknown action: {action}",
                        "available_actions": [
                            "start_app", "stop_app", "read_log", "get_screen",
                            "get_ui_state", "navigate", "set_aprs_region", "raw_command"
                        ]
                    }

                # Send result back to client
                await websocket.send_json(result)

        except WebSocketDisconnect:
            logger.info(f"[CLIENT] Disconnected: {client_id}")
        except Exception as e:
            logger.error(f"[CLIENT {client_id}] Error: {e}")
            # Try to recover
            recovered = await self.handle_error(e)
            if not recovered:
                logger.error(f"[CLIENT {client_id}] Unrecoverable error, closing connection")
        finally:
            if websocket in self.connected_clients:
                self.connected_clients.remove(websocket)


# FastAPI app
app = FastAPI(title="PortaPack Service", version="1.0.0")
service = PortaPackService()


@app.on_event("startup")
async def startup():
    """Connect to PortaPack on startup."""
    logger.info("[STARTUP] Starting PortaPack Service...")
    connected = await service.connect()

    if not connected:
        logger.error("[STARTUP] Failed to connect to PortaPack!")
    else:
        logger.info("[STARTUP] PortaPack Service ready on port 5052")


@app.on_event("shutdown")
async def shutdown():
    """Disconnect from PortaPack on shutdown."""
    logger.info("[SHUTDOWN] Stopping PortaPack Service...")
    await service.disconnect()


@app.websocket("/portapack")
async def websocket_endpoint(websocket: WebSocket):
    """WebSocket endpoint for PortaPack commands."""
    await service.handle_client(websocket)


@app.get("/")
async def root():
    """Service info."""
    return {
        "service": "PortaPack H2 Serial Service",
        "version": "1.0.0",
        "port": service.port,
        "connected": service.serial_conn is not None and service.serial_conn.is_open,
        "clients": len(service.connected_clients),
        "websocket": "ws://localhost:5052/portapack"
    }


@app.get("/health")
async def health():
    """Health check endpoint."""
    is_connected = service.serial_conn is not None and service.serial_conn.is_open

    return JSONResponse(
        status_code=200 if is_connected else 503,
        content={
            "status": "healthy" if is_connected else "unhealthy",
            "connected": is_connected,
            "clients": len(service.connected_clients)
        }
    )


if __name__ == "__main__":
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=5052,
        log_level="info"
    )
