# POCSAG-TX App - Claude Code Session Prompt

**Purpose**: Complete context for starting a new Claude Code session to work on the POCSAG-TX (Pager Transmit) app.

**Last Updated**: 2025-11-22

---

## 🎯 Quick Context

You're working on the **POCSAG-TX app** for the Claude SDR Control project. This app sends messages to pagers via a PortaPack H2 SDR device.

**Current Status**: 🔴 Phase 0 (Not Started - Planning Phase)
**Your Mission**: Implement Phase 1 from [TODO.md](TODO.md) and [ROADMAP.md](ROADMAP.md)

---

## 📡 What is POCSAG?

**POCSAG** is a pager protocol used for one-way messaging to pagers (beepers). Still in use for:
- Hospital staff paging
- Fire/rescue emergency alerts
- Industrial notifications
- Amateur radio EmComm

**Key Technical Details**:
- **Frequencies**: Varies (137-470 MHz)
- **Baud rates**: 512, 1200, 2400
- **RIC**: 21-bit Receiver Identity Code (address)
- **Function codes**: 0 (Numeric), 1 (Tone only), 3 (Alphanumeric)

---

## 📂 Critical File Locations

```
dev/SDR/claude-sdr-control/
├── sdr_web_server.py              (FastAPI server, port 5051)
├── static/
│   └── pocsag-dashboard.html      (TO BE CREATED)
├── src/claude_sdr/
│   ├── controllers/
│   │   └── portapack.py           (Serial control - REUSE)
│   └── encoders/
│       └── pocsag.py              (TO BE CREATED)
└── apps/pocsag-tx/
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

### 1. POCSAG Encoder (`src/claude_sdr/encoders/pocsag.py`)

**Message encoding**:
- Alphanumeric messages (function 3)
- Numeric messages (function 0)
- Tone only (function 1)
- RIC address encoding
- Checksum calculation

### 2. Web Dashboard (`static/pocsag-dashboard.html`)

**Interface**:
- Message composer (textarea)
- RIC address input
- Function code selector
- Frequency selector
- Baud rate selector
- Send button
- Transmission history

### 3. Server Integration (`sdr_web_server.py`)

**Add endpoints**:
```python
@app.post("/api/pocsag/send")
async def send_pocsag_message(message: dict):
    # Send message via PortaPack

@app.get("/api/pocsag/history")
async def get_pocsag_history():
    # Return sent messages
```

**PortaPack commands**:
```python
# Start POCSAG-TX app
controller.send_command("appstart pocsag_tx")

# Configure message
# (Check PortaPack Serial Console API docs)
```

---

## ⚠️ CRITICAL WARNINGS

### 1. Transmission Legality
**WARNING**: Transmitting on pager frequencies may be illegal without proper licensing! Only transmit on authorized frequencies (amateur radio bands or licensed frequencies).

### 2. Serial Console Commands
Check PortaPack Serial Console API docs for correct commands for POCSAG-TX app configuration.

---

## 🎨 UI Theme & Colors

**VSCode Dark Theme**:
- Background: `#1e1e1e`
- Headers: `#569cd6`
- Values: `#4ec9b0`
- Borders: `#007acc`

---

## 📖 Documentation Links

**This App**:
- [TODO.md](TODO.md)
- [ROADMAP.md](ROADMAP.md)

**Project-Wide**:
- [../../README.md](../../README.md)
- [../../TODO.md](../../TODO.md)
- [../../research/portapack-serial-console.md](../../research/portapack-serial-console.md)

**External**:
- [POCSAG Wikipedia](https://en.wikipedia.org/wiki/POCSAG)
- [PortaPack POCSAG-TX Wiki](https://github.com/portapack-mayhem/mayhem-firmware/wiki/POCSAG)

---

## 🏗️ Infrastructure Integration

**How This App Integrates with Infrastructure**:

Your app is part of a **unified multi-app dashboard**. The infrastructure provides:
- **Unified layout** - Navbar with app switcher tabs
- **WebSocket routing** - `/ws/pocsag` for real-time updates
- **API routing** - `/api/v1/pocsag/*` for REST endpoints
- **Theme** - Shared VSCode dark theme

**What Your App Provides**:
1. **Dashboard HTML** - `static/pocsag-tx-dashboard.html` (app-specific content only, NO navbar)
2. **REST API endpoints** - Implement `/api/v1/pocsag/*` endpoints
3. **WebSocket handler** - Implement `/ws/pocsag` WebSocket endpoint
4. **Encoder module** - `src/claude_sdr/encoders/pocsag.py`

**Dashboard Structure**:
```
Unified Dashboard (infrastructure)
├── Navbar with app switcher tabs
├── App Container
│   └── YOUR APP LOADS HERE
│       (static/pocsag-tx-dashboard.html)
└── Footer
```

**Your dashboard should**:
- ❌ NOT include navbar (infrastructure provides it)
- ❌ NOT include theme toggle (infrastructure provides it)
- ✅ ONLY include app-specific content (message form, history table, status)
- ✅ Connect to `/ws/pocsag` (not `/ws`)
- ✅ Call `/api/v1/pocsag/*` (not `/api/pocsag/*`)

**App Registry** (`static/app-registry.json`):
Your app is registered in the app registry with:
```json
{
  "id": "pocsag-tx",
  "name": "POCSAG-TX",
  "icon": "📟",
  "description": "Pager transmission",
  "html": "pocsag-tx-dashboard.html",
  "api": "/api/v1/pocsag",
  "ws": "/ws/pocsag",
  "status": "development"
}
```

**Example Integration**:
```javascript
// In your dashboard HTML, connect to app-specific WebSocket:
const ws = new WebSocket('ws://localhost:5051/ws/pocsag');

// Call app-specific API:
fetch('/api/v1/pocsag/send', {
    method: 'POST',
    body: JSON.stringify({address: 123456, message: 'Test'})
})
    .then(response => response.json())
    .then(data => console.log('Sent:', data));
```

**See Also**: [../../infrastructure/SESSION-PROMPT.md](../../infrastructure/SESSION-PROMPT.md) for complete infrastructure documentation.

---

## 🤖 Your First Steps

1. **Read this entire document**
2. **Read [TODO.md](TODO.md) and [ROADMAP.md](ROADMAP.md)**
3. **Research POCSAG protocol**
4. **Understand infrastructure** - Read [../../infrastructure/SESSION-PROMPT.md](../../infrastructure/SESSION-PROMPT.md)
5. **Check PortaPack Serial Console API** for POCSAG-TX commands
6. **Create pocsag.py encoder** (`src/claude_sdr/encoders/pocsag.py`)
7. **Create dashboard** (`static/pocsag-tx-dashboard.html` - app content only, NO navbar)
8. **Integrate with server** (WebSocket `/ws/pocsag`, API `/api/v1/pocsag/*`)
9. **Register app** in `static/app-registry.json`
10. **Test transmission** (on legal frequencies only!)

---

**Created**: 2025-11-22
**For**: Claude Code sessions working on POCSAG-TX app
**Context**: ADS-B Phase 2.7 complete, infrastructure Phase 2 planning, POCSAG-TX Phase 1 to start
