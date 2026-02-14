# SigGen App - TODO List

**App**: Signal Generator
**Status**: 🔴 Not Started (Planning Phase)
**Last Updated**: 2025-11-22

---

## 📡 What is Signal Generator?

Signal generator for transmitting test signals and tones:
- CW (Continuous Wave) - Carrier wave
- Tones - Sine waves at specific frequencies
- AFSK - Audio Frequency Shift Keying
- FSK - Frequency Shift Keying
- Modulated signals for testing receivers

**Use Cases**:
- Receiver testing and alignment
- Antenna testing (SWR sweeps)
- RF path verification
- Frequency calibration
- Amateur radio experimentation

**Frequency range**: 1 MHz - 6 GHz (PortaPack H2 / HackRF One)

---

## ✅ COMPLETED

**None yet** - This app is in planning phase.

---

## 🔥 HIGH PRIORITY (Phase 1: Basic Signal Generation)

### Core Functionality
- [ ] **Serial Console integration** - Control PortaPack SignalGen app
- [ ] **CW generation** - Continuous Wave carrier
- [ ] **Tone generation** - Sine wave tones
- [ ] **Frequency control** - Set exact frequency
- [ ] **Amplitude control** - Set output power
- [ ] **Modulation selector** - CW, AM, FM, SSB

### Web Interface
- [ ] **Frequency input** - Enter frequency (MHz)
- [ ] **Mode selector** - CW, Tone, AFSK, FSK
- [ ] **Power slider** - Adjust output power
- [ ] **Start/Stop buttons** - Enable/disable transmission
- [ ] **Presets** - Save frequently used configurations

---

## 🎨 MEDIUM PRIORITY (Phase 2: Advanced Features)

### Advanced Signal Types
- [ ] **Sweep mode** - Frequency sweeps for antenna testing
- [ ] **Pulse mode** - Pulsed carrier (duty cycle control)
- [ ] **Modulation** - AM, FM, SSB modulation
- [ ] **Audio input** - Modulate with audio from file

### Testing Features
- [ ] **SWR sweep** - Antenna SWR measurement (if hardware supports)
- [ ] **Signal strength** - Measure received signal strength
- [ ] **Spectrum view** - Show generated signal in spectrum

---

## 🔧 LOW PRIORITY (Phase 3: Professional Features)

### Automation
- [ ] **Scheduled transmission** - Auto-start at specific time
- [ ] **Sequence mode** - Transmit multiple signals in sequence
- [ ] **Remote control** - API for external triggering

### Safety
- [ ] **Power limits** - Enforce maximum power
- [ ] **Duty cycle limits** - Prevent overheating
- [ ] **Transmission timeout** - Auto-stop after N minutes

---

## 💡 FUTURE IDEAS

- [ ] **DTMF tones** - Generate touch-tone sequences
- [ ] **Burst mode** - Short signal bursts
- [ ] **Noise generator** - White/pink noise for testing
- [ ] **Arbitrary waveforms** - Custom signal shapes

---

## ⚠️ CRITICAL WARNINGS

### 1. Transmission Legality
**WARNING**: Transmitting on unauthorized frequencies is ILLEGAL in most countries!
- Only transmit on authorized frequencies (amateur radio bands if licensed)
- Check local regulations before transmitting
- Use dummy load or shielded environment for testing

### 2. RF Safety
**DANGER**: RF energy can be harmful!
- Keep safe distance from antennas during transmission
- Use appropriate power levels
- Never touch antenna during transmission

### 3. Equipment Damage
**CAUTION**: Improper use can damage equipment!
- Use dummy load or attenuator for testing
- Don't transmit without antenna (can damage PA)
- Respect duty cycle limits (prevent overheating)

---

## 🐛 Known Issues

**None yet** - App not started.

---

## 🔗 Related Files

**Documentation**:
- [ROADMAP.md](ROADMAP.md) - SigGen app mini-roadmap
- [SESSION-PROMPT.md](SESSION-PROMPT.md) - Claude Code start prompt
- [../../TODO.md](../../TODO.md) - Global TODO list

**External References**:
- [PortaPack SignalGen Wiki](https://github.com/portapack-mayhem/mayhem-firmware/wiki/Signal-Generator)
- [HackRF One Specs](https://greatscottgadgets.com/hackrf/one/)
- [Amateur Radio Bands](https://www.arrl.org/band-plan)

---

**Maintained by**: Robin (RetryR)
**Last Review**: 2025-11-22
**Next Review**: After Phase 1 implementation starts
