# SDR Documentation Index

**Last Updated**: 2025-11-22

## Overview

This directory contains documentation for Software Defined Radio (SDR) equipment, projects, and integrations.

---

## 📡 Hardware Documentation

### [PortaPack H2](portapack-h2.md)
- **Device**: PortaPack H2 for HackRF One
- **Type**: Handheld SDR transceiver (1 MHz - 6 GHz)
- **Key Features**:
  - Standalone operation (no PC required)
  - OR PC control via HackRF Mode
  - Touchscreen interface
  - Multiple apps (spectrum analyzer, transmitter, receiver, etc.)
- **PC Control**: ✅ YES - via Serial Console API (Mayhem firmware)
- **Status**: ✅ Documented + In Production Use

---

## 🔌 Infrastructure

### [PortaPack H2 Serial Gateway](serial-gateway/)
**WebSocket Gateway for PortaPack H2 Serial Communication**

- **Purpose**: Single WebSocket service that owns exclusive COM3 serial access
- **Why**: Multiple apps can't share COM3 - gateway provides concurrent access
- **Status**: 🟢 **PRODUCTION READY - REQUIRED FOR ALL COM3 COMMUNICATION**
- **Port**: WebSocket server on `ws://localhost:5052/portapack`

**🚨 CRITICAL REQUIREMENT**:
- **ONLY the gateway may connect to COM3** - All other apps MUST use WebSocket API
- **NO direct serial access** - Apps connecting directly to COM3 will cause conflicts

**Quick Links**:
- [Gateway README](serial-gateway/README.md) - Overview and quick start
- [API Reference](serial-gateway/docs/API_REFERENCE.md) - Complete API documentation
- [Examples](serial-gateway/examples/) - Python code examples

**What It Does**:
- ✅ **Exclusive COM3 access** - Single process owns serial port (no conflicts)
- ✅ **WebSocket API** - JSON-based commands (start_app, raw_command, get_ui_state)
- ✅ **Fast button commands** - 0.1s timeout for button/keyboard/touch (18× faster)
- ✅ **Auto-reconnect** - Handles serial errors gracefully
- ✅ **Thread-safe** - asyncio.Lock protects serial communication
- ✅ **App-specific exit sequences** - Documented exit paths for ADS-B, APRS, etc.

**Performance**:
```
✅ Button commands: ~0.4s (fast timeout)
✅ App switching: ~10.6s (consistent)
✅ Exit to menu: ~2.5s (ADS-B), ~6.3s (APRS)
✅ No delays: Smart timeout handling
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

## 🤖 AI Integration Projects

### [Claude SDR Control](claude-sdr-control/)
**AI-Powered Live Aircraft Tracking & SDR Dashboard**

- **Goal**: Control SDR equipment using natural language via Claude Code
- **Status**: 🟢 **PRODUCTION READY - ALL CORE FEATURES WORKING**
- **Phase**: Phase 2.7 Complete (Live tracking + Flight replay + Web dashboard)
- **Priority**: MAINTENANCE

**Quick Links**:
- [Project README](claude-sdr-control/README.md) - Complete overview
- [Web Server README](claude-sdr-control/WEB-SERVER-README.md) - Dashboard documentation
- [Handoff Guide](claude-sdr-control/overdracht02.md) - Complete system status (Gen 9→10)
- [Roadmap](claude-sdr-control/planning/roadmap.md) - Original implementation timeline
- [Python API Design](claude-sdr-control/specs/python-api-design.md) - Technical specs

**What's Working Now (2025-11-22)**:
- ✅ **Live ADS-B Aircraft Tracking** - Real-time aircraft positions via PortaPack H2
- ✅ **Flight Track Replay** - Animated playback with speed control (1x/5x/10x)
- ✅ **Web Dashboard** - FastAPI server on port 5051 with live map (Leaflet.js)
- ✅ **AR-Ready Interface** - 3-screen view optimized for AR glasses
- ✅ **Remote Access** - Tailscale integration for remote monitoring
- ✅ **Serial File Reading** - Read PortaPack files via serial console
- ✅ **WebSocket Updates** - Real-time data broadcasts every 2 seconds

**Current Use Cases**:
```
✅ Live aircraft tracking with rotating markers on map
✅ Flight track replay with turquoise trails
✅ Download ADS-B log from PortaPack (413KB in 1m25s)
✅ REPLAY mode for instant playback from local cache
✅ LIVE mode for real-time serial monitoring
✅ Multi-aircraft simultaneous replay
```

**Research Documents**:
- [PortaPack Serial Console API](claude-sdr-control/research/portapack-serial-console.md)
- [HackRF Python Libraries](claude-sdr-control/research/hackrf-python-libraries.md)
- [GNU Radio Python API](claude-sdr-control/research/gnu-radio-api.md)
- [Windows SDR Software APIs](claude-sdr-control/research/windows-sdr-software.md)
- [Existing AI + SDR Projects](claude-sdr-control/research/ai-sdr-examples.md)

---

## 🎯 Project Status Summary

| Project | Status | Phase | Last Update | Next Steps |
|---------|--------|-------|-------------|------------|
| **PortaPack H2 Docs** | ✅ Complete | - | 2025-11-21 | Keep updated |
| **Claude SDR Control** | ✅ **Production** | **Phase 2.7** | **2025-11-22** | Enhancements (auto-zoom, timeline scrubber) |

**Achievements**:
- 🎉 **Robin's 28-year dream realized** (1997 first SDR → 2025 AI-controlled SDR)
- ⚡ Built in 2 sessions (2025-11-21 22:46 → 2025-11-22 02:25)
- 🐛 6 major bugs fixed and documented
- 📊 Performance: 60fps animation, 2-sec updates, instant REPLAY mode
- 🚀 Latest commit: `da2ebad` - "Track replay animation FIXED"

---

## 📚 Additional Resources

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

**AI + SDR Projects**:
- [AIR-T (Deepwave Digital)](https://www.crowdsupply.com/deepwave-digital/air-t)
- [DeepSig](https://www.deepsig.ai/)
- [Remote SDR (F1ATB)](https://github.com/F1ATB/Remote-SDR)

---

## 🗂️ Directory Structure

```
dev/SDR/
├── INDEX.md (this file)
├── portapack-h2.md
│
├── serial-gateway/                       - 🔌 PortaPack H2 WebSocket Gateway (REQUIRED)
│   ├── README.md                         - Gateway overview and quick start
│   ├── gateway_service.py                - WebSocket gateway service (port 5052)
│   │
│   ├── docs/
│   │   └── API_REFERENCE.md              - Complete API documentation
│   │
│   └── examples/
│       ├── complete_workflow.py          - ADS-B → APRS → ADS-B workflow
│       └── rapid_app_switching.py        - Rapid app switching test
│
└── claude-sdr-control/
    ├── README.md                          - Project overview
    ├── TODO.md                            - 🆕 Global TODO list
    ├── WEB-SERVER-README.md              - Web dashboard docs
    ├── overdracht02.md                   - Complete handoff (Gen 9→10)
    │
    ├── sdr_web_server.py                 - FastAPI server (port 5051)
    ├── sdr_control.py                    - CLI interface
    ├── static/
    │   ├── dashboard.html                - Main dashboard (673 lines)
    │   └── ar-view.html                  - 3-screen AR container
    │
    ├── src/claude_sdr/
    │   ├── controllers/
    │   │   ├── portapack.py              - Serial control (13KB)
    │   │   └── unified.py                - Unified API (7.5KB)
    │   └── parsers/
    │       └── adsb.py                   - ADS-B parser (9.8KB)
    │
    ├── infrastructure/                   - 🏗️ Cross-app infrastructure (Web server, unified dashboard, API)
    │   ├── TODO.md                       - Infrastructure tasks
    │   ├── ROADMAP.md                    - Infrastructure roadmap
    │   └── SESSION-PROMPT.md             - Infrastructure session prompt
    │
    ├── apps/                             - 🆕 Per-app development structure
    │   ├── adsb/                         - ✅ ADS-B aircraft tracking (Phase 2.7 Complete)
    │   ├── aprs-rx/                      - 📋 APRS receive (Planning)
    │   ├── aprs-tx/                      - 📋 APRS transmit (Planning)
    │   ├── btle-rx/                      - 📋 Bluetooth Low Energy receive (Planning)
    │   ├── pocsag-tx/                    - 📋 POCSAG pager transmit (Planning)
    │   ├── rds/                          - 📋 FM RDS decoder (Planning)
    │   ├── sonde/                        - 📋 Weather balloon tracking (Planning)
    │   ├── weatherstation/               - 📋 Weather station receiver (Planning)
    │   ├── siggen/                       - 📋 Signal generator (Planning)
    │   ├── looking-glass/                - 📋 Spectrum analyzer (Planning)
    │   ├── recon/                        - 📋 Signal reconnaissance (Planning)
    │   └── subghz/                       - 📋 Sub-GHz transceiver (Planning)
    │       └── Each app contains:
    │           ├── TODO.md               - App-specific tasks
    │           ├── ROADMAP.md            - App mini-roadmap
    │           └── SESSION-PROMPT.md     - Claude Code start prompt
    │
    ├── research/                         - Research documents
    │   ├── portapack-serial-console.md
    │   ├── hackrf-python-libraries.md
    │   ├── gnu-radio-api.md
    │   ├── windows-sdr-software.md
    │   └── ai-sdr-examples.md
    │
    ├── planning/
    │   └── roadmap.md                    - Original 12-week plan
    │
    └── specs/
        └── python-api-design.md          - API specification
```

**🏗️ Infrastructure** (Cross-App Components):
The `infrastructure/` directory contains documentation for components shared by ALL apps:
- **Web server** - FastAPI server (sdr_web_server.py)
- **Unified dashboard** - Multi-app layout with app switcher
- **WebSocket broadcasting** - Real-time updates for all apps
- **REST API** - Versioned endpoints (/api/v1/{app}/)
- **Theme & layout** - Shared UI components

**Current State**: Phase 1 Complete (single-app ADS-B)
**Next Phase**: Unified multi-app dashboard with app switcher tabs

**🆕 Per-App Development Structure**:
Each PortaPack app gets its own directory in `apps/` with:
- **TODO.md** - App-specific task list
- **ROADMAP.md** - App mini-roadmap (phases/features)
- **SESSION-PROMPT.md** - Complete context for new Claude Code sessions

**Apps Documented** (12 total):
- ✅ **adsb** - ADS-B aircraft tracking (Phase 2.7 Complete - PRODUCTION)
- 📋 **aprs-rx** - APRS receive (Amateur Packet Reporting System)
- 📋 **aprs-tx** - APRS transmit
- 📋 **btle-rx** - Bluetooth Low Energy receive (beacons, IoT devices)
- 📋 **pocsag-tx** - POCSAG pager transmit
- 📋 **rds** - FM radio RDS decoder (station name, song info)
- 📋 **sonde** - Weather balloon tracking (radiosondes)
- 📋 **weatherstation** - Weather station receiver (433/868/915 MHz)
- 📋 **siggen** - Signal generator (test signals, CW, tones)
- 📋 **looking-glass** - Spectrum analyzer (waterfall display)
- 📋 **recon** - Signal reconnaissance (frequency scanner)
- 📋 **subghz** - Sub-GHz transceiver (remote controls, IoT)

**Architecture**:
- **Infrastructure** provides unified dashboard, web server, API for ALL apps
- **Apps** provide app-specific dashboards, parsers, and logic
- Each app integrates into infrastructure via app registry
- Clear separation: cross-app (infrastructure) vs app-specific (apps/)

This enables focused, modular development per app with clear handoff between sessions. Each app can be developed independently in dedicated Claude Code sessions.

---

## 🔮 Future Projects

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
**Last Review**: 2025-11-22
**Next Review**: When adding new SDR apps (AIS, APRS, POCSAG)
