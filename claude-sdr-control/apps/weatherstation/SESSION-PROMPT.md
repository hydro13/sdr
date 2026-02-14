# WeatherStation App - Claude Code Session Prompt

**Purpose**: This document provides complete context for starting a new Claude Code session to work on the WeatherStation receiver app.

**Last Updated**: 2025-11-22

---

## 🎯 Quick Context

You're working on the **WeatherStation app** for the Claude SDR Control project. This app receives and decodes transmissions from consumer weather stations via a PortaPack H2 SDR device.

**Current Status**: 🔴 Phase 0 (Not Started - Planning Phase)
**Your Mission**: Implement Phase 1 from [TODO.md](TODO.md) and [ROADMAP.md](ROADMAP.md)

---

## 📡 What is Weather Station Reception?

**Consumer weather stations** consist of outdoor sensor units that wirelessly transmit data to indoor displays. By receiving these transmissions, we can:
- Monitor real-time weather conditions
- Log historical weather data
- Track multiple weather stations
- Export data for analysis
- Integrate with home automation

**Common Weather Station Types**:
- **Acurite 5-in-1** - Temperature, humidity, wind, rain, pressure (433 MHz)
- **Ambient Weather WS-2902** - Full weather station (915 MHz)
- **Fine Offset WH65B** - Temperature, humidity, wind, rain (433/868/915 MHz)
- **LaCrosse TX141** - Temperature/humidity sensor (433/915 MHz)
- **Oregon Scientific THGR122NX** - Temperature/humidity (433 MHz)

**Technical Details**:
- **Frequencies**:
  - **433.92 MHz** - Europe, Asia, Australia (most common)
  - **868 MHz** - Europe (newer models)
  - **915 MHz** - North America ISM band
- **Modulation**: OOK (On-Off Keying), FSK (Frequency Shift Keying), ASK
- **Protocols**: 50+ different protocols (manufacturer-specific)
- **Update rate**: 30-60 seconds typical
- **Range**: 30-100 meters (varies by model and environment)

**Data Transmitted**:
- **Temperature**: Indoor/outdoor, °C or °F
- **Humidity**: Relative humidity %
- **Barometric pressure**: hPa, mmHg, or inHg
- **Wind speed**: km/h, mph, or m/s
- **Wind direction**: 0-360° (compass heading)
- **Rainfall**: mm or inches (cumulative)
- **UV index**: 0-15 scale
- **Station ID**: Unique identifier or channel number

---

## 📂 Critical File Locations

```
dev/SDR/claude-sdr-control/
├── sdr_web_server.py              (FastAPI server, port 5051)
├── static/
│   ├── dashboard.html             (ADS-B dashboard - USE AS TEMPLATE for layout)
│   └── weather-dashboard.html     (TO BE CREATED)
├── src/claude_sdr/
│   ├── controllers/
│   │   └── portapack.py           (Serial control - REUSE)
│   └── parsers/
│       ├── adsb.py                (Reference for parser structure)
│       └── weatherstation.py      (TO BE CREATED)
├── logs/
│   └── WEATHER.TXT                (PortaPack weather log - TO BE CAPTURED)
├── data/
│   └── weather.db                 (SQLite database for historical data - TO BE CREATED)
└── apps/weatherstation/
    ├── TODO.md                    (This app's tasks)
    ├── ROADMAP.md                 (This app's mini-roadmap)
    └── SESSION-PROMPT.md          (This file)
```

---

## ✅ What Exists (REUSE THIS!)

**Working Infrastructure from ADS-B App**:
- ✅ PortaPack Serial Console API integration
- ✅ FastAPI server with WebSocket support
- ✅ Web dashboard with live data display
- ✅ LIVE mode and REPLAY mode architecture
- ✅ REST API endpoints
- ✅ VSCode dark theme styling

**What You Can Copy**:
- Serial communication code (fopen, fread)
- Web dashboard structure (data table, live updates)
- WebSocket broadcast system
- File caching (REPLAY mode)

**What's Different from ADS-B**:
- **ADS-B**: Position tracking on map, single protocol
- **Weather**: Sensor data (temp/humidity/pressure), multiple protocols, graphs/charts

---

## 🔨 What Needs Building (Phase 1)

### 1. Weather Station Parser (`src/claude_sdr/parsers/weatherstation.py`)

**Key Weather Station Protocols** (start with these):

**Acurite 5-in-1** (Model 06002M):
- **Frequency**: 433.92 MHz
- **Modulation**: OOK
- **Data**: Wind speed, wind direction, temperature, humidity, rainfall
- **Message format**: 56-bit packets
- **Update rate**: 18 seconds

**Fine Offset WH24/WH65B**:
- **Frequency**: 433/868/915 MHz (varies by region)
- **Modulation**: FSK
- **Data**: Temperature, humidity, wind, rain, UV, light
- **Message format**: Variable length
- **Station ID**: 8-bit ID field

**LaCrosse TX141-Bv2**:
- **Frequency**: 433.92 MHz
- **Modulation**: OOK
- **Data**: Temperature, humidity
- **Message format**: 40-bit packets
- **Channel**: 1-3

**Dataclass Structure**:
```python
@dataclass
class WeatherStation:
    station_id: str           # Unique ID or channel number
    station_type: str         # Protocol/model name
    timestamp: datetime

    # Temperature
    temperature: float | None  # Celsius
    temperature_f: float | None  # Fahrenheit (calculated)

    # Humidity
    humidity: int | None      # Percentage (0-100)

    # Pressure
    pressure_hpa: float | None  # hPa
    pressure_inhg: float | None  # inHg (calculated)

    # Wind
    wind_speed_kmh: float | None  # km/h
    wind_speed_mph: float | None  # mph (calculated)
    wind_direction: int | None    # 0-360 degrees
    wind_gust_kmh: float | None   # Gust speed

    # Rainfall
    rainfall_mm: float | None  # mm (cumulative)
    rainfall_in: float | None  # inches (calculated)

    # Other
    uv_index: int | None
    light_lux: int | None
    battery_low: bool
    signal_rssi: int | None

    # Historical data (for graphing)
    history: list  # [(timestamp, temp, humidity, pressure), ...]
```

**Parser Requirements**:
- Decode multiple weather station protocols
- Extract sensor readings
- Handle unit conversions (°C ↔ °F, hPa ↔ inHg, km/h ↔ mph)
- Validate checksums (protocol-specific)
- Store historical data for graphing
- Handle missing sensors gracefully (not all stations have all sensors)

**Parsing Approach**:
1. **Identify protocol** - Check message format/length/frequency
2. **Extract station ID** - Unique identifier
3. **Decode sensor data** - Temperature, humidity, pressure, wind, rain
4. **Validate checksum** - Discard corrupted messages
5. **Convert units** - Provide both metric and imperial
6. **Log to database** - Store for historical graphs

### 2. Weather Dashboard (`static/weather-dashboard.html`)

**Copy from**: [dashboard.html](../../static/dashboard.html)

**Modifications needed**:
- **Weather display panel** (large, prominent):
  - Current temperature (big font, color-coded)
  - Humidity %
  - Barometric pressure
  - Wind speed + direction (compass rose)
  - Rainfall (daily/weekly/monthly)

- **Graphs** (Chart.js):
  - Temperature over 24 hours
  - Humidity over 24 hours
  - Barometric pressure trend (rising/falling indicator)
  - Wind speed histogram

- **Station list table**:
  - Station ID, Type, Temp, Humidity, Pressure, Wind, Rain, Last Update

- **Live updates**: WebSocket updates every 30-60 seconds (weather updates slower than ADS-B)

**UI Sections**:
1. **Current Weather Panel**:
   - Large temperature display (color-coded: blue=cold, green=mild, orange=warm, red=hot)
   - Humidity gauge (0-100%)
   - Barometric pressure with trend arrow (↑/↓)
   - Wind compass rose with speed
   - Rainfall gauge

2. **Historical Graphs**:
   - 24-hour temperature chart
   - 24-hour humidity chart
   - Pressure trend chart

3. **Station List Table**:
   - All detected weather stations
   - Click to view details

### 3. Database Integration (`data/weather.db`)

**SQLite database** for storing historical weather data:

**Table: weather_readings**
```sql
CREATE TABLE weather_readings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    station_id TEXT NOT NULL,
    station_type TEXT,
    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
    temperature REAL,
    humidity INTEGER,
    pressure_hpa REAL,
    wind_speed_kmh REAL,
    wind_direction INTEGER,
    wind_gust_kmh REAL,
    rainfall_mm REAL,
    uv_index INTEGER,
    battery_low INTEGER,
    signal_rssi INTEGER
);

CREATE INDEX idx_station_timestamp ON weather_readings(station_id, timestamp);
```

**Why database instead of in-memory?**
- Weather data accumulates over time (days/weeks/months)
- Historical graphs need past data
- Analysis and export require persistent storage

### 4. Server Integration (`sdr_web_server.py`)

**Add endpoints**:
```python
@app.get("/api/weather/stations")
async def get_weather_stations():
    """Return all weather stations detected"""
    # Return list of WeatherStation objects

@app.get("/api/weather/station/{station_id}")
async def get_weather_station(station_id: str):
    """Return current weather for specific station"""
    # Return WeatherStation object

@app.get("/api/weather/station/{station_id}/history")
async def get_weather_history(station_id: str, hours: int = 24):
    """Return historical data for graphing"""
    # Query database for past N hours
    # Return [(timestamp, temp, humidity, pressure), ...]

@app.websocket("/ws/weather")
async def weather_websocket(websocket: WebSocket):
    """Broadcast weather updates"""
    # Broadcast current weather every 30-60 seconds
```

**PortaPack commands**:
```python
# Start Weather Station app
controller.send_command("appstart weatherstation")

# Read weather log
controller.send_command("fopen WEATHER/WEATHER.TXT")
log_data = controller.read_file()
```

---

## ⚠️ CRITICAL WARNINGS

### 1. Multiple Protocols
**WARNING**: Weather stations use 50+ different protocols!
- Start with 2-3 common protocols (Acurite, Fine Offset, LaCrosse)
- Add more protocols incrementally
- Protocol auto-detection is challenging

### 2. Unit Conversions
**IMPORTANT**: Provide both metric and imperial units!
- Temperature: °C ↔ °F (F = C × 9/5 + 32)
- Pressure: hPa ↔ inHg (1 hPa = 0.02953 inHg)
- Wind speed: km/h ↔ mph (1 km/h = 0.621371 mph)
- Rainfall: mm ↔ inches (1 mm = 0.0393701 inches)

### 3. Data Update Rate
Weather stations update every 30-60 seconds (much slower than ADS-B). Adjust WebSocket broadcast interval accordingly.

### 4. Sensor Availability
Not all weather stations have all sensors:
- Basic: Temperature + humidity only
- Mid-range: + barometric pressure
- Advanced: + wind + rain + UV

Handle missing sensors gracefully (None values).

### 5. Battery Status
Many outdoor sensors are battery-powered. Monitor battery_low flag and alert user.

### 6. fopen Mode Parameter (From ADS-B Experience)
**NEVER** add mode parameter to fopen command!

---

## 🎨 UI Theme & Colors

**VSCode Dark Theme**:
- Background: `#1e1e1e`
- Headers: `#569cd6`
- Values: `#4ec9b0`
- Borders: `#007acc`

**Temperature Color Coding**:
- **Blue** (#3498db): <10°C (cold)
- **Green** (#2ecc71): 10-20°C (mild)
- **Orange** (#f39c12): 20-30°C (warm)
- **Red** (#e74c3c): >30°C (hot)

**Humidity Color Coding**:
- **Yellow** (#f1c40f): <30% (dry)
- **Green** (#2ecc71): 30-60% (comfortable)
- **Blue** (#3498db): >60% (humid)

**Pressure Trend Indicators**:
- **↑** Rising (high pressure, good weather)
- **→** Stable
- **↓** Falling (low pressure, bad weather incoming)

---

## 🚀 How to Start Development

**Step 1: Research Weather Station Protocols**
```bash
# Study rtl_433 source code for protocol implementations
# https://github.com/merbanan/rtl_433/tree/master/src/devices
```

**Step 2: Create Weather Parser**
```bash
cd dev/SDR/claude-sdr-control
# Create src/claude_sdr/parsers/weatherstation.py
# Start with 1-2 protocols (Acurite, Fine Offset)
```

**Step 3: Create Database**
```python
# Create data/weather.db
import sqlite3
conn = sqlite3.connect('data/weather.db')
# CREATE TABLE weather_readings ...
```

**Step 4: Test Parser with Sample Data**
```python
# Create test_weather_parser.py
from src.claude_sdr/parsers.weatherstation import WeatherStationParser

parser = WeatherStationParser()
# Feed sample weather data
station = parser.parse_message(message_data)
print(f"Temp: {station.temperature}°C, Humidity: {station.humidity}%")
```

**Step 5: Integrate with Server**
```bash
# Add weather endpoints to sdr_web_server.py
# Add database queries for historical data
# Add WebSocket support
```

**Step 6: Create Dashboard**
```bash
# Copy dashboard.html to weather-dashboard.html
# Add Chart.js for graphs
# Design weather display panel
```

**Step 7: Test Live**
```bash
python sdr_web_server.py
# Visit http://localhost:5051/static/weather-dashboard.html
# Test with real weather station or sample data
```

---

## 📖 Documentation Links

**This App**:
- [TODO.md](TODO.md)
- [ROADMAP.md](ROADMAP.md)

**Project-Wide**:
- [../../README.md](../../README.md)
- [../../TODO.md](../../TODO.md)
- [../../research/portapack-serial-console.md](../../research/portapack-serial-console.md)

**External Resources**:
- [rtl_433](https://github.com/merbanan/rtl_433) - Reference weather station decoder
- [rtl_433 Protocol List](https://github.com/merbanan/rtl_433/tree/master/src/devices)
- [Weather Station Hacking](https://github.com/lucsmall/BetterWeatherStation)
- [PortaPack Weather Station Wiki](https://github.com/portapack-mayhem/mayhem-firmware/wiki/Weather-Station)

---

## 🏗️ Infrastructure Integration

**How This App Integrates with Infrastructure**:

Your app is part of a **unified multi-app dashboard**. The infrastructure provides:
- **Unified layout** - Navbar with app switcher tabs
- **WebSocket routing** - `/ws/weather` for real-time updates
- **API routing** - `/api/v1/weather/*` for REST endpoints
- **Theme** - Shared VSCode dark theme

**What Your App Provides**:
1. **Dashboard HTML** - `static/weatherstation-dashboard.html` (app-specific content only, NO navbar)
2. **REST API endpoints** - Implement `/api/v1/weather/*` endpoints
3. **WebSocket handler** - Implement `/ws/weather` WebSocket endpoint
4. **Parser module** - `src/claude_sdr/parsers/weather.py`

**Dashboard Structure**:
```
Unified Dashboard (infrastructure)
├── Navbar with app switcher tabs
├── App Container
│   └── YOUR APP LOADS HERE
│       (static/weatherstation-dashboard.html)
└── Footer
```

**Your dashboard should**:
- ❌ NOT include navbar (infrastructure provides it)
- ❌ NOT include theme toggle (infrastructure provides it)
- ✅ ONLY include app-specific content (weather cards, charts, history)
- ✅ Connect to `/ws/weather` (not `/ws`)
- ✅ Call `/api/v1/weather/*` (not `/api/*`)

**App Registry** (`static/app-registry.json`):
Your app is registered in the app registry with:
```json
{
  "id": "weatherstation",
  "name": "WeatherStation",
  "icon": "🌡️",
  "description": "Weather station receiver",
  "html": "weatherstation-dashboard.html",
  "api": "/api/v1/weather",
  "ws": "/ws/weather",
  "status": "development"
}
```

**Example Integration**:
```javascript
// In your dashboard HTML, connect to app-specific WebSocket:
const ws = new WebSocket('ws://localhost:5051/ws/weather');

// Call app-specific API:
fetch('/api/v1/weather/current')
    .then(response => response.json())
    .then(data => updateWeatherDisplay(data));
```

**See Also**: [../../infrastructure/SESSION-PROMPT.md](../../infrastructure/SESSION-PROMPT.md) for complete infrastructure documentation.

---

## 🤖 Your First Steps

1. **Read this entire document**
2. **Read [TODO.md](TODO.md) and [ROADMAP.md](ROADMAP.md)**
3. **Understand infrastructure** - Read [../../infrastructure/SESSION-PROMPT.md](../../infrastructure/SESSION-PROMPT.md)
4. **Study rtl_433 source code** - Protocol implementations
5. **Choose 2-3 protocols to support** (Acurite, Fine Offset, LaCrosse)
6. **Create weatherstation.py** - Build parser (`src/claude_sdr/parsers/weather.py`)
7. **Create weather.db** - Set up database
8. **Test parser** - Verify with sample data
9. **Integrate server** (WebSocket `/ws/weather`, API `/api/v1/weather/*`)
10. **Create dashboard** (`static/weatherstation-dashboard.html` - app content only, NO navbar)
11. **Register app** in `static/app-registry.json`
12. **Test end-to-end** - Verify with real weather station

---

**Created**: 2025-11-22
**For**: Claude Code sessions working on WeatherStation app
**Context**: ADS-B Phase 2.7 complete, infrastructure Phase 2 planning, WeatherStation Phase 1 to start
