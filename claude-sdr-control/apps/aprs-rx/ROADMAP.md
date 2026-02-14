# APRS-RX App - Mini Roadmap

**App**: APRS (Amateur Packet Reporting System) - Receive Only
**Current Version**: 0.0.0 (Not Started)
**Last Updated**: 2025-11-22

---

## 🎯 Vision

Build a **professional-grade APRS monitoring system** for amateur radio operators, enabling real-time tracking of stations, weather data, and messaging via PortaPack H2.

---

## 📡 What is APRS?

APRS (Automatic Packet Reporting System) is a digital communication protocol used worldwide by amateur radio operators for:
- **Position reporting** - GPS tracking of mobile stations (cars, bikes, hikers)
- **Weather stations** - Automated weather data transmission
- **Emergency communication** - Disaster relief coordination
- **Messages** - Short text messaging between stations
- **Telemetry** - Remote sensor data

**Key Differences from ADS-B**:
- ADS-B: Aircraft only, 1090 MHz, global standard
- APRS: Amateur radio, 144.390 MHz (varies by region), customizable data

---

## 🚀 Phase 1: Basic APRS Reception (NOT STARTED)

**Goal**: Receive and display APRS packets on a map

**Timeline**: 2-3 sessions (estimate: 6-10 hours)

### Features
1. **PortaPack integration**
   - Start APRS app via Serial Console
   - Read APRS log file (APRS.TXT)
   - Parse APRS packets

2. **APRS parser**
   - Decode position reports
   - Extract callsign, lat/lon, altitude
   - Parse APRS symbols/icons
   - Extract comment field

3. **Web dashboard**
   - Map with station markers
   - Station list table
   - Live mode (serial monitoring)
   - Replay mode (local cache)

4. **Station tracking**
   - Plot stations on map
   - Show callsign labels
   - Display symbol/icon
   - Track position history

### Technical Approach
- Create `src/claude_sdr/parsers/aprs.py` (based on adsb.py structure)
- APRS packet format: `CALLSIGN>DIGI1,DIGI2:!DDMM.mmN/DDDMM.mmW$comment`
- Use ax25 library for packet decoding (if needed)
- Map markers: Different colors per station type (mobile, fixed, weather)

### Success Criteria
- ✅ APRS packets decoded correctly
- ✅ Stations plotted on map with correct symbols
- ✅ Live mode receives packets in real-time
- ✅ Replay mode works from cached log

---

## 🗺️ Phase 2: Station Information (FUTURE)

**Goal**: Display detailed station info and metadata

**Timeline**: 1-2 sessions (estimate: 3-5 hours)

### Features
1. **Station info panel**
   - Click marker to show details
   - Callsign, name, location
   - QRZ.com lookup integration
   - Equipment info (from comment field)

2. **Symbol decoding**
   - Map APRS symbols to icons
   - Primary/alternate symbol tables
   - Custom overlay characters

3. **Distance calculations**
   - Distance from home station
   - Bearing to station
   - Range circles on map

### Success Criteria
- ✅ Info panel shows correct data
- ✅ Symbols display correctly
- ✅ Distance/bearing accurate

---

## 📊 Phase 3: Weather & Telemetry (FUTURE)

**Goal**: Display weather station data and telemetry

**Timeline**: 2-3 sessions (estimate: 5-8 hours)

### Features
1. **Weather station support**
   - Parse weather reports
   - Display temperature, wind, pressure
   - Weather graphs over time
   - Alert on severe weather

2. **Telemetry display**
   - Decode telemetry packets
   - Graph sensor values
   - Battery voltage monitoring
   - Custom telemetry definitions

### Success Criteria
- ✅ Weather data displayed correctly
- ✅ Graphs show historical data
- ✅ Telemetry values accurate

---

## 💬 Phase 4: Messaging (FUTURE)

**Goal**: Display and send APRS messages

**Timeline**: 2-3 sessions (estimate: 5-8 hours)

### Features
1. **Message display**
   - Show received messages
   - Message history per station
   - Alert on new messages
   - Bulletin board support

2. **Message sending** (if PortaPack TX supported)
   - Send messages to specific callsigns
   - Acknowledge received messages
   - Group messages

### Success Criteria
- ✅ Messages displayed correctly
- ✅ Message history preserved
- ✅ Alerts work

---

## 🌐 Phase 5: APRS-IS Integration (FUTURE)

**Goal**: Connect to worldwide APRS-IS network

**Timeline**: 2-3 sessions (estimate: 4-6 hours)

### Features
1. **APRS-IS gateway**
   - Forward received packets to APRS-IS
   - Receive packets from APRS-IS
   - Filter by distance/callsign
   - Compare local RF vs internet

2. **Global coverage**
   - Show stations beyond RF range
   - Internet-gated stations (I-gates)
   - Propagation path analysis

### Success Criteria
- ✅ APRS-IS connection stable
- ✅ Packets forwarded correctly
- ✅ Filters work as expected

---

## 🎯 Success Metrics

**Phase 1 Target**:
- 📍 APRS packets decoded
- 📍 Stations plotted on map
- 📍 Live mode working
- 📍 Replay mode working

**Phase 3 Target**:
- 📍 Weather data displayed
- 📍 Messages shown
- 📍 100+ stations trackable

**Phase 5 Target**:
- 📍 APRS-IS integration
- 📍 Global coverage
- 📍 Mobile-responsive UI

---

## 🔗 Related Documents

- [TODO.md](TODO.md) - Detailed task list
- [SESSION-PROMPT.md](SESSION-PROMPT.md) - Claude Code start prompt
- [../../TODO.md](../../TODO.md) - Global TODO
- [../../README.md](../../README.md) - Project overview

---

## 📚 External Resources

**APRS Protocol**:
- [APRS 101 Specification (PDF)](http://www.aprs.org/doc/APRS101.PDF)
- [APRS.org](http://www.aprs.org/)
- [APRS-IS Network](https://www.aprs-is.net/)

**PortaPack APRS**:
- [Mayhem APRS-RX Wiki](https://github.com/portapack-mayhem/mayhem-firmware/wiki/APRS-RX)
- [PortaPack Serial Console API](../../research/portapack-serial-console.md)

**Amateur Radio**:
- [QRZ.com](https://www.qrz.com/) - Callsign lookup
- [APRS.fi](https://aprs.fi/) - Live APRS tracking map

---

**Maintained by**: Robin (RetryR)
**Last Review**: 2025-11-22
**Next Review**: After Phase 1 starts
