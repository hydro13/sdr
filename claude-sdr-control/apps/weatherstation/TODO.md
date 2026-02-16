# WeatherStation App - TODO List

**App**: Weather Station Receiver
**Status**: PRODUCTION (REPLAY + LIVE mode)
**Last Updated**: 2026-02-16

---

## What is WeatherStation Receiver?

Weather station receiver for decoding transmissions from consumer weather stations:

- Acurite, Fine Offset, LaCrosse, Oregon Scientific
- Temperature, humidity, pressure, wind, rain, UV
- 433/868/915 MHz ISM bands

---

## COMPLETED

- [x] **Weather Parser** - `src/claude_sdr/parsers/weatherstation.py`
  - WeatherSensor and WeatherReading dataclasses
  - Temperature, humidity, pressure, wind speed/gust/direction, rain, UV
  - History tracking (last 1440 readings = 24h at 1/min)
  - Multi-sensor support with per-sensor history
  - Battery status tracking
- [x] **Dashboard** - `static/weatherstation-dashboard.html`
  - 6 weather cards (temp, humidity, pressure, wind, direction, rain)
  - Wind direction compass arrow with CSS rotation
  - Chart.js temperature 24h line chart (multi-sensor)
  - Chart.js humidity chart
  - Sensor table with color-coded temps and battery status
- [x] **Server Integration** - `sdr_web_server.py`
  - WebSocket endpoint `/ws/weatherstation`
  - REST API `/api/v1/weather/sensors`, `/api/v1/weather/sensor/{id}/history`
  - Background update loop (REPLAY + LIVE mode)
- [x] **Sample Data** - `logs/WEATHER/WEATHER.TXT`
  - 4320 entries: 24h x 3 sensors with realistic daily curves
  - Temperature sine wave (3-13C), humidity inverse, pressure oscillation
- [x] **LIVE Mode** - `portapack.py:read_weatherstation_log()`
  - Serial reading from PortaPack `LOGS/WEATHER/WEATHER.TXT`

---

## TODO (Phase 2: Enhancements)

- [ ] **Pressure trend** - Rising/falling indicator
- [ ] **Wind rose** - Directional wind distribution chart
- [ ] **Rain accumulation** - Daily/weekly totals
- [ ] **Weather alerts** - Temperature/humidity threshold notifications
- [ ] **Export data** - Download as CSV/JSON
- [ ] **Home Assistant** - MQTT integration

---

## Related Files

- Parser: `src/claude_sdr/parsers/weatherstation.py`
- Dashboard: `static/weatherstation-dashboard.html`
- Sample data: `logs/WEATHER/WEATHER.TXT`
- PortaPack app: `weatherstation`

---

**Maintained by**: Robin (RetryR)
**Last Review**: 2026-02-16
