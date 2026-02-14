# BTLE-RX App - Claude Code Session Prompt

**Purpose**: Complete context for starting a new Claude Code session to work on the BTLE-RX app.

**Last Updated**: 2025-11-22

---

## 🎯 Quick Context

You're working on the **BTLE-RX app** for the Claude SDR Control project. This app detects Bluetooth Low Energy devices via a PortaPack H2 SDR device.

**Current Status**: 🔴 Phase 0 (Not Started - Planning Phase)
**Your Mission**: Implement Phase 1 from [TODO.md](TODO.md) and [ROADMAP.md](ROADMAP.md)

---

## 📡 What is BTLE-RX?

**BTLE** (Bluetooth Low Energy) receiver for passive monitoring of BLE advertising packets:
- **Frequency**: 2.4 GHz (channels 37, 38, 39)
- **Device types**: Smartwatches, trackers, beacons, IoT devices
- **Data**: MAC address, device name, RSSI, manufacturer data, service UUIDs

---

## 📂 Critical File Locations

```
dev/SDR/claude-sdr-control/
├── static/btle-dashboard.html     (TO BE CREATED)
├── src/claude_sdr/
│   ├── controllers/portapack.py   (REUSE)
│   └── parsers/btle.py            (TO BE CREATED)
└── apps/btle-rx/
    ├── TODO.md
    ├── ROADMAP.md
    └── SESSION-PROMPT.md          (This file)
```

---

## 🔨 What Needs Building (Phase 1)

### 1. BLE Parser (`src/claude_sdr/parsers/btle.py`)
- Decode BLE advertising packets
- Extract MAC address, device name, RSSI
- Parse iBeacon/Eddystone data

### 2. Web Dashboard (`static/btle-dashboard.html`)
- Device list table
- RSSI graph
- Device filtering

### 3. Server Integration (`sdr_web_server.py`)
- `/api/btle/devices` endpoint
- WebSocket support

---

## ⚠️ CRITICAL WARNINGS

- BLE uses 2.4 GHz (same as Wi-Fi) - potential interference
- RSSI-based distance estimation is approximate
- MAC addresses can be randomized (privacy feature)

---

## 📖 Documentation Links

- [TODO.md](TODO.md)
- [ROADMAP.md](ROADMAP.md)
- [../../README.md](../../README.md)

**External**:
- [BLE Specification](https://www.bluetooth.com/specifications/specs/)
- [PortaPack BTLE-RX Wiki](https://github.com/portapack-mayhem/mayhem-firmware/wiki/BTLE-RX)

---

## 🏗️ Infrastructure Integration

**How This App Integrates with Infrastructure**:

Your app is part of a **unified multi-app dashboard**. Infrastructure provides unified layout, WebSocket routing (`/ws/btle`), API routing (`/api/v1/btle/*`), and shared theme.

**What Your App Provides**:
1. **Dashboard HTML** - `static/btle-rx-dashboard.html` (NO navbar, content only!)
2. **REST API endpoints** - `/api/v1/btle/*`
3. **WebSocket handler** - `/ws/btle`
4. **Parser module** - `src/claude_sdr/parsers/btle.py`

**See Also**: [../../infrastructure/SESSION-PROMPT.md](../../infrastructure/SESSION-PROMPT.md)

---

## 🤖 Your First Steps

1. Read this document, TODO.md, and ROADMAP.md
2. **Understand infrastructure** - Read [../../infrastructure/SESSION-PROMPT.md](../../infrastructure/SESSION-PROMPT.md)
3. Study BLE advertising packet format
4. Create btle.py parser
5. Create dashboard (`static/btle-rx-dashboard.html` - NO navbar!)
6. Integrate server - Add `/api/v1/btle/*` and `/ws/btle`
7. Register app in `static/app-registry.json`
8. Test end-to-end in unified dashboard

---

**Created**: 2025-11-22
**For**: Claude Code sessions working on BTLE-RX app
**Context**: Infrastructure Phase 2 planning, BTLE-RX Phase 1 to start
