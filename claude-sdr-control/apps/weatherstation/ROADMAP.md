# WeatherStation App - Mini Roadmap

**App**: Weather Station Receiver
**Current Version**: 0.0.0 (Not Started)
**Last Updated**: 2025-11-22

---

## 🎯 Vision

Build a **universal weather station receiver and data logger** for decoding transmissions from consumer weather stations and displaying real-time weather data.

---

## 📡 What is Weather Station Reception?

**Consumer weather stations** transmit sensor data wirelessly from outdoor units to indoor displays. By receiving these transmissions with an SDR, we can:
- Monitor weather conditions remotely
- Log historical data
- Track multiple weather stations
- Export data for analysis
- Integrate with home automation

**Common Weather Station Brands**:
- **Acurite** - Popular in North America (433 MHz)
- **Ambient Weather** - Various models (915 MHz, 433 MHz)
- **Fine Offset** - OEM for many brands (433 MHz, 868 MHz, 915 MHz)
- **LaCrosse** - Temperature/humidity sensors (433 MHz, 915 MHz)
- **Oregon Scientific** - Various weather sensors (433 MHz)
- **Nexus** - Temperature/humidity (433 MHz)

**Technical Details**:
- **Frequencies**:
  - 433.92 MHz (Europe, Asia, Australia)
  - 868 MHz (Europe)
  - 915 MHz (North America - ISM band)
- **Modulation**: OOK, FSK, ASK
- **Protocols**: Varies by manufacturer (50+ protocols)
- **Update rate**: 30-60 seconds typically

**Data Types**:
- Temperature (°C/°F)
- Humidity (%)
- Barometric pressure (hPa, inHg)
- Wind speed (km/h, mph, m/s)
- Wind direction (0-360°)
- Rainfall (mm, inches)
- UV index
- Light intensity
- Station ID / Channel number

---

## 🚀 Phase 1: Basic Weather Reception (NOT STARTED)

**Goal**: Receive and decode weather station transmissions

**Timeline**: 2-3 sessions (estimate: 6-10 hours)

### Features
1. **PortaPack integration**
   - Start Weather Station app via Serial Console
   - Read weather data stream
   - Support common protocols (Acurite, Fine Offset, LaCrosse)

2. **Weather data parser**
   - Decode temperature, humidity
   - Decode pressure, wind, rain (if available)
   - Extract station ID
   - Timestamp all readings

3. **Web dashboard**
   - Current weather display
   - Temperature/humidity graphs
   - Wind display (speed + direction)
   - Station list table
   - Live updates via WebSocket

4. **Data logging**
   - Save weather data to database
   - Historical data retrieval
   - Export as CSV/JSON

### Technical Approach
- Create `src/claude_sdr/parsers/weatherstation.py`
- Support protocol auto-detection (if possible)
- Handle multiple weather station protocols:
  - Acurite 5-in-1, 592TXR, Tower sensors
  - Fine Offset WH24, WH25, WH65B
  - LaCrosse TX141, WS7000
- Database: SQLite for weather data storage
- Dataclass for weather readings

### Success Criteria
- ✅ Weather data decoded correctly
- ✅ Temperature/humidity displayed
- ✅ Graphs show historical data
- ✅ Multiple stations trackable
- ✅ Data logged to database

---

## 🎨 Phase 2: Data Visualization (FUTURE)

**Goal**: Advanced weather data visualization

**Timeline**: 2-3 sessions (estimate: 5-8 hours)

### Features
1. **Advanced graphs**
   - 24-hour temperature trend
   - Humidity vs temperature correlation
   - Barometric pressure trend (weather prediction)
   - Wind rose diagram

2. **Weather alerts**
   - Temperature threshold alerts
   - Humidity alerts (mold risk)
   - Wind speed alerts
   - Rapid pressure change alerts (storm warning)

3. **Comparison view**
   - Compare multiple stations
   - Indoor vs outdoor
   - Historical comparison (same day last year)

### Success Criteria
- ✅ Advanced graphs working
- ✅ Alerts functional
- ✅ Comparison view useful

---

## 🌐 Phase 3: Integration (FUTURE)

**Goal**: Integrate with other systems

**Timeline**: 1-2 sessions (estimate: 3-5 hours)

### Features
1. **Home Assistant integration**
   - Publish weather data to MQTT
   - Create HA entities for sensors
   - Dashboard integration

2. **Weather API comparison**
   - Compare with OpenWeatherMap
   - Calibration assistance
   - Accuracy verification

3. **Grafana export**
   - Export data to Grafana
   - Custom dashboards
   - Long-term trend analysis

### Success Criteria
- ✅ MQTT publishing working
- ✅ Home Assistant integration functional
- ✅ Grafana dashboards created

---

## 🎯 Success Metrics

**Phase 1 Target**:
- 📍 Weather data decoded
- 📍 Temp/humidity displayed
- 📍 Graphs working
- 📍 Data logged

**Phase 2 Target**:
- 📍 Advanced graphs
- 📍 Alerts functional
- 📍 Multiple stations compared

**Phase 3 Target**:
- 📍 MQTT integration
- 📍 Home Assistant working
- 📍 Grafana export functional

---

## 🔗 Related Documents

- [TODO.md](TODO.md) - Detailed task list
- [SESSION-PROMPT.md](SESSION-PROMPT.md) - Claude Code start prompt
- [../../TODO.md](../../TODO.md) - Global TODO
- [../../README.md](../../README.md) - Project overview

---

## 📚 External Resources

**Weather Station Protocols**:
- [rtl_433](https://github.com/merbanan/rtl_433) - Reference decoder (600+ device protocols)
- [rtl_433 Protocol List](https://github.com/merbanan/rtl_433/tree/master/src/devices) - Protocol specifications
- [Weather Station Hacking](https://github.com/lucsmall/BetterWeatherStation) - Reverse engineering guides

**PortaPack Weather Station**:
- [PortaPack Weather Station Wiki](https://github.com/portapack-mayhem/mayhem-firmware/wiki/Weather-Station)
- [PortaPack Serial Console API](../../research/portapack-serial-console.md)

**Integration**:
- [Home Assistant MQTT](https://www.home-assistant.io/integrations/mqtt/)
- [OpenWeatherMap API](https://openweathermap.org/api)
- [Grafana](https://grafana.com/)

---

**Maintained by**: Robin (RetryR)
**Last Review**: 2025-11-22
**Next Review**: After Phase 1 starts
