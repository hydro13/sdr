# APRS-TX App - Claude Code Session Prompt

**Purpose**: Complete context for starting a new Claude Code session to work on the APRS-TX app.

**Last Updated**: 2025-11-22

---

## 🎯 Quick Context

You're working on the **APRS-TX app** for the Claude SDR Control project. This app transmits APRS position beacons and messages via amateur radio using a PortaPack H2 SDR device.

**Current Status**: 🔴 Phase 0 (Not Started - Planning Phase)
**Your Mission**: Implement Phase 1 from [TODO.md](TODO.md) and [ROADMAP.md](ROADMAP.md)

---

## 📡 What is APRS-TX?

**APRS** transmitter for sending:
- GPS position beacons
- Text messages
- Weather data
- Telemetry

**⚠️ REQUIRES AMATEUR RADIO LICENSE!**

**Technical Details**:
- **Frequency**: 144.390 MHz (North America)
- **Protocol**: AX.25 packet radio
- **Power**: Verify legal limits for your license class

---

## 📂 Critical File Locations

```
dev/SDR/claude-sdr-control/
├── static/aprs-tx-dashboard.html  (TO BE CREATED)
├── src/claude_sdr/
│   ├── controllers/portapack.py   (REUSE)
│   └── encoders/aprs.py           (TO BE CREATED)
└── apps/aprs-tx/
    ├── TODO.md
    ├── ROADMAP.md
    └── SESSION-PROMPT.md          (This file)
```

---

## 🔨 What Needs Building (Phase 1)

### 1. APRS Encoder (`src/claude_sdr/encoders/aprs.py`)
- Encode position beacons
- Generate valid APRS packets
- Calculate checksums

### 2. Web Dashboard (`static/aprs-tx-dashboard.html`)
- Beacon configuration form
- Manual beacon button
- Beacon history log

### 3. Server Integration (`sdr_web_server.py`)
- `/api/aprs/beacon` endpoint
- Beacon configuration storage

---

## ⚠️ CRITICAL WARNINGS

### 1. Licensing
**YOU MUST HAVE AN AMATEUR RADIO LICENSE** to legally transmit on APRS frequencies!

### 2. Frequency Verification
Verify legal APRS frequency for your region before transmitting.

### 3. Power Limits
Ensure PortaPack transmission power complies with license limits.

---

## 📖 Documentation Links

- [TODO.md](TODO.md)
- [ROADMAP.md](ROADMAP.md)
- [../../README.md](../../README.md)

**External**:
- [APRS 101 Specification](http://www.aprs.org/doc/APRS101.PDF)
- [PortaPack APRS-TX Wiki](https://github.com/portapack-mayhem/mayhem-firmware/wiki/APRS-TX)

---

## 🏗️ Infrastructure Integration

**How This App Integrates with Infrastructure**:

Your app is part of a **unified multi-app dashboard**. The infrastructure provides:
- **Unified layout** - Navbar with app switcher tabs
- **WebSocket routing** - `/ws/aprs-tx` for real-time updates
- **API routing** - `/api/v1/aprs-tx/*` for REST endpoints
- **Theme** - Shared VSCode dark theme

**What Your App Provides**:
1. **Dashboard HTML** - `static/aprs-tx-dashboard.html` (app-specific content only, NO navbar)
2. **REST API endpoints** - Implement `/api/v1/aprs-tx/*` endpoints
3. **WebSocket handler** - Implement `/ws/aprs-tx` WebSocket endpoint (if needed)
4. **Encoder module** - `src/claude_sdr/encoders/aprs.py`

**Your dashboard should**:
- ❌ NOT include navbar (infrastructure provides it)
- ❌ NOT include theme toggle (infrastructure provides it)
- ✅ ONLY include app-specific content (beacon config, transmission controls)
- ✅ Connect to `/ws/aprs-tx` if needed
- ✅ Call `/api/v1/aprs-tx/*` (not `/api/*`)

**See Also**: [../../infrastructure/SESSION-PROMPT.md](../../infrastructure/SESSION-PROMPT.md) for complete infrastructure documentation.

---

## 🤖 Your First Steps

1. Read this document, TODO.md, and ROADMAP.md
2. **Understand infrastructure** - Read [../../infrastructure/SESSION-PROMPT.md](../../infrastructure/SESSION-PROMPT.md)
3. Verify amateur radio licensing requirements
4. Study APRS packet format
5. Create aprs.py encoder (`src/claude_sdr/encoders/aprs.py`)
6. Create dashboard (`static/aprs-tx-dashboard.html` - NO navbar!)
7. Integrate server - Add `/api/v1/aprs-tx/*` endpoints
8. Register app - Add to `static/app-registry.json`
9. Test transmission (on authorized frequencies only!)

---

**Created**: 2025-11-22
**For**: Claude Code sessions working on APRS-TX app
**Context**: Infrastructure Phase 2 planning, APRS-TX Phase 1 to start
