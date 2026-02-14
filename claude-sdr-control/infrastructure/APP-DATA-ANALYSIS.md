# App Data Analysis - All 12 PortaPack Apps

**Purpose**: Comprehensive analysis of data needs for all apps to design generic database schema

**Created**: 2025-11-22
**Status**: Analysis Complete

---

## 📊 Data Categories (Cross-App Patterns)

All apps share these common data needs:

1. **App Settings** - App-specific configuration
2. **Runtime Records** - Data generated during operation
3. **Files/Logs** - Binary data, raw logs
4. **User Notes** - User annotations per app or record
5. **Favorites** - User-marked important items
6. **Historical Data** - Past sessions, tracks, captures

---

## ✈️ 1. ADS-B (Aircraft Tracking)

**Status**: Production (complete)

**Data Types**:
- **Settings**: map_zoom, auto_follow, replay_speed, update_interval
- **Runtime Records**:
  - Aircraft (ICAO, callsign, position, altitude, speed, heading)
  - Flight tracks (waypoint history)
  - Sessions (date, aircraft count, frames received)
- **Files**:
  - Raw logs (ADSB.TXT, ~7601 lines)
  - Exports (KML, GPX, JSON)
  - Screenshots
- **User Notes**:
  - Per aircraft (e.g., "This is a regular Brussels-London flight")
  - Per track (e.g., "Unusual flight path")
- **Favorites**:
  - Favorite aircraft (by ICAO)
  - Favorite tracks
- **Historical Data**:
  - Aircraft database (ICAO → registration, type, operator)
  - Track archive (past flights)

**Storage Needs**: ~1MB per day (logs), 10-50KB per track

---

## 📡 2. APRS-RX (Amateur Radio Position Reports - Receive)

**Status**: Planning

**Data Types**:
- **Settings**: frequency, call_sign, ssid, filter_range_km
- **Runtime Records**:
  - Stations (callsign, position, altitude, comment)
  - Messages (from, to, message text, timestamp)
  - Telemetry (weather data, battery voltage)
- **Files**:
  - Raw logs (APRS.TXT)
  - Position history exports
- **User Notes**:
  - Per station (e.g., "This is my home station, QTH: JO20KF")
  - Per message
- **Favorites**:
  - Favorite stations
  - Important messages
- **Historical Data**:
  - Station database (callsign → name, location, equipment)
  - Message archive

**Storage Needs**: ~500KB per day (logs), similar to ADS-B

---

## 📤 3. APRS-TX (Amateur Radio Position Reports - Transmit)

**Status**: Planning

**Data Types**:
- **Settings**: my_callsign, my_ssid, my_position, beacon_interval
- **Runtime Records**:
  - Sent beacons (timestamp, position, comment)
  - Sent messages (to, message, acknowledged)
- **Files**:
  - Transmission logs
- **User Notes**:
  - Per beacon configuration
- **Favorites**:
  - Saved beacon templates
  - Frequent contacts
- **Historical Data**:
  - Transmission history
  - Message archive

**Storage Needs**: ~100KB per day (mostly config, minimal logs)

---

## 📲 4. BTLE-RX (Bluetooth Low Energy Receiver)

**Status**: Planning

**Data Types**:
- **Settings**: scan_duration, filter_manufacturer, show_unknown
- **Runtime Records**:
  - Devices (MAC address, name, manufacturer, signal strength)
  - Advertisement packets (raw data, timestamp)
  - Services discovered (UUID, characteristics)
- **Files**:
  - Raw packet captures (PCAP format)
  - Device database exports
- **User Notes**:
  - Per device (e.g., "This is my smartwatch")
  - Per manufacturer
- **Favorites**:
  - Known devices
  - Devices of interest
- **Historical Data**:
  - Device sightings (MAC → timestamps, locations)
  - Manufacturer database

**Storage Needs**: ~2MB per day (many devices in urban areas)

---

## 📟 5. POCSAG-TX (Pager Transmitter)

**Status**: Planning

**Data Types**:
- **Settings**: frequency, baud_rate, function_bits
- **Runtime Records**:
  - Sent messages (address, message text, timestamp)
  - Transmission queue
- **Files**:
  - Message templates
  - Transmission logs
- **User Notes**:
  - Per template
- **Favorites**:
  - Saved templates
  - Frequent addresses
- **Historical Data**:
  - Transmission history

**Storage Needs**: ~50KB per day (text messages only)

---

## 📻 6. RDS (FM Radio Data Decoder)

**Status**: Planning

**Data Types**:
- **Settings**: frequency_range, scan_interval, show_station_logos
- **Runtime Records**:
  - Stations (frequency, PI code, name, program type)
  - Radio text messages (RT)
  - Alternative frequencies (AF list)
- **Files**:
  - Station logos (PNG)
  - Raw RDS data captures
- **User Notes**:
  - Per station (e.g., "Best signal at 95.5 FM")
- **Favorites**:
  - Favorite stations
- **Historical Data**:
  - Station database (frequency → name, format, coverage)
  - Scan results archive

**Storage Needs**: ~200KB per day (logs), ~500KB (station logos)

---

## 🎈 7. Sonde (Weather Balloon Decoder)

**Status**: Planning

**Data Types**:
- **Settings**: frequency, sonde_type, auto_track
- **Runtime Records**:
  - Balloons (serial number, position, altitude, temperature, pressure, humidity)
  - Flight paths (tracks)
  - Burst events (max altitude, landing prediction)
- **Files**:
  - Raw telemetry logs
  - Track exports (KML, GPX)
- **User Notes**:
  - Per launch (e.g., "Meteorological service, Brussels")
  - Per balloon type
- **Favorites**:
  - Tracked launches
- **Historical Data**:
  - Launch database (date, location, max altitude, duration)
  - Landing predictions vs. actual

**Storage Needs**: ~100KB per flight, ~1MB per day

---

## 🌡️ 8. WeatherStation (Weather Station Decoder)

**Status**: Planning

**Data Types**:
- **Settings**: frequency_range, station_types, update_interval
- **Runtime Records**:
  - Stations (ID, position, manufacturer)
  - Weather data (temperature, humidity, pressure, wind speed, rain)
  - Time series (historical readings)
- **Files**:
  - CSV exports (time series data)
  - Graphs (temperature, pressure plots)
- **User Notes**:
  - Per station (e.g., "This is the airport station")
- **Favorites**:
  - Monitored stations
- **Historical Data**:
  - Weather database (station → readings over time)
  - Statistics (min/max temp, rainfall totals)

**Storage Needs**: ~500KB per day (time series data)

---

## 🎛️ 9. SigGen (Signal Generator)

**Status**: Planning

**Data Types**:
- **Settings**: frequency, amplitude, modulation, waveform
- **Runtime Records**:
  - Presets (saved signal configurations)
  - Generation sessions (start/stop times, duration)
- **Files**:
  - Waveform files (I/Q samples)
  - Preset exports
- **User Notes**:
  - Per preset (e.g., "Test signal for antenna tuning")
- **Favorites**:
  - Favorite presets
- **Historical Data**:
  - Usage history (which presets used when)

**Storage Needs**: ~10MB per waveform file, minimal logs

---

## 👁️ 10. Looking Glass (Spectrum Analyzer)

**Status**: Planning

**Data Types**:
- **Settings**: frequency_range, resolution_bw, averaging, waterfall_speed
- **Runtime Records**:
  - Scans (frequency range, timestamp, peak signals)
  - Signal events (new signals detected, signal disappeared)
  - Waterfall captures (time-frequency heatmap)
- **Files**:
  - Waterfall screenshots (PNG)
  - CSV exports (frequency → power)
  - I/Q recordings
- **User Notes**:
  - Per scan (e.g., "Cellular band scan, 850MHz")
  - Per signal (e.g., "This is my local repeater")
- **Favorites**:
  - Saved frequency ranges
  - Interesting signals
- **Historical Data**:
  - Scan archive
  - Signal activity timeline

**Storage Needs**: ~5MB per waterfall capture, ~100KB per scan

---

## 🔍 11. Recon (Frequency Scanner)

**Status**: Planning

**Data Types**:
- **Settings**: frequency_ranges, squelch_level, scan_speed, hold_time
- **Runtime Records**:
  - Frequency hits (frequency, timestamp, signal strength, duration)
  - Active transmissions (current activity)
  - Scan sessions (date, ranges scanned, hits found)
- **Files**:
  - Hit logs (CSV, JSON)
  - Audio recordings (if enabled)
- **User Notes**:
  - Per frequency (e.g., "Local police dispatch, 155.475 MHz")
  - Per scan range
- **Favorites**:
  - Known frequencies
  - Interesting ranges
- **Historical Data**:
  - Frequency database (frequency → service, location, notes)
  - Activity patterns (which frequencies active when)

**Storage Needs**: ~200KB per day (logs), ~10MB per hour (audio recordings)

---

## 🔓 12. SubGHz (Sub-GHz Decoder)

**Status**: Planning

**Data Types**:
- **Settings**: frequency, modulation, protocols (OOK, FSK, etc.)
- **Runtime Records**:
  - Captured signals (timestamp, frequency, protocol, decoded data)
  - Device database (remote controls, sensors, car keys)
  - Protocol analysis (bit patterns, timing)
- **Files**:
  - Raw signal captures (I/Q samples)
  - Protocol definitions (JSON)
  - Replay files
- **User Notes**:
  - Per captured signal (e.g., "Garage door remote")
  - Per protocol
- **Favorites**:
  - Known devices
  - Saved captures
- **Historical Data**:
  - Capture archive
  - Device database (ID → type, manufacturer, notes)

**Storage Needs**: ~1MB per capture, ~500KB per day (logs)

---

## 📊 Cross-App Data Patterns Summary

**Common Data Types** (All 12 Apps):

| Data Type | Examples | Storage Method |
|-----------|----------|----------------|
| **Settings** | frequency, zoom_level, auto_update | `app_settings` table (JSON) |
| **Runtime Records** | aircraft, stations, devices | `app_data_records` table (JSON) |
| **Files/Logs** | ADSB.TXT, APRS.TXT, PCAP captures | `app_files` table (binary + file_path) |
| **User Notes** | "This is my home station" | `user_notes` table |
| **Favorites** | favorite aircraft, favorite stations | `is_favorite` flag in records |
| **Historical Data** | tracks, scans, captures | Same tables with timestamps |

**Storage Estimates** (per app per day):

- **Logs**: 50KB - 5MB
- **Captures**: 0 - 10MB (spectrum analyzer, audio)
- **Time Series**: 100KB - 2MB (weather stations)
- **Database Growth**: ~10MB per month average (all apps combined)

---

## 🗄️ Database Schema Design Conclusions

**Generic Tables Work for ALL Apps!**

1. **`app_settings`** - App-specific configuration (JSON)
2. **`app_data_records`** - Runtime records (JSON, flexible schema)
3. **`app_files`** - Binary data + file paths
4. **`user_notes`** - User annotations
5. **(Optional) App-specific tables** - For performance (e.g., `adsb_aircraft`, `adsb_tracks`)

**Why JSON Works**:
- Each app has unique data fields
- Flexible schema (no migrations when app adds new fields)
- Still queryable (SQLite JSON functions)
- Easy to export/import

**When to Add Dedicated Tables**:
- Frequently queried data (e.g., aircraft lookup by ICAO)
- Large datasets (>10,000 records)
- Type safety needed (e.g., lat/lon as REAL not TEXT)
- Complex queries (joins, aggregations)

**Migration Strategy**:
1. **Start**: Use generic tables (`app_data_records`, `app_files`)
2. **Measure**: Track query performance
3. **Optimize**: Add dedicated tables for hot data (e.g., `adsb_aircraft`)
4. **Migrate**: Move data from generic → dedicated (keep both for compatibility)

---

## ✅ Validation Against ADS-B (Production App)

**ADS-B Current Data** (analyzed from production code):
- ✅ Aircraft tracking → `app_data_records` (record_type='aircraft')
- ✅ Flight tracks → `app_data_records` (record_type='track') OR `adsb_tracks` (dedicated)
- ✅ Raw logs (ADSB.TXT) → `app_files` (file_type='raw_log')
- ✅ Exports (KML/GPX) → `app_files` (file_type='export')
- ✅ User notes → `user_notes` (per aircraft or track)
- ✅ App settings → `app_settings` (map zoom, replay speed, etc.)

**Conclusion**: Generic schema handles ADS-B completely! ✅

---

## 🚀 Next Steps

1. ✅ App data analysis complete
2. ⏳ Extend database models (add `app_settings`, `app_data_records`, `app_files`, `user_notes`)
3. ⏳ Create migration path for ADS-B (ADSB.TXT → database)
4. ⏳ Document API endpoints for app data
5. ⏳ Update WEB-SERVER-README with app data architecture

---

**Maintained by**: Claude Code (Gen 11)
**Reviewed by**: Robin (RetryR)
**Last Updated**: 2025-11-22
