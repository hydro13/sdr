# Sonde App - Claude Code Session Prompt

**Purpose**: Complete context for starting a new Claude Code session to work on the Sonde (Radiosonde Tracking) app.

**Last Updated**: 2025-11-22

---

## 🎯 Quick Context

You're working on the **Sonde app** for the Claude SDR Control project. This app tracks weather balloons (radiosondes) via a PortaPack H2 SDR device and displays their position, altitude, and telemetry data.

**Current Status**: 🔴 Phase 0 (Not Started - Planning Phase)
**Your Mission**: Implement Phase 1 from [TODO.md](TODO.md) and [ROADMAP.md](ROADMAP.md)

---

## 📡 What is Radiosonde Tracking?

**Radiosondes** are small weather instruments carried by weather balloons, launched twice daily from weather stations worldwide. They transmit:
- GPS position (lat/lon/altitude)
- Temperature, humidity, pressure
- Wind speed and direction
- Sonde ID and type

**Key Technical Details**:
- **Frequency**: 400-406 MHz (varies by region)
- **Modulation**: FSK (Frequency Shift Keying)
- **Sonde types**: RS41 (most common), RS92, DFM, M10, iMet
- **Flight profile**: Ascent (1-3 hours) → Burst (20-35 km) → Descent (30-60 min)

---

## 📂 Critical File Locations

```
dev/SDR/claude-sdr-control/
├── sdr_web_server.py              (FastAPI server, port 5051)
├── static/
│   ├── dashboard.html             (ADS-B dashboard - USE AS TEMPLATE)
│   └── sonde-dashboard.html       (TO BE CREATED)
├── src/claude_sdr/
│   ├── controllers/
│   │   └── portapack.py           (Serial control - REUSE)
│   └── parsers/
│       ├── adsb.py                (ADS-B parser - USE AS TEMPLATE)
│       └── sonde.py               (TO BE CREATED)
└── apps/sonde/
    ├── TODO.md                    (This app's tasks)
    ├── ROADMAP.md                 (This app's mini-roadmap)
    └── SESSION-PROMPT.md          (This file)
```

---

## ✅ What Exists (REUSE THIS!)

**Working Infrastructure from ADS-B App**:
- ✅ PortaPack Serial Console API integration
- ✅ FastAPI server with WebSocket support
- ✅ Web dashboard with Leaflet.js map
- ✅ Position tracking and trail drawing
- ✅ LIVE mode and REPLAY mode architecture
- ✅ VSCode dark theme styling

**What You Can Copy**:
- Map and marker system (from dashboard.html)
- Position tracking (similar to aircraft tracking)
- Serial communication (fopen, fread)
- WebSocket broadcasts

---

## 🔨 What Needs Building (Phase 1)

### 1. Sonde Parser (`src/claude_sdr/parsers/sonde.py`)

**Based on**: [adsb.py](../../src/claude_sdr/parsers/adsb.py) structure

**Sonde Data to Parse**:
- Sonde ID (unique identifier)
- Sonde type (RS41, RS92, DFM, M10, iMet)
- GPS position (lat, lon, altitude)
- Meteorological data (temp, humidity, pressure)
- Timestamp
- Position history (for trail)

**Dataclass Structure**:
```python
@dataclass
class Radiosonde:
    sonde_id: str
    sonde_type: str
    latitude: float | None
    longitude: float | None
    altitude: int | None
    temperature: float | None  # Celsius
    humidity: float | None     # %
    pressure: float | None     # hPa
    timestamp: datetime
    position_history: list  # [(timestamp, lat, lon, alt, temp, hum, press), ...]
```

### 2. Web Dashboard (`static/sonde-dashboard.html`)

**Copy from**: [dashboard.html](../../static/dashboard.html)

**Modifications needed**:
- Table columns: Sonde ID, Type, Alt, Temp, Humidity, Pressure, Last Update
- Marker icon: Balloon icon (🎈)
- Trail color: Different color (e.g., yellow for ascent, red for descent)
- Telemetry panel: Show temp/humidity/pressure graphs
- Altitude graph: Show altitude over time

### 3. Server Integration (`sdr_web_server.py`)

**Add endpoints**:
```python
@app.get("/api/sondes")
async def get_sondes():
    # Return all tracked sondes

@app.get("/api/sonde/{sonde_id}/track")
async def get_sonde_track(sonde_id: str):
    # Return position history for sonde

@app.websocket("/ws/sonde")
async def sonde_websocket(websocket: WebSocket):
    # Broadcast sonde updates every 2 seconds
```

**PortaPack commands**:
```python
# Start Sonde app
controller.send_command("appstart sonde")

# Read sonde log
controller.send_command("fopen SONDE/SONDE.TXT")
log_data = controller.read_file()
```

---

## ⚠️ CRITICAL WARNINGS (From ADS-B Experience)

### 1. fopen Mode Parameter
**NEVER** add mode parameter!

### 2. Parser Clear in REPLAY Mode
Must clear parser before re-parsing.

### 3. Position History Recording
Only record when data changes.

---

## 🎨 UI Theme & Colors

**VSCode Dark Theme**:
- Background: `#1e1e1e`
- Balloon marker: Yellow (#ffcc00) for ascent, Red (#ff3300) for descent
- Trail: Gradient (yellow → red based on altitude)

---

## 📖 Documentation Links

**This App**:
- [TODO.md](TODO.md)
- [ROADMAP.md](ROADMAP.md)

**Project-Wide**:
- [../../README.md](../../README.md)
- [../../research/portapack-serial-console.md](../../research/portapack-serial-console.md)

**External**:
- [SondeHub](https://sondehub.org/)
- [Radiosonde Wikipedia](https://en.wikipedia.org/wiki/Radiosonde)
- [PortaPack Sonde Wiki](https://github.com/portapack-mayhem/mayhem-firmware/wiki/Radiosonde)

---

## 🏗️ Infrastructure Integration

**How This App Integrates with Infrastructure**:

Your app is part of a **unified multi-app dashboard**. The infrastructure provides:
- **Unified layout** - Navbar with app switcher tabs
- **WebSocket routing** - `/ws/sonde` for real-time updates
- **API routing** - `/api/v1/sonde/*` for REST endpoints
- **Theme** - Shared VSCode dark theme

**What Your App Provides**:
1. **Dashboard HTML** - `static/sonde-dashboard.html` (app-specific content only, NO navbar)
2. **REST API endpoints** - Implement `/api/v1/sonde/*` endpoints
3. **WebSocket handler** - Implement `/ws/sonde` WebSocket endpoint
4. **Parser module** - `src/claude_sdr/parsers/sonde.py`

**Dashboard Structure**:
```
Unified Dashboard (infrastructure)
├── Navbar with app switcher tabs
├── App Container
│   └── YOUR APP LOADS HERE
│       (static/sonde-dashboard.html)
└── Footer
```

**Your dashboard should**:
- ❌ NOT include navbar (infrastructure provides it)
- ❌ NOT include theme toggle (infrastructure provides it)
- ✅ ONLY include app-specific content (map, balloon table, telemetry)
- ✅ Connect to `/ws/sonde` (not `/ws`)
- ✅ Call `/api/v1/sonde/*` (not `/api/*`)

**App Registry** (`static/app-registry.json`):
Your app is registered in the app registry with:
```json
{
  "id": "sonde",
  "name": "Sonde",
  "icon": "🎈",
  "description": "Weather balloon tracking",
  "html": "sonde-dashboard.html",
  "api": "/api/v1/sonde",
  "ws": "/ws/sonde",
  "status": "development"
}
```

**Example Integration**:
```javascript
// In your dashboard HTML, connect to app-specific WebSocket:
const ws = new WebSocket('ws://localhost:5051/ws/sonde');

// Call app-specific API:
fetch('/api/v1/sonde/balloons')
    .then(response => response.json())
    .then(data => updateBalloonTable(data));
```

**See Also**: [../../infrastructure/SESSION-PROMPT.md](../../infrastructure/SESSION-PROMPT.md) for complete infrastructure documentation.

---

## 🤖 Your First Steps

1. **Read this entire document**
2. **Read [TODO.md](TODO.md) and [ROADMAP.md](ROADMAP.md)**
3. **Understand infrastructure** - Read [../../infrastructure/SESSION-PROMPT.md](../../infrastructure/SESSION-PROMPT.md)
4. **Study [adsb.py](../../src/claude_sdr/parsers/adsb.py)** - Understand working parser
5. **Create sonde.py** - Build sonde parser (`src/claude_sdr/parsers/sonde.py`)
6. **Create dashboard** (`static/sonde-dashboard.html` - app content only, NO navbar)
7. **Integrate server** (WebSocket `/ws/sonde`, API `/api/v1/sonde/*`)
8. **Register app** in `static/app-registry.json`
9. **Test end-to-end** - Verify full workflow

---

**Created**: 2025-11-22
**For**: Claude Code sessions working on Sonde app
**Context**: ADS-B Phase 2.7 complete, infrastructure Phase 2 planning, Sonde Phase 1 to start
