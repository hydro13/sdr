# SigGen App - Mini Roadmap

**App**: Signal Generator
**Current Version**: 0.0.0 (Not Started)
**Last Updated**: 2025-11-22

---

## 🎯 Vision

Build a **remote-controlled signal generator** for transmitting test signals, tones, and modulated carriers for receiver testing and RF experimentation.

---

## 📡 What is Signal Generation?

**Signal generators** produce RF signals for testing and experimentation:

**Common Uses**:
- **Receiver testing** - Verify receiver sensitivity and selectivity
- **Antenna testing** - SWR sweeps, resonance testing
- **Transmitter alignment** - Frequency calibration
- **Propagation testing** - Test signal for radio propagation studies
- **Amateur radio** - Experimentation and learning

**PortaPack H2 Capabilities**:
- **Frequency range**: 1 MHz - 6 GHz
- **Modulation**: CW, AM, FM, SSB, FSK
- **Output power**: -10 dBm to +10 dBm (approx)
- **Frequency resolution**: 1 Hz

---

## 🚀 Phase 1: Basic Signal Generation (NOT STARTED)

**Goal**: Generate CW and tone signals remotely

**Timeline**: 1-2 sessions (estimate: 3-5 hours)

### Features
1. **PortaPack integration**
   - Start SignalGen app via Serial Console
   - Set frequency, mode, power
   - Start/stop transmission

2. **Web interface**
   - Frequency input (MHz)
   - Mode selector (CW, Tone, FM)
   - Power slider
   - Start/Stop buttons
   - Safety warnings

3. **Signal types**
   - CW (Continuous Wave)
   - Tone (sine wave at audio frequency)
   - Basic FM modulation

### Safety Features
- Transmission time limit (auto-stop after N minutes)
- Frequency validation (warn if outside amateur bands)
- Power limits

### Success Criteria
- ✅ CW signal generated successfully
- ✅ Frequency control working
- ✅ Power control working
- ✅ Safety limits enforced

---

## 🎨 Phase 2: Advanced Signals (FUTURE)

**Goal**: Sweep mode and modulation

**Timeline**: 1-2 sessions (estimate: 3-5 hours)

### Features
- Frequency sweep (for SWR testing)
- Pulse mode (duty cycle control)
- AM/FM/SSB modulation
- Audio input (modulate with audio file)

---

## 🔧 Phase 3: Automation (FUTURE)

**Goal**: Scheduled and sequenced transmission

**Timeline**: 1 session (estimate: 2-3 hours)

### Features
- Scheduled transmission
- Sequence mode (multiple signals)
- API for remote control

---

## ⚠️ CRITICAL SAFETY WARNINGS

### 1. Legal Transmission
**⚠️ WARNING**: Transmitting on unauthorized frequencies is ILLEGAL!
- Only transmit on licensed amateur radio bands (if licensed)
- Check local regulations BEFORE transmitting
- Use dummy load or shielded environment for testing

### 2. RF Safety
**⚠️ DANGER**: RF energy can cause harm!
- Maintain safe distance from antennas
- Never touch antenna during transmission
- Use appropriate power levels

### 3. Equipment Protection
**⚠️ CAUTION**: Improper use can damage equipment!
- Use dummy load for testing (50Ω termination)
- Never transmit without antenna or dummy load
- Respect duty cycle limits to prevent overheating

---

## 🎯 Success Metrics

**Phase 1 Target**:
- 📍 CW signal generated
- 📍 Frequency/power control working
- 📍 Safety limits enforced

**Phase 2 Target**:
- 📍 Sweep mode functional
- 📍 Modulation working

**Phase 3 Target**:
- 📍 Automation features working
- 📍 API functional

---

## 🔗 Related Documents

- [TODO.md](TODO.md)
- [SESSION-PROMPT.md](SESSION-PROMPT.md)

---

**Maintained by**: Robin (RetryR)
**Last Review**: 2025-11-22
