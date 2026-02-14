# Sonde App - TODO List

**App**: Weather Balloon (Radiosonde) Tracking
**Status**: 🔴 Not Started (Planning Phase)
**Last Updated**: 2025-11-22

---

## 📡 What is Radiosonde Tracking?

Radiosondes are small weather instruments carried by weather balloons, transmitting:
- GPS position (latitude, longitude, altitude)
- Temperature, humidity, pressure
- Wind speed and direction
- Telemetry data

**Frequency**: 400-406 MHz (varies by region)
**Common types**: RS41, RS92, DFM, M10, iMet

---

## ✅ COMPLETED

**None yet** - This app is in planning phase.

---

## 🔥 HIGH PRIORITY (Phase 1: Basic Radiosonde Tracking)

### Core Functionality
- [ ] **Serial Console integration** - Control PortaPack Sonde app
- [ ] **Sonde decoder** - Decode RS41, RS92, DFM, M10, iMet
- [ ] **Position tracking** - Track balloon GPS coordinates
- [ ] **Altitude graph** - Show balloon ascent/descent
- [ ] **Live mode** - Real-time balloon tracking
- [ ] **Replay mode** - Playback saved sonde logs

### Data Display
- [ ] **Balloon position on map** - Plot current position
- [ ] **Flight path trail** - Show ascent path
- [ ] **Telemetry dashboard** - Temperature, humidity, pressure
- [ ] **Altitude profile** - Graph altitude over time
- [ ] **Predicted landing** - Calculate landing zone (if possible)

---

## 🎨 MEDIUM PRIORITY (Phase 2: Advanced Features)

### Dashboard Improvements
- [ ] **Multiple balloons** - Track multiple sondes simultaneously
- [ ] **Sonde info panel** - Detailed telemetry data
- [ ] **Burst detection** - Alert when balloon bursts (max altitude)
- [ ] **Landing prediction** - Use wind data to predict landing zone
- [ ] **Distance/bearing** - Show distance and bearing to balloon

### Map Features
- [ ] **Auto-zoom to balloon** - Zoom map to fit flight path
- [ ] **Range circles** - Show estimated radio range
- [ ] **Predicted path overlay** - Show predicted descent path
- [ ] **Landing zone marker** - Mark predicted landing spot

---

## 🔧 LOW PRIORITY (Phase 3: Recovery Features)

### Recovery Tools
- [ ] **Turn-by-turn directions** - Navigate to landing zone
- [ ] **Offline maps** - Support for offline navigation
- [ ] **Export KML** - Export flight path for Google Earth
- [ ] **Recovery checklist** - Sonde recovery workflow

### Integration
- [ ] **SondeHub integration** - Upload to SondeHub network
- [ ] **APRS integration** - Cross-reference with APRS data
- [ ] **Weather overlay** - Show weather conditions on map

---

## 💡 FUTURE IDEAS

- [ ] **Multiple sonde types** - Support all radiosonde types
- [ ] **Automatic frequency scanning** - Auto-detect active sondes
- [ ] **Alert system** - Notify when new balloon detected
- [ ] **Historical data** - Browse past sonde flights
- [ ] **Community features** - Share sonde findings with other trackers

---

## 🐛 Known Issues

**None yet** - App not started.

---

## 🔗 Related Files

**Documentation**:
- [ROADMAP.md](ROADMAP.md) - Sonde app mini-roadmap
- [SESSION-PROMPT.md](SESSION-PROMPT.md) - Claude Code start prompt
- [../../TODO.md](../../TODO.md) - Global TODO list

**External References**:
- [Radiosonde Wikipedia](https://en.wikipedia.org/wiki/Radiosonde)
- [SondeHub](https://sondehub.org/) - Global radiosonde tracking network
- [PortaPack Sonde Wiki](https://github.com/portapack-mayhem/mayhem-firmware/wiki/Radiosonde)

---

**Maintained by**: Robin (RetryR)
**Last Review**: 2025-11-22
**Next Review**: After Phase 1 implementation starts
