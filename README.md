# Claude SDR Control -- AI-Powered Software Defined Radio

> **28-year dream realized**: AI-powered aircraft tracking with PortaPack H2 + HackRF One

![Dashboard Home](screenshots/screenshot-home.png)

## Overview

Claude SDR Control is an advanced software-defined radio system that combines the power of PortaPack H2/HackRF One hardware with AI-driven automation. The system provides real-time aircraft tracking, a serial gateway for multi-client SDR access, and a modular architecture for expanding to additional radio applications.

## Screenshots

| Dashboard | ADS-B Tracking | Gateway |
|-----------|---------------|---------|
| ![Home](screenshots/screenshot-home.png) | ![ADS-B](screenshots/screenshot-adsb.png) | ![Gateway](screenshots/screenshot-gateway.png) |

### Hardware Setup

![Dual PortaPack Setup](screenshots/workspace-setup.jpg)

*Two PortaPack H2 devices running ADS-B tracking simultaneously, connected to a MacBook.*

## Features

### Core Capabilities
- **Live ADS-B Aircraft Tracking** -- Real-time aircraft monitoring with position data
- **Serial Gateway** -- Multi-client WebSocket access to PortaPack H2
- **Modular App Architecture** -- 12 radio applications planned, each with its own development track

### Advanced Features
- **AI-Powered Control** -- Claude Code integration for intelligent automation
- **Flight Track Replay** -- Animated playback with speed control (1x/5x/10x)
- **WebSocket Broadcasting** -- Real-time data updates every 2 seconds
- **Auto-Reconnect** -- Graceful handling of serial errors

## Hardware Requirements

### Primary Hardware
- **PortaPack H2** -- Portable SDR platform
- **HackRF One** -- Software-defined radio transceiver (1 MHz - 6 GHz)
- **Antenna Kit** -- Appropriate antennas for target frequencies

### Optional Hardware
- **GPS Module** -- For location-aware applications
- **External Amplifier** -- For improved reception
- **Directional Antennas** -- For specific frequency bands

## Software Requirements

### System Requirements
- **Python 3.10+** -- Core runtime environment
- **Operating System** -- Windows, macOS, or Linux
- **Serial Port Access** -- USB connection to PortaPack H2
- **Web Browser** -- Modern browser for dashboard access

### Dependencies
- FastAPI -- Web framework and API server
- Uvicorn -- ASGI web server
- WebSockets -- Real-time communication
- PySerial -- Serial port communication

## Quick Start

### 1. Clone Repository
```bash
git clone <repository-url>
cd sdr/
```

### 2. Install Dependencies
```bash
pip install -r requirements.txt
```

### 3. Configure Environment
```bash
cp config.example.env .env
# Edit .env with your specific settings (serial port, etc.)
```

### 4. Connect Hardware
- Connect PortaPack H2 to computer via USB
  - **macOS/Linux**: Device appears as `/dev/ttyACM0` or `/dev/tty.usbserial-*`
  - **Windows**: Device appears as `COM3` (or similar)
- Ensure proper antenna connections
- Power on PortaPack H2 in Normal Mayhem UI mode (NOT HackRF mode)

### 5. Start Serial Gateway
```bash
cd serial-gateway/
python gateway_service.py
```

The gateway provides WebSocket access at `ws://localhost:5052/portapack`.

### 6. Run Live Aircraft Tracking
```bash
cd claude-sdr-control/
python live_aircraft_tracking.py
```

## Architecture

```
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│  Client App 1   │    │  Client App 2   │    │  Client App 3   │
│  (Python)       │    │  (JavaScript)   │    │  (Any language)  │
└────────┬────────┘    └────────┬────────┘    └────────┬────────┘
         │                      │                      │
         └──────────────────────┴──────────────────────┘
                                │
                     WebSocket (port 5052)
                                │
                   ┌────────────▼────────────┐
                   │    Serial Gateway       │
                   │  (gateway_service.py)   │
                   └────────────┬────────────┘
                                │
                     Serial (115200 baud)
                                │
                   ┌────────────▼────────────┐
                   │   PortaPack H2          │
                   │   + HackRF One          │
                   └─────────────────────────┘
```

### Component Overview
- **Hardware Layer** -- PortaPack H2/HackRF One SDR platform
- **Gateway Layer** -- Serial gateway for exclusive port access and multi-client WebSocket
- **Application Layer** -- Python scripts and examples for SDR control
- **Documentation Layer** -- Per-app roadmaps, TODO lists, and infrastructure guides

## Configuration

### Environment Variables
```bash
SDR_PORT=/dev/ttyACM0          # macOS/Linux. Use COM3 on Windows
SDR_WEB_PORT=5051              # Web dashboard port
SDR_GATEWAY_PORT=5052          # WebSocket gateway port
```

### Device Configuration
- **Baudrate**: 115200 (default)
- **Timeout**: 5.0 seconds
- **Buffer Size**: 8192 bytes

## Application Modules

| Module | Description | Status |
| ------ | ----------- | ------ |
| `adsb` | Aircraft tracking via ADS-B signals | Production |
| `aprs-rx` | APRS packet reception | Planning |
| `aprs-tx` | APRS packet transmission | Planning |
| `looking-glass` | Spectrum analysis and visualization | Planning |
| `recon` | Frequency reconnaissance and scanning | Planning |
| `siggen` | Programmable signal generation | Planning |
| `rds` | FM RDS data broadcasting | Planning |
| `weatherstation` | Weather data reception | Planning |
| `pocsag-tx` | Pager protocol transmission | Planning |
| `btle-rx` | Bluetooth LE signal analysis | Planning |
| `subghz` | Sub-GHz protocol handling | Planning |
| `sonde` | Radiosonde weather balloon tracking | Planning |

## Contributing

We welcome contributions! Please see the app-specific TODO.md and ROADMAP.md files in `claude-sdr-control/apps/` for areas that need work.

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## Credits

### Hardware
- **PortaPack H2** -- Portable SDR platform by ShareBrained Technology
- **HackRF One** -- Open-source SDR hardware by Great Scott Gadgets

### Software
- **Claude Code** -- AI development assistant by Anthropic
- **FastAPI** -- Modern web framework for Python APIs
- **PySerial** -- Cross-platform serial port library

### Community
- **PortaPack Community** -- Firmware development and documentation
- **SDR Community** -- Open-source radio development
- **Amateur Radio Community** -- Protocol documentation and testing

---

*Built for the Software Defined Radio community*
