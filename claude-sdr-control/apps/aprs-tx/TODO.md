# APRS-TX App - TODO List

**App**: APRS (Amateur Packet Reporting System) - Transmit Only
**Status**: 🔴 Not Started (Planning Phase)
**Last Updated**: 2025-11-22

---

## 📡 What is APRS-TX?

APRS transmitter for sending position reports, messages, and telemetry via amateur radio:
- Beacon your GPS position
- Send messages to other stations
- Transmit weather data
- Report telemetry

**Frequency**: 144.390 MHz (North America), 144.800 MHz (Europe)
**Requires**: Amateur radio license!

---

## 🔥 HIGH PRIORITY (Phase 1: Basic Position Beaconing)

### Core Functionality
- [ ] **Serial Console integration** - Control PortaPack APRS-TX app
- [ ] **Position beacon** - Transmit GPS coordinates
- [ ] **Beacon configuration** - Set callsign, symbol, comment
- [ ] **Interval control** - Beacon every N minutes
- [ ] **Manual beacon** - Trigger immediate transmission
- [ ] **Beacon history** - Log sent beacons

---

## 🎨 MEDIUM PRIORITY (Phase 2: Messaging)

### Message Features
- [ ] **Send messages** - Text messages to callsigns
- [ ] **Message templates** - Pre-defined messages
- [ ] **Message acknowledgment** - Request/receive ACKs

---

## 🔧 LOW PRIORITY (Phase 3: Advanced Features)

### Advanced Features
- [ ] **Weather reporting** - Send weather station data
- [ ] **Telemetry transmission** - Custom telemetry packets
- [ ] **Object reporting** - Report fixed objects
- [ ] **Status messages** - Broadcast status updates

---

## 🔗 Related Files

**Documentation**:
- [ROADMAP.md](ROADMAP.md)
- [SESSION-PROMPT.md](SESSION-PROMPT.md)
- [../../TODO.md](../../TODO.md)

---

**Maintained by**: Robin (RetryR)
**Last Review**: 2025-11-22
