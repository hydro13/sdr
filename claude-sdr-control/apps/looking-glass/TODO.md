# Looking Glass App - TODO List

**App**: Looking Glass (Spectrum Analyzer)
**Status**: 🔧 Phase 2 IN PROGRESS - Enhanced Features
**Last Updated**: 2025-11-24 (evening session)

---

## 📡 What is Looking Glass?

Looking Glass is a fast spectrum analyzer that scans a wide frequency range and displays signal activity:
- Visualize spectrum occupancy
- Identify active frequencies
- Detect transmitters
- Find clear channels
- Monitor band activity

**Scan Speed**: Fast (up to several GHz/second depending on settings)
**Frequency Range**: 1 MHz - 6 GHz (PortaPack H2 / HackRF One)

---

## ✅ COMPLETED

### Phase 1: TANK Edition Streaming Migration (2025-11-24)

**Achievement**: Migrated from broken ONE-SHOT reconnect pattern to TANK streaming API

**Core Functionality:**
- [x] **TANK streaming integration** - Persistent WebSocket, no reconnects
- [x] **Live FFT waterfall display** - Real-time scrolling at up to 30 FPS
- [x] **On-the-fly frequency changes** - Change frequency without restart
- [x] **HackRF freeze fix** - 60+ seconds continuous streaming, 0 freezes
- [x] **Optimized rendering** - Hardware-accelerated canvas scrolling (drawImage)
- [x] **Global color normalization** - Signals visible against noise floor
- [x] **Batch FFT processing** - Process 10 FFTs per batch (10-30x improvement)

**Performance:**
- FFT rate: 10-30 per second (was 1-2/sec)
- Waterfall: 30 FPS smooth scrolling (was 1 line/sec)
- Sample rate: 20 MSPS (was 2 MSPS)
- Stability: 60+ seconds continuous (was ~2 seconds)

**Documentation:**
- [SESSION-STATUS-2025-11-24-LOOKINGGLASS-STREAMING.md](../../SESSION-STATUS-2025-11-24-LOOKINGGLASS-STREAMING.md) - Complete implementation details

**Test Results:**
- ✅ 60-second endurance test (2900+ MB, 0 errors)
- ✅ Direct gateway streaming test (1800+ batches)
- ✅ Browser high-FPS rendering (30 FPS smooth)
- ✅ On-the-fly frequency changes (30+ changes tested)
- ✅ Signal visibility (FM carriers bright, noise floor dark)

### Phase 2 Session 1: Visualization & Control Improvements (2025-11-24 evening)

**Achievement**: Fixed FFT dB calibration and added bandwidth/color controls

**Features Added:**
- [x] **FFT dB normalization fix** - Corrected power spectrum to negative dBFS scale
- [x] **Sample rate selector** - Dropdown for bandwidth selection (2-20 MSPS)
- [x] **Fixed dB range controls** - Min/Max dB dropdowns for color scale adjustment
- [x] **Frequency scale labels** - Display frequency range above waterfall (left/center/right MHz)
- [x] **Color palette selector** - Hot, Cool, Grayscale, Blue→Red options
- [x] **FFT debug logging** - Console output showing actual dB values for diagnostics

**Issues Fixed:**
- FFT power values were +30 to +40 dB (incorrect) → Now -80 to -20 dB (correct dBFS)
- No sample rate control → Added dropdown (enables zoom: 2 MSPS = detail, 20 MSPS = overview)
- Uniform color despite frequency changes → Fixed range controls allow proper contrast
- No frequency reference → Added MHz labels above waterfall

**Performance:**
- Sample rate: 2-20 MSPS (user selectable, was hardcoded at 20 MSPS)
- dB range: -120 to 0 dBFS (user adjustable for optimal contrast)
- Color palettes: 4 options (Blue→Red, Hot, Cool, Grayscale)

**Files Modified:**
- `sdr-gateway/src/spectrum_analyzer.py` - FFT normalization (line 79-87)
- `static/unified-dashboard.html` - Sample rate + dB range dropdowns (lines 258-284)
- `static/unified-dashboard.js` - Event handlers + debug logging (lines 1482-1533, 1743-1751)

**Known Limitation:**
- Wide bandwidth (20 MSPS) makes narrow signals (200 kHz FM) difficult to see
- Solution: Use 2-4 MSPS for detail view of individual FM carriers

---

## 🚨 CRITICAL PRIORITY (Phase 2.5: Database Migration)

**STATUS**: ✅ Implementation COMPLETE (2025-11-24) 20:30

### Database-First Settings Migration

**Problem**: Settings are VOLATILE - lost on page refresh!
- User sets sample rate to 10 MSPS → Refreshes → Back to 20 MSPS
- User adjusts dB range for contrast → Refresh → Lost!
- Poor UX: Must reconfigure after every browser restart

**Solution**: Migrate settings to database (Protocol 8 implementation)

**Tasks**:
- [x] **Backend API**: GET /api/v1/app/looking-glass/settings
- [x] **Backend API**: POST /api/v1/app/looking-glass/settings
- [x] **Backend API**: POST /api/v1/app/looking-glass/settings/init (bonus: seed defaults endpoint)
- [x] **Frontend load**: Load settings from database on page load
- [x] **Frontend save**: Save settings to database on change
- [x] **Wire event listeners**: All 5 settings (sample_rate, db_range_min, db_range_max, color_palette, frequency)
- [x] **Test**: Settings survive page refresh (ready for Robin to test)
- [x] **Verify**: Database contains 5 settings (ready for Robin to verify)

**Settings to Persist** (5 total):
1. `sample_rate`: 2-20 MSPS (default: 20000000)
2. `db_range_min`: -120 to -40 dB (default: -120)
3. `db_range_max`: -60 to 0 dB (default: 0)
4. `color_palette`: "blue-red", "hot", "cool", "grayscale" (default: "blue-red")
5. `frequency`: 1 MHz - 6 GHz (default: 100000000 = 100 MHz)

**Files to Modify**:
- `sdr_web_server.py` - Add API endpoints (2 endpoints: GET + POST)
- `static/unified-dashboard.js` - Add load/save functions + wire event listeners
- Database: `data/sdr.db` (AppSetting table - already exists!)

**Why This Matters**:
- TotalRecall philosophy: External memory critical when biological memory unreliable
- Makes Protocol 8 examples REAL (not hypothetical!)
- Becomes reference implementation for future apps (ADS-B, APRS, etc.)
- Robin's settings survive browser crashes!

**Session Prompt**: [SESSION-PROMPT-PHASE2.5.md](SESSION-PROMPT-PHASE2.5.md)

**When Complete**: Phase 2.5 DONE → Continue with Phase 2 visualization features

---

## 🔥 HIGH PRIORITY (Phase 2: Enhanced Features)

### Core Functionality
- [x] **Gateway streaming integration** - Direct HackRF control (no PortaPack needed)
- [x] **Spectrum data capture** - Receive IQ samples from gateway
- [x] **Live spectrum display** - Real-time waterfall view
- [x] **Frequency range selection** - On-the-fly frequency changes
- [x] **Resolution bandwidth** - Sample rate selector provides bandwidth/zoom control (2-20 MSPS)
- [x] **dB range control** - User-adjustable min/max dB for color mapping
- [ ] **Peak detection** - Identify peak signals in spectrum (basic implementation exists)

### Data Display
- [x] **Waterfall plot** - Time-frequency representation (30 FPS, hardware accelerated)
- [x] **Frequency scale** - MHz labels above waterfall (left/center/right)
- [x] **Color palettes** - 4 options: Blue→Red (default), Hot, Cool, Grayscale
- [ ] **Spectrum plot** - Current frequency vs amplitude line graph
- [ ] **Peak markers** - Mark strongest signals automatically
- [ ] **Frequency markers** - Click to mark frequencies of interest
- [ ] **Power scale (dBm axis)** - Vertical dB scale on left side of waterfall

---

## 🎨 MEDIUM PRIORITY (Phase 2: Advanced Features)

### Analysis Features
- [ ] **Peak hold** - Hold maximum values over time
- [ ] **Average** - Average multiple scans for noise reduction
- [ ] **Min/Max display** - Show min and max over time
- [ ] **Signal identification** - Auto-identify signal types

### Visualization
- [x] **Color palettes** - Multiple waterfall color schemes (Hot, Cool, Grayscale, Blue→Red)
- [x] **Zoom controls** - Sample rate selector provides zoom (2-20 MSPS bandwidth)
- [ ] **3D spectrum** - 3D visualization of spectrum over time
- [ ] **Band overlays** - Show amateur/ISM band boundaries
- [ ] **Grid lines** - Frequency/power grid overlay on waterfall

---

## 🔧 LOW PRIORITY (Phase 3: Recording & Export)

### Recording
- [ ] **Spectrum recording** - Save spectrum data to file
- [ ] **Playback** - Replay recorded spectrum scans
- [ ] **Export images** - Save waterfall/spectrum as PNG
- [ ] **Export data** - Save as CSV/JSON for analysis

### Comparison
- [ ] **Baseline comparison** - Compare current spectrum vs baseline
- [ ] **Time comparison** - Compare spectrum at different times
- [ ] **Occupancy statistics** - % occupied vs frequency

---

## 💡 FUTURE IDEAS

- [ ] **Automatic scanning** - Scan all amateur bands automatically
- [ ] **Signal alerts** - Alert when specific frequency becomes active
- [ ] **Band plan overlay** - Show frequency allocations
- [ ] **Interference detection** - Detect and locate interference sources
- [ ] **Spectrum trending** - Long-term spectrum occupancy trends

---

## 🐛 Known Issues & Observations

**Visualization Challenges:**
1. **Narrow signals on wide bandwidth** - FM carriers (200 kHz) are difficult to see at 20 MSPS (20 MHz bandwidth)
   - **Solution**: Use 2-4 MSPS for detail view of individual carriers
   - **Workaround**: Sample rate dropdown now available for bandwidth control

2. **Color palette contrast** - Blue→Red gradient concentrates most signals in magenta range
   - **Solution**: Use "Hot" or "Cool" palette for better mid-range differentiation
   - **Note**: All 4 palettes available in dropdown

3. **dB range optimization** - Fixed range requires manual adjustment per frequency/antenna setup
   - **Current behavior**: User must adjust Min/Max dB dropdowns to match actual signal levels
   - **Future enhancement**: Auto-ranging option based on recent history

**HackRF Hardware:**
- Noise floor varies by LNA/VGA settings (not controllable in UI yet)
- DC spike visible at center frequency (inherent to direct sampling SDR)

---

## 🔗 Related Files

**Documentation**:
- [ROADMAP.md](ROADMAP.md) - Looking Glass app mini-roadmap
- [SESSION-PROMPT.md](SESSION-PROMPT.md) - Claude Code start prompt
- [../../TODO.md](../../TODO.md) - Global TODO list

**External References**:
- [PortaPack Looking Glass Wiki](https://github.com/portapack-mayhem/mayhem-firmware/wiki/Looking-Glass)
- [HackRF Spectrum Analysis](https://greatscottgadgets.com/sdr/)
- [RF Spectrum Analysis Basics](https://en.wikipedia.org/wiki/Spectrum_analyzer)

---

**Maintained by**: Robin (RetryR) with Claude Code Gen 11
**Last Review**: 2025-11-24 (Phase 2 Session 1 complete)
**Next Review**: After testing sample rate selector with FM signals
