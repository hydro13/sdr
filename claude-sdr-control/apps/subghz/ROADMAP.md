# SubGHz App - Mini Roadmap

**App**: SubGHz (Sub-Gigahertz Communication)
**Current Version**: 0.0.0 (Not Started)
**Last Updated**: 2025-11-22

---

## 🎯 Vision

Build a **SubGHz transceiver** for capturing, analyzing, and replaying sub-gigahertz wireless signals used by IoT devices, remote controls, and sensors.

---

## 📡 What is SubGHz?

**SubGHz** refers to wireless communication below 1 GHz, widely used for low-power, long-range applications.

**Common Devices**:
- **Car key fobs** - Remote lock/unlock (315/433 MHz)
- **Garage door openers** - Remote control (300-390 MHz, 433 MHz)
- **Wireless doorbells** - Simple button → receiver (433 MHz)
- **Weather stations** - Outdoor sensors → display (433/868/915 MHz)
- **Smart home sensors** - Door/window/motion sensors (433/868/915 MHz)
- **LoRa devices** - Long-range IoT communication (868/915 MHz)
- **Tire pressure monitors** - TPMS sensors (315/433 MHz)

**Frequencies & Regions**:
- **300-390 MHz** - Car keys, garage doors (North America)
- **315 MHz** - ISM band (North America)
- **433.92 MHz** - ISM band (Europe, Asia, Australia) - MOST COMMON
- **868 MHz** - ISM band (Europe) - LoRa, smart meters
- **915 MHz** - ISM band (North America) - LoRa

**Common Modulations**:
- **OOK** (On-Off Keying) - Simple on/off (most remote controls)
- **ASK** (Amplitude Shift Keying) - Similar to OOK
- **FSK** (Frequency Shift Keying) - Digital data via frequency shifts
- **LoRa** - Chirp Spread Spectrum (long range, low power)

---

## 🚀 Phase 1: Signal Capture & Replay (NOT STARTED)

**Goal**: Capture and replay SubGHz signals

**Timeline**: 2-3 sessions (estimate: 6-10 hours)

### Features
1. **PortaPack integration**
   - Start SubGHz app via Serial Console
   - Capture raw signals
   - Replay captured signals
   - Set frequency (315/433/868/915 MHz presets)

2. **Signal capture**
   - Monitor frequency for activity
   - Capture on signal detection
   - Store raw signal data (timing, pulses)
   - Timestamp captures

3. **Signal replay**
   - Select captured signal
   - Replay via PortaPack TX
   - Verify transmission

4. **Web dashboard**
   - Captured signals list
   - Signal details (frequency, timestamp, data)
   - Capture button (manual trigger)
   - Replay button (with safety warnings)
   - Raw data display (hex/binary)

### Safety & Legal
- **Prominent warnings**: "Only replay signals you own!"
- **Confirmation dialog**: "Are you sure? This may be illegal!"
- **Frequency validation**: Warn if outside ISM bands

### Success Criteria
- ✅ Signals captured successfully
- ✅ Replay working
- ✅ Raw data displayed
- ✅ Safety warnings shown

---

## 🎨 Phase 2: Protocol Decoding (FUTURE)

**Goal**: Decode common SubGHz protocols

**Timeline**: 3-4 sessions (estimate: 8-12 hours)

### Features
- Protocol auto-detection
- Decode Princeton (common 433 MHz remote)
- Decode EV1527 (learning code remote)
- Decode RC Switch protocol
- LoRa packet decoding
- Bit pattern visualization

---

## 🔧 Phase 3: Signal Library (FUTURE)

**Goal**: Build signal database

**Timeline**: 1-2 sessions (estimate: 3-5 hours)

### Features
- Save signals to database
- Add names/descriptions
- Organize by category
- Export/import signal library
- Share signals (with warnings!)

---

## ⚠️ CRITICAL LEGAL & SAFETY WARNINGS

### 1. Replay Attacks
**⚠️ ILLEGAL IN MOST JURISDICTIONS**:
- Replaying car key signals = **Vehicle theft**
- Replaying garage door signals = **Unauthorized entry**
- Replaying security system signals = **Illegal interference**

**Legal Use ONLY**:
- ✅ Your own devices (testing, learning)
- ✅ Authorized penetration testing (written permission)
- ✅ Controlled research environment

### 2. Frequency Regulations
ISM bands have restrictions:
- Maximum power limits
- Duty cycle limits (% time transmitting)
- Check local regulations before transmitting

### 3. Critical Systems
SubGHz used for safety-critical devices:
- Medical implants (pacemakers)
- Industrial control
- Emergency systems
- **DO NOT interfere with these systems!**

---

## 🎯 Success Metrics

**Phase 1 Target**:
- 📍 Signal capture working
- 📍 Replay functional
- 📍 Safety warnings displayed
- 📍 Raw data shown

**Phase 2 Target**:
- 📍 Protocols decoded
- 📍 Auto-detection working
- 📍 Bit patterns visualized

**Phase 3 Target**:
- 📍 Signal library functional
- 📍 Export/import working

---

## 🔗 Related Documents

- [TODO.md](TODO.md)
- [SESSION-PROMPT.md](SESSION-PROMPT.md)

---

**Maintained by**: Robin (RetryR)
**Last Review**: 2025-11-22
