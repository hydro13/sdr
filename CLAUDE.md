# CLAUDE.md - SDR Project

> **Current Version:** 1.0
> **Last Updated:** 2025-12-06

---

## Project Overview

**Claude SDR Control** is an AI-powered Software Defined Radio (SDR) control system with live aircraft tracking and web dashboard capabilities.

**Status**: PRODUCTION READY - Phase 2.7 Complete
**Hardware**: PortaPack H2 + HackRF One (1 MHz - 6 GHz SDR transceiver)

### Robin's 28-Year Dream Realized

- **1997**: Robin's first SDR
- **2025-11-22**: AI-controlled SDR with live aircraft tracking, flight path replay, and AR-ready interface!
- **Built in**: 2 sessions (~7.5 hours total)

---

## Quick Start

### Start the Web Dashboard

```bash
cd D:\AI-DEV\SDR\claude-sdr-control
python sdr_web_server.py
```

**Browser**: http://localhost:5051
**Remote**: http://MAIN:5051 (via Tailscale)

### Hardware Setup

1. Connect PortaPack H2 to PC (COM3 on Windows)
2. Ensure Mayhem firmware v2.3.1+ is installed
3. Start in Normal Mayhem UI (NOT HackRF mode)
4. Start ADS-B RX app on PortaPack

---

## Architecture

```
┌─────────────────────────────────────────────────────┐
│           User (Web Browser / AR Glasses)           │
│        http://localhost:5051 or MAIN:5051          │
└──────────────────┬──────────────────────────────────┘
                   ↓
┌─────────────────────────────────────────────────────┐
│     Web Dashboard (dashboard.html + ar-view.html)   │
│  - Live map (Leaflet.js)                           │
│  - Aircraft table                                   │
│  - Flight track replay with animation               │
└──────────────────┬──────────────────────────────────┘
                   ↓ (WebSocket + REST API)
┌─────────────────────────────────────────────────────┐
│       FastAPI Server (sdr_web_server.py)            │
│  - Port 5051                                        │
│  - WebSocket broadcasts (every 2 seconds)           │
└──────────────────┬──────────────────────────────────┘
                   ↓
┌─────────────────────────────────────────────────────┐
│        PortaPackController (Serial Console)         │
│  - File reading (fopen, fread, fsize)              │
│  - App management (applist, appstart)               │
│  - Serial communication (COM3, 115200 baud)         │
└──────────────────┬──────────────────────────────────┘
                   ↓
┌─────────────────────────────────────────────────────┐
│         PortaPack H2 + HackRF One                   │
│  - ADS-B RX app                                     │
│  - LOGS/ADSB.TXT file                              │
│  - 1 MHz - 6 GHz SDR transceiver                   │
└─────────────────────────────────────────────────────┘
```

---

## Directory Structure

```
D:\AI-DEV\SDR\
├── CLAUDE.md (this file)
├── INDEX.md                          - Project index
├── portapack-h2.md                   - Hardware docs
│
├── serial-gateway/                   - WebSocket Gateway (port 5052)
│   ├── README.md
│   ├── gateway_service.py
│   └── docs/API_REFERENCE.md
│
└── claude-sdr-control/               - Main project
    ├── README.md                     - Complete overview
    ├── TODO.md                       - Global tasks
    ├── WEB-SERVER-README.md          - Dashboard docs
    │
    ├── sdr_web_server.py             - FastAPI server (port 5051)
    ├── sdr_control.py                - CLI interface
    ├── static/
    │   ├── dashboard.html            - Main dashboard
    │   └── ar-view.html              - AR view
    │
    ├── src/claude_sdr/
    │   ├── controllers/
    │   │   ├── portapack.py          - Serial control
    │   │   └── unified.py            - Unified API
    │   └── parsers/
    │       └── adsb.py               - ADS-B parser
    │
    ├── infrastructure/               - Cross-app infrastructure
    │   └── TODO.md
    │
    ├── apps/                         - Per-app development
    │   ├── adsb/                     - Aircraft tracking (PRODUCTION)
    │   ├── aprs-rx/                  - APRS receive
    │   ├── aprs-tx/                  - APRS transmit
    │   ├── looking-glass/            - Spectrum analyzer
    │   ├── recon/                    - Signal reconnaissance
    │   ├── sonde/                    - Weather balloon tracking
    │   └── ... (12 apps total)
    │
    ├── research/                     - Research documents
    └── specs/                        - API specifications
```

---

## Key Documentation

| Document | Purpose |
|----------|---------|
| [INDEX.md](INDEX.md) | Project overview and navigation |
| [claude-sdr-control/README.md](claude-sdr-control/README.md) | Main project documentation |
| [claude-sdr-control/TODO.md](claude-sdr-control/TODO.md) | Global task list |
| [serial-gateway/README.md](serial-gateway/README.md) | WebSocket gateway docs |

---

## For Claude Code Sessions

### Starting a Session

1. **Read this file first** - Understand the project context
2. **Check TODO.md** - See what needs doing
3. **Check apps/<app>/SESSION-PROMPT.md** - For app-specific work

### Key Files to Know

- **sdr_web_server.py** - Main server (port 5051)
- **serial-gateway/gateway_service.py** - COM3 gateway (port 5052)
- **static/dashboard.html** - Web dashboard UI
- **src/claude_sdr/parsers/adsb.py** - ADS-B data parser

### Critical Rules

1. **ONLY the gateway may connect to COM3** - All apps use WebSocket API
2. **PortaPack must be in Normal mode** - NOT HackRF mode (blue screen)
3. **CRLF line endings** - Serial commands require `\r\n`
4. **Baudrate: 115200** - Auto-configured in library

---

## What's Working

### Phase 2.7 Complete (2025-11-22)

- Live ADS-B aircraft tracking with web dashboard
- Flight track replay with animation (1x/5x/10x speed)
- WebSocket broadcasts every 2 seconds
- REPLAY mode for instant playback from local cache
- LIVE mode for real-time serial monitoring
- AR-ready 3-screen interface
- Remote access via Tailscale

### Apps Ready for Development (12 total)

- **adsb** - Aircraft tracking (PRODUCTION)
- **aprs-rx/tx** - Amateur radio packet system
- **looking-glass** - Spectrum analyzer
- **recon** - Signal reconnaissance
- **sonde** - Weather balloon tracking
- **weatherstation** - 433/868/915 MHz receivers
- **btle-rx** - Bluetooth Low Energy
- **pocsag-tx** - Pager transmit
- **rds** - FM radio RDS decoder
- **siggen** - Signal generator
- **subghz** - Sub-GHz transceiver

---

## Performance Stats

- **Animation**: 60fps smooth (requestAnimationFrame)
- **WebSocket updates**: Every 2 seconds
- **REPLAY mode read**: ~400KB instant (local file)
- **LIVE mode read**: ~10KB in 5 seconds (serial bottleneck)
- **Download log**: 413KB in ~1m25s (~4.8 KB/sec)

---

## Related Projects

- **PortaPack Mayhem**: https://github.com/portapack-mayhem/mayhem-firmware
- **pyhackrf2**: https://pypi.org/project/pyhackrf2/
- **GNU Radio**: https://www.gnuradio.org/

---

## Project Owner

**Robin (RetryR)**

**Gitea**: http://main:3000/Mblock/SDR

---

> "What if controlling your SDR was as simple as having a conversation?"
>
> **We built it.**
