# BTLE-RX App - Mini Roadmap

**App**: Bluetooth Low Energy - Receive Only
**Current Version**: 0.0.0 (Not Started)
**Last Updated**: 2025-11-22

---

## 🎯 Vision

Build a **BLE device discovery and tracking system** for detecting and analyzing Bluetooth Low Energy devices, beacons, and IoT sensors.

---

## 📡 What is BTLE-RX?

**BTLE** (Bluetooth Low Energy) is a wireless communication protocol for low-power devices. The RX mode passively listens for advertising packets from:
- Smartwatches, fitness trackers
- Apple AirTags, Tile trackers
- iBeacons, Eddystone beacons
- IoT sensors, smart home devices

**Technical Details**:
- **Frequency**: 2.4 GHz (channels 37, 38, 39)
- **Advertising packets**: Broadcasted by BLE devices
- **MAC address**: Unique device identifier
- **RSSI**: Signal strength (estimate proximity)

---

## 🚀 Phase 1: Basic BLE Detection (NOT STARTED)

**Goal**: Detect and list BLE devices

**Timeline**: 2-3 sessions (estimate: 5-8 hours)

### Features
- PortaPack BTLE-RX integration
- BLE packet decoder
- Device discovery list
- RSSI monitoring
- Device name display

---

## 🎨 Phase 2: Beacon Support (FUTURE)

**Goal**: Support iBeacon and Eddystone

**Timeline**: 1-2 sessions (estimate: 3-5 hours)

### Features
- iBeacon decoding (UUID, Major, Minor)
- Eddystone decoding (URL, UID, TLM)
- Beacon filtering
- Proximity zones (immediate, near, far)

---

## 🔗 Related Documents

- [TODO.md](TODO.md)
- [SESSION-PROMPT.md](SESSION-PROMPT.md)

---

**Maintained by**: Robin (RetryR)
**Last Review**: 2025-11-22
