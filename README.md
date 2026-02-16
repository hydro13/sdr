# Claude SDR Control — AI-Powered Software Defined Radio

> **28-year dream realized**: AI-powered aircraft tracking with PortaPack H2 + HackRF One

## Overview

Claude SDR Control is an advanced software-defined radio system that combines the power of PortaPack H2/HackRF One hardware with AI-driven automation. The system provides real-time aircraft tracking, APRS communication, frequency hopping, and a comprehensive web dashboard for monitoring and control.

## 🚀 Features

### Core Capabilities
- **🛫 Live ADS-B Aircraft Tracking** — Real-time aircraft monitoring with position data
- **📡 APRS Communication** — Both receive (RX) and transmit (TX) capabilities  
- **🔍 Spectrum Analysis** — Looking Glass frequency analysis and visualization
- **📻 Signal Generation** — Programmable signal generator for testing
- **🎵 RDS Broadcasting** — FM radio data system transmission
- **🌦️ Weather Station Monitoring** — Receive and decode weather data
- **🔊 POCSAG Paging** — Pager protocol transmission
- **📱 Bluetooth LE Reception** — BTLE signal analysis
- **🏠 Sub-GHz Communication** — 315/433/868/915 MHz protocols
- **⚡ Frequency Hopping** — Automated frequency scanning and analysis

### Advanced Features
- **🤖 AI-Powered Control** — Claude Code integration for intelligent automation
- **🌐 Web Dashboard** — Real-time monitoring and control interface
- **📊 Data Logging** — Comprehensive signal and activity logging
- **🎯 Auto-Configuration** — Smart device detection and setup
- **🔄 Live Updates** — Real-time status and data streaming
- **📱 AR-Ready Interface** — Augmented reality visualization support

## 🛠️ Hardware Requirements

### Primary Hardware
- **PortaPack H2** — Portable SDR platform
- **HackRF One** — Software-defined radio transceiver
- **Antenna Kit** — Appropriate antennas for target frequencies

### Optional Hardware  
- **GPS Module** — For location-aware applications
- **External Amplifier** — For improved reception
- **Directional Antennas** — For specific frequency bands

## 💻 Software Requirements

### System Requirements
- **Python 3.10+** — Core runtime environment
- **Operating System** — Windows, macOS, or Linux
- **Serial Port Access** — USB connection to PortaPack H2
- **Web Browser** — Modern browser for dashboard access

### Dependencies
- FastAPI — Web framework and API server
- Uvicorn — ASGI web server
- WebSockets — Real-time communication
- PySerial — Serial port communication
- Requests — HTTP client library
- NumPy — Numerical computing (optional)

## 🚀 Quick Start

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
# Edit .env with your specific settings
```

### 4. Connect Hardware
- Connect PortaPack H2 to computer via USB
- Ensure proper antenna connections
- Power on PortaPack H2

### 5. Run Live Aircraft Tracking
```bash
cd claude-sdr-control/
python live_aircraft_tracking.py
```

### 6. Start Web Dashboard
```bash
cd serial-gateway/
python gateway_service.py
```

Access dashboard at: `http://localhost:5051`

## 🏗️ Architecture

```
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│   PortaPack H2  │────│  Claude SDR     │────│   Web Client    │
│   + HackRF One  │USB │   Control       │WS  │   Dashboard     │
└─────────────────┘    └─────────────────┘    └─────────────────┘
         │                       │                       │
         │ RF Signals            │ Data Processing       │ User Interface
         ▼                       ▼                       ▼
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│   Antennas      │    │   Parsers &     │    │   Real-time     │
│   (Multi-band)  │    │   Controllers   │    │   Monitoring    │
└─────────────────┘    └─────────────────┘    └─────────────────┘
```

### Component Overview
- **Hardware Layer** — PortaPack H2/HackRF One SDR platform
- **Control Layer** — Python controllers for device communication  
- **Processing Layer** — Signal parsers and data extractors
- **API Layer** — FastAPI web server and WebSocket gateway
- **Interface Layer** — Web dashboard and real-time visualization

## 🖼️ Screenshots

*Screenshots will be added in future releases showing:*
- Live aircraft tracking interface
- Spectrum analyzer display  
- Web dashboard overview
- APRS message handling
- Frequency hopping visualization

## 🔧 Configuration

### Environment Variables
```bash
SDR_PORT=/dev/ttyACM0          # Linux/Mac. Use COM3 on Windows
SDR_WEB_PORT=5051             # Web dashboard port
SDR_GATEWAY_PORT=5052         # WebSocket gateway port
```

### Device Configuration
- **Baudrate**: 115200 (default)
- **Timeout**: 5.0 seconds
- **Buffer Size**: 8192 bytes

## 📋 Application Modules

| Module | Description | Status |
|--------|-------------|--------|
| `adsb` | Aircraft tracking via ADS-B signals | ✅ Active |
| `aprs-rx` | APRS packet reception | ✅ Active |
| `aprs-tx` | APRS packet transmission | ✅ Active |
| `looking-glass` | Spectrum analysis and visualization | ✅ Active |
| `recon` | Frequency reconnaissance and scanning | ✅ Active |
| `siggen` | Programmable signal generation | ✅ Active |
| `rds` | FM RDS data broadcasting | ✅ Active |
| `weatherstation` | Weather data reception | ✅ Active |
| `pocsag-tx` | Pager protocol transmission | ✅ Active |
| `btle-rx` | Bluetooth LE signal analysis | ✅ Active |
| `subghz` | Sub-GHz protocol handling | ✅ Active |
| `sonde` | Radiosonde weather balloon tracking | ✅ Active |

## 🤝 Contributing

We welcome contributions! Please see our contributing guidelines for:
- Code style and standards
- Testing requirements
- Pull request process
- Issue reporting

## 📄 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## 🙏 Credits

### Hardware
- **PortaPack H2** — Portable SDR platform by ShareBrained Technology
- **HackRF One** — Open-source SDR hardware by Great Scott Gadgets

### Software
- **Claude Code** — AI development assistant by Anthropic
- **FastAPI** — Modern web framework for Python APIs
- **Python Serial** — Cross-platform serial port library

### Community
- **PortaPack Community** — Firmware development and documentation
- **SDR Community** — Open-source radio development
- **Amateur Radio Community** — Protocol documentation and testing

---

*Built with ❤️ for the Software Defined Radio community*