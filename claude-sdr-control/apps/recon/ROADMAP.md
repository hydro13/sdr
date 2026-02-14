# Recon App - Mini Roadmap

**App**: Recon (Signal Reconnaissance)
**Current Version**: 0.0.0 (Not Started)
**Last Updated**: 2025-11-22

---

## 🎯 Vision

Build an **automated frequency scanner** that discovers active signals, logs found frequencies, and builds a database of local RF activity.

---

## 📡 What is Recon?

**Recon** (Reconnaissance) is an automated scanner that sweeps frequency ranges looking for active transmissions.

**How it Works**:
1. **Scan**: Sweep through frequency range
2. **Detect**: Check for signal presence (RSSI threshold)
3. **Lock**: Stop on active signal
4. **Listen**: Monitor signal (configurable dwell time)
5. **Resume**: Continue scanning when signal ends
6. **Log**: Save found frequencies

**Scan Strategies**:
- **Sequential**: Scan frequencies in order (low → high)
- **Random**: Random frequency selection (faster coverage)
- **Priority**: Check important frequencies more often
- **Smart**: Skip known-empty frequencies

**Use Cases**:
- Find active frequencies in amateur bands
- Hunt for specific transmissions
- Build frequency database of local activity
- Monitor band occupancy
- Automated signal intelligence

---

## 🚀 Phase 1: Basic Scanning (NOT STARTED)

**Goal**: Auto-scan frequency ranges and detect signals

**Timeline**: 2-3 sessions (estimate: 6-10 hours)

### Features
1. **PortaPack integration**
   - Start Recon app via Serial Console
   - Configure scan range, step size
   - Set squelch threshold
   - Control scan/pause/stop

2. **Signal detection**
   - RSSI-based detection
   - Squelch threshold (ignore weak signals)
   - Lock onto active signals
   - Resume after signal ends

3. **Web dashboard**
   - Current frequency display
   - RSSI meter
   - Found frequencies table
   - Scan progress bar
   - Scan controls (start/pause/stop)

4. **Frequency logging**
   - Save found frequencies to database
   - Track when last active
   - Add user notes

### Success Criteria
- ✅ Scanner sweeps frequency range
- ✅ Signals detected correctly
- ✅ Locks onto active signals
- ✅ Found frequencies logged
- ✅ Dashboard shows progress

---

## 🎨 Phase 2: Advanced Scanning (FUTURE)

**Goal**: Multiple scan modes and smarter detection

**Timeline**: 2-3 sessions (estimate: 5-8 hours)

### Features
- Sequential/random/priority scan modes
- Custom frequency lists
- Band scanning (preset amateur/ISM bands)
- Dwell time configuration
- Hysteresis (prevent rapid lock/unlock)

---

## 📊 Phase 3: Database & Analysis (FUTURE)

**Goal**: Frequency database and activity analysis

**Timeline**: 2-3 sessions (estimate: 5-8 hours)

### Features
- Persistent frequency database
- Activity statistics (most active frequencies)
- Time-of-day analysis
- Band occupancy heatmap
- Export/import frequency lists

---

## 🎯 Success Metrics

**Phase 1 Target**:
- 📍 Scanner working
- 📍 Signal detection accurate
- 📍 Frequencies logged
- 📍 Dashboard functional

**Phase 2 Target**:
- 📍 Multiple scan modes
- 📍 Smart scanning
- 📍 Custom frequency lists

**Phase 3 Target**:
- 📍 Database functional
- 📍 Statistics generated
- 📍 Export/import working

---

## 🔗 Related Documents

- [TODO.md](TODO.md)
- [SESSION-PROMPT.md](SESSION-PROMPT.md)

---

**Maintained by**: Robin (RetryR)
**Last Review**: 2025-11-22
