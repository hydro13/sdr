# SubGHz App - Claude Code Session Prompt

**Purpose**: This document provides complete context for starting a new Claude Code session to work on the SubGHz app.

**Last Updated**: 2025-11-22

---

## 🎯 Quick Context

You're working on the **SubGHz app** for the Claude SDR Control project. This app captures and replays sub-gigahertz wireless signals via a PortaPack H2 SDR device.

**Current Status**: 🔴 Phase 0 (Not Started - Planning Phase)
**Your Mission**: Implement Phase 1 from [TODO.md](TODO.md) and [ROADMAP.md](ROADMAP.md)

---

## ⚠️ CRITICAL LEGAL & ETHICAL WARNINGS

**READ THIS FIRST - THIS IS NON-NEGOTIABLE**

### 1. Replay Attack Legality

**⚠️ REPLAYING CAPTURED SIGNALS CAN BE A SERIOUS CRIME**

**ILLEGAL Uses** (felonies in most jurisdictions):
- ❌ **Car key fobs**: Replaying captured car unlock signals = **Vehicle theft**
- ❌ **Garage door openers**: Unauthorized entry = **Breaking and entering**
- ❌ **Security systems**: Disabling alarms = **Burglary tools**
- ❌ **Access control**: Replaying badge signals = **Unauthorized access**
- ❌ **Payment systems**: RFID/NFC replay = **Fraud**

**Legal Uses ONLY**:
- ✅ **Your own devices** - Testing/learning with devices you own
- ✅ **Authorized pentest** - Written permission from owner
- ✅ **Controlled research** - Academic/security research in lab
- ✅ **Receive-only** - Monitoring signals (no transmission)

### 2. Security Research Ethics

If building this for security research:
- **Responsible disclosure**: Report vulnerabilities to manufacturers
- **No harm**: Don't cause damage or unauthorized access
- **Permission**: Get written authorization before testing
- **Controlled environment**: Lab testing only

### 3. Implementation Requirements

**MANDATORY Safety Features**:
1. **Legal warning dialog** - MUST show before ANY replay
2. **Confirmation checkbox** - "I own this device / have authorization"
3. **Frequency validation** - Warn if outside ISM bands
4. **Transmission logging** - Log all replays with timestamps
5. **Default: Receive-only** - Transmission disabled by default

---

## 📡 What is SubGHz?

**SubGHz** refers to wireless communication below 1 GHz (sub-gigahertz).

**Why Below 1 GHz?**
- **Better range** - Lower frequencies penetrate obstacles better
- **Lower power** - Battery-operated devices
- **Cheaper hardware** - Simpler RF components
- **Less crowded** - Fewer devices than 2.4 GHz (Wi-Fi/Bluetooth)

**Common Protocols**:

**OOK** (On-Off Keying):
- Simplest modulation (carrier on = 1, off = 0)
- Most garage doors, simple remotes
- Easy to capture and replay

**ASK** (Amplitude Shift Keying):
- Similar to OOK but varies amplitude
- Common in wireless doorbells

**FSK** (Frequency Shift Keying):
- Data encoded via frequency shifts
- More robust than OOK
- Used in weather stations, sensors

**LoRa** (Long Range):
- Chirp Spread Spectrum modulation
- Very long range (km+)
- Low power
- Used in IoT, smart cities

**Signal Structure**:
```
Typical OOK Remote Control Signal:
[Preamble] [Sync] [Address] [Command] [Stop]

Example timing (microseconds):
Preamble: 9000μs HIGH, 4500μs LOW (wake up receiver)
Sync: 560μs pulse (start of data)
Bit 0: 560μs HIGH, 560μs LOW (short-short)
Bit 1: 560μs HIGH, 1690μs LOW (short-long)
Stop: 560μs HIGH (end of transmission)

Address: 24 bits (which remote?)
Command: 8 bits (which button?)
```

---

## 📂 Critical File Locations

```
dev/SDR/claude-sdr-control/
├── sdr_web_server.py              (FastAPI server, port 5051)
├── static/
│   └── subghz-dashboard.html      (TO BE CREATED)
├── src/claude_sdr/
│   ├── controllers/
│   │   └── portapack.py           (Serial control - REUSE)
│   └── protocols/
│       ├── subghz.py              (TO BE CREATED)
│       └── ook_decoder.py         (TO BE CREATED - optional)
├── data/
│   └── subghz_signals.db          (SQLite database for signals - TO BE CREATED)
└── apps/subghz/
    ├── TODO.md                    (This app's tasks)
    ├── ROADMAP.md                 (This app's mini-roadmap)
    └── SESSION-PROMPT.md          (This file)
```

---

## ✅ What Exists (REUSE THIS!)

**Working Infrastructure**:
- ✅ PortaPack Serial Console API integration
- ✅ FastAPI server
- ✅ VSCode dark theme styling

---

## 🔨 What Needs Building (Phase 1)

### 1. SubGHz Signal Handler (`src/claude_sdr/protocols/subghz.py`)

**Signal Data Structure**:
```python
@dataclass
class SubGHzSignal:
    signal_id: str            # UUID
    frequency_mhz: float      # Frequency (315, 433, 868, 915)
    modulation: str           # "OOK", "ASK", "FSK", "LoRa"
    raw_data: str             # Hex-encoded raw data
    pulse_data: list[int] | None  # Pulse timing (μs) for OOK/ASK
    timestamp: datetime
    rssi_dbm: int | None      # Signal strength when captured
    name: str | None          # User-assigned name
    notes: str | None         # User notes
```

**Capture Process**:
1. Monitor frequency for activity
2. Detect carrier (RSSI threshold)
3. Capture raw I/Q samples or pulse timing
4. Store signal data
5. Save to database

**Replay Process**:
1. Load signal from database
2. Validate frequency (warn if not ISM band)
3. **Show legal warning dialog**
4. Transmit via PortaPack

### 2. Web Dashboard (`static/subghz-dashboard.html`)

**⚠️ LEGAL WARNING PANEL** (must be PROMINENT):
```html
<div class="legal-warning" style="border: 3px solid red; padding: 20px; margin: 20px 0;">
    <h2 style="color: red;">⚠️ LEGAL WARNING ⚠️</h2>
    <p><strong>Replaying captured signals may be ILLEGAL!</strong></p>
    <ul>
        <li>Car keys = Vehicle theft (felony)</li>
        <li>Garage doors = Unauthorized entry (felony)</li>
        <li>Security systems = Burglary tools (felony)</li>
    </ul>
    <p><strong>ONLY use with devices you own or have written authorization to test!</strong></p>
    <label>
        <input type="checkbox" id="legal-acknowledgment">
        I understand and acknowledge the legal risks. I will only use this tool legally and ethically.
    </label>
</div>
```

**UI Sections**:

1. **Frequency Selector**:
   - Presets: 315, 433.92, 868, 915 MHz
   - Custom frequency input
   - ISM band indicator (green = ISM, red = other)

2. **Capture Panel**:
   - **CAPTURE** button (start monitoring for signal)
   - Status: "Idle" / "Monitoring" / "Capturing..."
   - RSSI meter (live signal strength)
   - Captured signal preview

3. **Captured Signals Table**:
   - Signal ID (short UUID)
   - Frequency (MHz)
   - Modulation
   - Timestamp
   - RSSI
   - Name (editable)
   - Actions: View Raw, Replay, Delete

4. **Signal Details Panel**:
   - Raw data (hex dump)
   - Pulse timing (if OOK/ASK)
   - Frequency, modulation
   - Add/edit name and notes

5. **Replay Controls**:
   - **REPLAY** button (RED, requires checkbox + confirmation)
   - Transmission count (how many times to replay)
   - Delay between replays (ms)

**Replay Confirmation Dialog**:
```javascript
async function replaySignal(signalId) {
    // Check legal acknowledgment
    if (!document.getElementById('legal-acknowledgment').checked) {
        alert('You must acknowledge the legal warning before replaying signals!');
        return;
    }

    // Confirmation dialog
    const confirmed = confirm(
        '⚠️ WARNING ⚠️\n\n' +
        'Are you sure you want to replay this signal?\n\n' +
        'This may be ILLEGAL if you do not own the device or have authorization!\n\n' +
        'Only proceed if you understand the legal and ethical implications.'
    );

    if (!confirmed) {
        return;
    }

    // Replay
    await fetch(`/api/subghz/replay/${signalId}`, { method: 'POST' });
}
```

### 3. Database (`data/subghz_signals.db`)

**Table: signals**:
```sql
CREATE TABLE signals (
    id TEXT PRIMARY KEY,      -- UUID
    frequency_mhz REAL NOT NULL,
    modulation TEXT,
    raw_data TEXT NOT NULL,
    pulse_data TEXT,          -- JSON-encoded list
    captured_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    rssi_dbm INTEGER,
    name TEXT,
    notes TEXT
);

CREATE TABLE replay_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    signal_id TEXT NOT NULL,
    replayed_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    frequency_mhz REAL,
    user_notes TEXT,
    FOREIGN KEY (signal_id) REFERENCES signals(id)
);

CREATE INDEX idx_signals_frequency ON signals(frequency_mhz);
CREATE INDEX idx_signals_captured ON signals(captured_at DESC);
```

### 4. Server Integration (`sdr_web_server.py`)

**Add endpoints**:
```python
@app.post("/api/subghz/capture")
async def capture_subghz(frequency_mhz: float):
    """Start monitoring frequency for signal"""
    # Start PortaPack SubGHz RX
    # Wait for signal detection
    # Capture signal data
    # Save to database
    # Return signal ID

@app.get("/api/subghz/signals")
async def get_subghz_signals():
    """Get all captured signals"""
    # Query database
    # Return list of signals

@app.get("/api/subghz/signal/{signal_id}")
async def get_subghz_signal(signal_id: str):
    """Get signal details"""
    # Query database
    # Return signal data

@app.post("/api/subghz/replay/{signal_id}")
async def replay_subghz_signal(signal_id: str):
    """Replay captured signal"""
    # ⚠️ LOG THIS ACTION ⚠️
    # Load signal from database
    # Validate frequency
    # Send to PortaPack for TX
    # Log to replay_log table
    # Return status

@app.delete("/api/subghz/signal/{signal_id}")
async def delete_subghz_signal(signal_id: str):
    """Delete signal"""
    # Delete from database

@app.put("/api/subghz/signal/{signal_id}/name")
async def update_signal_name(signal_id: str, name: str, notes: str):
    """Update signal name/notes"""
    # Update database
```

**PortaPack commands**:
```python
# Start SubGHz RX
controller.send_command("appstart subghz_rx")
controller.send_command(f"freq {frequency_hz}")

# Capture signal
# (PortaPack SubGHz app may have auto-capture mode)
# Read captured data via serial

# Replay signal
controller.send_command("appstart subghz_tx")
controller.send_command(f"freq {frequency_hz}")
controller.send_command(f"tx_data {hex_data}")
```

---

## ⚠️ IMPLEMENTATION REQUIREMENTS

### 1. Legal Warning MANDATORY
**CRITICAL**: Cannot be bypassed or hidden!
- Show on page load
- Require checkbox acknowledgment
- Show again before EVERY replay
- Log all replay attempts with timestamps

### 2. Receive-Only by Default
Transmission features DISABLED until user explicitly enables:
- Checkbox: "Enable transmission (I understand the legal risks)"
- Default: Receive/capture ONLY

### 3. Replay Logging
**ALL replays MUST be logged**:
- Signal ID
- Timestamp
- Frequency
- User notes (why was this replayed?)

### 4. Frequency Validation
Warn if replaying on non-ISM frequencies:
- ISM bands: 315, 433.05-434.79, 868-868.6, 902-928 MHz (varies by region)
- Other: Show warning "This frequency may require license!"

---

## 🎨 UI Theme & Colors

**Legal Warning Panel**:
- Border: `#e74c3c` (red, 3px solid)
- Background: `#2c1e1e` (dark red tint)
- Text: `#ff6b6b` (light red)
- Checkbox: Large, prominent

**Buttons**:
- CAPTURE: `#2ecc71` (green)
- REPLAY: `#e74c3c` (red, requires confirmation)
- DELETE: `#95a5a6` (gray)

---

## 📖 Documentation Links

**This App**:
- [TODO.md](TODO.md)
- [ROADMAP.md](ROADMAP.md)

**Project-Wide**:
- [../../README.md](../../README.md)
- [../../research/portapack-serial-console.md](../../research/portapack-serial-console.md)

**External**:
- [SubGHz Wikipedia](https://en.wikipedia.org/wiki/Sub-GHz)
- [Flipper Zero SubGHz](https://docs.flipper.net/sub-ghz)
- [LoRa Alliance](https://lora-alliance.org/)
- [OOK Modulation](https://en.wikipedia.org/wiki/On%E2%80%93off_keying)

---

## 🏗️ Infrastructure Integration

**How This App Integrates with Infrastructure**:

Your app is part of a **unified multi-app dashboard**. The infrastructure provides:
- **Unified layout** - Navbar with app switcher tabs
- **WebSocket routing** - `/ws/subghz` for real-time updates
- **API routing** - `/api/v1/subghz/*` for REST endpoints
- **Theme** - Shared VSCode dark theme

**What Your App Provides**:
1. **Dashboard HTML** - `static/subghz-dashboard.html` (app-specific content only, NO navbar)
2. **REST API endpoints** - Implement `/api/v1/subghz/*` endpoints
3. **WebSocket handler** - Implement `/ws/subghz` WebSocket endpoint
4. **Parser module** - `src/claude_sdr/parsers/subghz.py`

**Dashboard Structure**:
```
Unified Dashboard (infrastructure)
├── Navbar with app switcher tabs
├── App Container
│   └── YOUR APP LOADS HERE
│       (static/subghz-dashboard.html)
└── Footer
```

**Your dashboard should**:
- ❌ NOT include navbar (infrastructure provides it)
- ❌ NOT include theme toggle (infrastructure provides it)
- ✅ ONLY include app-specific content (capture controls, signal library, legal warnings)
- ✅ Connect to `/ws/subghz` (not `/ws`)
- ✅ Call `/api/v1/subghz/*` (not `/api/*`)

**App Registry** (`static/app-registry.json`):
Your app is registered in the app registry with:
```json
{
  "id": "subghz",
  "name": "SubGHz",
  "icon": "📻",
  "description": "Sub-GHz transceiver",
  "html": "subghz-dashboard.html",
  "api": "/api/v1/subghz",
  "ws": "/ws/subghz",
  "status": "development"
}
```

**Example Integration**:
```javascript
// In your dashboard HTML, connect to app-specific WebSocket:
const ws = new WebSocket('ws://localhost:5051/ws/subghz');

// Call app-specific API:
fetch('/api/v1/subghz/signals')
    .then(response => response.json())
    .then(data => updateSignalLibrary(data));
```

**See Also**: [../../infrastructure/SESSION-PROMPT.md](../../infrastructure/SESSION-PROMPT.md) for complete infrastructure documentation.

---

## 🤖 Your First Steps

1. **Read this entire document** - ESPECIALLY legal warnings!
2. **Understand legal implications** - This is NOT optional!
3. **Read [TODO.md](TODO.md) and [ROADMAP.md](ROADMAP.md)**
4. **Understand infrastructure** - Read [../../infrastructure/SESSION-PROMPT.md](../../infrastructure/SESSION-PROMPT.md)
5. **Research SubGHz protocols** - OOK, ASK, FSK, LoRa
6. **Design legal warning UI** - Prominent, unavoidable
7. **Create subghz.py** - Signal capture/replay handler (`src/claude_sdr/parsers/subghz.py`)
8. **Create database** - Signals and replay log
9. **Create dashboard** (`static/subghz-dashboard.html` - app content only, NO navbar) - With MANDATORY legal warnings
10. **Implement replay logging** - Log every transmission
11. **Integrate server** (WebSocket `/ws/subghz`, API `/api/v1/subghz/*`)
12. **Register app** in `static/app-registry.json`
13. **Test with YOUR OWN devices** - NEVER test unauthorized devices!

---

## 🎉 Final Reminder

**This tool is for**:
- ✅ Learning about wireless protocols
- ✅ Testing your own devices
- ✅ Authorized security research
- ✅ Hobbyist experimentation (receive-only)

**This tool is NOT for**:
- ❌ Unauthorized access
- ❌ Vehicle theft
- ❌ Security system bypass
- ❌ Any illegal activity

**Build responsibly. Use ethically. Stay legal.**

---

**Created**: 2025-11-22
**For**: Claude Code sessions working on SubGHz app
**Context**: ADS-B Phase 2.7 complete, infrastructure Phase 2 planning, SubGHz Phase 1 to start. Legal/ethical considerations are CRITICAL for this app!
