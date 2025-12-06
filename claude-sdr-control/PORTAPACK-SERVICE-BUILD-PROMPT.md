# PortaPack Service Build Prompt

**Mission**: Build a ROCK-SOLID centralized service that gives COMPLETE control over the PortaPack H2 via Serial Console API.

---

## 🎯 Goal

Create `portapack_service.py` - a FastAPI WebSocket service that:
- Owns COM3 **exclusively** (only ONE connection to H2!)
- Provides **complete control** over PortaPack H2
- Offers **high-level API** for all apps (web server, ADS-B, APRS, etc.)
- Knows H2 **inside out** (menu structure, UI state, screen parsing)
- Handles **errors gracefully** (reconnects, timeouts, H2 resets)

---

## 📐 Architecture

```
┌─────────────────────────────────────────────┐
│  Multiple Apps (Web Server, etc.)          │
│                                             │
│  Client 1 ─┐                                │
│  Client 2 ─┼→ WebSocket (ws://localhost:5052/portapack)
│  Client 3 ─┘                                │
└─────────────┬───────────────────────────────┘
              │ JSON messages
              ▼
┌─────────────────────────────────────────────┐
│  PortaPack Service (port 5052)              │
│  ════════════════════════════════════       │
│                                             │
│  ✅ Exclusive COM3 access                   │
│  ✅ Command queueing (asyncio.Lock)         │
│  ✅ High-level API methods                  │
│  ✅ Screen parsing                          │
│  ✅ UI state tracking                       │
│  ✅ Menu navigation                         │
│  ✅ File operations (fread logs)            │
│  ✅ Error recovery                          │
│                                             │
└─────────────┬───────────────────────────────┘
              │ Serial (115200 baud, exclusive)
              ▼
     PortaPack H2 (COM3)
```

---

## 🔑 Critical Requirements

### 1. **Exclusive COM3 Access**
- Only the service connects to COM3
- All apps connect via WebSocket
- Thread-safe command queueing (asyncio.Lock)

### 2. **Complete H2 Control**
The service must be able to:
- ✅ Start/stop apps (appstart, appstop)
- ✅ Read log files (fread LOGS/ADSB.TXT, etc.)
- ✅ Navigate menus (keyboard commands)
- ✅ Read screen state (screenframe, accessibility_readall)
- ✅ Set frequencies, gains, settings
- ✅ Navigate entire UI (know where cursor is, get to any menu)
- ✅ Recover from errors (H2 reset, timeout, disconnect)

### 3. **High-Level API**
Apps should call clean methods like:
```python
# Via WebSocket JSON:
{"action": "start_app", "app_name": "aprsrx"}
{"action": "read_log", "path": "LOGS/ADSB.TXT", "offset": 0, "size": 10000}
{"action": "get_screen_text"}
{"action": "navigate_to_frequency", "freq": 145825000}
{"action": "set_aprs_region", "region_id": 5}
```

Not raw commands like:
```python
{"command": "keyboard RIGHT"}  # ❌ Too low-level!
```

---

## 📚 PortaPack H2 Serial Console API Reference

### Core Commands (Already Tested ✅)

```python
# System
version                          # Get firmware version

# App Management
applist                          # List all apps
appstart adsbrx                 # Start ADS-B RX app
appstart aprsrx                 # Start APRS RX app
appstop                         # Stop current app

# File Operations
fread LOGS/ADSB.TXT 0 10000     # Read file (offset, size in bytes)
fread LOGS/APRS/APRS.TXT 0 5000

# Screen Reading
screenframe                     # Get screen as text (raw)
accessibility_readall           # Get UI elements with focus info

# Input Simulation
keyboard UP                     # Arrow keys (UP, DOWN, LEFT, RIGHT)
keyboard ENTER                  # Confirm/select
keyboard TAB                    # Next field
keyboard ESC                    # Back/cancel
keyboard 0-9                    # Digit keys
```

### Response Format
Commands return:
```
[command output lines]
ch>                             # Command prompt (indicates command done)
```

Example:
```
version
version ?
ch>
```

---

## 🧠 H2 Firmware Knowledge (From Source Code)

### APRS RX App (`ui_aprs_rx.cpp`)

**UI Layout:**
```
[MAN] [144.8000] [RF] [LNA] [VGA] [VOL]
         ↑           ↑
   Region dropdown  Frequency field
```

**Key Behaviors:**
1. **Region dropdown** (options_region):
   - 10 regions (0-9): MAN, NA, NZ, JAP, PHI, EUR, THA, AUS, BR, ISS
   - When changed, frequency **automatically updates** (no manual typing!)
   - Navigate with UP/DOWN arrows
   - Wraps around (0 ↔ 9)

2. **Initial focus**: options_region (line 71-73)
3. **Navigation**: LEFT/RIGHT between fields

**Region → Frequency Mapping:**
```python
{
    0: 144800000,  # MAN (Manual)
    1: 144390000,  # NA (North America)
    2: 144575000,  # NZ (New Zealand)
    3: 144640000,  # JAP (Japan)
    4: 144740000,  # PHI (Philippines)
    5: 144800000,  # EUR (Europe)
    6: 144900000,  # THA (Thailand)
    7: 145175000,  # AUS (Australia)
    8: 145570000,  # BR (Brazil)
    9: 145825000,  # ISS (Space Station)
}
```

### ADS-B RX App
- Writes to `LOGS/ADSB.TXT`
- Format: ICAO, latitude, longitude, altitude, speed, heading
- Updates continuously while app runs

---

## 💡 Implementation Strategy

### Phase 1: Low-Level Foundation
File: `portapack_service.py` (CURRENT VERSION - already exists!)

**Status**: ✅ Basic version working
- Serial connection management
- Basic send_command() method
- WebSocket endpoint
- FastAPI server

**What's Missing**:
- High-level API methods
- Screen parsing
- UI state tracking
- Menu navigation
- File reading helpers
- Error recovery

### Phase 2: High-Level API (YOUR TASK!)

Add these methods to `PortaPackService` class:

```python
class PortaPackService:
    """Centralized PortaPack H2 control service."""

    def __init__(self, port: str = "COM3"):
        self.port = port
        self.serial_conn = None
        self.command_lock = asyncio.Lock()
        self.connected_clients = []

        # NEW: State tracking
        self.current_app = None
        self.screen_cache = None
        self.ui_state = {}

    # ═══════════════════════════════════════════════════════════
    # LOW-LEVEL (Already implemented ✅)
    # ═══════════════════════════════════════════════════════════

    async def connect(self) -> bool:
        """Connect to H2 via serial."""
        # Already implemented ✅

    async def send_command(self, command: str, timeout: float = 5.0) -> str:
        """Send raw command to H2."""
        # Already implemented ✅

    # ═══════════════════════════════════════════════════════════
    # HIGH-LEVEL API (TO IMPLEMENT! 🚧)
    # ═══════════════════════════════════════════════════════════

    async def start_app(self, app_name: str) -> dict:
        """
        Start an app on H2.

        Args:
            app_name: App identifier (e.g., "aprsrx", "adsbrx")

        Returns:
            {"status": "ok", "app": app_name}
        """
        # TODO: Implement
        # - Send "appstart {app_name}"
        # - Wait for app to load
        # - Update self.current_app
        # - Return status

    async def read_log_file(self, path: str, offset: int = 0, size: int = 10000) -> str:
        """
        Read log file from H2.

        Args:
            path: File path on H2 (e.g., "LOGS/ADSB.TXT")
            offset: Byte offset to start reading
            size: Number of bytes to read

        Returns:
            File content as string
        """
        # TODO: Implement
        # - Send "fread {path} {offset} {size}"
        # - Parse response
        # - Return clean file content (strip "ch>" prompt)

    async def get_screen_text(self) -> str:
        """
        Get current screen content as text.

        Returns:
            Screen text (parsed from screenframe)
        """
        # TODO: Implement
        # - Send "screenframe"
        # - Parse response
        # - Cache result in self.screen_cache
        # - Return parsed text

    async def get_ui_state(self) -> dict:
        """
        Get current UI state (focused element, values).

        Returns:
            {
                "focused_element": "options_region",
                "elements": [
                    {"name": "options_region", "value": "EUR", "focused": True},
                    {"name": "field_frequency", "value": "144800000", "focused": False}
                ]
            }
        """
        # TODO: Implement
        # - Send "accessibility_readall"
        # - Parse response
        # - Extract focused element
        # - Build state dict
        # - Update self.ui_state
        # - Return state

    async def navigate_ui(self, direction: str, count: int = 1) -> dict:
        """
        Navigate UI with arrow keys.

        Args:
            direction: "UP", "DOWN", "LEFT", "RIGHT"
            count: Number of times to press key

        Returns:
            {"status": "ok", "direction": direction, "count": count}
        """
        # TODO: Implement
        # - Send "keyboard {direction}" count times
        # - Add small delays between keypresses
        # - Return status

    async def set_aprs_region(self, region_id: int) -> dict:
        """
        Change APRS region (smart navigation).

        Args:
            region_id: Region ID (0-9)

        Returns:
            {"status": "ok", "region_id": region_id, "frequency": 145825000}
        """
        # TODO: Implement
        # Strategy:
        # 1. Get current UI state (which region is selected?)
        # 2. Calculate delta (target - current)
        # 3. Navigate UP/DOWN the right number of times
        # 4. Verify change (read screen again)
        # 5. Return new frequency

    async def navigate_to_frequency(self, freq_hz: int) -> dict:
        """
        Navigate to frequency field and set value.

        Args:
            freq_hz: Frequency in Hz (e.g., 145825000)

        Returns:
            {"status": "ok", "frequency": freq_hz}
        """
        # TODO: Implement
        # Strategy:
        # 1. Get UI state (where is focus?)
        # 2. Navigate to frequency field (RIGHT from region)
        # 3. Press ENTER (open keyboard)
        # 4. Type digits
        # 5. Press ENTER (confirm)
        # 6. Verify change

    async def handle_error(self, error: Exception) -> bool:
        """
        Handle errors and attempt recovery.

        Args:
            error: Exception that occurred

        Returns:
            True if recovered, False if unrecoverable
        """
        # TODO: Implement
        # - Detect error type (timeout, disconnect, etc.)
        # - Attempt reconnect if needed
        # - Send "version" to test connection
        # - Restore last known state
        # - Return success/failure
```

### Phase 3: WebSocket Message Handler

Update `handle_client()` to support high-level actions:

```python
async def handle_client(self, websocket: WebSocket):
    """Handle WebSocket client connection."""
    await websocket.accept()
    self.connected_clients.append(websocket)

    try:
        while True:
            data = await websocket.receive_text()
            request = json.loads(data)

            action = request.get("action")

            # Route to appropriate method
            if action == "start_app":
                result = await self.start_app(request["app_name"])
            elif action == "read_log":
                result = await self.read_log_file(
                    request["path"],
                    request.get("offset", 0),
                    request.get("size", 10000)
                )
            elif action == "get_screen":
                result = await self.get_screen_text()
            elif action == "get_ui_state":
                result = await self.get_ui_state()
            elif action == "set_aprs_region":
                result = await self.set_aprs_region(request["region_id"])
            elif action == "raw_command":
                # Fallback for raw commands
                result = await self.send_command(request["command"])
            else:
                result = {"status": "error", "message": f"Unknown action: {action}"}

            await websocket.send_json(result)

    except WebSocketDisconnect:
        self.connected_clients.remove(websocket)
```

---

## 🧪 Testing Strategy

### Test 1: Basic Commands
```python
# test_portapack_service.py (already exists! ✅)
# Tests: version, appstart
```

### Test 2: File Reading
```python
async def test_read_log():
    """Test reading APRS log file."""
    async with websockets.connect("ws://localhost:5052/portapack") as ws:
        await ws.send(json.dumps({
            "action": "read_log",
            "path": "LOGS/APRS/APRS.TXT",
            "offset": 0,
            "size": 5000
        }))
        response = await ws.recv()
        result = json.loads(response)

        assert result["status"] == "ok"
        assert "APRS" in result["content"]  # Should contain APRS data
        print(f"✅ Read {len(result['content'])} bytes")
```

### Test 3: Screen Reading
```python
async def test_screen_state():
    """Test reading screen and UI state."""
    async with websockets.connect("ws://localhost:5052/portapack") as ws:
        # Start APRS app
        await ws.send(json.dumps({"action": "start_app", "app_name": "aprsrx"}))
        await ws.recv()

        # Get screen text
        await ws.send(json.dumps({"action": "get_screen"}))
        response = await ws.recv()
        result = json.loads(response)

        assert result["status"] == "ok"
        print(f"Screen: {result['screen'][:100]}...")

        # Get UI state
        await ws.send(json.dumps({"action": "get_ui_state"}))
        response = await ws.recv()
        result = json.loads(response)

        assert result["status"] == "ok"
        assert "focused_element" in result
        print(f"✅ Focused: {result['focused_element']}")
```

### Test 4: APRS Region Change
```python
async def test_aprs_region():
    """Test smart APRS region navigation."""
    async with websockets.connect("ws://localhost:5052/portapack") as ws:
        # Start APRS
        await ws.send(json.dumps({"action": "start_app", "app_name": "aprsrx"}))
        await ws.recv()

        # Change to ISS (region 9)
        await ws.send(json.dumps({
            "action": "set_aprs_region",
            "region_id": 9
        }))
        response = await ws.recv()
        result = json.loads(response)

        assert result["status"] == "ok"
        assert result["region_id"] == 9
        assert result["frequency"] == 145825000
        print(f"✅ Region changed to ISS (145.825 MHz)")
```

---

## 📁 Files You Need

### Current Working Files
1. **portapack_service.py** - Base service (already exists! ✅)
   - Location: `D:\AI-DEV\TotalRecallV4\TotalRecallv4-repo\dev\SDR\claude-sdr-control\portapack_service.py`
   - Status: Basic version working (version, appstart tested)

2. **test_portapack_service.py** - Test client (already exists! ✅)
   - Location: Same directory
   - Status: Basic tests passing

### Reference Files
3. **Firmware source code** - Understanding H2 behavior
   - `D:\AI-DEV\mayhem-firmware\firmware\application\apps\ui_aprs_rx.cpp`
   - `D:\AI-DEV\mayhem-firmware\firmware\application\apps\ui_aprs_rx.hpp`

4. **Documentation**
   - `D:\AI-DEV\TotalRecallV4\TotalRecallv4-repo\dev\SDR\portapack-h2.md` - Serial Console API reference

---

## 🎯 Your Mission

**Expand `portapack_service.py` to include:**

1. ✅ Keep existing: `connect()`, `send_command()`, WebSocket handler
2. 🚧 Add: `read_log_file()` - Parse fread responses
3. 🚧 Add: `get_screen_text()` - Parse screenframe
4. 🚧 Add: `get_ui_state()` - Parse accessibility_readall
5. 🚧 Add: `navigate_ui()` - Smart arrow key navigation
6. 🚧 Add: `set_aprs_region()` - Intelligent region changing
7. 🚧 Add: `handle_error()` - Recovery mechanisms
8. 🚧 Update: `handle_client()` - Route high-level actions
9. 🚧 Create: Comprehensive test suite

**Success Criteria:**
- Service can read ANY log file
- Service knows current UI state at all times
- Service can navigate to any menu/field
- Service recovers from H2 resets automatically
- Apps use clean high-level API (no raw commands!)

---

## 🚨 Critical Notes

1. **COM3 is SACRED**: Only the service touches COM3!
2. **Error handling**: H2 WILL reset, timeout, disconnect - handle it!
3. **Screen parsing**: screenframe output is TEXT - parse carefully!
4. **UI state**: Always know where cursor is BEFORE navigating!
5. **Testing**: Test EVERYTHING - this is the foundation for all apps!

---

## 📞 Questions to Answer

Before you start, make sure you know:
- ✅ How to send serial commands? (Yes - send_command() exists)
- ✅ How to parse responses? (Yes - strip "ch>" prompt)
- ⏳ How to detect which UI element has focus? (accessibility_readall)
- ⏳ How to navigate between fields? (LEFT/RIGHT/UP/DOWN)
- ⏳ How to read log files? (fread command)
- ⏳ How to recover from errors? (reconnect, verify with version)

---

**Ready? Let's build the ULTIMATE PortaPack control service!**

---

**Session Started**: 2025-11-22
**Current Status**: Basic service working (version, appstart ✅), high-level API needed
**H2 Connected**: Yes (COM3, 115200 baud)
**Service Running**: Yes (port 5052)
