# APRS-RX App - Claude Code Session Prompt

**Purpose**: This document provides complete context for starting a new Claude Code session to work on the APRS-RX (Amateur Packet Reporting System) app.

**Last Updated**: 2025-11-22

---

## 🎯 Quick Context

You're working on the **APRS-RX app** for the Claude SDR Control project. This app tracks amateur radio stations via a PortaPack H2 SDR device and displays them on a web dashboard.

**Current Status**: 🔴 Phase 0 (Not Started - Planning Phase)
**Your Mission**: Implement Phase 1 from [TODO.md](TODO.md) and [ROADMAP.md](ROADMAP.md)

---

## 📡 What is APRS?

**APRS** (Automatic Packet Reporting System) is a digital communication protocol used by amateur radio operators worldwide for:

- **Position tracking** - GPS coordinates from mobile stations (cars, boats, hikers)
- **Weather stations** - Automated weather data (temperature, wind, pressure)
- **Messaging** - Short text messages between stations
- **Telemetry** - Remote sensor readings
- **Emergency communication** - Disaster relief coordination

**Key Technical Details**:
- **Frequency**: 144.390 MHz (North America), 144.800 MHz (Europe), varies by region
- **Protocol**: AX.25 packet radio with APRS extensions
- **Packet format**: `CALLSIGN>DIGI1,DIGI2:!DDMM.mmN/DDDMM.mmW$comment`
- **Symbols**: 2-character codes for station type (car, house, weather station, etc.)
- **Data rate**: 1200 baud typically

---

## 📂 Critical File Locations

```
dev/SDR/claude-sdr-control/
├── sdr_web_server.py              (FastAPI server, port 5051)
├── static/
│   ├── dashboard.html             (ADS-B dashboard - USE AS TEMPLATE)
│   └── aprs-dashboard.html        (TO BE CREATED)
├── src/claude_sdr/
│   ├── controllers/
│   │   └── portapack.py           (Serial control - REUSE)
│   └── parsers/
│       ├── adsb.py                (ADS-B parser - USE AS TEMPLATE)
│       └── aprs.py                (TO BE CREATED)
├── logs/
│   └── APRS.TXT                   (PortaPack APRS log - TO BE CAPTURED)
└── apps/aprs-rx/
    ├── TODO.md                    (This app's tasks)
    ├── ROADMAP.md                 (This app's mini-roadmap)
    └── SESSION-PROMPT.md          (This file)
```

---

## ✅ What Exists (REUSE THIS!)

**Working Infrastructure from ADS-B App**:
- ✅ PortaPack Serial Console API integration ([portapack.py](../../src/claude_sdr/controllers/portapack.py))
- ✅ FastAPI server with WebSocket support ([sdr_web_server.py](../../sdr_web_server.py))
- ✅ Web dashboard with Leaflet.js map ([dashboard.html](../../static/dashboard.html))
- ✅ Flight track replay with 60fps animation
- ✅ LIVE mode and REPLAY mode architecture
- ✅ REST API endpoints
- ✅ VSCode dark theme styling

**What You Can Copy**:
- Serial communication code (fopen, fread, fseek)
- Web dashboard structure (map, table, controls)
- Animation loop (requestAnimationFrame)
- WebSocket broadcast system
- File caching (REPLAY mode)

---

## 🔨 What Needs Building (Phase 1)

### 1. APRS Parser (`src/claude_sdr/parsers/aprs.py`)

**Based on**: [adsb.py](../../src/claude_sdr/parsers/adsb.py) structure

**Key differences from ADS-B**:
- ADS-B: Binary protocol with fixed message types
- APRS: Text protocol with variable formats

**APRS Packet Format Examples**:
```
# Position without timestamp
N0CALL>APRS,WIDE1-1:!4903.50N/07201.75W-Test

# Position with timestamp
N0CALL>APRS,WIDE1-1:@092345z4903.50N/07201.75W>Test1234

# Weather station
N0CALL>APRS,WIDE1-1:@092345z4903.50N/07201.75W_000/000g000t077r000p000P000h50b09900

# Message
N0CALL>APRS,WIDE1-1::WU2Z     :Testing{003
```

**Parser Requirements**:
- Extract callsign (from `>` prefix)
- Parse latitude/longitude (DDMM.mm format)
- Decode APRS symbols (2-character codes)
- Extract comment field
- Handle timestamps (DHM, HMS formats)
- Parse weather data (if present)
- Track position history (like ADS-B)

**Dataclass Structure** (similar to Aircraft):
```python
@dataclass
class APRSStation:
    callsign: str
    latitude: float | None
    longitude: float | None
    altitude: int | None
    symbol_table: str  # / or \
    symbol_code: str   # Single character
    comment: str
    timestamp: datetime
    position_history: list  # [(timestamp, lat, lon, alt), ...]
    # Weather data (if applicable)
    temperature: float | None
    wind_speed: int | None
    wind_direction: int | None
```

### 2. Web Dashboard (`static/aprs-dashboard.html`)

**Copy from**: [dashboard.html](../../static/dashboard.html)

**Modifications needed**:
- Table columns: Callsign, Symbol, Lat/Lon, Comment, Last Heard
- Marker icons: Map APRS symbols to icons (see symbol table below)
- Info display: Show station info instead of flight info
- WebSocket endpoint: `/ws/aprs` (add to server)
- REST endpoint: `/api/aprs/{callsign}/track`

**APRS Symbol Table** (examples):
- `/` = Car (primary table)
- `\` = Alternate table
- `/-` = House
- `/k` = School
- `/_` = Weather Station
- `/O` = Balloon
- `/>` = Car (different icon)

### 3. Server Integration (`sdr_web_server.py`)

**Add endpoints**:
```python
@app.get("/api/aprs/stations")
async def get_aprs_stations():
    # Return all tracked stations

@app.get("/api/aprs/{callsign}/track")
async def get_station_track(callsign: str):
    # Return position history for station

@app.websocket("/ws/aprs")
async def aprs_websocket(websocket: WebSocket):
    # Broadcast APRS updates every 2 seconds
```

**PortaPack commands**:
```python
# Start APRS app
controller.send_command("appstart aprs_rx")

# Read APRS log
controller.send_command("fopen APRS/APRS.TXT")
log_data = controller.read_file()
```

---

## ⚠️ CRITICAL WARNINGS (From ADS-B Experience)

### 1. fopen Mode Parameter
**NEVER** add mode parameter to fopen command!
```python
# ✅ CORRECT:
self.send_command(f"fopen {file_path}")

# ❌ WRONG (creates "APRS.TXT r" file!):
self.send_command(f"fopen {file_path} r")
```

### 2. Parser Clear in REPLAY Mode
Must clear parser before re-parsing:
```python
if replay_mode:
    parser.clear()  # CRITICAL!
    log_data = local_log.read_text(...)
```

### 3. Animation Loop Timing
Use elapsed time, NOT delta time:
```javascript
// ✅ CORRECT:
const elapsedSeconds = (now - replay.startTime) / 1000;
const targetIndex = Math.floor(elapsedSeconds * playbackSpeed);
```

### 4. Position History Recording
Only record when lat/lon CHANGES:
```python
if position_changed and self.latitude is not None and self.longitude is not None:
    self.position_history.append(...)
```

---

## 🎨 UI Theme & Colors

**VSCode Dark Theme** (maintain consistency):
- Background: `#1e1e1e`
- Headers: `#569cd6` (keyword blue)
- Values: `#4ec9b0` (turquoise)
- Borders: `#007acc` (accent blue)
- Station markers: `#ff6600` (bright orange) or symbol-specific colors
- Trails: `#4ec9b0` (turquoise, opacity 0.7)

**Buttons**:
- LIVE MODE / REPLAY MODE (toggle active state)
- DOWNLOAD LOG (via serial)
- CLEAR DATA (danger red styling)
- SPEED: 1x → 5x → 10x → 1x

---

## 🚀 How to Start Development

**Step 1: Create APRS Parser**
```bash
cd dev/SDR/claude-sdr-control
# Create src/claude_sdr/parsers/aprs.py
# Use adsb.py as template
```

**Step 2: Test with Sample Data**
```python
# Create test_aprs_parser.py
from src.claude_sdr.parsers.aprs import APRSParser

parser = APRSParser()
packet = "N0CALL>APRS,WIDE1-1:!4903.50N/07201.75W-Test"
station = parser.parse_packet(packet)
print(f"Callsign: {station.callsign}, Position: {station.latitude},{station.longitude}")
```

**Step 3: Integrate with Server**
```bash
# Add APRS endpoints to sdr_web_server.py
# Add WebSocket support for APRS
```

**Step 4: Create Dashboard**
```bash
# Copy dashboard.html to aprs-dashboard.html
# Modify for APRS-specific data
```

**Step 5: Test Live**
```bash
python sdr_web_server.py
# Visit http://localhost:5051/static/aprs-dashboard.html
```

---

## 📖 Documentation Links

**This App**:
- [TODO.md](TODO.md) - Task list for this app
- [ROADMAP.md](ROADMAP.md) - Mini-roadmap for this app

**Project-Wide**:
- [../../README.md](../../README.md) - Project overview
- [../../TODO.md](../../TODO.md) - Global TODO list
- [../../WEB-SERVER-README.md](../../WEB-SERVER-README.md) - Web server docs

**Research**:
- [../../research/portapack-serial-console.md](../../research/portapack-serial-console.md) - Serial Console API
- [APRS 101 Specification (PDF)](http://www.aprs.org/doc/APRS101.PDF)

---

## 🛠️ Development Guidelines

### When Building Phase 1

1. **Copy working code** - Start from ADS-B implementation
2. **Adapt for APRS** - Modify parser for text protocol
3. **Test incrementally** - Parser → Server → Dashboard
4. **Maintain theme** - Use VSCode dark colors
5. **Update docs** - Mark TODO items complete as you go

### Code Style

**Python**:
- Use type hints
- Docstrings for all functions
- Follow PEP 8
- Copy patterns from [adsb.py](../../src/claude_sdr/parsers/adsb.py)

**JavaScript**:
- Use `const`/`let` (not `var`)
- Comment complex logic
- Keep functions small
- Copy patterns from [dashboard.html](../../static/dashboard.html)

---

## 🎯 Success Criteria for Phase 1

After implementing Phase 1, these should work:

- ✅ APRS parser decodes packets correctly
- ✅ Stations plotted on map with correct symbols
- ✅ Live mode receives packets in real-time
- ✅ Replay mode works from cached log
- ✅ Position history tracked
- ✅ Dashboard shows station list
- ✅ Animation smooth (60fps)
- ✅ No bugs from ADS-B reintroduced

---

## 💡 Quick Tips

**APRS Parsing**:
- Latitude format: `DDMM.mm` (degrees + decimal minutes)
- Convert to decimal: `degrees + (minutes / 60)`
- Longitude has 3-digit degrees: `DDDMM.mm`
- North/South: `N` or `S` character
- East/West: `E` or `W` character

**Symbol Mapping**:
- Symbol table: `/` (primary) or `\` (alternate)
- Symbol code: Single ASCII character
- Full list: [APRS Symbol Tables](http://www.aprs.org/symbols.html)

**Testing Without Hardware**:
- Create fake APRS.TXT with sample packets
- Use REPLAY mode for development
- Test with real data later

---

## 🏗️ Infrastructure Integration

**How This App Integrates with Infrastructure**:

Your app is part of a **unified multi-app dashboard**. The infrastructure provides:
- **Unified layout** - Navbar with app switcher tabs
- **WebSocket routing** - `/ws/aprs` for real-time updates
- **API routing** - `/api/v1/aprs/*` for REST endpoints
- **Theme** - Shared VSCode dark theme

**What Your App Provides**:
1. **Dashboard HTML** - `static/aprs-rx-dashboard.html` (app-specific content only, NO navbar)
2. **REST API endpoints** - Implement `/api/v1/aprs/*` endpoints
3. **WebSocket handler** - Implement `/ws/aprs` WebSocket endpoint
4. **Parser module** - `src/claude_sdr/parsers/aprs.py`

**Dashboard Structure**:
```
Unified Dashboard (infrastructure)
├── Navbar with app switcher tabs
├── App Container
│   └── YOUR APP LOADS HERE
│       (static/aprs-rx-dashboard.html)
└── Footer
```

**Your dashboard should**:
- ❌ NOT include navbar (infrastructure provides it)
- ❌ NOT include theme toggle (infrastructure provides it)
- ✅ ONLY include app-specific content (map, table, controls)
- ✅ Connect to `/ws/aprs` (not `/ws`)
- ✅ Call `/api/v1/aprs/*` (not `/api/*`)

**See Also**: [../../infrastructure/SESSION-PROMPT.md](../../infrastructure/SESSION-PROMPT.md) for complete infrastructure documentation.

---

## 🤖 Your First Steps

1. **Read this entire document** - Get full context
2. **Read [TODO.md](TODO.md)** - See what needs doing
3. **Read [ROADMAP.md](ROADMAP.md)** - Understand the plan
4. **Understand infrastructure** - Read [../../infrastructure/SESSION-PROMPT.md](../../infrastructure/SESSION-PROMPT.md)
5. **Study [adsb.py](../../src/claude_sdr/parsers/adsb.py)** - Understand working parser
6. **Create aprs.py** - Build APRS parser (copy and adapt)
7. **Test parser** - Verify with sample packets
8. **Integrate server** - Add `/api/v1/aprs/*` endpoints and `/ws/aprs` WebSocket
9. **Create dashboard** - Create `static/aprs-rx-dashboard.html` (NO navbar, content only!)
10. **Register app** - Add to `static/app-registry.json`
11. **Test end-to-end** - Verify full workflow in unified dashboard

---

## 🎉 Good Luck!

You have a **working ADS-B system** as a template. The architecture is proven. Now adapt it for APRS! 🚀

**Remember**:
- Copy working code from ADS-B
- Adapt for text-based APRS protocol
- Test incrementally
- Maintain consistency with project theme

---

**Created**: 2025-11-22
**For**: Claude Code sessions working on APRS-RX app
**Context**: ADS-B Phase 2.7 complete, infrastructure Phase 2 planning, APRS Phase 1 to start
