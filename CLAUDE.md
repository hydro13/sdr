# CLAUDE.md - SDR Project

> **Current Version:** 1.1
> **Last Updated:** 2026-02-16

---

## Project Overview

**Claude SDR Control** is an AI-powered Software Defined Radio (SDR) control system with live aircraft tracking and web dashboard capabilities.

**Status**: Open-source release - core infrastructure + serial gateway
**Hardware**: PortaPack H2 + HackRF One (1 MHz - 6 GHz SDR transceiver)

### Robin's 28-Year Dream Realized

- **1997**: Robin's first SDR
- **2025-11-22**: AI-controlled SDR with live aircraft tracking, flight path replay, and AR-ready interface!
- **Built in**: 2 sessions (~7.5 hours total)

---

## Quick Start

### Start the Serial Gateway

```bash
cd serial-gateway/
python gateway_service.py
```

The gateway connects to the PortaPack H2 and provides WebSocket access on `ws://localhost:5052/portapack`.

### Hardware Setup

1. Connect PortaPack H2 to PC via USB
   - **macOS/Linux**: Device appears as `/dev/ttyACM0` or `/dev/tty.usbserial-*`
   - **Windows**: Device appears as `COM3` (or similar)
2. Ensure Mayhem firmware v2.3.1+ is installed
3. Start in Normal Mayhem UI (NOT HackRF mode)
4. Start ADS-B RX app on PortaPack

---

## Architecture

```
┌─────────────────────────────────────────────────────┐
│              Client Applications                     │
│        (Python, JavaScript, any language)            │
└──────────────────┬──────────────────────────────────┘
                   ↓ WebSocket (port 5052)
┌─────────────────────────────────────────────────────┐
│       Serial Gateway (gateway_service.py)           │
│  - Exclusive serial port access                     │
│  - Multi-client WebSocket server                    │
│  - Command queue & serialization                    │
└──────────────────┬──────────────────────────────────┘
                   ↓ Serial (115200 baud)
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
sdr/
├── CLAUDE.md (this file)
├── INDEX.md                          - Project index
├── README.md                         - Public overview
├── portapack-h2.md                   - Hardware docs
├── requirements.txt                  - Python dependencies
├── config.example.env                - Environment config template
│
├── serial-gateway/                   - WebSocket Gateway (port 5052)
│   ├── README.md
│   ├── gateway_service.py
│   └── docs/API_REFERENCE.md
│
└── claude-sdr-control/               - Main project
    ├── live_aircraft_tracking.py     - Live ADS-B tracking
    ├── check_adsb_filesize.py        - ADS-B file checker
    ├── debug_portapack.py            - Debug utility
    ├── examples/basic_usage.py       - Usage example
    │
    ├── infrastructure/               - Cross-app infrastructure docs
    │   ├── TODO.md
    │   └── ROADMAP.md
    │
    └── apps/                         - Per-app development
        ├── adsb/                     - Aircraft tracking (PRODUCTION)
        ├── aprs-rx/                  - APRS receive
        ├── aprs-tx/                  - APRS transmit
        ├── looking-glass/            - Spectrum analyzer
        ├── recon/                    - Signal reconnaissance
        ├── sonde/                    - Weather balloon tracking
        └── ... (12 apps total)
```

---

## Key Documentation

| Document | Purpose |
|----------|---------|
| [INDEX.md](INDEX.md) | Project overview and navigation |
| [serial-gateway/README.md](serial-gateway/README.md) | WebSocket gateway docs |
| [serial-gateway/docs/API_REFERENCE.md](serial-gateway/docs/API_REFERENCE.md) | Gateway API reference |

---

## For Claude Code Sessions

### Starting a Session

1. **Read this file first** - Understand the project context
2. **Check infrastructure/TODO.md** - See what needs doing
3. **Check apps/<app>/TODO.md** - For app-specific tasks

### Key Files to Know

- **serial-gateway/gateway_service.py** - Serial port gateway (port 5052)
- **claude-sdr-control/live_aircraft_tracking.py** - Live ADS-B tracking
- **claude-sdr-control/examples/basic_usage.py** - Usage examples

### Critical Rules

1. **ONLY the gateway may connect to the serial port** - All apps use WebSocket API
2. **PortaPack must be in Normal mode** - NOT HackRF mode (blue screen)
3. **CRLF line endings** - Serial commands require `\r\n`
4. **Baudrate: 115200** - Auto-configured in library

---

## What's Working

### Serial Gateway (Production)

- Exclusive serial port access with multi-client WebSocket support
- Command queue with thread-safe serialization
- Fast button commands (~0.4s, 18x faster than direct serial)
- App switching (~10.6s consistent)
- Auto-reconnect on serial errors

### ADS-B Aircraft Tracking (Production)

- Live aircraft tracking with position data
- Flight track replay with animation (1x/5x/10x speed)
- WebSocket broadcasts every 2 seconds
- REPLAY mode for instant playback from local cache
- LIVE mode for real-time serial monitoring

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

- **Button commands**: ~0.4s (fast timeout)
- **App switching**: ~10.6s (consistent)
- **Exit to menu**: ~2.5s (ADS-B), ~6.3s (APRS)
- **WebSocket updates**: Every 2 seconds
- **REPLAY mode read**: ~400KB instant (local file)
- **LIVE mode read**: ~10KB in 5 seconds (serial bottleneck)

---

## Related Projects

- **PortaPack Mayhem**: https://github.com/portapack-mayhem/mayhem-firmware
- **pyhackrf2**: https://pypi.org/project/pyhackrf2/
- **GNU Radio**: https://www.gnuradio.org/

---

## Project Owner

**Robin (RetryR)**

---

> "What if controlling your SDR was as simple as having a conversation?"
>
> **We built it.**
