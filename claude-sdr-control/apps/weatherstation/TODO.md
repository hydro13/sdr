# WeatherStation App - TODO List

**App**: Weather Station Receiver
**Status**: 🔴 Not Started (Planning Phase)
**Last Updated**: 2025-11-22

---

## 📡 What is WeatherStation Receiver?

Weather station receiver for decoding transmissions from consumer weather stations:
- Acurite weather stations
- Ambient Weather stations
- Fine Offset stations
- LaCrosse weather stations
- Oregon Scientific stations
- And many more...

**Frequency**: Typically 433 MHz, 868 MHz, 915 MHz (varies by region and model)

**Data Transmitted**:
- Temperature (indoor/outdoor)
- Humidity
- Barometric pressure
- Wind speed and direction
- Rainfall
- UV index
- Station ID

---

## ✅ COMPLETED

**None yet** - This app is in planning phase.

---

## 🔥 HIGH PRIORITY (Phase 1: Basic Weather Data Reception)

### Core Functionality
- [ ] **Serial Console integration** - Control PortaPack Weather Station app
- [ ] **Protocol decoder** - Support multiple weather station protocols
- [ ] **Weather data parsing** - Extract temperature, humidity, pressure, wind, rain
- [ ] **Station identification** - Detect and track individual weather stations
- [ ] **Live monitoring** - Real-time weather data display
- [ ] **Replay mode** - Playback saved weather logs

### Data Display
- [ ] **Weather dashboard** - Display current conditions
- [ ] **Temperature graph** - Show temperature over time
- [ ] **Humidity graph** - Show humidity over time
- [ ] **Wind display** - Speed and direction (compass rose)
- [ ] **Rainfall tracking** - Cumulative rainfall
- [ ] **Barometric pressure** - Trend indicator (rising/falling)
- [ ] **Station list** - Table of detected weather stations

---

## 🎨 MEDIUM PRIORITY (Phase 2: Data Visualization)

### Dashboard Improvements
- [ ] **Multiple stations** - Track multiple weather stations simultaneously
- [ ] **Historical data** - Save and browse past weather data
- [ ] **Export data** - Download as CSV/JSON for analysis
- [ ] **Weather alerts** - Alert on temperature/humidity thresholds
- [ ] **Comparison view** - Compare multiple stations

### Graphs & Charts
- [ ] **24-hour graphs** - Temperature/humidity over 24 hours
- [ ] **Wind rose** - Directional wind distribution
- [ ] **Pressure trend** - Barometer rising/falling indicator
- [ ] **Rain accumulation** - Daily/weekly/monthly totals

---

## 🔧 LOW PRIORITY (Phase 3: Integration)

### Integration Features
- [ ] **Weather API integration** - Compare with official weather data
- [ ] **Home Assistant** - Publish to Home Assistant MQTT
- [ ] **Grafana** - Export to Grafana for visualization
- [ ] **Calibration** - Calibrate sensors against known values

---

## 💡 FUTURE IDEAS

- [ ] **Protocol identification** - Auto-detect weather station protocol
- [ ] **Station database** - Store known weather station models
- [ ] **Weather forecast** - Predict weather from pressure trends
- [ ] **Lightning detection** - Detect lightning sensors (if supported)
- [ ] **Soil moisture** - Support for garden sensors

---

## 🐛 Known Issues

**None yet** - App not started.

---

## 🔗 Related Files

**Documentation**:
- [ROADMAP.md](ROADMAP.md) - WeatherStation app mini-roadmap
- [SESSION-PROMPT.md](SESSION-PROMPT.md) - Claude Code start prompt
- [../../TODO.md](../../TODO.md) - Global TODO list

**External References**:
- [rtl_433](https://github.com/merbanan/rtl_433) - Popular weather station decoder (reference)
- [PortaPack Weather Station Wiki](https://github.com/portapack-mayhem/mayhem-firmware/wiki/Weather-Station)
- [Weather Station Protocols](https://github.com/merbanan/rtl_433/tree/master/src/devices) - Protocol specs

---

**Maintained by**: Robin (RetryR)
**Last Review**: 2025-11-22
**Next Review**: After Phase 1 implementation starts
