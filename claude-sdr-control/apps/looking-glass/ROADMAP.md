# Looking Glass App - Mini Roadmap

**App**: Looking Glass (Spectrum Analyzer)
**Current Version**: v0.2.0 (Phase 1 Complete, Phase 2 In Progress)
**Last Updated**: 2025-11-24

---

## 🎯 Vision

Build a **web-based spectrum analyzer** with waterfall display for visualizing RF spectrum activity in real-time, using the SDR Gateway TANK Edition streaming API.

---

## 📡 What is Looking Glass?

**Looking Glass** is a fast spectrum analyzer that displays RF spectrum activity as a waterfall plot in real-time.

**What it Shows**:
- **Waterfall plot**: Time-frequency representation (history of spectrum over time)
- **Spectrum plot**: Frequency vs signal strength (planned)
- **Peak signals**: Strongest transmitters in the scanned range (basic implementation exists)
- **Band activity**: Which frequencies are occupied

**Use Cases**:
- **Find clear frequencies** - Identify unused channels for communication
- **Interference hunting** - Locate sources of interference
- **Band monitoring** - See activity in amateur/ISM bands
- **Signal discovery** - Find unknown transmitters
- **Spectrum documentation** - Record spectrum occupancy over time

**Technical Details**:
- **Architecture**: Gateway streaming (persistent WebSocket connection)
- **FFT rate**: 10-30 per second (batch processing)
- **Sample rate**: 2-20 MSPS (user selectable)
- **Waterfall FPS**: Up to 30 FPS (hardware-accelerated canvas)
- **Frequency range**: 1 MHz - 6 GHz (HackRF One)
- **FFT size**: 4096 bins (configurable)

---

## ✅ Phase 1: TANK Edition Streaming Migration (COMPLETE - 2025-11-24)

**Status**: ✅ COMPLETE

**Achievement**: Migrated from broken ONE-SHOT reconnect pattern to TANK streaming API.

### Completed Features
- ✅ **Gateway streaming integration** - Persistent WebSocket, no reconnects
- ✅ **Live FFT waterfall display** - Real-time scrolling at 30 FPS
- ✅ **On-the-fly frequency changes** - Change frequency without restart
- ✅ **HackRF freeze fix** - 60+ seconds continuous streaming
- ✅ **Optimized rendering** - Hardware-accelerated canvas scrolling (drawImage)
- ✅ **Global color normalization** - Signals visible against noise floor
- ✅ **Batch FFT processing** - Process 10 FFTs per batch

### Performance Achieved
- FFT rate: 10-30 per second (was 1-2/sec)
- Waterfall: 30 FPS smooth scrolling (was 1 line/sec)
- Sample rate: 20 MSPS (was 2 MSPS)
- Stability: 60+ seconds continuous (was ~2 seconds)

### Documentation
- [SESSION-STATUS-2025-11-24-LOOKINGGLASS-STREAMING.md](../../SESSION-STATUS-2025-11-24-LOOKINGGLASS-STREAMING.md)

---

## 🔧 Phase 2: Enhanced Features (IN PROGRESS)

**Status**: 🔧 IN PROGRESS

### Session 1: Visualization & Control Improvements (COMPLETE - 2025-11-24 evening)

**Completed**:
- ✅ **FFT dB normalization fix** - Corrected power spectrum to negative dBFS scale
- ✅ **Sample rate selector** - Dropdown for bandwidth selection (2-20 MSPS)
- ✅ **Fixed dB range controls** - Min/Max dB dropdowns for color scale adjustment
- ✅ **Frequency scale labels** - Display frequency range above waterfall
- ✅ **Color palette selector** - Hot, Cool, Grayscale, Blue→Red options
- ✅ **FFT debug logging** - Console output for diagnostics

### High Priority (Remaining)
- [ ] **Spectrum plot** - Current frequency vs amplitude line graph
- [ ] **Peak markers** - Mark strongest signals automatically
- [ ] **Frequency markers** - Click to mark frequencies of interest
- [ ] **Power scale (dBm axis)** - Vertical dB scale on left side of waterfall

### Medium Priority
- [ ] **Peak hold** - Hold maximum values over time
- [ ] **Average** - Average multiple scans for noise reduction
- [ ] **Min/Max display** - Show min and max over time
- [ ] **Signal identification** - Auto-identify signal types
- [ ] **3D spectrum** - 3D visualization of spectrum over time
- [ ] **Band overlays** - Show amateur/ISM band boundaries
- [ ] **Grid lines** - Frequency/power grid overlay on waterfall

---

## 🚨 Phase 2.5: Database-First Settings Migration (NEXT SESSION - CRITICAL)

**Status**: 🔥 HIGHEST PRIORITY - Next to Execute
**Session Prompt**: [SESSION-PROMPT-PHASE2.5.md](SESSION-PROMPT-PHASE2.5.md)

### Objective

Implement Protocol 8 database-first pattern for Looking Glass settings persistence.

**Problem**: All user settings (sample rate, dB range, color palette, frequency) are **VOLATILE** - lost on page refresh!

**Current Behavior**:
- User sets sample rate to 10 MSPS → Refreshes browser → Back to 20 MSPS default
- User adjusts dB range for better contrast → Refresh → Lost!
- User selects favorite color palette → Refresh → Back to default
- Poor UX: Must reconfigure settings after every browser restart or crash

**Solution**: Migrate to database storage using AppSetting table in `data/sdr.db`

### Implementation Tasks

**Backend** (sdr_web_server.py):
- [ ] GET `/api/v1/app/looking-glass/settings` - Load all settings from database
- [ ] POST `/api/v1/app/looking-glass/settings` - Save settings to database

**Frontend** (unified-dashboard.js):
- [ ] Load settings from database on page load (call GET endpoint)
- [ ] Save settings to database on change (call POST endpoint)
- [ ] Wire up event listeners for all 5 controls

**Database**:
- [ ] Store 5 settings in AppSetting table:
  1. `sample_rate`: 2-20 MSPS (default: 20000000)
  2. `db_range_min`: -120 to -40 dB (default: -120)
  3. `db_range_max`: -60 to 0 dB (default: 0)
  4. `color_palette`: "blue-red", "hot", "cool", "grayscale" (default: "blue-red")
  5. `frequency`: 1 MHz - 6 GHz (default: 100000000)

**Testing**:
- [ ] Settings persist across page refresh
- [ ] Settings persist across browser restart
- [ ] Database contains exactly 5 settings after first use
- [ ] Default values work when database empty

### Why This Is Critical

1. **Protocol 8 Implementation**: Makes DEVELOPMENT-PROTOCOLS.md examples REAL (not hypothetical!)
2. **Reference Implementation**: Becomes template for all future SDR apps
3. **External Memory Strategy**: Persistent storage for user settings (survives crashes and system changes)
4. **Better UX**: Settings survive browser crashes/refreshes
5. **Database-First Pattern**: Establishes infrastructure for future features

### Architecture Pattern

```
User Changes Setting in UI
         ↓
JavaScript Event Listener
         ↓
POST /api/v1/app/looking-glass/settings
         ↓
AppSetting Table (data/sdr.db)
         ↓
Settings Persist FOREVER

On Page Load:
GET /api/v1/app/looking-glass/settings
         ↓
AppSetting Table
         ↓
Restore UI State
```

### Success Metrics

- ✅ Settings survive page refresh (test in browser DevTools)
- ✅ Settings survive browser restart (close VSCode → reopen → check)
- ✅ Database query shows 5 records in `app_settings` table
- ✅ All controls load saved values on page load
- ✅ All controls trigger saves on change
- ✅ Protocol 8 examples in DEVELOPMENT-PROTOCOLS.md are now REAL code

### When Complete

**Impact**: Looking Glass becomes the **database-first template** for all future apps. Every new SDR app will reference Looking Glass as the standard implementation of Protocol 8.

**Next Step**: Continue Phase 2 visualization features (spectrum plot, peak markers) with confidence that settings persist.

---

## 📊 Phase 3: Recording & Export (PLANNED)

**Status**: Not Started

### Features
- [ ] Record spectrum to file
- [ ] Playback recorded data
- [ ] Export waterfall as PNG
- [ ] Export data as CSV
- [ ] Baseline comparison
- [ ] Occupancy statistics

---

## 🎯 Success Metrics

**Phase 1** ✅:
- ✅ Waterfall displayed smoothly (30 FPS achieved)
- ✅ Streaming mode working (TANK Edition API)
- ✅ Frequency range configurable (on-the-fly changes)
- ✅ No HackRF freezes (60+ seconds tested)

**Phase 2** 🔧:
- ✅ Color palettes selectable (4 options)
- ✅ Sample rate control (2-20 MSPS zoom)
- ✅ dB range control (user-adjustable)
- 🔧 Spectrum plot (in progress)
- 🔧 Peak markers (in progress)

**Phase 3** 📋:
- 📋 Recording functional
- 📋 Playback working
- 📋 Export working

---

## 🔗 Related Documents

- [TODO.md](TODO.md) - Detailed task tracking (source of truth)
- [SESSION-PROMPT.md](SESSION-PROMPT.md) - Claude Code start prompt
- [GATEWAY-INTEGRATION.md](GATEWAY-INTEGRATION.md) - Gateway integration guide

---

## 📝 Architecture Notes

**Changed from Original Plan**:
- ❌ ~~PortaPack Serial Console~~ → ✅ Gateway WebSocket streaming
- ❌ ~~Request/response pattern~~ → ✅ Persistent connection (TANK Edition)
- ❌ ~~ONE-SHOT mode~~ → ✅ Continuous streaming

**Key Lessons**:
- Persistent connections required for high-throughput streaming
- Batch FFT processing critical (10x improvement)
- Global color normalization needed for signal visibility
- Hardware-accelerated canvas rendering essential for 30 FPS

---

**Maintained by**: Robin (RetryR) with Claude Code Gen 11
**Last Review**: 2025-11-24 (Phase 2 Session 1 complete)
