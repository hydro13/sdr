# Claude SDR Control -- AI-Powered Software Defined Radio

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.104+-green.svg)](https://fastapi.tiangolo.com/)

> **28-year dream realized**: AI-powered aircraft tracking and radio decoding with PortaPack H2 + HackRF One

![Two hours of flights at Brussels Airport as a photo at night, with star trails](screenshots/night-brussels.jpg)

*Two hours of real flights at Brussels Airport on 29 December 2026, drawn by this app as a photo with a long exposure. Flights, stars and land are real; the lamps are simulated, and the clouds of that night are left out.*

## Overview

Claude SDR Control is an advanced software-defined radio system that combines PortaPack H2/HackRF One hardware with AI-driven automation. The system provides real-time aircraft tracking, FM radio playback, signal reconnaissance, and a modular architecture for more radio applications -- all controllable through a web dashboard.

## Screenshots

### Night photos and time-lapses

Flights that really took place, as a camera on a tripod would see them: with the stars, land and town lights of that place and night. [How it works](#routes-around-brussels-airport)

![Time-lapse of the flights at Brussels Airport in the evening](screenshots/night-timelapse.webp)

| At the end of the runway, with the lamps of each aircraft | Salt Lake City, just before sunrise |
|-----------------------------------------------------------|-------------------------------------|
| ![Departures seen from beside the runway](screenshots/night-close.jpg) | ![Flights at Salt Lake City with mountains behind](screenshots/night-world.jpg) |

Choose the place, the moment, the lens and what is in the picture, and save it as a photo up to 8K or a video up to 4K:

![The page for night photos with its settings](screenshots/night-photo.jpg)

### Aircraft

![Live map with aircraft around Brussels](screenshots/adsb-live.jpg)

The antenna position in these pictures is an example: Brussels Airport.

| Flight history with the track flown | Statistics |
|-------------------------------------|------------|
| ![A stored flight on the map](screenshots/adsb-history.jpg) | ![Statistics of the received aircraft](screenshots/adsb-statistics.jpg) |

**Routes in 3D.** All flights of one day to and from Brussels Airport, arrivals in blue and departures in orange:

![Routes around Brussels Airport](screenshots/routes-brussels.jpg)

| The same day from the side, by height | Any other airport, here Amsterdam by runway |
|---------------------------------------|---------------------------------------------|
| ![Routes by height](screenshots/routes-height.jpg) | ![Routes around Amsterdam Airport Schiphol](screenshots/routes-world.jpg) |

### Other radio apps

![Home page with all apps](screenshots/home.jpg)

These pages are shown with example data, not with received signals:

| FM Radio | Weather Station | Recon Scanner |
|-------------|-----------------|---------------|
| ![FM Radio](screenshots/screenshot-fm.jpg) | ![Weather](screenshots/screenshot-weatherstation.jpg) | ![Recon](screenshots/screenshot-recon.jpg) |

| SubGHz | APRS-RX |
|--------|---------|
| ![SubGHz](screenshots/screenshot-subghz.jpg) | ![APRS](screenshots/screenshot-aprs-rx.jpg) |

### Hardware Setup

![Dual PortaPack Setup](screenshots/workspace-setup.jpg)

*Two PortaPack H2 devices running ADS-B tracking simultaneously, connected to a MacBook.*

## Features

### Core Capabilities
- **Live ADS-B Aircraft Tracking** -- Map with trails colored by altitude, distance and direction, range per antenna setup, flight history with replay, statistics, and alerts
- **Airband** -- Listen to pilots and air traffic control (AM, 118-137 MHz, 25 and 8.33 kHz channels) in the browser, with a waterfall to click on, squelch and the channels of some 8,400 airports in more than 200 countries ([OurAirports](https://ourairports.com/data/), public domain)
- **Weather Station** -- Temperature, humidity, wind and rain of wireless sensors nearby on 433 and 868 MHz
- **APRS** -- Positions, weather and messages of radio amateurs on a map
- **SubGHz** -- See what remotes, doorbells and alarm sensors nearby send: device, code, frequency, strength and pulses
- **FM Radio** -- Tune and listen to FM broadcast stations (87.5-108 MHz) directly in the browser, with station names, song titles (RDS), a scan for stations and a waterfall
- **HackRF Gateway** -- Direct USB IQ streaming from HackRF One with multi-client WebSocket access
- **Serial Gateway** -- Multi-client WebSocket access to PortaPack H2 serial console
- **7 IQ Decoders** -- Real-time signal processing pipelines for ADS-B, Weather, SubGHz, APRS, Recon, FM radio with RDS, and Airband

### Advanced Features
- **AI-Powered Control** -- Claude Code integration for intelligent SDR automation
- **Flight Track Replay** -- Animated playback with speed control (10x to 120x)
- **Airport Routes in 3D** -- Arrivals, departures and holding patterns around Brussels Airport as lines of light that grow brighter with use, per day or period, seen from any side
- **Night Photos and Time-lapses** -- The same flights as a long exposure at night, with the real stars, moon, land and weather of that moment, saved as a picture up to 8K or a video up to 4K
- **WebSocket Broadcasting** -- Data updates every 2 seconds; live aircraft up to 10 times per second
- **Web Audio Streaming** -- 48 kHz PCM audio over WebSocket for browser playback
- **Per-App Dashboards** -- Dedicated web UIs for each radio application
- **Three Data Source Modes** -- Replay (stored log), Serial (PortaPack), Gateway (HackRF direct)

## Hardware Requirements

### Primary Hardware
- **HackRF One** -- Software-defined radio transceiver (1 MHz - 6 GHz)
- **PortaPack H2** (optional) -- Portable SDR platform with touchscreen UI
- **Antenna Kit** -- Appropriate antennas for target frequencies

### Optional Hardware
- **Second HackRF One** -- For simultaneous multi-frequency operation
- **GPS Module** -- For location-aware applications
- **External Amplifier** -- For improved reception

### Strong Signals

The HackRF One takes at most **-5 dBm** at its antenna connector; more [can damage it](https://hackrf.readthedocs.io/en/latest/hackrf_one.html). The app never switches on its RF amplifier, and the gateway lowers the other gains within a second when a signal is too strong, and raises them again afterwards. That keeps reception readable, but does not limit what enters the connector: stay away from transmitters nearby, or use an attenuator.

## Software Requirements

### System Requirements
- **Python 3.10+** -- Core runtime environment
- **Operating System** -- Windows, macOS, or Linux
- **rtl_433** -- Only for the weather station and SubGHz: `brew install rtl_433`, `apt install rtl-433`, or its [releases](https://github.com/merbanan/rtl_433/releases) for Windows
- **Web Browser** -- Modern browser for dashboard and FM radio audio
- **libhackrf** -- HackRF USB library (for Gateway mode). On Windows, put `hackrf-0.dll` (conda-forge package `libhackrf0`) and its dependencies in `Library\bin` of the Python environment, or in a folder on `PATH`

### Dependencies
- FastAPI + Uvicorn -- Web framework and ASGI server
- WebSockets -- Real-time communication
- NumPy + SciPy -- DSP signal processing for IQ decoders
- pyhackrf2 -- HackRF One USB control
- pyModeS -- ADS-B Mode-S message decoding
- PySerial -- Serial port communication (PortaPack mode)
- SQLAlchemy -- Configuration database

## Quick Start

### 1. Clone Repository
```bash
git clone https://github.com/hydro13/sdr.git
cd sdr/
```

### 2. Set Up Virtual Environment
```bash
python -m venv .venv
source .venv/bin/activate  # Linux/macOS
# or .venv\Scripts\activate on Windows
```

### 3. Install Dependencies
```bash
pip install -r requirements.txt
```

### 4. Configure Environment (Optional)
```bash
cp config.example.env .env
# Edit .env to set your hardware ports (e.g., SDR_PORT=/dev/ttyACM0)
```

### 5. Start Web Dashboard
```bash
cd claude-sdr-control/
python sdr_web_server.py
```
Open **http://localhost:5051** in your browser.

**Note:** The system starts in REPLAY mode, which reads stored logs from `claude-sdr-control/logs/`. Those logs are not in this repository, so the pages are empty until you choose a live source or put a log there, such as `ADSB.TXT` from a PortaPack.

### 6. Optional: Start HackRF Gateway (for direct IQ streaming)
```bash
cd claude-sdr-control/sdr-gateway/src/
python gateway_service.py
```
The gateway provides WebSocket IQ streaming at `ws://localhost:5053`.

To track aircraft directly from the HackRF, open the ADS-B dashboard and choose **HackRF** as the source in its menu. Two more things in that menu make the page complete:

- **Set antenna position** adds distance, direction and range per direction, and shows aircraft on the ground. The position is stored as `SDR_RECEIVER_LAT` and `SDR_RECEIVER_LON` in your local `.env`.
- **Aircraft data** downloads a list of types, registrations and airlines (about 9 MB) into `claude-sdr-control/data/`. It contains information from the [Mictronics aircraft database](https://github.com/Mictronics/aircraft-database), made available under the [ODC Attribution License](https://opendatacommons.org/licenses/by/1-0/), via [tar1090-db](https://github.com/wiedehopf/tar1090-db).

Outlined aircraft on the map were not received by your HackRF but by others: they come from [adsb.fi](https://adsb.fi), a community network. Switch them off with **Aircraft from adsb.fi** in the same menu. They never count in your list, history, range or statistics. The server asks adsb.fi at most once every 5 seconds for everything together, for the area around a fixed public point (`CENTER` in `network_aircraft.py`, Brussels Airport); your antenna position is not sent. adsb.fi allows this data for [personal, non-commercial use](https://github.com/adsbfi/opendata#terms) only.

While receiving, the server offers the messages in Beast format on `127.0.0.1:30005`, for programs such as readsb and tar1090. Set `SDR_BEAST_PORT` to change the port (0 switches it off) and `SDR_BEAST_HOST` to let other computers connect. To share what you receive with adsb.fi or adsb.lol, also from Windows, see [beast-feeder](beast-feeder/README.md). Nothing is shared unless you start that.

#### Routes around Brussels Airport

**Routes** on the aircraft page opens a 3D view of the flights to and from Brussels Airport: every flight is a thin line, so routes that are used more become brighter. Choose a period, play it back, filter by runway, height and kind, and turn the view until you look at the airport from the side. The server works out the runway and holding patterns from the positions; these are routes as flown, not official procedures.

It uses what your receiver recorded, and fills the gaps with what others received. That is stored apart (`adsb_network_tracks`), so your history, range and statistics stay your own:

- `SDR_RECORD_NETWORK=1` in `.env` keeps the flights that [adsb.fi](https://adsb.fi) shows from now on, for personal, non-commercial use.
- `python import_adsblol.py 2026-12-24 2026-12-30` in `claude-sdr-control` adds past days from the [adsb.lol archive](https://github.com/adsblol/globe_history_2026) ([ODbL](https://opendatacommons.org/licenses/odbl/1-0/)). It reads about 2.7 GB per day and only keeps the flights near the airport. A day appears there the next morning. To have Windows do this every day: `powershell -ExecutionPolicy Bypass -File windows\install-archive.ps1` (with `-Remove` to stop). To keep the whole archive on an own disk, see [adsblol-mirror](adsblol-mirror/README.md).

**Every other airport in the world** can be chosen too, when you keep a searchable copy of the archive with [adsblol-mirror](adsblol-mirror/README.md): set `SDR_ARCHIVE` in `.env` to its folder and install `duckdb`. A day takes some 5 to 20 seconds the first time somebody looks at it, and is then kept in the database. Airports and runways come from [OurAirports](https://ourairports.com/data/) (public domain), downloaded once into `claude-sdr-control/data/airports/`.

**Clip** moves the camera for you while the flights of the period appear, and makes a video of it up to 4K with 60 pictures per second: a circle at the same height or rising and sinking, a spiral, there and back, or along the approach of a runway. Set how far it turns, how long it takes, and the height and distance at the start and the end; circles end where they began. It turns around the airport, or around any point you choose, like a holding pattern. **Record** keeps how you move the camera yourself, and takes out the shaking of the hand. The browser draws the pictures of a video one by one, so it is smooth even when the page is not. It works for night photos too.

**Night photo** shows the flights as a camera on a tripod would, with the shutter open for a minute up to twelve hours. Choose where you stand, the lens and the exposure, and switch each part on or off: stars and planets, their trails, the moon, the landscape, the lights of towns, and the clouds and haze of that night. Save a picture up to 8K, or a time-lapse up to 4K in which the trails stay or fade, also with a moving camera. Videos need [FFmpeg](https://ffmpeg.org) on the computer with the server, and are also kept in `claude-sdr-control/data/videos/`.

Flights, sky, land, roads and weather are real; the lamps of aircraft and roads and the shapes of clouds are simulated. The browser gets the land from [Terrain Tiles](https://github.com/tilezen/joerd/blob/master/docs/attribution.md), [EOxCloudless 2016](https://cloudless.eox.at) (CC BY 4.0), [OpenFreeMap](https://openfreemap.org) and NASA; the server gets weather reports from the [Iowa Environmental Mesonet](https://mesonet.agron.iastate.edu), or else from [Open-Meteo](https://open-meteo.com) (CC BY 4.0). Keep the sources with pictures that you share: a small line in the corner does that.

Each type of aircraft has its own lamps. From close by, the wing tips, the body and the tail leave separate lines, as far apart as the type is wide ([FAA](https://www.faa.gov/airports/engineering/aircraft_char_database) sizes). The A320 family flashes as the maker of its lamps describes, other Airbus and Boeing types as their family usually does, and all others as is usual for their class, so a new type has lamps at once. The lists of aircraft are downloaded again every week, when you downloaded them before. `claude-sdr-control/data/aircraft-lights.csv` then has all types, how often they fly in your copy of the archive, and what each profile is based on.

Aircraft send their altitude for a standard air pressure. The pressure that low aircraft have set is stored too, and used to correct the heights.

Flights, range and statistics received from the HackRF are kept in `claude-sdr-control/data/sdr.db`, flights for one year.

#### Run unattended

`station.py` keeps aircraft reception going without anyone watching: it starts the web server, the gateway and the decoder, and starts them again when one stops or when the HackRF sends nothing any more. If a PortaPack comes back in its own menu, for example after losing power, it is switched to HackRF mode over USB. The log is `claude-sdr-control/logs/station.log`.

Settings in `.env`, both optional:

- `SDR_HOSTS`: addresses for the web page, such as `127.0.0.1,192.168.1.50`. The page has no password, so only use addresses on a network you trust.
- `SDR_SHARE_WITH`: networks to share with, such as `adsb.fi,adsb.lol`. Read [what you share](beast-feeder/README.md#what-you-share) first.

On Windows, this starts it now and with every start of Windows, also when nobody signs in. Use PowerShell as administrator; without those rights it starts when you sign in. Add `-Remove` to undo it.

```powershell
powershell -ExecutionPolicy Bypass -File windows\install-station.ps1
```

Windows does not go to sleep by itself while this runs, but closing the lid may still do that.

### 7. Optional: Start Serial Gateway (for PortaPack serial console)
```bash
cd serial-gateway/
python gateway_service.py
```
The serial gateway runs at `ws://localhost:5052/portapack`.

## Architecture

```
┌─────────────────────────────────────────────────────────┐
│              Web Browser (Dashboard / FM Radio)          │
│           http://localhost:5051 + WebSocket              │
└──────────────────────┬──────────────────────────────────┘
                       │
              REST API + WebSocket
                       │
┌──────────────────────▼──────────────────────────────────┐
│          FastAPI Server (sdr_web_server.py)              │
│  - Port 5051                                            │
│  - IQ Decoder management (7 decoders)                   │
│  - FM Audio WebSocket streaming (PCM 48kHz)             │
│  - Per-app dashboards and APIs                          │
│  - Three data source modes (replay/serial/gateway)      │
└────────┬───────────────────────────────┬────────────────┘
         │                               │
    WebSocket IQ                    WebSocket Serial
    (port 5053)                     (port 5052)
         │                               │
┌────────▼────────┐          ┌───────────▼───────────┐
│  HackRF Gateway │          │   Serial Gateway      │
│  (Direct USB)   │          │   (PortaPack Console)  │
│  - IQ streaming │          │   - File reading       │
│  - Multi-client │          │   - App management     │
│  - Freq control │          │   - Serial commands    │
└────────┬────────┘          └───────────┬───────────┘
         │                               │
    USB (libhackrf)               Serial (115200 baud)
         │                               │
┌────────▼────────┐          ┌───────────▼───────────┐
│   HackRF One    │          │   PortaPack H2        │
│   (SDR Radio)   │          │   + HackRF One        │
└─────────────────┘          └───────────────────────┘
```

### IQ Decoder Pipeline

```
HackRF One (USB) → Gateway (ws://5053) → IQ Decoder → Parser → Dashboard
                                            │
                                    ┌───────┴───────┐
                                    │  7 Decoders:  │
                                    │  - ADS-B      │
                                    │  - FM + RDS   │
                                    │  - Airband    │
                                    │  - Weather    │
                                    │  - APRS       │
                                    │  - Recon      │
                                    │  - SubGHz     │
                                    └───────────────┘
```

## Application Modules

| Module | Frequency | Description | Status |
| ------ | --------- | ----------- | ------ |
| `adsb` | 1090 MHz | Aircraft tracking via ADS-B/Mode-S | **Production** |
| `fm` | 87.5-108 MHz | FM radio with browser audio, station names and radio text (RDS), and a scan for stations | **Development** |
| `airband` | 118-137 MHz | Live aviation voice (AM) with browser audio | **Development** |
| `recon` | Sweep | Frequency reconnaissance and signal scanning | Active |
| `weatherstation` | 433/868 MHz | Wireless thermometers and weather stations nearby, with a day of history; needs [rtl_433](https://github.com/merbanan/rtl_433) | **Development** |
| `subghz` | 315/433/868/915 MHz | Log of remotes, doorbells and other short transmissions nearby; needs rtl_433 | **Development** |
| `aprs-rx` | 144.800 MHz (Europe), others per region | Positions, weather and messages of radio amateurs on a map | **Development** |
| `looking-glass` | Configurable | Spectrum analysis and visualization | Development |
| `aprs-tx` | 144.800 MHz | APRS packet transmission | Planning |
| `siggen` | Configurable | Programmable signal generation | Planning |
| `pocsag-tx` | Various | Pager protocol transmission | Planning |
| `btle-rx` | 2.4 GHz | Bluetooth LE signal analysis | Planning |
| `sonde` | 400-406 MHz | Radiosonde weather balloon tracking | Planning |

## Configuration

### Environment Variables
```bash
SDR_PORT=/dev/ttyACM0          # macOS/Linux. Use COM3 on Windows
SDR_WEB_PORT=5051              # Web dashboard port
SDR_GATEWAY_PORT=5052          # Serial gateway port (PortaPack)
SDR_HACKRF_PORT=5053           # HackRF IQ gateway port
SDR_RECEIVER_LAT=              # Receiver position in decimal degrees (optional)
SDR_RECEIVER_LON=
```

### Device Configuration
- **Serial Baudrate**: 115200 (default)
- **HackRF Sample Rate**: 2-20 MSPS (configurable per decoder)
- **HackRF Gain**: LNA 0-40 dB, VGA 0-62 dB

## Project Structure

```
sdr/
├── README.md                          # This file
├── LICENSE                            # MIT License
├── screenshots/                       # Dashboard screenshots
│
├── adsblol-mirror/                    # Own copy of the worldwide adsb.lol archive, stands alone
├── beast-feeder/                      # Shares received aircraft messages, stands alone
├── serial-gateway/                    # PortaPack Serial Gateway (port 5052)
│   └── gateway_service.py
│
└── claude-sdr-control/                # Main project
    ├── sdr_web_server.py              # FastAPI server (port 5051)
    ├── station.py                     # Keeps reception running unattended
    ├── sdr_web_server.db              # SQLAlchemy config database
    │
    ├── sdr-gateway/src/               # HackRF IQ Gateway (port 5053)
    │   ├── gateway_service.py
    │   ├── gain_guard.py              # Lowers the gain when signals are too strong
    │   ├── hackrf_backend.py
    │   ├── spectrum_analyzer.py
    │   └── ...
    │
    ├── src/claude_sdr/
    │   ├── adsb_history.py            # Flights, range, statistics and alerts
    │   ├── adsb_api.py                # HTTP API of the aircraft page
    │   ├── aircraft_registry.py       # Type, registration and airline per aircraft
    │   ├── network_aircraft.py        # Aircraft received by others, from adsb.fi
    │   ├── airport.py                 # Airports and runways
    │   ├── airport_routes.py          # Runways, holding patterns and routes near Brussels Airport
    │   ├── airport_archive.py         # The same for every airport, from the worldwide archive
    │   ├── aircraft_lights.py         # Lamps of every type of aircraft, for the night photos
    │   ├── night_photo.py             # Weather and videos for the night photos
    │   ├── ax25.py, aprs.py           # Packets of radio amateurs, and what they say
    │   ├── bursts.py                  # Finds transmissions, reads simple remotes
    │   ├── transmissions.py           # Log of the SubGHz page
    │   ├── weather_sensors.py         # Sensors heard, with their history
    │   ├── rds.py                     # RDS: station name and text from an FM signal
    │   ├── beast_output.py            # Received messages for other programs (port 30005)
    │   ├── decoders/                  # IQ signal decoders (7 decoders)
    │   │   ├── base.py                # Base decoder (Gateway WebSocket client)
    │   │   ├── adsb_decoder.py        # 1090 MHz Mode-S demodulation
    │   │   ├── airband_decoder.py     # Aviation voice (AM) → 48kHz PCM audio
    │   │   ├── fm_decoder.py          # FM broadcast → 48kHz PCM audio, scan for stations
    │   │   ├── tuned_decoder.py       # Shared by airband, FM, weather, SubGHz and APRS
    │   │   ├── weather_decoder.py     # 433/868 MHz weather sensors, through rtl_433
    │   │   ├── subghz_decoder.py      # Remotes and other short transmissions
    │   │   ├── rtl_433_decoder.py     # Shared by weather and SubGHz: rtl_433
    │   │   ├── aprs_decoder.py        # 144.8 MHz, radio amateurs
    │   │   └── recon_decoder.py       # Frequency sweep + FFT
    │   ├── parsers/                   # Data parsers
    │   │   ├── adsb.py
    │   │   └── recon.py
    │   └── controllers/
    │       ├── portapack.py           # PortaPack serial control
    │       └── unified.py             # Unified controller API
    │
    ├── static/                        # Web dashboards
    │   ├── dashboard.html             # Main dashboard
    │   ├── fm.html/.js                # FM radio with RDS
    │   ├── airband.html/.js           # Aviation voice
    │   ├── listen.js/.css, waterfall.js  # Shared by airband, FM radio, weather, SubGHz and APRS
    │   ├── adsb-dashboard.html/.css/.js  # ADS-B aircraft tracking
    │   ├── airport-routes.html/.css/.js  # Routes around Brussels Airport in 3D
    │   ├── airport-night.js           # Night photos and time-lapses of the routes
    │   ├── airport-clip.js, video-maker.js  # Camera paths and recordings; making videos
    │   ├── night-sky.js, night-land.js   # Stars, planets and moon; land and lamps
    │   ├── recon-dashboard.html       # Recon scanner
    │   ├── weather.html/.js           # Weather sensors
    │   ├── subghz.html/.js            # Remotes, doorbells
    │   ├── aprs.html/.js              # Radio amateurs on a map
    │   └── ar-view.html               # AR overlay view
    │
    └── apps/                          # Per-app development docs
        ├── adsb/
        ├── fm/
        ├── recon/
        ├── weatherstation/
        └── ...
```

## Current Status

### Production Ready
- **ADS-B Aircraft Tracking** — Live map, history, statistics, routes in 3D and night photos, received directly with a HackRF
- **Web Dashboard** — Complete FastAPI-based web interface with WebSocket support
- **HackRF Gateway** — Stable IQ streaming from HackRF One hardware
- **Serial Gateway** — Reliable PortaPack H2 serial console access

### Active Development
- **FM Radio** — Sound, station names and radio text (RDS) received directly with a HackRF
- **Recon Scanner** — Frequency reconnaissance and signal detection
- **Weather Station** — Wireless weather sensors on 433 and 868 MHz, decoded by rtl_433
- **APRS-RX** — Positions, weather and messages of radio amateurs on a map
- **SubGHz** — Log of remotes, doorbells and other short transmissions

### Experimental/Planning
- **APRS-TX** — Amateur radio packet transmission
- **Bluetooth LE** — BLE signal analysis
- **Radiosonde Tracking** — Weather balloon monitoring
- **Signal Generator** — Programmable RF signal generation

### Platforms Tested
- ✅ **Windows** (aircraft reception with a HackRF runs on it, also unattended)
- ✅ **macOS**
- ✅ **Linux** (Ubuntu, Debian tested)

## Contributing

We welcome contributions! This project represents a 28-year passion for combining AI with software-defined radio.

### How to Contribute
- 🐛 **Report bugs** using our [issue templates](.github/ISSUE_TEMPLATE/)
- 💡 **Suggest features** for new radio protocols or improvements
- 🚀 **Submit pull requests** for bug fixes or enhancements
- 📚 **Improve documentation** and user guides
- 🧪 **Test on different hardware** configurations

### Areas We Need Help
- New radio application modules
- Mobile-responsive web interface improvements
- Signal processing optimizations
- Cross-platform testing and compatibility
- Documentation and tutorials

See our [Contributing Guide](CONTRIBUTING.md) for detailed information on:
- Development environment setup
- Code style guidelines
- Hardware requirements (or how to develop without hardware!)
- Pull request process

**Note:** You don't need SDR hardware to contribute! The REPLAY mode works with stored logs, and the tests make their own signals (`python -m pytest tests` in `claude-sdr-control`).

## Roadmap

### Night photos

- [x] Lamps per type of aircraft: rhythm, color and place
- [ ] The aircraft themselves in 3D, for short exposures and for watching live. Needs free models per type, or simple shapes in the right size
- [ ] Better flash patterns for the types that fly most and now have those of their class (`aircraft-lights.csv` has them in that order)

### AI Radio Intelligence System

This project is evolving into an **AI Radio Intelligence System** — transforming from single-SDR signal processing into a comprehensive, AI-powered radio monitoring platform.

### Vision: The AI Radio Brain
Claude (the AI assistant) will become the "Radio Brain" that continuously monitors the radio spectrum, automatically identifies and classifies signals, learns patterns, detects anomalies, and provides intelligent insights about radio activity.

### 4-Phase Evolution Plan

**Phase 1: Multi-SDR Gateway** *(4-6 weeks)*  
Extend gateway to handle 2+ HackRF devices simultaneously with role-based assignment (Monitor/Scanner). Enable concurrent operations like ADS-B tracking + ATC monitoring.

**Phase 2: Spectrum Intelligence** *(6-8 weeks)*  
Wideband FFT spectrum sweeping, signal detection, SQLite database logging, waterfall visualization, and baseline pattern learning.

**Phase 3: Classification & Recognition** *(8-10 weeks)*  
Modulation recognition (AM/FM/OOK/FSK/LoRa), Dutch/Belgian frequency allocation database, protocol fingerprinting, and auto-decoder activation.

**Phase 4: AI Radio Brain** *(8-12 weeks)*  
Full AI integration where Claude analyzes spectrum data, learns patterns, detects anomalies, provides natural language insights, and makes intelligent SDR control decisions.

### End State Capabilities
- Dual-HackRF intelligent spectrum surveillance
- Automatic signal classification for 50+ protocols  
- AI-powered anomaly detection and pattern learning
- Natural language radio environment summaries
- Cross-signal correlation and network discovery
- Autonomous SDR tuning and decoder activation

**📋 Full Technical Roadmap**: [RADIO-BRAIN-ROADMAP.md](RADIO-BRAIN-ROADMAP.md)  
*Comprehensive 4-phase plan with architecture, APIs, implementation strategy, and success metrics.*

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## Credits

### Hardware
- **PortaPack H2** -- Portable SDR platform by ShareBrained Technology
- **HackRF One** -- Open-source SDR hardware by Great Scott Gadgets

### Software
- **Claude Code** -- AI development assistant by Anthropic
- **FastAPI** -- Modern web framework for Python APIs
- **pyModeS** -- ADS-B Mode-S decoding library
- **pyhackrf2** -- HackRF One Python bindings
- **SciPy** -- Scientific computing for DSP filters

### Community
- **PortaPack Community** -- Firmware development and documentation
- **SDR Community** -- Open-source radio development
- **Amateur Radio Community** -- Protocol documentation and testing

---

*Built for the Software Defined Radio community*
