# BTLE-RX App - TODO List

**App**: Bluetooth Low Energy - Receive Only
**Status**: 🔴 Not Started (Planning Phase)
**Last Updated**: 2025-11-22

---

## 📡 What is BTLE-RX?

BTLE (Bluetooth Low Energy) receiver for detecting and analyzing BLE devices:
- Fitness trackers, smartwatches
- Beacons (iBeacon, Eddystone)
- IoT sensors
- Smart home devices
- Tile trackers, AirTags

**Frequency**: 2.4 GHz (channels 37, 38, 39 for advertising)

---

## 🔥 HIGH PRIORITY (Phase 1: Basic BLE Detection)

### Core Functionality
- [ ] **Serial Console integration** - Control PortaPack BTLE-RX app
- [ ] **BLE packet decoder** - Decode advertising packets
- [ ] **Device discovery** - List nearby BLE devices
- [ ] **Device tracking** - Track device MAC addresses
- [ ] **RSSI monitoring** - Signal strength tracking
- [ ] **Live mode** - Real-time BLE monitoring

### Data Display
- [ ] **Device list** - Table of detected devices
- [ ] **MAC address display** - Show device addresses
- [ ] **Device name** - Show advertised name (if available)
- [ ] **RSSI graph** - Signal strength over time
- [ ] **Proximity estimation** - Estimate distance from RSSI

---

## 🎨 MEDIUM PRIORITY (Phase 2: Beacon Support)

### Beacon Features
- [ ] **iBeacon detection** - Apple iBeacon support
- [ ] **Eddystone detection** - Google Eddystone support
- [ ] **UUID filtering** - Filter by beacon UUID
- [ ] **Major/Minor values** - Display iBeacon identifiers
- [ ] **Telemetry data** - Eddystone-TLM support

---

## 🔧 LOW PRIORITY (Phase 3: Advanced Analysis)

### Analysis Features
- [ ] **Manufacturer data** - Decode manufacturer-specific data
- [ ] **Service UUIDs** - Display advertised services
- [ ] **Advertising interval** - Calculate packet rate
- [ ] **Device fingerprinting** - Identify device types
- [ ] **Historical data** - Track devices over time

---

## 💡 FUTURE IDEAS

- [ ] **AirTag detection** - Detect Apple AirTags
- [ ] **Tile tracker detection** - Detect Tile trackers
- [ ] **Anti-stalking alerts** - Alert on tracking devices
- [ ] **Proximity alerts** - Notify when device enters/leaves range
- [ ] **BLE mesh support** - Analyze BLE mesh networks

---

## 🔗 Related Files

**Documentation**:
- [ROADMAP.md](ROADMAP.md)
- [SESSION-PROMPT.md](SESSION-PROMPT.md)
- [../../TODO.md](../../TODO.md)

**External References**:
- [BLE Specification](https://www.bluetooth.com/specifications/specs/)
- [PortaPack BTLE-RX Wiki](https://github.com/portapack-mayhem/mayhem-firmware/wiki/BTLE-RX)

---

**Maintained by**: Robin (RetryR)
**Last Review**: 2025-11-22
