# APRS-RX App - TODO List

**App**: APRS (Amateur Packet Reporting System) - Receive Only
**Status**: 🔴 Not Started (Planning Phase)
**Last Updated**: 2025-11-22

---

## 📡 What is APRS?

APRS (Automatic Packet Reporting System) is a digital communication protocol used by amateur radio operators to transmit real-time tactical information, including:
- GPS position reports from vehicles, portable radios, weather stations
- Weather station data
- Telemetry data
- Text messages
- Emergency notifications

**Frequency**: Typically 144.390 MHz (North America), 144.800 MHz (Europe)

---

## ✅ COMPLETED

**None yet** - This app is in planning phase.

---

## 🔥 HIGH PRIORITY (Phase 1: Basic APRS Reception)

### Core Functionality
- [ ] **Serial Console integration** - Control PortaPack APRS app via serial
- [ ] **APRS packet parsing** - Decode APRS packets from PortaPack
- [ ] **Station tracking** - Track amateur radio stations by callsign
- [ ] **Position plotting** - Plot station positions on map
- [ ] **Live mode** - Real-time APRS monitoring
- [ ] **Replay mode** - Playback saved APRS logs

### Data Display
- [ ] **Station list** - Table of received stations
- [ ] **Callsign display** - Show callsign on markers
- [ ] **Position history** - Track station movement over time
- [ ] **Message display** - Show APRS text messages
- [ ] **Weather data** - Display weather station reports

---

## 🎨 MEDIUM PRIORITY (Phase 2: UI Enhancements)

### Dashboard Improvements
- [ ] **Station info panel** - Detailed station information
- [ ] **Symbol display** - Show APRS symbol/icon for station type
- [ ] **Altitude display** - Show station altitude (if available)
- [ ] **Speed/heading** - Show mobile station speed and heading
- [ ] **Distance calculation** - Distance from home station
- [ ] **QRZ lookup** - Link to QRZ.com for callsign info

### Map Features
- [ ] **Auto-zoom to stations** - Zoom map to fit all stations
- [ ] **Station trails** - Show movement path for mobile stations
- [ ] **Range circles** - Show estimated radio range
- [ ] **Grid squares** - Display Maidenhead grid overlay
- [ ] **APRS-IS integration** - Compare with APRS-IS network data

---

## 🔧 LOW PRIORITY (Phase 3: Advanced Features)

### Performance
- [ ] **Lazy loading** - Don't load all stations at once
- [ ] **Virtual scrolling** - Handle 1000+ stations
- [ ] **Trail optimization** - Simplify movement paths

### Data Enhancements
- [ ] **Historical data** - Save and browse past APRS activity
- [ ] **Export tracks** - Download as KML/GPX/JSON
- [ ] **Statistics** - Activity graphs, station counts
- [ ] **Filtering** - Filter by callsign prefix, symbol type, distance

### Integration
- [ ] **APRS-IS gateway** - Forward packets to APRS-IS network
- [ ] **Reverse beacon** - Track propagation via reverse beacon network
- [ ] **WSPR integration** - Combine with WSPR app data
- [ ] **Contest logging** - Integration with amateur radio contest tools

---

## 💡 FUTURE IDEAS (Parking Lot)

### Advanced Features
- [ ] **Digipeater mapping** - Visualize APRS digipeater network
- [ ] **Path analysis** - Show packet routing paths
- [ ] **RF coverage map** - Heatmap of received signal strengths
- [ ] **Alert system** - Notify on specific callsigns or keywords
- [ ] **Voice announcements** - TTS for new stations

### AI Features
- [ ] **Natural language search** - "Show me all mobile stations"
- [ ] **Anomaly detection** - Alert on unusual activity
- [ ] **Propagation prediction** - Predict station visibility
- [ ] **Pattern recognition** - Identify regular net schedules

---

## 🐛 Known Issues

**None yet** - App not started.

---

## 📊 Success Metrics

**Target (Phase 1)**:
- [ ] APRS packets decoded correctly
- [ ] Stations plotted on map
- [ ] Live mode working
- [ ] Replay mode functional
- [ ] 60fps smooth animation

**Target (Phase 2)**:
- [ ] 100+ stations trackable
- [ ] Symbol display working
- [ ] Distance calculations accurate
- [ ] Mobile-responsive design

---

## 🔗 Related Files

**Code** (to be created):
- src/claude_sdr/parsers/aprs.py - APRS parser
- static/aprs-dashboard.html - Web dashboard
- (TBD based on implementation)

**Documentation**:
- [ROADMAP.md](ROADMAP.md) - APRS-RX app mini-roadmap
- [SESSION-PROMPT.md](SESSION-PROMPT.md) - Claude Code start prompt
- [../../TODO.md](../../TODO.md) - Global TODO list

**External References**:
- [APRS Protocol Spec](http://www.aprs.org/doc/APRS101.PDF)
- [APRS-IS Network](https://www.aprs-is.net/)
- [PortaPack APRS App](https://github.com/portapack-mayhem/mayhem-firmware/wiki/APRS-RX)

---

**Maintained by**: Robin (RetryR)
**Last Review**: 2025-11-22
**Next Review**: After Phase 1 implementation starts
