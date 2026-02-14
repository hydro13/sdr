# Recon App - TODO List

**App**: Recon (Signal Reconnaissance)
**Status**: 🔴 Not Started (Planning Phase)
**Last Updated**: 2025-11-22

---

## 📡 What is Recon?

Recon (Reconnaissance) is an automated frequency scanner that searches for active signals across frequency ranges:
- Auto-scan frequency ranges
- Detect active transmissions
- Lock onto signals of interest
- Save found frequencies
- Sequential or random scanning

**Use Cases**:
- Find active frequencies in a band
- Hunt for specific signal types
- Monitor band activity automatically
- Build frequency database of local activity

**Scan Speed**: Configurable (fast sweep vs detailed analysis)

---

## ✅ COMPLETED

**None yet** - This app is in planning phase.

---

## 🔥 HIGH PRIORITY (Phase 1: Basic Signal Scanning)

### Core Functionality
- [ ] **Serial Console integration** - Control PortaPack Recon app
- [ ] **Frequency scanning** - Auto-scan frequency ranges
- [ ] **Signal detection** - Detect carrier presence via RSSI
- [ ] **Lock-on** - Stop on active signals
- [ ] **Resume scanning** - Continue after signal ends
- [ ] **Found frequency list** - Track discovered signals

### Data Display
- [ ] **Current frequency** - Display scanning progress
- [ ] **Signal strength meter** - RSSI graph
- [ ] **Found frequencies table** - List of discovered signals
- [ ] **Scan progress** - Visual progress bar
- [ ] **Time on frequency** - How long locked on signal

---

## 🎨 MEDIUM PRIORITY (Phase 2: Advanced Scanning)

### Scan Modes
- [ ] **Sequential scan** - Scan in order (low to high)
- [ ] **Random scan** - Random frequency selection
- [ ] **Priority scan** - Check priority frequencies more often
- [ ] **Band scan** - Scan specific amateur/ISM bands
- [ ] **Custom ranges** - User-defined frequency lists

### Detection
- [ ] **Squelch threshold** - Ignore weak signals
- [ ] **Dwell time** - How long to stay on signal
- [ ] **Hysteresis** - Prevent rapid lock/unlock
- [ ] **Signal classification** - Identify signal types (FM, AM, digital)

---

## 🔧 LOW PRIORITY (Phase 3: Database & Logging)

### Frequency Database
- [ ] **Save found frequencies** - Persistent storage
- [ ] **Frequency notes** - Add descriptions to frequencies
- [ ] **Activity log** - When was frequency last active
- [ ] **Export** - Export frequency list (CSV, JSON)
- [ ] **Import** - Import frequency lists

### Statistics
- [ ] **Most active frequencies** - Ranking by activity
- [ ] **Time-of-day analysis** - When are frequencies active
- [ ] **Band occupancy** - % occupied per band
- [ ] **Heatmap** - Frequency activity over time

---

## 💡 FUTURE IDEAS

- [ ] **Auto-record** - Record audio when signal detected
- [ ] **Signal fingerprinting** - Identify known transmitters
- [ ] **Geolocation** - Track mobile transmitters (with GPS)
- [ ] **Alert system** - Notify on specific frequencies
- [ ] **AI signal classification** - Auto-identify signal types

---

## 🐛 Known Issues

**None yet** - App not started.

---

## 🔗 Related Files

**Documentation**:
- [ROADMAP.md](ROADMAP.md) - Recon app mini-roadmap
- [SESSION-PROMPT.md](SESSION-PROMPT.md) - Claude Code start prompt
- [../../TODO.md](../../TODO.md) - Global TODO list

**External References**:
- [PortaPack Recon Wiki](https://github.com/portapack-mayhem/mayhem-firmware/wiki/Recon)
- [Scanner Basics](https://en.wikipedia.org/wiki/Scanner_(radio))

---

**Maintained by**: Robin (RetryR)
**Last Review**: 2025-11-22
**Next Review**: After Phase 1 implementation starts
