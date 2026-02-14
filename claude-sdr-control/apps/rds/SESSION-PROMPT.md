# RDS App - Claude Code Session Prompt

**Purpose**: This document provides complete context for starting a new Claude Code session to work on the RDS (Radio Data System) app.

**Last Updated**: 2025-11-22

---

## 🎯 Quick Context

You're working on the **RDS app** for the Claude SDR Control project. This app decodes digital information transmitted alongside FM radio broadcasts via a PortaPack H2 SDR device.

**Current Status**: 🔴 Phase 0 (Not Started - Planning Phase)
**Your Mission**: Implement Phase 1 from [TODO.md](TODO.md) and [ROADMAP.md](ROADMAP.md)

---

## 📡 What is RDS?

**RDS** (Radio Data System) is a digital communication protocol used by FM radio stations to transmit metadata alongside audio broadcasts.

**What RDS Provides**:
- **Station Name** - 8-character identifier (e.g., "BBC R 1", "NPR NEWS")
- **Song/Artist Info** - Up to 64 characters of scrolling text
- **Genre** - Program type (News, Rock, Classical, etc.)
- **Alternative Frequencies** - Other frequencies for the same station
- **Traffic Info** - Traffic announcement flags
- **Time** - Current date/time

**Why RDS is Useful**:
- Auto-tune car radios to correct frequency
- Display song/artist information
- Switch to traffic announcements automatically
- Maintain station during travel (AF switching)

**Technical Details**:
- **Frequency**: FM band (87.5-108 MHz) + 57 kHz subcarrier
- **Data rate**: 1187.5 baud
- **Encoding**: Differential BPSK (Binary Phase-Shift Keying)
- **Error correction**: Modified Hamming code (detects/corrects bit errors)
- **Data format**: 104-bit groups (4 blocks of 26 bits each)

---

## 📂 Critical File Locations

```
dev/SDR/claude-sdr-control/
├── sdr_web_server.py              (FastAPI server, port 5051)
├── static/
│   ├── dashboard.html             (ADS-B dashboard - USE AS TEMPLATE for layout)
│   └── rds-dashboard.html         (TO BE CREATED)
├── src/claude_sdr/
│   ├── controllers/
│   │   └── portapack.py           (Serial control - REUSE)
│   └── parsers/
│       ├── adsb.py                (Reference for parser structure)
│       └── rds.py                 (TO BE CREATED)
├── logs/
│   └── RDS.TXT                    (PortaPack RDS log - TO BE CAPTURED)
└── apps/rds/
    ├── TODO.md                    (This app's tasks)
    ├── ROADMAP.md                 (This app's mini-roadmap)
    └── SESSION-PROMPT.md          (This file)
```

---

## ✅ What Exists (REUSE THIS!)

**Working Infrastructure from ADS-B App**:
- ✅ PortaPack Serial Console API integration ([portapack.py](../../src/claude_sdr/controllers/portapack.py))
- ✅ FastAPI server with WebSocket support ([sdr_web_server.py](../../sdr_web_server.py))
- ✅ Web dashboard with live data display ([dashboard.html](../../static/dashboard.html))
- ✅ LIVE mode and REPLAY mode architecture
- ✅ REST API endpoints
- ✅ VSCode dark theme styling

**What You Can Copy**:
- Serial communication code (fopen, fread, fseek)
- Web dashboard structure (data table, live updates)
- WebSocket broadcast system
- File caching (REPLAY mode)

---

## 🔨 What Needs Building (Phase 1)

### 1. RDS Parser (`src/claude_sdr/parsers/rds.py`)

**Based on**: [adsb.py](../../src/claude_sdr/parsers/adsb.py) structure (for parser patterns, not protocol)

**Key RDS Concepts**:

**RDS Group Structure**:
```
Group (104 bits) = 4 Blocks (26 bits each)
Block A: PI (Program Identification) - 16 bits + checkword (10 bits)
Block B: Group Type + PTY + TA/MS + DI + segment address - 16 bits + checkword
Block C: Data (varies by group type) - 16 bits + checkword
Block D: Data (varies by group type) - 16 bits + checkword
```

**RDS Group Types** (most important):
- **Group 0A/0B**: PS (Program Service name) + AF (Alternative Frequencies)
  - PS transmitted in segments (2 chars per group, 4 groups = 8 chars total)
  - Example: "BBC R 1 " (note: 8 characters, space-padded)

- **Group 2A/2B**: RT (Radio Text)
  - RT transmitted in segments (4 chars per group, 16 groups = 64 chars max)
  - Example: "Now Playing: Bohemian Rhapsody - Queen"

- **Group 0A**: AF (Alternative Frequencies)
  - List of other frequencies for same station
  - Format: Method A (pairs) or Method B (frequency list)

- **Group 4A**: CT (Clock Time)
  - Current date and time

**PTY Codes** (Program Type):
```
0 = No program type
1 = News
2 = Current Affairs
3 = Information
4 = Sport
5 = Education
6 = Drama
7 = Culture
8 = Science
9 = Varied
10 = Pop Music
11 = Rock Music
12 = Easy Listening
13 = Light Classical
14 = Serious Classical
15 = Other Music
... (up to 31)
```

**Parser Requirements**:
- Extract PI (Program Identification) code
- Decode PS (station name) from Group 0A/0B
- Decode RT (radio text) from Group 2A/2B
- Extract PTY (program type code)
- Decode AF (alternative frequencies) from Group 0A
- Validate checkwords (error correction)
- Handle partial/incomplete data gracefully

**Dataclass Structure**:
```python
@dataclass
class RDSStation:
    pi_code: str           # 4-character hex (e.g., "C201")
    frequency: float       # MHz (e.g., 99.5)
    ps_name: str          # 8 characters max (e.g., "BBC R 1 ")
    radio_text: str       # 64 characters max
    pty_code: int         # 0-31
    pty_name: str         # Genre name
    ta_flag: bool         # Traffic Announcement flag
    tp_flag: bool         # Traffic Program flag
    ms_flag: bool         # Music/Speech flag
    alt_frequencies: list # Alternative frequencies in MHz
    timestamp: datetime
    signal_strength: int | None  # RSSI if available
```

**Parsing Challenges**:
1. **Segmented data**: PS and RT transmitted in pieces across multiple groups
2. **Error correction**: Implement checkword validation
3. **Data persistence**: PS/RT segments must be accumulated
4. **Bit errors**: Radio interference causes corrupted bits
5. **Partial reception**: May not receive all groups

### 2. Web Dashboard (`static/rds-dashboard.html`)

**Copy from**: [dashboard.html](../../static/dashboard.html)

**Modifications needed**:
- **Table columns**: Frequency, PI Code, Station (PS), Radio Text (RT), PTY, Signal
- **Layout**: Focus on text display (not map-centric like ADS-B)
- **Radio text display**: Scrolling text area (like old car radios)
- **PTY display**: Show genre name (not just code)
- **Alternative frequencies**: Clickable list to switch frequency
- **Live updates**: WebSocket updates every 1-2 seconds

**UI Sections**:
1. **Station Tuner**: Frequency input, tune button, signal meter
2. **RDS Display Panel**:
   - PS name (large, prominent)
   - Radio text (scrolling marquee style)
   - PTY (genre)
   - Traffic flags (TA/TP icons)
   - Alternative frequencies (dropdown)
3. **Station Scanner**: Auto-scan FM band, list detected RDS stations
4. **Station List Table**: All received stations with RDS data

### 3. Server Integration (`sdr_web_server.py`)

**Add endpoints**:
```python
@app.get("/api/rds/stations")
async def get_rds_stations():
    """Return all RDS stations detected"""
    # Return list of RDSStation objects

@app.get("/api/rds/station/{frequency}")
async def get_rds_station(frequency: float):
    """Return RDS data for specific frequency"""
    # Return RDSStation object for frequency

@app.post("/api/rds/tune")
async def tune_rds_station(frequency: float):
    """Tune PortaPack to frequency"""
    # Send tune command to PortaPack

@app.websocket("/ws/rds")
async def rds_websocket(websocket: WebSocket):
    """Broadcast RDS updates"""
    # Broadcast current RDS data every 1-2 seconds
```

**PortaPack commands** (check Serial Console API docs):
```python
# Start RDS app
controller.send_command("appstart rds")

# Tune to frequency (example - verify actual command)
controller.send_command(f"freq {frequency_hz}")

# Read RDS log
controller.send_command("fopen RDS/RDS.TXT")
log_data = controller.read_file()
```

---

## ⚠️ CRITICAL WARNINGS

### 1. RDS Data is Segmented
**WARNING**: PS and RT are NOT transmitted as complete strings!
- PS: Transmitted in 2-character segments across 4 groups (total: 8 chars)
- RT: Transmitted in 4-character segments across 16 groups (total: 64 chars)

**Implication**: Parser must accumulate segments and assemble complete strings.

**Example PS Transmission**:
```
Group 1: chars 0-1 "BB"
Group 2: chars 2-3 "C "
Group 3: chars 4-5 "R "
Group 4: chars 6-7 "1 "
Result: "BBC R 1 "
```

### 2. Checkword Validation
RDS uses modified Hamming code for error detection/correction. Implement checkword validation to discard corrupted data.

### 3. Regional Variations
RDS parameters vary by region:
- **Europe**: RDS standard
- **North America**: RBDS (Radio Broadcast Data System) - slightly different PTY codes
- **PI codes**: Vary by country

### 4. FM Frequency Ranges
- **Europe/Asia**: 87.5-108 MHz
- **Japan**: 76-95 MHz
- **North America**: 88-108 MHz (RBDS)

### 5. fopen Mode Parameter (From ADS-B Experience)
**NEVER** add mode parameter to fopen command!
```python
# ✅ CORRECT:
self.send_command(f"fopen RDS/RDS.TXT")

# ❌ WRONG:
self.send_command(f"fopen RDS/RDS.TXT r")
```

---

## 🎨 UI Theme & Colors

**VSCode Dark Theme** (maintain consistency):
- Background: `#1e1e1e`
- Headers: `#569cd6` (keyword blue)
- Values: `#4ec9b0` (turquoise)
- Borders: `#007acc` (accent blue)
- PS name: `#ffffff` (white, large font)
- Radio text: `#dcdcdc` (light gray, scrolling)
- PTY: `#ce9178` (string orange)
- Traffic flags: `#ff0000` (red for active TA)

**Station Tuner**:
- Frequency display: Large, digital-style font
- Signal meter: Gradient bar (green → yellow → red)
- Tune button: Blue accent color

---

## 🚀 How to Start Development

**Step 1: Create RDS Parser**
```bash
cd dev/SDR/claude-sdr-control
# Create src/claude_sdr/parsers/rds.py
```

**Step 2: Test with Sample RDS Data**
```python
# Create test_rds_parser.py
from src.claude_sdr.parsers.rds import RDSParser

parser = RDSParser()
# Feed RDS group data (check PortaPack log format)
station = parser.parse_group(group_data)
print(f"Station: {station.ps_name}, Text: {station.radio_text}")
```

**Step 3: Integrate with Server**
```bash
# Add RDS endpoints to sdr_web_server.py
# Add WebSocket support for RDS
```

**Step 4: Create Dashboard**
```bash
# Copy dashboard.html to rds-dashboard.html
# Modify for RDS-specific data display
```

**Step 5: Test Live**
```bash
python sdr_web_server.py
# Visit http://localhost:5051/static/rds-dashboard.html
# Tune to local FM station with RDS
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

**External Resources**:
- [RDS Standard (IEC 62106)](https://tech.ebu.ch/docs/techreview/trev_305-radiodata.pdf) - Official specification
- [RDS Wikipedia](https://en.wikipedia.org/wiki/Radio_Data_System) - Overview and examples
- [PTY Codes List](http://www.pira.cz/rds/show.asp?art=rds_pty) - Program type codes
- [RDS Spy](http://rdsspy.com/) - Reference RDS decoder software

---

## 🛠️ Development Guidelines

### When Building Phase 1

1. **Research RDS protocol first** - Understand group structure, segmentation
2. **Copy working code** - Start from ADS-B parser structure
3. **Adapt for RDS** - Modify for RDS-specific data format
4. **Handle segmentation** - Accumulate PS/RT segments correctly
5. **Validate checkwords** - Implement error detection
6. **Test incrementally** - Parser → Server → Dashboard
7. **Maintain theme** - Use VSCode dark colors
8. **Update docs** - Mark TODO items complete as you go

### Code Style

**Python**:
- Use type hints
- Docstrings for all functions
- Follow PEP 8
- Copy patterns from [adsb.py](../../src/claude_sdr/parsers/adsb.py)

**JavaScript**:
- Use `const`/`let` (not `var`)
- Comment complex logic (especially RDS decoding)
- Keep functions small
- Copy patterns from [dashboard.html](../../static/dashboard.html)

---

## 🎯 Success Criteria for Phase 1

After implementing Phase 1, these should work:

- ✅ RDS parser decodes groups correctly
- ✅ PS (station name) assembled from segments
- ✅ RT (radio text) assembled from segments
- ✅ PTY (program type) displayed with genre name
- ✅ PI code extracted correctly
- ✅ Alternative frequencies listed
- ✅ Live mode receives RDS data in real-time
- ✅ Replay mode works from cached log
- ✅ Dashboard shows RDS info prominently
- ✅ WebSocket updates smooth (<2 seconds)
- ✅ No bugs from ADS-B reintroduced

---

## 💡 Quick Tips

**RDS Group Type Detection**:
- Group type encoded in Block B, bits 12-15
- Group version (A/B) in bit 11
- Example: `0000` = Group 0A, `0001` = Group 0B

**PS Segment Assembly**:
- Segment address in Block B, bits 0-1
- 4 segments total (addresses 0-3)
- Each segment = 2 characters from Block D

**RT Segment Assembly**:
- Segment address in Block B, bits 0-3
- 16 segments max (addresses 0-15)
- Each segment = 4 characters from Blocks C+D (Group 2A) or 2 characters from Block D (Group 2B)

**Checkword Validation**:
- Each block has 10-bit checkword (syndrome pattern)
- Offset words: A, B, C, C' (Group 0-15), D (all groups)
- Syndrome = received checkword XOR calculated checkword
- If syndrome = 0, data valid; if syndrome matches offset pattern, apply offset

**Testing Without Hardware**:
- Create fake RDS.TXT with sample RDS groups
- Use REPLAY mode for development
- Test with real FM stations later

---

## 🏗️ Infrastructure Integration

**How This App Integrates with Infrastructure**:

Your app is part of a **unified multi-app dashboard**. The infrastructure provides:
- **Unified layout** - Navbar with app switcher tabs
- **WebSocket routing** - `/ws/rds` for real-time updates
- **API routing** - `/api/v1/rds/*` for REST endpoints
- **Theme** - Shared VSCode dark theme

**What Your App Provides**:
1. **Dashboard HTML** - `static/rds-dashboard.html` (app-specific content only, NO navbar)
2. **REST API endpoints** - Implement `/api/v1/rds/*` endpoints
3. **WebSocket handler** - Implement `/ws/rds` WebSocket endpoint
4. **Parser module** - `src/claude_sdr/parsers/rds.py`

**Dashboard Structure**:
```
Unified Dashboard (infrastructure)
├── Navbar with app switcher tabs
├── App Container
│   └── YOUR APP LOADS HERE
│       (static/rds-dashboard.html)
└── Footer
```

**Your dashboard should**:
- ❌ NOT include navbar (infrastructure provides it)
- ❌ NOT include theme toggle (infrastructure provides it)
- ✅ ONLY include app-specific content (station table, text display)
- ✅ Connect to `/ws/rds` (not `/ws`)
- ✅ Call `/api/v1/rds/*` (not `/api/*`)

**App Registry** (`static/app-registry.json`):
Your app is registered in the app registry with:
```json
{
  "id": "rds",
  "name": "RDS",
  "icon": "📻",
  "description": "FM radio RDS decoder",
  "html": "rds-dashboard.html",
  "api": "/api/v1/rds",
  "ws": "/ws/rds",
  "status": "development"
}
```

**Example Integration**:
```javascript
// In your dashboard HTML, connect to app-specific WebSocket:
const ws = new WebSocket('ws://localhost:5051/ws/rds');

// Call app-specific API:
fetch('/api/v1/rds/stations')
    .then(response => response.json())
    .then(data => updateStationTable(data));
```

**See Also**: [../../infrastructure/SESSION-PROMPT.md](../../infrastructure/SESSION-PROMPT.md) for complete infrastructure documentation.

---

## 🤖 Your First Steps

1. **Read this entire document** - Get full context
2. **Read [TODO.md](TODO.md)** - See what needs doing
3. **Read [ROADMAP.md](ROADMAP.md)** - Understand the plan
4. **Understand infrastructure** - Read [../../infrastructure/SESSION-PROMPT.md](../../infrastructure/SESSION-PROMPT.md)
5. **Study RDS specification** - [RDS Standard PDF](https://tech.ebu.ch/docs/techreview/trev_305-radiodata.pdf)
6. **Research RDS group structure** - Understand segmented data
7. **Study [adsb.py](../../src/claude_sdr/parsers/adsb.py)** - Understand working parser
8. **Create rds.py** - Build RDS parser (`src/claude_sdr/parsers/rds.py`)
9. **Implement segment assembly** - PS and RT accumulation
10. **Add checkword validation** - Error detection/correction
11. **Test parser** - Verify with sample RDS data
12. **Integrate server** (WebSocket `/ws/rds`, API `/api/v1/rds/*`)
13. **Create dashboard** (`static/rds-dashboard.html` - app content only, NO navbar)
14. **Register app** in `static/app-registry.json`
15. **Test end-to-end** - Verify full workflow with real FM station

---

## 🎉 Good Luck!

You have a **working ADS-B system** as a template for the architecture. Now adapt it for RDS! The main challenges are:
1. **Segmented data** - PS/RT transmitted in pieces
2. **Error correction** - Checkword validation
3. **Text-focused UI** - Different from position tracking

**Remember**:
- RDS is TEXT data, not POSITION data
- Segmentation is CRITICAL (PS/RT assembled from multiple groups)
- Checkword validation prevents corrupted data
- Test incrementally, maintain consistency with project theme

---

**Created**: 2025-11-22
**For**: Claude Code sessions working on RDS app
**Context**: ADS-B Phase 2.7 complete, infrastructure Phase 2 planning, RDS Phase 1 to start
