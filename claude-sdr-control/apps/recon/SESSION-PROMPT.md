# Recon App - Claude Code Session Prompt

**Purpose**: This document provides complete context for starting a new Claude Code session to work on the Recon (Signal Reconnaissance) app.

**Last Updated**: 2025-11-22

---

## 🎯 Quick Context

You're working on the **Recon app** for the Claude SDR Control project. This app automatically scans frequency ranges and detects active signals via a PortaPack H2 SDR device.

**Current Status**: 🔴 Phase 0 (Not Started - Planning Phase)
**Your Mission**: Implement Phase 1 from [TODO.md](TODO.md) and [ROADMAP.md](ROADMAP.md)

---

## 📡 What is Recon?

**Recon** (Reconnaissance) is an automated frequency scanner that discovers active transmissions.

**Scanning Process**:
1. **Tune** to frequency
2. **Measure** signal strength (RSSI)
3. **Compare** to threshold (squelch)
4. **Lock** if signal present, else continue
5. **Resume** when signal ends

**Key Parameters**:
- **Start/Stop frequency**: Scan range
- **Step size**: Frequency increment (e.g., 25 kHz for NFM)
- **Squelch**: RSSI threshold for detection (-80 dBm typical)
- **Dwell time**: How long to stay on signal (e.g., 5 seconds)
- **Hysteresis**: Prevent rapid lock/unlock (e.g., signal must drop 5 dB below squelch to resume)

**Use Cases**:
- Find active frequencies in 2m/70cm amateur bands
- Hunt for specific transmitters
- Monitor ISM band activity (433/868/915 MHz)
- Build frequency database

---

## 📂 Critical File Locations

```
dev/SDR/claude-sdr-control/
├── sdr_web_server.py              (FastAPI server, port 5051)
├── static/
│   └── recon-dashboard.html       (TO BE CREATED)
├── src/claude_sdr/
│   ├── controllers/
│   │   └── portapack.py           (Serial control - REUSE)
│   └── scanners/
│       └── recon.py               (TO BE CREATED)
├── data/
│   └── recon.db                   (SQLite database for found frequencies - TO BE CREATED)
└── apps/recon/
    ├── TODO.md                    (This app's tasks)
    ├── ROADMAP.md                 (This app's mini-roadmap)
    └── SESSION-PROMPT.md          (This file)
```

---

## ✅ What Exists (REUSE THIS!)

**Working Infrastructure**:
- ✅ PortaPack Serial Console API integration
- ✅ FastAPI server with WebSocket support
- ✅ VSCode dark theme styling

---

## 🔨 What Needs Building (Phase 1)

### 1. Recon Scanner (`src/claude_sdr/scanners/recon.py`)

**Scan Configuration**:
```python
@dataclass
class ScanConfig:
    start_freq_mhz: float
    stop_freq_mhz: float
    step_khz: float
    squelch_dbm: int          # RSSI threshold for detection
    dwell_time_sec: int       # How long to stay on signal
    hysteresis_db: int        # Hysteresis to prevent rapid unlock
    mode: str                 # "sequential" or "random"
```

**Found Frequency**:
```python
@dataclass
class FoundFrequency:
    frequency_mhz: float
    rssi_dbm: int
    first_seen: datetime
    last_seen: datetime
    count: int                # How many times detected
    notes: str | None
```

**Scanner Logic**:
1. Start at `start_freq_mhz`
2. Tune to frequency
3. Wait for RSSI stabilization (~100ms)
4. Check RSSI vs squelch
5. If RSSI > squelch:
   - Lock (stop scanning)
   - Monitor signal for `dwell_time_sec`
   - Log frequency to database
   - When signal drops below (squelch - hysteresis), resume
6. Step to next frequency (+ `step_khz`)
7. If frequency > `stop_freq_mhz`, wrap to `start_freq_mhz`

**Database Integration**:
- SQLite database: `data/recon.db`
- Table: `found_frequencies`
- Store frequency, RSSI, timestamps, count, notes

### 2. Web Dashboard (`static/recon-dashboard.html`)

**UI Sections**:

1. **Scan Configuration Panel**:
   - Start frequency (MHz)
   - Stop frequency (MHz)
   - Step size (kHz) - Presets: 6.25, 12.5, 25, 50, 100 kHz
   - Squelch (dBm) - Slider: -100 to -40 dBm
   - Dwell time (seconds)
   - Scan mode (Sequential/Random)

2. **Scan Status Panel**:
   - **Current frequency**: Large display (e.g., "146.5200 MHz")
   - **Status**: "SCANNING" / "LOCKED" / "PAUSED"
   - **RSSI meter**: Real-time signal strength bar
   - **Progress bar**: Scan progress (% of range)
   - **Time on frequency**: If locked, show dwell countdown

3. **Scan Controls**:
   - **START** button (green)
   - **PAUSE** button (yellow)
   - **STOP** button (red)
   - **CLEAR DATABASE** button (with confirmation)

4. **Found Frequencies Table**:
   - Frequency (MHz)
   - RSSI (dBm)
   - First Seen
   - Last Seen
   - Count (# times detected)
   - Notes (editable)
   - Actions: Tune, Delete

### 3. Database (`data/recon.db`)

**Table: found_frequencies**:
```sql
CREATE TABLE found_frequencies (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    frequency_mhz REAL NOT NULL UNIQUE,
    rssi_dbm INTEGER,
    first_seen DATETIME DEFAULT CURRENT_TIMESTAMP,
    last_seen DATETIME DEFAULT CURRENT_TIMESTAMP,
    count INTEGER DEFAULT 1,
    notes TEXT
);

CREATE INDEX idx_frequency ON found_frequencies(frequency_mhz);
CREATE INDEX idx_last_seen ON found_frequencies(last_seen DESC);
```

### 4. Server Integration (`sdr_web_server.py`)

**Add endpoints**:
```python
@app.post("/api/recon/start")
async def start_recon(config: ScanConfig):
    """Start scanning"""
    # Configure PortaPack
    # Start scan loop
    # Return status

@app.post("/api/recon/pause")
async def pause_recon():
    """Pause scanning"""

@app.post("/api/recon/stop")
async def stop_recon():
    """Stop scanning"""

@app.get("/api/recon/status")
async def get_recon_status():
    """Get current scan status"""
    # Return: scanning/locked/paused, current_freq, rssi, progress

@app.get("/api/recon/found")
async def get_found_frequencies():
    """Get all found frequencies from database"""
    # Query: SELECT * FROM found_frequencies ORDER BY last_seen DESC

@app.post("/api/recon/found/{frequency}/notes")
async def update_frequency_notes(frequency: float, notes: str):
    """Update notes for frequency"""

@app.delete("/api/recon/found/{frequency}")
async def delete_found_frequency(frequency: float):
    """Delete frequency from database"""

@app.websocket("/ws/recon")
async def recon_websocket(websocket: WebSocket):
    """Broadcast scan status in real-time"""
    # Send current frequency, RSSI, status every ~100ms
```

**PortaPack commands**:
```python
# Start Recon app
controller.send_command("appstart recon")

# Configure scan (example - verify actual commands)
controller.send_command(f"recon_start {start_freq_hz}")
controller.send_command(f"recon_stop {stop_freq_hz}")
controller.send_command(f"recon_step {step_hz}")

# Get current frequency and RSSI
# (Via continuous serial stream or polling)
```

---

## ⚠️ CRITICAL WARNINGS

### 1. Scan Speed vs Resolution
**Tradeoff**: Fast scanning vs accurate signal detection
- Too fast: Miss signals (not enough time for RSSI stabilization)
- Too slow: Takes forever to scan range

**Recommendation**:
- Wait ~100ms after tuning for RSSI to stabilize
- Step size should match signal bandwidth (e.g., 25 kHz for NFM)

### 2. Squelch Threshold
Set squelch correctly:
- Too sensitive (-100 dBm): Locks on noise
- Too high (-40 dBm): Misses weak signals
- Typical: -80 to -70 dBm for FM signals

### 3. Hysteresis
Prevents rapid lock/unlock on fading signals:
- Signal must drop 5-10 dB below squelch to resume scanning
- Prevents "flapping" on marginal signals

### 4. Database Size
Found frequency database can grow large:
- Implement cleanup (delete old entries)
- Provide "Clear Database" button
- Consider maximum database size limit

---

## 🎨 UI Theme & Colors

**VSCode Dark Theme**:
- Background: `#1e1e1e`
- Headers: `#569cd6`
- Values: `#4ec9b0`

**Status Colors**:
- **SCANNING**: `#3498db` (blue)
- **LOCKED**: `#e74c3c` (red)
- **PAUSED**: `#f39c12` (yellow)

**RSSI Meter**:
- Signal strength bar (green → yellow → red based on RSSI)

---

## 📖 Documentation Links

**This App**:
- [TODO.md](TODO.md)
- [ROADMAP.md](ROADMAP.md)

**Project-Wide**:
- [../../README.md](../../README.md)
- [../../research/portapack-serial-console.md](../../research/portapack-serial-console.md)

**External**:
- [PortaPack Recon Wiki](https://github.com/portapack-mayhem/mayhem-firmware/wiki/Recon)
- [Scanner Basics](https://en.wikipedia.org/wiki/Scanner_(radio))

---

## 🏗️ Infrastructure Integration

**How This App Integrates with Infrastructure**:

Your app is part of a **unified multi-app dashboard**. The infrastructure provides:
- **Unified layout** - Navbar with app switcher tabs
- **WebSocket routing** - `/ws/recon` for real-time updates
- **API routing** - `/api/v1/recon/*` for REST endpoints
- **Theme** - Shared VSCode dark theme

**What Your App Provides**:
1. **Dashboard HTML** - `static/recon-dashboard.html` (app-specific content only, NO navbar)
2. **REST API endpoints** - Implement `/api/v1/recon/*` endpoints
3. **WebSocket handler** - Implement `/ws/recon` WebSocket endpoint
4. **Processor module** - `src/claude_sdr/processors/recon.py`

**Dashboard Structure**:
```
Unified Dashboard (infrastructure)
├── Navbar with app switcher tabs
├── App Container
│   └── YOUR APP LOADS HERE
│       (static/recon-dashboard.html)
└── Footer
```

**Your dashboard should**:
- ❌ NOT include navbar (infrastructure provides it)
- ❌ NOT include theme toggle (infrastructure provides it)
- ✅ ONLY include app-specific content (scan controls, frequency table)
- ✅ Connect to `/ws/recon` (not `/ws`)
- ✅ Call `/api/v1/recon/*` (not `/api/*`)

**App Registry** (`static/app-registry.json`):
Your app is registered in the app registry with:
```json
{
  "id": "recon",
  "name": "Recon",
  "icon": "🔍",
  "description": "Signal reconnaissance",
  "html": "recon-dashboard.html",
  "api": "/api/v1/recon",
  "ws": "/ws/recon",
  "status": "development"
}
```

**Example Integration**:
```javascript
// In your dashboard HTML, connect to app-specific WebSocket:
const ws = new WebSocket('ws://localhost:5051/ws/recon');

// Call app-specific API:
fetch('/api/v1/recon/start', {
    method: 'POST',
    body: JSON.stringify({start_freq: 433000000, end_freq: 435000000})
})
    .then(response => response.json())
    .then(data => console.log('Scan started:', data));
```

**See Also**: [../../infrastructure/SESSION-PROMPT.md](../../infrastructure/SESSION-PROMPT.md) for complete infrastructure documentation.

---

## 🤖 Your First Steps

1. **Read this entire document**
2. **Read [TODO.md](TODO.md) and [ROADMAP.md](ROADMAP.md)**
3. **Understand infrastructure** - Read [../../infrastructure/SESSION-PROMPT.md](../../infrastructure/SESSION-PROMPT.md)
4. **Understand scanning algorithms** - Sequential vs random
5. **Create recon.py** - Scanner logic with state machine (`src/claude_sdr/processors/recon.py`)
6. **Create recon.db** - Database for found frequencies
7. **Create dashboard** (`static/recon-dashboard.html` - app content only, NO navbar) - Scan controls and found frequencies table
8. **Implement squelch logic** - RSSI threshold detection
9. **Integrate server** (WebSocket `/ws/recon`, API `/api/v1/recon/*`)
10. **Register app** in `static/app-registry.json`
11. **Test scanning** - Verify scan speed and detection accuracy
12. **Test lock/resume** - Verify hysteresis works correctly
13. **Test database** - Verify frequencies saved and retrieved correctly

---

**Created**: 2025-11-22
**For**: Claude Code sessions working on Recon app
**Context**: ADS-B Phase 2.7 complete, infrastructure Phase 2 planning, Recon Phase 1 to start. Automated scanning - requires state machine and database
