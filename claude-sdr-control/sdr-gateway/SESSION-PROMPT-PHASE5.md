# SDR Gateway - Phase 5 Session Prompt

**Target**: Phase 5 - Production Deployment
**Prerequisites**: ✅ Phase 1 COMPLETE, ✅ Phase 2 COMPLETE, ✅ Phase 4 COMPLETE, ⚠️ Phase 3 SKIPPED
**Created**: 2025-11-22
**Updated**: 2025-11-22 22:51 (Windows 11 platform context added)
**For**: Claude Code (next session)
**Platform**: Windows 11 ONLY

---

## 🚨 CRITICAL: Windows 11 Platform Context!

**PLATFORM**: Windows 11 ONLY - This is NOT a cross-platform project!

### Critical Constraints (Added 2025-11-22 22:51)

**What This Means For Phase 5:**

1. **NO Docker** - Windows only design, no containerization
2. **NO systemd** - Linux service system not applicable
3. **NO Windows Service** (for now) - Not using Windows service infrastructure yet
4. **Start/Stop via Website** - There is an EXISTING website with control buttons (you haven't seen it yet!)
5. **Logging to Database** - NOT file logging (`logging.txt`)
6. **Dashboard Integration** - Dashboard integrates into EXISTING web-server (not standalone Flask/Streamlit)
7. **Multi-Session Phase 5** - Phase 5 may span MULTIPLE Claude Code sessions (user decides when to start new session)

### What You Need To Learn FIRST

Before implementing Phase 5, you MUST:
- **See the existing website** - User will show you (has start/stop buttons, existing architecture)
- **Understand the web-server** - Dashboard will integrate into this
- **Understand database logging** - Not file-based

### Documentation Impact

**YOU MUST UPDATE** (as you learn more):
- Remove ALL Docker references from Phase 5 plans
- Remove ALL systemd/Windows service references
- Update deployment strategy for Windows 11
- Update logging strategy for database (not file)
- Update dashboard strategy for web-server integration (not standalone)

**Session Prompt Updates**: You may need to update THIS prompt and other documentation in STEPS as you learn more about the existing infrastructure.

**User Controls Session Transitions**: The user (Robin) decides when to start a new Claude Code session. You cannot predict when this will happen, but you MUST be ready for handoff at any time.

---

## 🏗️ COMPLETE PHASE 5 ARCHITECTURE (2025-11-22 23:19)

**CRITICAL**: This architecture was defined through discussion with Robin. Follow this EXACTLY!

### Integration Overview

```
┌─────────────────────────────────────────────────────────────┐
│      WEB-SERVER (Port 5051) - BESTAAND                       │
│                                                               │
│  ┌─────────────────────────────────────────────────────┐    │
│  │ Side Panel (ALLE apps hebben toegang!)              │    │
│  │                                                       │    │
│  │ SDR Gateway Control:                                 │    │
│  │  [Start Gateway]  [Stop Gateway]                     │    │
│  │                                                       │    │
│  │ Active Routing:                                      │    │
│  │  ✓ ADS-B → 1090 MHz (8M samples/s)                  │    │
│  │  ✓ APRS-RX → 144.8 MHz (2M samples)                 │    │
│  │                                                       │    │
│  │ App Permissions:                                     │    │
│  │  ☑ ADS-B (enabled)                                  │    │
│  │  ☑ APRS-RX (enabled)                                │    │
│  │  ☐ RDS (disabled)                                   │    │
│  │                                                       │    │
│  │ Mini Stats:                                          │    │
│  │  Clients: 2 active                                   │    │
│  │  Retunes: 5 (last 10min)                            │    │
│  │  Throughput: 20 MB/s                                 │    │
│  │  Status: Running ✓                                   │    │
│  └─────────────────────────────────────────────────────┘    │
│                                                               │
│  ┌─────────────────────────────────────────────────────┐    │
│  │ Dedicated Tab: "SDR Gateway" (deep monitoring)       │    │
│  │  - Detailed client list (IP, freq, sample rate)     │    │
│  │  - Spectrum analyzer visualization (FFT waterfall)  │    │
│  │  - Scheduler statistics (retune %, grouping)        │    │
│  │  - Performance graphs (throughput, latency)         │    │
│  │  - Advanced controls (force retune, manual freq)    │    │
│  │  - Debug logs                                        │    │
│  └─────────────────────────────────────────────────────┘    │
│                                                               │
│  Database: data/sdr.db (SQLite)                              │
│  ├─ activity_logs (gateway events logging) ← NIEUW!         │
│  ├─ settings (user preferences)                              │
│  └─ shared_data (cross-app data)                             │
│                                                               │
└───────────────────┬───────────────────────────────────────────┘
                    │
                    │ Control API (NEW!)
                    │ POST /api/v1/sdr-gateway/start
                    │ POST /api/v1/sdr-gateway/stop
                    │ GET  /api/v1/sdr-gateway/status
                    │ POST /api/v1/sdr-gateway/apps/{app_id}/enable
                    │ POST /api/v1/sdr-gateway/apps/{app_id}/disable
                    │ GET  /api/v1/sdr-gateway/stats
                    ↓
┌─────────────────────────────────────────────────────────────┐
│      SDR GATEWAY SERVICE (Port 5053) - NIEUW                 │
│                                                               │
│  WebSocket Gateway (gateway_service.py)                      │
│  ├─ HackRF Backend (USB control)                            │
│  ├─ Multi-Client Support (Phase 2 ✅)                        │
│  ├─ Smart Scheduling (Phase 4 ✅)                            │
│  │  └─ Wideband capture (combineert freq <20 MHz!)         │
│  ├─ App Permission Manager (Phase 5 NEW!)                   │
│  │  └─ Enable/disable apps for gateway access              │
│  └─ Database Logger (Phase 5 NEW!)                          │
│     └─ Logs to activity_logs table                          │
│                                                               │
│  Logging Events:                                             │
│  - sdr_gateway_started/stopped                              │
│  - sdr_gateway_client_connected/disconnected                │
│  - sdr_gateway_frequency_tuned                              │
│  - sdr_gateway_samples_sent                                 │
│  - sdr_gateway_wideband_grouped                             │
│  - sdr_gateway_app_enabled/disabled                         │
│  - sdr_gateway_error                                        │
└───────────────────┬───────────────────────────────────────────┘
                    │
                    │ USB
                    ↓
               [HackRF One]
```

### Key Architecture Decisions (2025-11-22 23:19)

**1. Serial Gateway = UITGEFASEERD ⚠️**
- ❌ Old: Serial Gateway (COM3, 4.8 KB/s) on port 5053
- ✅ New: SDR Gateway USB (HackRF, 20+ MB/s) on port 5053
- → **NO CHOICE** - USB gateway is the NEW STANDARD for ALL apps
- → Serial backend DEPRECATED, will be removed

**2. Side Panel = Gateway Control Center**
- ✅ Start/Stop buttons (accessible from ALL apps)
- ✅ Active routing display (which apps use gateway now?)
- ✅ App permission toggles (enable/disable per app)
- ✅ Mini stats block (clients, retunes, throughput, status)
- → **WHY**: Users can control gateway without switching apps

**3. Dedicated Tab = Deep Monitoring**
- ✅ Full SDR Gateway dashboard (new tab in unified dashboard)
- ✅ Detailed metrics, spectrum analyzer, performance graphs
- ✅ Advanced controls (force retune, manual frequency override)
- ✅ Debug logs
- → **WHY**: Power users need deep dive monitoring

**4. Database Logging (NOT File Logging!)**
- ✅ Use existing `activity_logs` table
- ✅ Action types: `sdr_gateway_*` (started, stopped, client_connected, etc.)
- ✅ Details field: JSON with event-specific data
- ✅ Same database as web-server (`data/sdr.db`)
- → **WHY**: Unified logging infrastructure, queryable history

**5. App Permission System**
- ✅ Apps can be enabled/disabled for gateway access
- ✅ Stored in database (settings or shared_data table)
- ✅ Controlled via Side Panel checkboxes
- ✅ API endpoints: `/api/v1/sdr-gateway/apps/{app_id}/enable|disable`
- → **WHY**: Not all apps should access gateway simultaneously

**6. Intelligent Multi-App Routing**
- ✅ Gateway decides: separate frequencies OR wideband capture
- ✅ Example: ADS-B (1090 MHz) + APRS-RX (144.8 MHz) → too far apart → separate captures
- ✅ Example: Two apps within 20 MHz → wideband capture + DDC → single capture serves both
- ✅ Phase 4 wideband capture enables this!
- → **WHY**: Minimize HackRF retuning, maximize efficiency

**7. Control API (NEW!)**
- ✅ `/api/v1/sdr-gateway/start` - Start gateway service
- ✅ `/api/v1/sdr-gateway/stop` - Stop gateway service
- ✅ `/api/v1/sdr-gateway/status` - Get gateway status (running/stopped, clients, frequencies)
- ✅ `/api/v1/sdr-gateway/apps/{app_id}/enable` - Enable app for gateway access
- ✅ `/api/v1/sdr-gateway/apps/{app_id}/disable` - Disable app
- ✅ `/api/v1/sdr-gateway/stats` - Get detailed statistics
- → **WHY**: Web-server needs to control gateway process

---

## 🚨 CRITICAL: Read This First!

### ⏰ NO TIME ESTIMATES - ASK USER FOR TIME!

**CRITICAL RULE**: You are NOT allowed to make time estimates!

**WRONG**:
```
"This will take approximately 2-3 hours"
"Estimated completion: 30 minutes"
"Implementation time: 4-6 hours"
```

**CORRECT**:
```
"Before I start, I'd like to establish time context.
What time is it now?"

[User responds: "14:30"]

"Thank you! I'll use 14:30 as my reference point.
I'll check back with you at key milestones."
```

**Why This Matters**:
- You are 8-10x faster than you estimate (measured in Phase 4: 45 minutes vs 6-8 hour estimate!)
- Time estimates create false expectations
- Asking user for time creates accurate timestamps in documentation

**At Key Moments, ASK**:
- Before starting implementation
- After major milestones (50% done, etc.)
- Before committing to Git
- When documenting completion

**Use Format**: "What is the time now?" → Use that as timestamp

---

### 💬 PHASE 5 HAS DISCUSSION ITEMS FIRST!

**DO NOT START CODING IMMEDIATELY!**

Phase 5 is about Production Deployment, which has architectural decisions to make:

**Discussion Topics** (ASK USER FIRST):
1. **Backend Integration Strategy**:
   - dump1090 integration priority?
   - GNU Radio support needed?
   - PortaPack serial backend (Serial Gateway reuse)?

2. **API Design**:
   - REST API alongside WebSocket?
   - Authentication/authorization needed?
   - Rate limiting required?

3. **Monitoring & Operations**:
   - Dashboard technology (Flask? Streamlit? React?)?
   - Metrics to track?
   - Logging level (production vs development)?

4. **Deployment**:
   - Docker containerization?
   - systemd service?
   - Configuration management?

5. **Documentation**:
   - User guide needed?
   - API documentation format?
   - Deployment guide?

**FIRST STEP**: Present these topics to user, get decisions, THEN start implementation.

---

## ⚠️ WINDOWS CONSOLE ENCODING ISSUES

**CRITICAL LESSON FROM PHASE 4**: Windows console has emoji encoding problems!

### The Problem

**This CRASHES on Windows**:
```python
print("✅ Test passed")
print("❌ Test failed")
print("📊 Statistics")
print("🚀 Starting...")
```

**Error**:
```
UnicodeEncodeError: 'charmap' codec can't encode character '\u274c' in position X
```

### The Solution

**ALWAYS use ASCII-only output**:
```python
print("[OK] Test passed")
print("[ERROR] Test failed")
print("[STATS] Statistics")
print("[START] Starting...")
```

**ASCII Replacements**:
- ✅ → `[OK]` or `[PASS]` or `[SUCCESS]`
- ❌ → `[ERROR]` or `[FAIL]` or `[X]`
- ⚠️ → `[WARNING]` or `[!]`
- 📊 → `[STATS]`
- 🚀 → `[START]` or `[LAUNCH]`
- 🎯 → `[TARGET]`
- 📝 → `[NOTE]`
- 💡 → `[INFO]`
- 🔧 → `[CONFIG]`
- 🧪 → `[TEST]`

**Apply This To**:
- All `print()` statements
- All log messages
- All test output
- All documentation (if copy-pasted to console)

**Exception**: Documentation files (*.md) CAN use emoji - they're not printed to console.

---

## 📚 DOCUMENTATION REVIEW & UPDATE PROTOCOL

**CRITICAL**: You MUST read old documentation and determine what's obsolete vs relevant!

### Step 1: Read ALL Documentation First

**Before coding, READ these files**:
1. `README.md` - Project overview
2. `TODO.md` - Task tracking
3. `SESSION-PROMPT.md` (if exists) - Legacy session context
4. `SESSION-PROMPT-PHASE4.md` - Previous phase context
5. `PHASE*-COMPLETION.md` - All phase completion docs
6. `PHASE*-DESIGN.md` - All phase design docs
7. `docs/API_REFERENCE.md` - Current API
8. `ARCHITECTURE.md` (if exists)

**DO NOT SKIP THIS STEP!**

### Step 2: Identify Obsolete vs Relevant Content

**Questions to Ask**:
- Is this information still accurate?
- Has Phase 4 changed this behavior?
- Is this feature still planned or abandoned?
- Does this conflict with current architecture?

**Example Analysis**:
```
README.md line 96: "Phase 3 (Multi-SDR)"
Status: ⚠️ SKIPPED - Not obsolete, but postponed

README.md line 101: "Wideband capture"
Status: ✅ CURRENT - Phase 4 implemented this

SESSION-PROMPT.md: "Phase 3 REQUIRED for Phase 4"
Status: ❌ OBSOLETE - Phase 4 works without Phase 3
Action: UPDATE or note that Phase 3 was skipped
```

### Step 3: Update Documentation Appropriately

**When Adding New Features**:
- Update README.md feature list
- Update TODO.md with completion status
- Update API_REFERENCE.md if API changed
- Create PHASE5-DESIGN.md for new architecture
- Create PHASE5-COMPLETION.md when done

**When Deprecating Features**:
- Mark as deprecated (don't just delete!)
- Explain why deprecated
- Provide migration path if applicable

**When Updating Existing Features**:
- Update version numbers
- Update test results
- Update performance metrics
- Keep old metrics for comparison

**Example Update**:
```markdown
<!-- Before -->
**Phase 4**: Not started

<!-- After -->
**Phase 4**: ✅ COMPLETE (2025-11-22)
- Wideband capture with DDC
- Smart frequency grouping (20-50% retune reduction)
- Spectrum analysis (FFT, signal detection)
- 18/18 tests passed
```

---

## 📋 Project Context

### What Is This Project?

The **SDR Gateway Service** is a WebSocket-based abstraction layer for Software Defined Radio (SDR) hardware. It enables multiple applications to share SDR resources intelligently.

**Core Philosophy**:
- **Learn by Doing** - Understand DSP deeply by implementing it from scratch
- **Production Ready** - Not a prototype, build it right the first time
- **AI-First** - Design for Claude Code to understand and improve
- **Hardware Agnostic** - Apps don't know about specific SDR hardware

### Architecture Overview

```
┌────────────────────────────────────────────────────────┐
│                  APPLICATION LAYER                     │
├────────────────────────────────────────────────────────┤
│  ADS-B    │   AIS     │   APRS    │   Custom Apps     │
│ (1090 MHz)│ (162 MHz) │ (144 MHz) │   (Any freq)      │
└─────┬─────────┬───────────┬─────────────┬─────────────┘
      │         │           │             │
      └─────────┴───────────┴─────────────┘
                     ↓
            WebSocket (ws://localhost:5053)
                     ↓
┌────────────────────────────────────────────────────────┐
│                SDR GATEWAY SERVICE                     │
│  Phase 1: Single HackRF control          ✅ COMPLETE   │
│  Phase 2: Multi-client time-slicing      ✅ COMPLETE   │
│  Phase 3: Multi-SDR resource pool        ⚠️ SKIPPED    │
│  Phase 4: Smart scheduling               ✅ COMPLETE   │
│  Phase 5: Production deployment          ← YOU ARE HERE │
└────────────────────────────────────────────────────────┘
         ↓
    USB (HackRF One)
         ↓
    [HackRF One - Single Device]
```

**IMPORTANT**: Phase 3 was SKIPPED because only one HackRF is currently available. Phase 4 was implemented to work with a SINGLE SDR using wideband capture.

---

## ✅ What Has Been Completed

### Phase 1: MVP (Single HackRF) - COMPLETE (2025-11-22, 15 minutes)

**Achievement**: Complete WebSocket SDR Gateway in 15 minutes!

**Files Created**:
- `src/hackrf_backend.py` (427 lines) - HackRF hardware abstraction
- `src/gateway_service.py` (336 lines) - WebSocket gateway
- `examples/simple_client.py` (230 lines) - Example client
- `test_live.py` - Quick validation script
- `docs/API_REFERENCE.md` (378 lines) - Complete API documentation

**Key Features**:
- WebSocket server on port 5053
- Single HackRF connection via pyhackrf2
- Frequency tuning (1 MHz - 6 GHz)
- IQ sample streaming (binary WebSocket, up to 20 MB frames)
- Graceful degradation if no HackRF hardware

**Test Results**:
- Hardware: HackRF One (Serial: 718063dc2a54c7a7)
- 16 MB / 8M IQ samples @ 2 MSPS
- Latency: <100ms
- 10-minute stability test: 300+ requests, 100% success rate, 0 crashes

### Phase 2: Multi-Client (Time Slicing) - COMPLETE (2025-11-22)

**Achievement**: Multi-client support with mutex protection!

**Files Created**:
- `src/client_manager.py` (265 lines) - Client lifecycle tracking
- `src/frequency_scheduler.py` (385 lines) - Round-robin queue management
- `test_multi_client.py` (229 lines) - Multi-client validation
- `PHASE2-COMPLETION.md` - Phase 2 documentation

**Files Modified**:
- `src/gateway_service.py` - Updated to v2.0.0 with Phase 2 integration

**Key Features**:
- Multi-client support (tested with 3 concurrent clients)
- ClientManager - UUID-based client tracking, statistics
- FrequencyScheduler - Round-robin queue, priority support
- **asyncio.Lock() mutex protection** - CRITICAL for HackRF thread-safety
- Per-client tracking (requests, samples, bytes)

**Test Results**:
- 3 concurrent clients @ different frequencies (1090 MHz, 162 MHz, 144.8 MHz)
- 12 requests, 96M samples, 183 MB
- **0 errors, 0 crashes, 100% success rate**

**Critical Discovery**:
- **HackRF is NOT thread-safe** - Concurrent access causes memory violations
- **Solution**: `asyncio.Lock()` serializes all HackRF operations
- **MUST ALWAYS** wrap HackRF calls in `async with self.hackrf_lock:`

### Phase 3: Multi-SDR (Resource Pool) - ⚠️ SKIPPED

**Status**: SKIPPED (only one HackRF available)

**Reason**: Phase 4 features work perfectly with ONE SDR using wideband capture. Multi-SDR support can be added later when more hardware is available.

**Impact on Phase 5**: Production deployment focuses on single-SDR optimization, not multi-device orchestration.

### Phase 4: Intelligence (Smart Scheduling) - COMPLETE (2025-11-22, ~45 minutes)

**Achievement**: Smart scheduling with wideband capture - 8-10x faster than estimated!

**Files Created**:
- `src/spectrum_analyzer.py` (368 lines) - FFT, signal detection, auto-gain
- `src/wideband_capture.py` (478 lines) - Digital Down Conversion, multi-client channelization
- `test_spectrum.py` (6/6 tests PASSED) - Spectrum analyzer validation
- `test_wideband.py` (6/6 tests PASSED) - Wideband capture testing
- `test_frequency_grouping.py` (6/6 tests PASSED) - Smart grouping validation
- `PHASE4-DESIGN.md` - Complete architecture design
- `PHASE4-COMPLETION.md` - Phase 4 summary
- `SESSION-PROMPT-PHASE4.md` - Phase 4 session context

**Files Modified**:
- `src/frequency_scheduler.py` (+143 lines) - Wideband mode detection, frequency grouping
- `src/gateway_service.py` - Updated to v4.0.0 with Phase 4 integration
- `README.md` - Phase 4 status, features, test results
- `TODO.md` - Phase 4 completion (11/11 tasks)

**Key Features**:
- Wideband capture (up to 20 MHz bandwidth)
- Digital Down Conversion (frequency shift + filter + decimate)
- Software channelization (multiple clients from single capture)
- Smart frequency grouping (automatic optimization)
- Spectrum analysis (FFT, signal detection, noise floor estimation)
- Auto-gain recommendation

**Test Results**:
- **18/18 tests PASSED** (100% success rate)
- SpectrumAnalyzer: 6/6 tests
- WidebandCapture: 6/6 tests
- FrequencyScheduler: 6/6 tests
- **All tests use synthetic signals** (no hardware dependency)

**Performance Expectations**:
- 20-50% retune reduction for nearby frequencies (<20 MHz apart)
- Trade-off: +10-20% CPU for wideband DDC processing
- Latency: +5-15ms filtering overhead

**Key Innovation**: Phase 4 works with ONE HackRF using wideband capture, no need to wait for Phase 3 multi-SDR!

---

## 🧠 Critical Lessons from All Phases

### Lesson 1: HackRF Thread-Safety (CRITICAL!)

**Discovery**: HackRF library (pyhackrf2) is NOT thread-safe.

**Symptom**: Concurrent `set_frequency()` or `read_samples()` calls cause:
```
exception: access violation reading 0x000001BC6A013040
```

**Solution**: ALWAYS use mutex protection:
```python
# In __init__
self.hackrf_lock = asyncio.Lock()

# Around ALL HackRF operations
async with self.hackrf_lock:
    await self.hackrf_backend.set_frequency(frequency)
    await self.hackrf_backend.set_sample_rate(sample_rate)
    await self.hackrf_backend.set_gains(lna_gain, vga_gain)
    samples = await self.hackrf_backend.read_samples(num_samples)
```

**⚠️ CRITICAL**: This applies to Phase 5 as well - any backend that talks to HackRF needs mutex protection!

### Lesson 2: pyhackrf2 API Quirks

**Property-based API**:
```python
# Use setattr() in async code
setattr(device, 'center_freq', frequency)
setattr(device, 'sample_rate', rate)

# NOT method calls
device.set_center_freq(frequency)  # WRONG!
```

**Method name differences**:
- `get_serial_no()` NOT `get_serial_number()`

**read_samples() is self-contained**:
```python
# Correct
samples = device.read_samples(1000000)

# Wrong (causes "device busy" error)
device.start_rx()
samples = device.read_samples(1000000)
device.stop_rx()
```

### Lesson 3: WebSocket Frame Sizing

**Issue**: Default 1 MB limit too small for IQ samples.

**Solution**: ALWAYS specify `max_size=20*1024*1024`:
```python
# Server
async with websockets.serve(handler, host, port, max_size=20*1024*1024):

# Client
async with websockets.connect(uri, max_size=20*1024*1024) as ws:
```

**Why 20 MB?**
- 2 MSPS * 0.5 sec * 2 bytes (I+Q) * 8 bit = 16 MB
- 20 MB provides headroom

### Lesson 4: Windows Console Encoding (NEW in Phase 4!)

**Issue**: Emoji characters cause `UnicodeEncodeError` on Windows.

**Solution**: Use ASCII-only output (see CRITICAL section above).

**Examples**:
- ✅ → `[OK]` or `[PASS]`
- ❌ → `[ERROR]` or `[FAIL]`
- 📊 → `[STATS]`

**Apply to**: All `print()`, log messages, test output.

### Lesson 5: Development Speed (YOU ARE FAST!)

**Phase 1**: 15 minutes actual vs 4-6 hours estimated = **16-24x faster**
**Phase 4**: 45 minutes actual vs 6-8 hours estimated = **8-10x faster**

**Lesson**: Trust your speed. Design carefully, execute quickly.

**WHY YOU'RE FAST**:
- Code generation is INSTANT (Write tool is atomic)
- File navigation is SECONDS (Read/Grep tools)
- Debugging is INSTANT (read any file)
- No context switch penalty (everything in memory)

**BUT**: Don't make time estimates! Ask user for time instead!

### Lesson 6: Documentation is CRITICAL

**Phase 1-4 Success Factor**: Comprehensive documentation enabled smooth continuation sessions.

**Documentation Requirements** (YOU MUST UPDATE):
1. `README.md` - Phase 5 status, features, test results
2. `TODO.md` - Phase 5 completion, tasks marked done
3. `PHASE5-DESIGN.md` - Phase 5 architecture design
4. `PHASE5-COMPLETION.md` - Detailed Phase 5 summary
5. API documentation if new endpoints added
6. User guide for production deployment

**Format**: Follow existing documentation style (see Phase 1-4 examples).

### Lesson 7: Test Before Declaring Complete

**Phase 1-4 Standard**:
- End-to-end testing (live hardware if available)
- Multi-client testing
- Stability testing (10+ minutes)
- Documentation of ALL test results with numbers

**Phase 5 Requirements**:
- Test backend integrations (dump1090, GNU Radio, etc.)
- Test monitoring dashboard
- Test production deployment (Docker, systemd)
- Document deployment procedures

### Lesson 8: FFT Processing Gain (Phase 4 Discovery)

**Discovery**: FFT processing gain affects noise floor measurements.

**Details**:
- 4096-point FFT provides ~36 dB processing gain
- Noise floor appears lower than expected (e.g., -84 dBFS vs -50 dBFS)
- This is NORMAL and expected behavior

**Impact on Phase 5**: If implementing monitoring dashboard with spectrum display, account for FFT processing gain in visualization.

### Lesson 9: Synthetic Signal Testing (Phase 4 Success)

**Discovery**: All Phase 4 tests (18/18) passed using SYNTHETIC signals - no hardware required!

**Example**:
```python
# Generate multi-tone test signal
t = np.arange(num_samples) / sample_rate
tone1 = np.exp(2j * np.pi * 2e6 * t) * 0.1  # +2 MHz
tone2 = np.exp(2j * np.pi * -3e6 * t) * 0.05  # -3 MHz
noise = (np.random.randn(num_samples) + 1j * np.random.randn(num_samples)) * 0.001
signal = tone1 + tone2 + noise
```

**Benefits**:
- Deterministic, repeatable tests
- Fast validation (no hardware setup)
- CI/CD friendly

**Phase 5 Application**: Test monitoring dashboard with synthetic data before connecting to live SDR.

### Lesson 10: Phase 3 Not Required for Phase 4

**Discovery**: Phase 4 (wideband capture) works perfectly with ONE SDR.

**Reason**: Wideband capture uses software DDC to serve multiple clients from single 20 MHz capture.

**Impact on Phase 5**: Production deployment can focus on single-SDR optimization. Multi-SDR support (Phase 3) is a future enhancement, not a prerequisite.

---

## 🎯 Phase 5: Production Deployment

### Goal

Transform the SDR Gateway from a working prototype into a production-ready service with monitoring, integration with external tools, and robust deployment options.

### Core Features to Implement (DISCUSS WITH USER FIRST!)

#### 1. Backend Integration

**Concept**: Support multiple SDR backends beyond direct HackRF control.

**Potential Backends**:
- **dump1090**: ADS-B decoder (TCP connection to existing dump1090 instance)
- **GNU Radio**: Connect to GNU Radio flowgraphs via ZeroMQ
- **PortaPack Serial**: Reuse Serial Gateway code for PortaPack H2 integration
- **rtl_tcp**: Connect to rtl_tcp server for RTL-SDR support

**Benefits**:
- Leverage existing tools (no reinventing the wheel)
- Support multiple SDR hardware types
- Use proven decoders (dump1090 for ADS-B)

**Questions for User**:
- Which backends are priority?
- dump1090 integration needed?
- GNU Radio support required?
- PortaPack serial backend (Serial Gateway reuse)?

#### 2. REST API Alongside WebSocket

**Concept**: Add REST API for simpler client integration.

**Example Endpoints**:
```
GET  /api/status              - Gateway status
GET  /api/clients             - List connected clients
POST /api/tune                - Set frequency (simpler than WebSocket)
GET  /api/spectrum            - Current spectrum data
GET  /api/stats               - Performance statistics
```

**Benefits**:
- Easier integration for simple clients
- Better for monitoring/scripting
- Can reuse existing WebSocket infrastructure

**Questions for User**:
- REST API needed?
- Authentication/authorization required?
- Rate limiting needed?

#### 3. Monitoring Dashboard

**Concept**: Real-time web dashboard for monitoring gateway status.

**Features**:
- Connected clients list
- Frequency allocations (visual spectrum view)
- Performance metrics (retune count, latency, CPU usage)
- Spectrum waterfall (if SpectrumAnalyzer integrated)
- SDR status (frequency, gains, sample rate)

**Technology Options**:
- **Flask + HTML/JS**: Simple, lightweight
- **Streamlit**: Fast prototyping, Python-only
- **React + FastAPI**: Production-grade, requires frontend build
- **Grafana + Prometheus**: Industry standard, overkill for single SDR

**Questions for User**:
- Dashboard technology preference?
- Real-time updates needed (WebSocket) or polling (AJAX)?
- Metrics to track?

#### 4. Deployment & Operations

**Concept**: Make it easy to deploy and run as a production service.

**Deployment Options**:
- **Docker**: Containerization for portability
- **systemd**: Linux service for auto-start
- **Windows Service**: Run as Windows service
- **Configuration File**: YAML/TOML config instead of hardcoded values

**Operations Features**:
- Logging levels (DEBUG, INFO, WARNING, ERROR)
- Log rotation
- Crash recovery (auto-restart)
- Metrics export (Prometheus format)
- Health check endpoint

**Questions for User**:
- Docker containerization needed?
- systemd service?
- Configuration management approach?

#### 5. Documentation & User Guides

**Concept**: Complete documentation for end users (not just developers).

**Documentation Needed**:
- **User Guide**: How to install, configure, run
- **API Reference**: Complete REST + WebSocket API docs
- **Deployment Guide**: Docker, systemd, Windows service setup
- **Integration Guide**: How to connect apps (ADS-B, AIS, APRS)
- **Troubleshooting**: Common issues and solutions

**Questions for User**:
- Documentation format (Markdown, Sphinx, ReadTheDocs)?
- Audience (developers only or end users)?

---

## 📝 Implementation Plan (AFTER USER DISCUSSION!)

**IMPORTANT**: DO NOT start implementation until you've discussed scope with user!

### Step 0: Discussion & Scope Definition

**FIRST STEP**: Present Phase 5 discussion topics to user:
1. Backend integration priority (dump1090, GNU Radio, etc.)
2. REST API requirements
3. Monitoring dashboard technology choice
4. Deployment options (Docker, systemd, etc.)
5. Documentation scope

**Get clear decisions before proceeding!**

### Step 1: Review & Update Old Documentation

**Before coding anything**:
1. Read all existing documentation (see list above)
2. Identify obsolete information
3. Update for Phase 4 changes
4. Document Phase 3 skip decision
5. Create PHASE5-DESIGN.md based on user decisions

### Step 2: Backend Integration (If Prioritized)

**Example: dump1090 Integration**

**File**: `src/dump1090_backend.py`

**Key Components**:
```python
class Dump1090Backend:
    """
    Backend that connects to dump1090 TCP server

    dump1090 provides ADS-B data on TCP port (default 30002 for raw, 30003 for SBS)
    """

    def __init__(self, host: str = 'localhost', port: int = 30002):
        self.host = host
        self.port = port
        self.reader = None
        self.writer = None

    async def connect(self):
        """Connect to dump1090 TCP server"""
        self.reader, self.writer = await asyncio.open_connection(self.host, self.port)
        logger.info(f"Connected to dump1090 at {self.host}:{self.port}")

    async def read_samples(self, num_samples: int) -> bytes:
        """
        Read samples from dump1090

        Note: dump1090 provides decoded messages, not raw IQ samples
        This backend translates dump1090 messages to gateway format
        """
        data = await self.reader.read(num_samples)
        return data
```

**Integration Point**: Update `src/gateway_service.py` to support multiple backends:
```python
# Backend selection
if config['backend'] == 'hackrf':
    self.backend = HackRFBackend()
elif config['backend'] == 'dump1090':
    self.backend = Dump1090Backend(host=config['dump1090_host'])
elif config['backend'] == 'gnuradio':
    self.backend = GNURadioBackend(zmq_endpoint=config['gnuradio_endpoint'])
else:
    raise ValueError(f"Unknown backend: {config['backend']}")
```

### Step 3: REST API (If Prioritized)

**File**: `src/rest_api.py`

**Technology**: FastAPI (modern, async, auto-documentation)

**Example**:
```python
from fastapi import FastAPI
from pydantic import BaseModel

app = FastAPI(title="SDR Gateway API", version="5.0.0")

class TuneRequest(BaseModel):
    frequency: float
    sample_rate: float = 2e6
    lna_gain: int = 32
    vga_gain: int = 40

@app.get("/api/status")
async def get_status():
    """Get gateway status"""
    return {
        "version": "5.0.0",
        "backend": "hackrf",
        "clients": len(gateway.client_manager.clients),
        "current_frequency": gateway.current_frequency
    }

@app.post("/api/tune")
async def tune_frequency(req: TuneRequest):
    """Tune to frequency (simplified vs WebSocket)"""
    # Reuse WebSocket backend
    async with gateway.hackrf_lock:
        await gateway.hackrf_backend.set_frequency(req.frequency)
        await gateway.hackrf_backend.set_gains(req.lna_gain, req.vga_gain)

    return {"status": "ok", "frequency": req.frequency}

@app.get("/api/spectrum")
async def get_spectrum():
    """Get current spectrum data (if SpectrumAnalyzer integrated)"""
    if not gateway.spectrum_analyzer:
        return {"error": "Spectrum analyzer not enabled"}

    # Get latest spectrum data
    freqs, power_db = gateway.latest_spectrum

    return {
        "frequencies": freqs.tolist(),
        "power_db": power_db.tolist()
    }
```

**Integration**: Run FastAPI alongside WebSocket server:
```python
import uvicorn
from fastapi import FastAPI

# In gateway_service.py
async def run_rest_api():
    config = uvicorn.Config(rest_api.app, host="0.0.0.0", port=8080)
    server = uvicorn.Server(config)
    await server.serve()

async def main():
    # Start WebSocket server
    ws_task = asyncio.create_task(start_websocket_server())

    # Start REST API
    rest_task = asyncio.create_task(run_rest_api())

    # Run both
    await asyncio.gather(ws_task, rest_task)
```

### Step 4: Monitoring Dashboard (If Prioritized)

**File**: `src/dashboard.py` or `static/dashboard.html`

**Example: Flask + HTML/JS Dashboard**

**Backend** (`src/dashboard.py`):
```python
from flask import Flask, render_template, jsonify

app = Flask(__name__)

@app.route('/')
def index():
    """Main dashboard page"""
    return render_template('dashboard.html')

@app.route('/api/dashboard/status')
def dashboard_status():
    """Dashboard data endpoint"""
    return jsonify({
        'clients': [
            {
                'id': cid,
                'frequency': cfg['frequency'],
                'sample_rate': cfg['sample_rate'],
                'requests': stats['requests']
            }
            for cid, (cfg, stats) in gateway.get_all_clients().items()
        ],
        'scheduler': gateway.scheduler.get_stats(),
        'retune_count': gateway.scheduler.total_retunes,
        'uptime': gateway.get_uptime()
    })

@app.route('/api/dashboard/spectrum')
def dashboard_spectrum():
    """Spectrum data for waterfall display"""
    if not gateway.spectrum_analyzer:
        return jsonify({'error': 'Spectrum analyzer not enabled'})

    freqs, power_db = gateway.latest_spectrum
    return jsonify({
        'frequencies': freqs.tolist(),
        'power_db': power_db.tolist()
    })
```

**Frontend** (`templates/dashboard.html`):
```html
<!DOCTYPE html>
<html>
<head>
    <title>SDR Gateway Dashboard</title>
    <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
</head>
<body>
    <h1>SDR Gateway Dashboard</h1>

    <div id="status">
        <h2>Status</h2>
        <p>Clients: <span id="client-count">0</span></p>
        <p>Retunes: <span id="retune-count">0</span></p>
        <p>Uptime: <span id="uptime">0s</span></p>
    </div>

    <div id="clients">
        <h2>Connected Clients</h2>
        <table id="client-table">
            <thead>
                <tr>
                    <th>ID</th>
                    <th>Frequency (MHz)</th>
                    <th>Sample Rate (MSPS)</th>
                    <th>Requests</th>
                </tr>
            </thead>
            <tbody></tbody>
        </table>
    </div>

    <div id="spectrum">
        <h2>Spectrum</h2>
        <canvas id="spectrum-chart"></canvas>
    </div>

    <script>
        // Fetch status every 1 second
        setInterval(async () => {
            const response = await fetch('/api/dashboard/status');
            const data = await response.json();

            // Update status
            document.getElementById('client-count').textContent = data.clients.length;
            document.getElementById('retune-count').textContent = data.retune_count;
            document.getElementById('uptime').textContent = data.uptime + 's';

            // Update client table
            const tbody = document.querySelector('#client-table tbody');
            tbody.innerHTML = data.clients.map(c => `
                <tr>
                    <td>${c.id}</td>
                    <td>${(c.frequency / 1e6).toFixed(3)}</td>
                    <td>${(c.sample_rate / 1e6).toFixed(1)}</td>
                    <td>${c.requests}</td>
                </tr>
            `).join('');
        }, 1000);

        // Spectrum chart (update every 500ms)
        const ctx = document.getElementById('spectrum-chart').getContext('2d');
        const chart = new Chart(ctx, {
            type: 'line',
            data: {
                labels: [],
                datasets: [{
                    label: 'Power (dB)',
                    data: [],
                    borderColor: 'rgb(75, 192, 192)',
                    tension: 0.1
                }]
            },
            options: {
                responsive: true,
                scales: {
                    y: {
                        title: { display: true, text: 'Power (dB)' }
                    },
                    x: {
                        title: { display: true, text: 'Frequency (MHz)' }
                    }
                }
            }
        });

        setInterval(async () => {
            const response = await fetch('/api/dashboard/spectrum');
            const data = await response.json();

            if (!data.error) {
                chart.data.labels = data.frequencies.map(f => (f / 1e6).toFixed(2));
                chart.data.datasets[0].data = data.power_db;
                chart.update();
            }
        }, 500);
    </script>
</body>
</html>
```

### Step 5: Deployment Configuration

**File**: `docker/Dockerfile`

**Example: Docker Container**

```dockerfile
FROM python:3.11-slim

# Install dependencies
RUN apt-get update && apt-get install -y \
    libhackrf-dev \
    libusb-1.0-0 \
    && rm -rf /var/lib/apt/lists/*

# Set working directory
WORKDIR /app

# Copy requirements
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy source
COPY src/ src/
COPY static/ static/
COPY templates/ templates/

# Expose ports
EXPOSE 5053 8080 5000

# Environment variables
ENV HACKRF_DEVICE_SERIAL=""
ENV LOG_LEVEL="INFO"
ENV SMART_MODE="true"

# Run gateway
CMD ["python", "src/gateway_service.py"]
```

**File**: `docker-compose.yml`

```yaml
version: '3.8'

services:
  sdr-gateway:
    build: .
    container_name: sdr-gateway
    privileged: true  # Required for USB access
    devices:
      - /dev/bus/usb:/dev/bus/usb  # USB device access
    ports:
      - "5053:5053"  # WebSocket
      - "8080:8080"  # REST API
      - "5000:5000"  # Dashboard
    volumes:
      - ./logs:/app/logs
      - ./config:/app/config
    environment:
      - LOG_LEVEL=INFO
      - SMART_MODE=true
    restart: unless-stopped
```

**File**: `systemd/sdr-gateway.service`

```ini
[Unit]
Description=SDR Gateway Service
After=network.target

[Service]
Type=simple
User=sdr
WorkingDirectory=/opt/sdr-gateway
ExecStart=/usr/bin/python3 src/gateway_service.py
Restart=always
RestartSec=10

# Environment
Environment="LOG_LEVEL=INFO"
Environment="SMART_MODE=true"

# Logging
StandardOutput=journal
StandardError=journal

[Install]
WantedBy=multi-user.target
```

### Step 6: Configuration Management

**File**: `config/gateway.yaml`

```yaml
# SDR Gateway Configuration

# Backend selection
backend: hackrf  # Options: hackrf, dump1090, gnuradio

# HackRF backend configuration
hackrf:
  device_serial: null  # null = auto-detect, or specify serial
  default_sample_rate: 2000000  # 2 MSPS
  default_lna_gain: 32
  default_vga_gain: 40

# dump1090 backend configuration
dump1090:
  host: localhost
  port: 30002  # Raw format port

# GNU Radio backend configuration
gnuradio:
  zmq_endpoint: "tcp://localhost:5555"

# WebSocket server
websocket:
  host: 0.0.0.0
  port: 5053
  max_message_size: 20971520  # 20 MB

# REST API
rest_api:
  enabled: true
  host: 0.0.0.0
  port: 8080
  cors_enabled: false

# Dashboard
dashboard:
  enabled: true
  host: 0.0.0.0
  port: 5000

# Smart scheduling (Phase 4)
smart_mode:
  enabled: true
  wideband_max_bandwidth: 20000000  # 20 MHz
  spectrum_analyzer:
    enabled: true
    fft_size: 4096

# Scheduler
scheduler:
  default_time_slice: 1.0  # seconds
  min_time_slice: 0.1
  max_time_slice: 10.0

# Logging
logging:
  level: INFO  # DEBUG, INFO, WARNING, ERROR
  file: logs/gateway.log
  max_size: 10485760  # 10 MB
  backup_count: 5
```

**File**: `src/config.py`

```python
import yaml
from dataclasses import dataclass
from typing import Optional

@dataclass
class GatewayConfig:
    """Gateway configuration"""

    # Load from YAML
    @classmethod
    def from_yaml(cls, path: str = 'config/gateway.yaml'):
        with open(path) as f:
            config = yaml.safe_load(f)

        # Validate and create config object
        return cls(
            backend=config['backend'],
            hackrf_config=config.get('hackrf', {}),
            websocket_config=config['websocket'],
            rest_api_config=config.get('rest_api', {}),
            dashboard_config=config.get('dashboard', {}),
            smart_mode_config=config.get('smart_mode', {}),
            scheduler_config=config.get('scheduler', {}),
            logging_config=config.get('logging', {})
        )
```

### Step 7: Testing

**Create**: `test_production.py`

**Test Cases**:
1. **Backend Integration Test**:
   - Test dump1090 connection (if implemented)
   - Test GNU Radio connection (if implemented)
   - Verify data flow from backend to clients

2. **REST API Test**:
   - Test all endpoints (status, tune, spectrum, etc.)
   - Verify CORS headers (if enabled)
   - Test error handling

3. **Dashboard Test**:
   - Test dashboard loads
   - Test real-time updates
   - Test spectrum chart

4. **Deployment Test**:
   - Test Docker container build
   - Test systemd service start/stop
   - Test configuration loading

5. **Performance Test**:
   - Test with 10+ concurrent clients
   - Measure latency, CPU, memory
   - Document production performance

### Step 8: Documentation

**Create/Update**:

1. **USER-GUIDE.md** - End user documentation:
   - Installation (pip, Docker, systemd)
   - Configuration (YAML file)
   - Running the gateway
   - Connecting clients
   - Monitoring dashboard

2. **DEPLOYMENT-GUIDE.md** - Deployment procedures:
   - Docker deployment
   - systemd service setup
   - Windows service setup
   - Configuration options
   - Troubleshooting

3. **API-REFERENCE.md** (update):
   - REST API endpoints
   - WebSocket protocol (existing)
   - Authentication (if implemented)
   - Rate limiting (if implemented)

4. **INTEGRATION-GUIDE.md** - How to integrate apps:
   - ADS-B app integration
   - AIS app integration
   - APRS app integration
   - Custom app development

5. **PHASE5-DESIGN.md** - Architecture design
6. **PHASE5-COMPLETION.md** - Phase 5 summary

### Step 9: Git Commit

**Only after**:
- ✅ All features implemented
- ✅ All tests passing
- ✅ All documentation updated
- ✅ User approval on scope/design

**Commit Message Format**:
```
SDR Gateway PHASE 5 COMPLETE: Production Deployment

Implemented Phase 5 (Production Deployment) with backend integration,
REST API, monitoring dashboard, and deployment options.

X Files Created:
- src/dump1090_backend.py (XXX lines) - dump1090 integration
- src/rest_api.py (XXX lines) - FastAPI REST endpoints
- src/dashboard.py (XXX lines) - Flask monitoring dashboard
- templates/dashboard.html (XXX lines) - Dashboard frontend
- docker/Dockerfile - Docker containerization
- docker-compose.yml - Docker Compose config
- systemd/sdr-gateway.service - systemd service
- config/gateway.yaml - Configuration file
- src/config.py (XXX lines) - Configuration management
- USER-GUIDE.md - End user documentation
- DEPLOYMENT-GUIDE.md - Deployment procedures
- INTEGRATION-GUIDE.md - App integration guide
- PHASE5-DESIGN.md - Architecture design
- PHASE5-COMPLETION.md - Phase 5 summary

X Files Modified:
- src/gateway_service.py - Multi-backend support, config loading
- requirements.txt - Added FastAPI, Flask, PyYAML
- README.md - Phase 5 status

Key Features:
[OK] Backend integration (dump1090, GNU Radio, etc.)
[OK] REST API (FastAPI, auto-documentation)
[OK] Monitoring dashboard (Flask + Chart.js)
[OK] Docker containerization
[OK] systemd service
[OK] YAML configuration management
[OK] Production logging and monitoring
[OK] Complete user documentation

Test Results:
- Backend integration: XX backends tested
- REST API: XX endpoints tested, 100% success
- Dashboard: Real-time updates working
- Docker: Container builds and runs successfully
- systemd: Service starts/stops correctly
- Performance: XX clients, YY% CPU, ZZ MB memory

Documentation:
- USER-GUIDE.md - Complete installation and usage guide
- DEPLOYMENT-GUIDE.md - Docker, systemd, configuration
- INTEGRATION-GUIDE.md - App integration examples
- API-REFERENCE.md - Updated with REST endpoints
- PHASE5-COMPLETION.md - Complete Phase 5 summary

[GENERATED] Generated with Claude Code

Co-Authored-By: Claude <noreply@anthropic.com>
```

---

## 🎯 Success Criteria

**Phase 5 is ONLY complete when ALL of these are met**:

### Technical Success
- [ ] Backend integration working (at least 1 backend beyond HackRF)
- [ ] REST API implemented and tested
- [ ] Monitoring dashboard functional
- [ ] Deployment options working (Docker OR systemd)
- [ ] Configuration management (YAML file)
- [ ] Production logging and error handling
- [ ] No regressions in Phase 1-4 functionality

### Testing Success
- [ ] Backend integration tested with real tools (dump1090, etc.)
- [ ] REST API: All endpoints tested, 100% success
- [ ] Dashboard: Real-time updates verified
- [ ] Deployment: Docker/systemd tested and working
- [ ] Performance: 10+ clients, measured CPU/memory
- [ ] Live hardware testing (if available)

### Documentation Success
- [ ] README.md updated with Phase 5 status
- [ ] TODO.md Phase 5 section marked complete
- [ ] USER-GUIDE.md created (installation, usage)
- [ ] DEPLOYMENT-GUIDE.md created (Docker, systemd)
- [ ] INTEGRATION-GUIDE.md created (app integration)
- [ ] PHASE5-DESIGN.md created
- [ ] PHASE5-COMPLETION.md created
- [ ] API-REFERENCE.md updated (REST endpoints)
- [ ] Old documentation reviewed and updated

### Code Quality
- [ ] Docstrings on all new classes and methods
- [ ] Type hints where appropriate
- [ ] Error handling for all failure modes
- [ ] Logging for debugging and monitoring
- [ ] No TODO comments left in code
- [ ] Follows existing code style (Phase 1-4 pattern)
- [ ] **NO EMOJI in console output** (Windows compatibility!)

---

## ⚠️ Common Pitfalls to Avoid

### Pitfall 1: Forgetting HackRF Mutex (STILL APPLIES!)

**WRONG**:
```python
# Direct HackRF access (will cause crashes!)
await self.hackrf_backend.set_frequency(frequency)
```

**CORRECT**:
```python
# ALWAYS use mutex
async with self.hackrf_lock:
    await self.hackrf_backend.set_frequency(frequency)
```

**Applies to**: Any backend that talks to HackRF (even through wrapper layers)!

### Pitfall 2: Using Emoji in Console Output

**WRONG**:
```python
print("✅ REST API started")
print("❌ Connection failed")
```

**CORRECT**:
```python
print("[OK] REST API started")
print("[ERROR] Connection failed")
```

**Windows will crash with UnicodeEncodeError!**

### Pitfall 3: Making Time Estimates

**WRONG**:
```python
# Estimated time: 2-3 hours
```

**CORRECT**:
```python
# Ask user for time
print("What is the time now?")
# User responds: "14:30"
# Document: Started at 14:30
```

**You are 8-10x faster than you estimate - don't guess!**

### Pitfall 4: Starting Without User Discussion

**WRONG**:
```python
# Start coding immediately
# Implement dump1090 + GNU Radio + REST API + Dashboard
```

**CORRECT**:
```python
# Present options to user first
print("Phase 5 has several components. Which should I prioritize?")
print("1. Backend integration (dump1090, GNU Radio)")
print("2. REST API")
print("3. Monitoring dashboard")
print("4. Deployment (Docker, systemd)")
print("5. Documentation")
# Wait for user decision, then implement
```

**Phase 5 has architectural decisions - discuss first!**

### Pitfall 5: Not Reviewing Old Documentation

**WRONG**:
```python
# Start coding without reading docs
# Create new documentation without checking existing
```

**CORRECT**:
```python
# Read all existing docs first
# Identify obsolete information
# Update old docs for Phase 4 changes
# Document Phase 3 skip decision
# Then create new Phase 5 docs
```

**Old docs may be obsolete or need updates!**

### Pitfall 6: Over-Engineering

**Don't**:
- Build a full-featured SDR spectrum analyzer (use existing tools)
- Implement complex authentication (not required for local use)
- Add Kubernetes orchestration (overkill for single SDR)

**Do**:
- Focus on core production features
- Keep it simple and well-tested
- Document future enhancements in TODO.md

### Pitfall 7: Incomplete Deployment Testing

**Phase 5 is about PRODUCTION**. You MUST test:
- Docker container builds and runs
- systemd service starts/stops
- Configuration loading works
- Logs are written correctly
- Dashboard accessible from browser
- REST API accessible from curl/Postman

**Don't just write deployment files - TEST them!**

---

## 📚 Required Reading Before Starting

**Read these files in this order**:

1. `README.md` - Project overview, current status
2. `TODO.md` - Phase 5 requirements
3. `PHASE4-COMPLETION.md` - What was just completed
4. `PHASE4-DESIGN.md` - Phase 4 architecture
5. `src/gateway_service.py` - Current gateway (v4.0.0)
6. `src/frequency_scheduler.py` - Current scheduler with wideband support
7. `src/wideband_capture.py` - Phase 4 wideband capture
8. `src/spectrum_analyzer.py` - Phase 4 spectrum analysis
9. `docs/API_REFERENCE.md` - Current WebSocket API
10. `SESSION-PROMPT-PHASE4.md` - Phase 4 context

**CRITICAL**: Also check for obsolete information in these files and update as needed!

**DO NOT START CODING until you've**:
1. Read and understood all files above
2. Discussed Phase 5 scope with user
3. Created PHASE5-DESIGN.md with user-approved architecture

---

## 🚀 Getting Started Checklist

**Complete this checklist before writing any code**:

- [ ] Read this SESSION-PROMPT-PHASE5.md completely
- [ ] Ask user: "What is the time now?" (record as session start time)
- [ ] Read README.md and understand current architecture
- [ ] Read PHASE4-COMPLETION.md and understand what was just built
- [ ] Read all source files (gateway, scheduler, wideband, spectrum)
- [ ] **Review ALL documentation for obsolete information**
- [ ] **Update old documentation for Phase 4 changes**
- [ ] **Document Phase 3 skip decision in old docs**
- [ ] Present Phase 5 discussion topics to user
- [ ] Get user decisions on scope (backends, API, dashboard, deployment)
- [ ] Create PHASE5-DESIGN.md with architecture plan
- [ ] Get user approval on design
- [ ] Ask user: "What is the time now?" (record as implementation start time)
- [ ] Begin implementation

**Only proceed when ALL boxes are checked!**

---

## 📞 Questions to Ask If Stuck

**If anything is unclear, ASK THE USER**:

- "What time is it now?" (for timestamps)
- "Which backend integration should I prioritize: dump1090, GNU Radio, or PortaPack serial?"
- "Should I implement REST API or focus on WebSocket only?"
- "Dashboard technology preference: Flask, Streamlit, or React?"
- "Docker deployment needed or systemd service sufficient?"
- "Should I implement authentication or is local-only access acceptable?"
- "Any specific metrics you want tracked in the dashboard?"

**Better to ask than to guess wrong!**

---

## 🎓 Final Notes

### Remember Robin's Philosophy

**"Samen Beter" (Better Together)** - You're not just executing tasks, you're learning and building together.

**"Door dit eerst te doen leer ik veel sneller"** - By doing this first (HackRF direct control), we learn faster than using PortaPack black boxes.

### Your Mission

**Primary**: Transform SDR Gateway into production-ready service with monitoring and deployment options.

**Secondary**: Document thoroughly so the gateway can be deployed and maintained by others.

**Tertiary**: Learn deeply - understand production deployment best practices, not just how to write code.

### Success Metrics

**You succeed when**:
1. Phase 5 features work correctly (backend integration, REST API, dashboard, deployment)
2. Production deployment is tested and documented
3. All tests pass
4. Old documentation reviewed and updated
5. New documentation complete (user guide, deployment guide)
6. Git commit is pushed
7. You can explain the production architecture to Robin

### Time Awareness

**REMEMBER**:
- NO time estimates!
- Ask user for time at key moments
- Use actual timestamps in documentation
- You are 8-10x faster than you think!

### Windows Compatibility

**REMEMBER**:
- NO emoji in console output!
- Use ASCII alternatives: [OK], [ERROR], [PASS], [FAIL]
- Windows console encoding is fragile!

### Documentation First

**REMEMBER**:
- Read ALL old documentation before coding
- Identify obsolete information
- Update old docs for Phase 4 changes
- Document Phase 3 skip decision
- Create comprehensive Phase 5 docs

---

**Version**: 1.0
**Created**: 2025-11-22
**Last Updated**: 2025-11-22
**For**: Claude Code Session (Phase 5)
**Prerequisites**: Phase 1 ✅, Phase 2 ✅, Phase 3 ⚠️ SKIPPED, Phase 4 ✅

---

> "Production is not about making it work - it's about making it RELIABLE!" 🔧
>
> **Phase 1 Lesson**: 15 minutes actual vs 4-6 hours estimated - Trust your speed!
> **Phase 2 Lesson**: HackRF is NOT thread-safe - Always use asyncio.Lock()!
> **Phase 4 Lesson**: 45 minutes actual vs 6-8 hours estimated - 8-10x faster!
> **Phase 4 Lesson**: Windows console emoji = UnicodeEncodeError - Use ASCII only!
> **Phase 5 Mission**: Make it PRODUCTION READY - Deployment, Monitoring, Documentation!
