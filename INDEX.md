# SDR Documentation Index

**Last Updated**: 2026-02-16

## Overview

This repository contains documentation and code for Software Defined Radio (SDR) equipment, projects, and integrations.

---

## Hardware Documentation

### [PortaPack H2](portapack-h2.md)
- **Device**: PortaPack H2 for HackRF One
- **Type**: Handheld SDR transceiver (1 MHz - 6 GHz)
- **Key Features**:
  - Standalone operation (no PC required)
  - OR PC control via HackRF Mode
  - Touchscreen interface
  - Multiple apps (spectrum analyzer, transmitter, receiver, etc.)
- **PC Control**: YES - via Serial Console API (Mayhem firmware)
- **Status**: Documented + In Production Use

---

## Infrastructure

### [PortaPack H2 Serial Gateway](serial-gateway/)
**WebSocket Gateway for PortaPack H2 Serial Communication**

- **Purpose**: Single WebSocket service that owns exclusive serial port access
- **Why**: Multiple apps can't share the serial port - gateway provides concurrent access
- **Status**: **PRODUCTION READY**
- **Port**: WebSocket server on `ws://localhost:5052/portapack`

**CRITICAL REQUIREMENT**:
- **ONLY the gateway may connect to the serial port** - All other apps MUST use WebSocket API
- **NO direct serial access** - Apps connecting directly will cause conflicts

**Quick Links**:
- [Gateway README](serial-gateway/README.md) - Overview and quick start
- [API Reference](serial-gateway/docs/API_REFERENCE.md) - Complete API documentation
- [Getting Started](serial-gateway/docs/GETTING_STARTED.md) - Setup tutorial
- [Examples](serial-gateway/examples/) - Python code examples

**What It Does**:
- **Exclusive serial port access** - Single process owns serial port (no conflicts)
- **WebSocket API** - JSON-based commands (start_app, raw_command, get_ui_state)
- **Fast button commands** - 0.1s timeout for button/keyboard/touch (18x faster)
- **Auto-reconnect** - Handles serial errors gracefully
- **Thread-safe** - asyncio.Lock protects serial communication
- **App-specific exit sequences** - Documented exit paths for ADS-B, APRS, etc.

**Performance**:
```
Button commands: ~0.4s (fast timeout)
App switching: ~10.6s (consistent)
Exit to menu: ~2.5s (ADS-B), ~6.3s (APRS)
No delays: Smart timeout handling
```

**Usage Example**:
```python
import asyncio, websockets, json

async def main():
    uri = "ws://localhost:5052/portapack"
    async with websockets.connect(uri) as ws:
        # Start ADS-B app
        await ws.send(json.dumps({
            "action": "start_app",
            "app_name": "adsbrx"
        }))
        response = json.loads(await ws.recv())
        print(response)

asyncio.run(main())
```

---

## AI Integration Projects

### [Claude SDR Control](claude-sdr-control/)
**AI-Powered Live Aircraft Tracking & SDR Dashboard**

- **Goal**: Control SDR equipment using natural language via Claude Code
- **Status**: **Core infrastructure available** - ADS-B tracking proven in production
- **Phase**: Phase 2.7 Complete (Live tracking + Flight replay + Web dashboard)

**What's Working (proven in 2025-11-22 sessions)**:
- Live ADS-B Aircraft Tracking - Real-time aircraft positions via PortaPack H2
- Flight Track Replay - Animated playback with speed control (1x/5x/10x)
- WebSocket Updates - Real-time data broadcasts every 2 seconds
- REPLAY mode for instant playback from local cache
- LIVE mode for real-time serial monitoring

**Key Files**:
- [live_aircraft_tracking.py](claude-sdr-control/live_aircraft_tracking.py) - Live ADS-B tracking
- [examples/basic_usage.py](claude-sdr-control/examples/basic_usage.py) - Usage examples
- [infrastructure/TODO.md](claude-sdr-control/infrastructure/TODO.md) - Infrastructure tasks
- [infrastructure/ROADMAP.md](claude-sdr-control/infrastructure/ROADMAP.md) - Infrastructure roadmap

---

## Project Status Summary

| Project | Status | Last Update |
| ------- | ------ | ----------- |
| **PortaPack H2 Docs** | Complete | 2025-11-21 |
| **Serial Gateway** | **Production** | 2025-11-22 |
| **ADS-B Tracking** | **Production** | 2025-11-22 |
| **Other Apps (11)** | Planning | 2025-11-22 |

**Achievements**:
- Robin's 28-year dream realized (1997 first SDR -> 2025 AI-controlled SDR)
- Built in 2 sessions (2025-11-21 22:46 -> 2025-11-22 02:25)
- 6 major bugs fixed and documented
- Performance: 60fps animation, 2-sec updates, instant REPLAY mode

---

## Additional Resources

### External Links

**PortaPack & HackRF**:
- [PortaPack Mayhem Firmware](https://github.com/portapack-mayhem/mayhem-firmware)
- [HackRF One Official Site](https://greatscottgadgets.com/hackrf/)
- [PortaPack Serial Console Wiki](https://github.com/portapack-mayhem/mayhem-firmware/wiki/USB-Serial-Console)

**SDR Software**:
- [SDR# (SDR Sharp)](https://airspy.com/download/)
- [SDR Console](https://www.sdr-radio.com/console)
- [GNU Radio](https://www.gnuradio.org/)
- [CubicSDR](https://cubicsdr.com/)

**Python SDR Libraries**:
- [pyhackrf2 (PyPI)](https://pypi.org/project/pyhackrf2/)
- [python-hackrf (PyPI)](https://pypi.org/project/python-hackrf/)
- [PySDR Guide](https://pysdr.org/)

---

## Directory Structure

```
sdr/
├── INDEX.md (this file)
├── CLAUDE.md                             - Claude Code session guide
├── README.md                             - Public project overview
├── portapack-h2.md                       - Hardware documentation
├── requirements.txt                      - Python dependencies
├── config.example.env                    - Environment config template
│
├── serial-gateway/                       - WebSocket Gateway (REQUIRED)
│   ├── README.md                         - Gateway overview and quick start
│   ├── gateway_service.py                - WebSocket gateway service (port 5052)
│   ├── docs/
│   │   ├── API_REFERENCE.md              - Complete API documentation
│   │   └── GETTING_STARTED.md            - Setup tutorial
│   └── examples/                         - Python code examples
│
└── claude-sdr-control/                   - Main SDR control project
    ├── live_aircraft_tracking.py         - Live ADS-B tracking
    ├── examples/basic_usage.py           - Usage example
    │
    ├── infrastructure/                   - Cross-app infrastructure
    │   ├── TODO.md                       - Infrastructure tasks
    │   ├── ROADMAP.md                    - Infrastructure roadmap
    │   ├── APP-DATA-ANALYSIS.md          - App data analysis
    │   └── APP-DATA-MIGRATION.md         - Data migration guide
    │
    └── apps/                             - Per-app development structure
        ├── adsb/                         - Aircraft tracking (Phase 2.7 Complete)
        ├── aprs-rx/                      - APRS receive (Planning)
        ├── aprs-tx/                      - APRS transmit (Planning)
        ├── btle-rx/                      - Bluetooth Low Energy receive (Planning)
        ├── pocsag-tx/                    - POCSAG pager transmit (Planning)
        ├── rds/                          - FM RDS decoder (Planning)
        ├── sonde/                        - Weather balloon tracking (Planning)
        ├── weatherstation/               - Weather station receiver (Planning)
        ├── siggen/                       - Signal generator (Planning)
        ├── looking-glass/                - Spectrum analyzer (Planning)
        ├── recon/                        - Signal reconnaissance (Planning)
        └── subghz/                       - Sub-GHz transceiver (Planning)
            Each app contains:
            ├── TODO.md                   - App-specific tasks
            └── ROADMAP.md               - App mini-roadmap
```

**Apps Documented** (12 total):
- **adsb** - ADS-B aircraft tracking (Phase 2.7 Complete - PRODUCTION)
- **aprs-rx** - APRS receive (Amateur Packet Reporting System)
- **aprs-tx** - APRS transmit
- **btle-rx** - Bluetooth Low Energy receive (beacons, IoT devices)
- **pocsag-tx** - POCSAG pager transmit
- **rds** - FM radio RDS decoder (station name, song info)
- **sonde** - Weather balloon tracking (radiosondes)
- **weatherstation** - Weather station receiver (433/868/915 MHz)
- **siggen** - Signal generator (test signals, CW, tones)
- **looking-glass** - Spectrum analyzer (waterfall display)
- **recon** - Signal reconnaissance (frequency scanner)
- **subghz** - Sub-GHz transceiver (remote controls, IoT)

---

## Future Projects

### Ideas for Future SDR Integration

**Satellite Tracking**:
- Auto-tune for ISS passes
- Doppler shift compensation
- Automatic recording of satellite telemetry

**Spectrum Monitoring**:
- Automated spectrum surveillance
- Anomaly detection
- Usage pattern analysis

**Emergency Services**:
- Monitor emergency frequencies
- Automatic transcription (Whisper AI)
- Alert system for keywords

**IoT Device Analysis**:
- Identify wireless devices
- Protocol analysis
- Security assessment

**Ham Radio Automation**:
- Automatic logging
- Contest operations
- Digital mode decoding

---

**Maintained by**: Robin (RetryR)
**Last Review**: 2026-02-16
