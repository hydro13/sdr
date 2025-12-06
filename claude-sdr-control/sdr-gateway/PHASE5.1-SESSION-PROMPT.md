# Phase 5.1: Advanced Features - Session Prompt

**Purpose**: Complete context for implementing Phase 5.1 Advanced Features
**Created**: 2025-11-23
**Phase**: Phase 5.1 (Advanced Features - WebSocket, Spectrum Analyzer, Performance)
**Prerequisites**: Phase 5 COMPLETE (90% - core production deployed)

---

## 🚨 DOCUMENTATION REQUIREMENTS - READ FIRST!

**CRITICAL**: Phase 5.1 has STRICT documentation requirements. You MUST:

### 1. Create Session Status Document (START of session)
**File**: `SESSION-STATUS-<date>-PHASE5.1.md`
**When**: At START of session, BEFORE writing any code
**Contents**:
- Session start time
- Phase 5.1 objectives
- Tasks planned for this session
- Architecture decisions to be made

### 2. Update Session Status Document (DURING session)
**When**: After EVERY major task completion
**Update with**:
- What was implemented
- Files modified/created (with line counts)
- Problems encountered and solutions
- Architecture decisions made
- Test results

### 3. Create Phase 5.1 Completion Document (END of session)
**File**: `PHASE5.1-COMPLETION.md`
**When**: When Phase 5.1 is COMPLETE (all tasks done)
**Contents**:
- Complete feature list (what was implemented)
- Files modified/created (full list with line counts)
- API changes (new endpoints, modified responses)
- Database changes (new event types, schema changes)
- Testing results (all tests with pass/fail status)
- Performance metrics (before/after comparisons)
- Architecture decisions (why certain approaches were chosen)
- Known limitations
- Integration points with existing phases
- Next steps (Phase 6 or future enhancements)

### 4. Update TODO.md (CONTINUOUS)
**When**: After EVERY task completion
**Update**:
- Mark completed tasks as [x]
- Update progress percentages
- Update "Last Updated" date
- Update Phase 5.1 status section
- Update Progress Tracking section

### 5. Update WEB-SERVER-README.md (IF API changes)
**When**: After adding/modifying API endpoints
**Update**:
- Add new endpoints to Gateway Control API section
- Update endpoint descriptions if behavior changed
- Add new examples
- Update architecture diagram if needed

### 6. Update SESSION-PROMPT.md (END of session)
**When**: At END of session
**Update**:
- Add Phase 5.1 completion notes
- Update "What's Already Been Done?" section
- Add new lessons learned
- Update architecture diagram if changed

### 📋 Documentation Checklist

Before ending session, verify ALL of these are complete:

- [ ] SESSION-STATUS-<date>-PHASE5.1.md created and complete
- [ ] PHASE5.1-COMPLETION.md created (if phase complete)
- [ ] TODO.md updated (tasks marked, progress updated)
- [ ] WEB-SERVER-README.md updated (if API changed)
- [ ] SESSION-PROMPT.md updated with Phase 5.1 notes
- [ ] All files have accurate line counts documented
- [ ] All architecture decisions documented with rationale
- [ ] All test results documented (pass/fail with details)
- [ ] All known issues/limitations documented

**IMPORTANT**: Do NOT end session until this checklist is 100% complete!

---

## 🎯 Phase 5.1 Objectives

### What Is Phase 5.1?

Phase 5.1 adds **advanced features** to the production-ready SDR Gateway web UI:

**Core Features**:
1. **WebSocket Real-time Updates** - Replace REST polling with WebSocket push
2. **Spectrum Analyzer Visualization** - FFT waterfall display for signal analysis
3. **Performance Profiling** - CPU/memory usage graphs
4. **Auto-restart Watchdog** - Automatic recovery from crashes
5. **Advanced Configuration UI** - Rich configuration editor

**Why Phase 5.1?**

Phase 5 (90% complete) provides PRODUCTION READY core functionality:
- Gateway start/stop control ✅
- Status monitoring (polling) ✅
- Client list ✅
- Database logging ✅
- Settings integration ✅

Phase 5.1 adds **advanced features** for power users and production monitoring.

---

## 📚 Required Reading (Read BEFORE starting!)

### Essential Documents (Read in this order)

1. **[TODO.md](TODO.md)** (793 lines)
   - Current project status
   - Phase 5 completion summary
   - Phase 5.1 task list
   - Architecture overview
   - Progress tracking

2. **[SESSION-STATUS-2025-11-23-UI-FIXES.md](SESSION-STATUS-2025-11-23-UI-FIXES.md)** (305 lines)
   - Latest session (Phase 5 UI integration)
   - Problems encountered and solutions
   - Lessons learned: "Gebruik wat er al bestaat!"
   - Architecture decisions made

3. **[PHASE5-DESIGN.md](PHASE5-DESIGN.md)** (1,106 lines)
   - Complete Phase 5 architecture
   - All API endpoints (9 endpoints)
   - Database schema
   - UI component structure
   - Performance metrics

4. **[PHASE5D-COMPLETION.md](PHASE5D-COMPLETION.md)** (411 lines)
   - Gateway dashboard implementation
   - REST polling architecture (2s/3s/5s intervals)
   - Current dashboard features
   - Performance metrics

5. **[WEB-SERVER-README.md](../WEB-SERVER-README.md)** (Gateway section, line 946+)
   - Current API endpoints
   - Gateway dashboard features
   - Database events
   - Security warnings

### Key Context Points

**Current Architecture** (Phase 5 - 90% complete):
```
Web Browser (localhost:5051)
  ↓ REST API (JSON/HTTP, polling 2s/3s/5s)
sdr_web_server.py (port 5051)
  - Gateway Control API (8 endpoints)
  - Process Manager (subprocess.Popen)
  - Database Logger (activity_logs)
  ↓ subprocess (CREATE_NEW_CONSOLE)
sdr-gateway/src/gateway_service.py (port 5053)
  - WebSocket Server (client connections)
  - HackRF Backend (pyhackrf2)
  - Multi-Client Support (Phase 2)
  - Smart Scheduling (Phase 4)
  ↓ USB
HackRF One
```

**What Works Now**:
- Gateway dashboard loads in unified dashboard (🔌 tab)
- Start/Stop buttons work (subprocess.Popen management)
- Status monitoring (REST polling every 2s)
- Client list (REST polling every 3s)
- Routing info (REST polling every 5s)
- Settings modal integration (Gateway Configuration)
- HackRF detection (radioconda path)
- Database logging (10 event types)

**What Phase 5.1 Adds**:
- WebSocket real-time updates (replace polling)
- Spectrum analyzer (FFT visualization)
- Performance graphs (CPU/memory)
- Auto-restart watchdog
- Advanced configuration UI

---

## 🏗️ Phase 5.1 Architecture

### Target Architecture (After Phase 5.1)

```
Web Browser (localhost:5051)
  ↓
  ├─ REST API (control: start/stop/config)
  └─ WebSocket (real-time: status/clients/routing/spectrum) ← NEW!
     ↓
sdr_web_server.py (port 5051)
  - Gateway Control API (8 endpoints - existing)
  - Gateway WebSocket Endpoint (/ws/gateway) ← NEW!
  - Process Manager (subprocess.Popen)
  - Database Logger (activity_logs)
  - Watchdog Monitor ← NEW!
  ↓ subprocess
gateway_service.py (port 5053)
  - WebSocket Server (client connections)
  - HackRF Backend
  - Performance Monitor ← NEW!
  - FFT Processor ← NEW!
  ↓
HackRF One
```

### New Components Overview

**1. WebSocket Endpoint** (`/ws/gateway` on port 5051)
- Browser connects to web-server WebSocket (NOT gateway WebSocket!)
- Web-server pushes real-time updates (status, clients, routing)
- Replaces REST polling (2s/3s/5s → instant push)
- Uses existing database queries (same data, different delivery)

**2. Spectrum Analyzer**
- FFT processing in gateway_service.py (numpy.fft)
- Spectrum data sent via WebSocket (frequency bins + power levels)
- Browser renders waterfall (HTML5 Canvas or Chart.js)
- Configurable FFT size (1024/2048/4096)

**3. Performance Monitor**
- psutil integration (CPU%, memory%, disk I/O)
- Performance data logged to database (new event type)
- Performance graphs on dashboard (Chart.js)
- Historical data (last 24h)

**4. Auto-restart Watchdog**
- Monitor gateway_process health (subprocess.poll())
- Detect crashes (process exit code != 0)
- Auto-restart with exponential backoff
- Log all restart events to database

**5. Advanced Configuration UI**
- Rich settings editor (beyond basic Settings modal)
- Validation and error messages
- Live preview of changes
- Configuration history (database-backed)

---

## 📋 Phase 5.1 Task List

### Task 1: WebSocket Real-time Updates ⭐ PRIORITY

**Goal**: Replace REST polling with WebSocket push for real-time updates

**Files to Modify**:
- `sdr_web_server.py` - Add `/ws/gateway` WebSocket endpoint
- `static/gateway-dashboard.html` - WebSocket client code
- `static/gateway-dashboard.js` - Replace fetch() polling with WebSocket handlers

**Implementation Steps**:
1. Add WebSocket endpoint to sdr_web_server.py:
   ```python
   @app.websocket("/ws/gateway")
   async def gateway_websocket(websocket: WebSocket):
       await websocket.accept()
       # Push updates every 1s (status, clients, routing)
   ```

2. Modify gateway-dashboard.js:
   - Remove polling intervals (setInterval)
   - Add WebSocket connection: `ws://localhost:5051/ws/gateway`
   - Add message handlers for status/clients/routing
   - Add reconnect logic (auto-reconnect on disconnect)

3. Update status push logic:
   - Use existing status functions (same queries)
   - Push JSON messages every 1s (instead of 2s/3s/5s polling)
   - Message format: `{"type": "status", "data": {...}}`

**Success Criteria**:
- WebSocket connects on dashboard load
- Status updates appear instantly (< 500ms latency)
- No more REST polling (verify in browser DevTools Network tab)
- WebSocket reconnects automatically on disconnect
- Database queries remain the same (no performance regression)

**Testing**:
- Browser DevTools → Network → WS tab shows active connection
- Status changes appear within 500ms
- Client connect/disconnect shows instantly
- No polling requests in Network tab
- Reconnect works after web-server restart

**Documentation**:
- Update SESSION-STATUS.md with WebSocket implementation details
- Document WebSocket message protocol
- Update PHASE5-DESIGN.md with WebSocket architecture
- Update TODO.md task as [x] complete

---

### Task 2: Spectrum Analyzer Visualization

**Goal**: Add FFT waterfall display for signal analysis

**Files to Create/Modify**:
- `sdr-gateway/src/spectrum_analyzer.py` - FFT processing module (NEW)
- `sdr-gateway/src/gateway_service.py` - Integrate FFT processor
- `static/gateway-dashboard.html` - Add spectrum canvas
- `static/gateway-dashboard.js` - Canvas rendering logic

**Implementation Steps**:
1. Create spectrum_analyzer.py:
   ```python
   import numpy as np

   class SpectrumAnalyzer:
       def __init__(self, fft_size=2048):
           self.fft_size = fft_size

       def process_iq_samples(self, iq_samples):
           # Convert to complex
           # Apply window (Hann)
           # Compute FFT
           # Convert to dB
           return frequency_bins, power_levels
   ```

2. Integrate into gateway_service.py:
   - Add spectrum analyzer instance
   - Process samples before sending to clients
   - Send spectrum data via WebSocket (separate message type)

3. Add Canvas to dashboard:
   - HTML5 Canvas element (waterfall display)
   - X-axis: Frequency, Y-axis: Time, Color: Power
   - Scrolling waterfall (newest at top)

4. Render spectrum in JavaScript:
   - Receive spectrum data from WebSocket
   - Draw to canvas (imageData manipulation)
   - Color mapping (blue=weak, red=strong)

**Success Criteria**:
- Spectrum display shows live FFT data
- Waterfall scrolls smoothly (30 FPS target)
- Frequency axis labeled correctly
- Power levels color-coded (blue→green→yellow→red)
- Configurable FFT size (1024/2048/4096)

**Testing**:
- Tune to 1090 MHz (ADS-B) → See strong signals
- Tune to empty frequency → See noise floor
- FFT size changes update display
- Performance acceptable (< 50ms FFT processing)

**Documentation**:
- Document FFT implementation in SESSION-STATUS.md
- Add spectrum analyzer section to PHASE5.1-COMPLETION.md
- Update TODO.md task as [x] complete
- Document performance metrics (FFT time, render FPS)

---

### Task 3: Performance Profiling

**Goal**: CPU/memory usage graphs on dashboard

**Files to Modify**:
- `sdr_web_server.py` - Add performance monitoring endpoints
- `sdr-gateway/src/gateway_service.py` - Add psutil monitoring
- `static/gateway-dashboard.html` - Add performance graphs
- `static/gateway-dashboard.js` - Chart.js integration

**Implementation Steps**:
1. Add psutil monitoring to gateway_service.py:
   ```python
   import psutil

   # Collect metrics every 5s
   cpu_percent = psutil.cpu_percent()
   memory_info = psutil.virtual_memory()
   # Log to database (new event type: sdr_gateway_performance)
   ```

2. Add performance API endpoint:
   - GET /api/v1/gateway/performance
   - Returns last 24h of metrics
   - Response: `{"metrics": [{"timestamp": "...", "cpu": 15.2, "memory": 45.8}, ...]}`

3. Add Chart.js graphs:
   - Line chart: CPU% over time
   - Line chart: Memory% over time
   - Update every 5s (via WebSocket or polling)

**Success Criteria**:
- CPU graph shows accurate values (matches Task Manager)
- Memory graph shows accurate values
- Historical data (last 24h) available
- Graphs update in real-time
- Performance overhead < 1% CPU

**Testing**:
- Start gateway → CPU/memory graphs populate
- High load test → CPU graph spikes visible
- 24h data query returns correct range
- Graph updates smoothly

**Documentation**:
- Document performance monitoring in SESSION-STATUS.md
- Add performance metrics to PHASE5.1-COMPLETION.md
- Update TODO.md task as [x] complete
- Document database schema for performance events

---

### Task 4: Auto-restart Watchdog

**Goal**: Automatic recovery from gateway crashes

**Files to Modify**:
- `sdr_web_server.py` - Add watchdog monitor thread

**Implementation Steps**:
1. Create watchdog thread:
   ```python
   import threading
   import time

   def watchdog_monitor():
       while True:
           if gateway_process and gateway_process.poll() is not None:
               # Process crashed (exit code != 0)
               exit_code = gateway_process.poll()
               log_error(f"Gateway crashed with exit code {exit_code}")

               # Auto-restart with exponential backoff
               restart_gateway()

           time.sleep(5)  # Check every 5s
   ```

2. Add restart logic:
   - Exponential backoff (5s, 10s, 20s, 40s, max 60s)
   - Log all restart attempts to database
   - Max restart attempts (e.g., 10 per hour)

3. Add watchdog status to dashboard:
   - Show restart count
   - Show last crash time
   - Show restart history

**Success Criteria**:
- Gateway restarts automatically after crash
- Exponential backoff prevents restart loops
- All restarts logged to database
- Dashboard shows restart history
- Max restart limit prevents infinite loops

**Testing**:
- Kill gateway process → Auto-restart works
- Repeated crashes → Exponential backoff verified
- Max restart limit hit → Watchdog stops
- Restart events in database

**Documentation**:
- Document watchdog implementation in SESSION-STATUS.md
- Add watchdog section to PHASE5.1-COMPLETION.md
- Update TODO.md task as [x] complete
- Document restart logic and backoff algorithm

---

### Task 5: Advanced Configuration UI

**Goal**: Rich configuration editor beyond basic Settings modal

**Files to Create/Modify**:
- `static/gateway-config.html` - Advanced config page (NEW)
- `static/gateway-config.js` - Config editor logic (NEW)
- `sdr_web_server.py` - Add config validation endpoints

**Implementation Steps**:
1. Create gateway-config.html:
   - Full-page configuration editor
   - Sections: Hardware, Scheduling, Performance, Logging
   - Live validation (invalid values show errors)
   - Preview mode (show what will change)

2. Add validation endpoints:
   - POST /api/v1/gateway/config/validate
   - Validates config before applying
   - Returns errors/warnings

3. Add configuration history:
   - Store all config changes in database
   - Show history on config page
   - Ability to rollback to previous config

**Success Criteria**:
- Config editor shows all settings
- Validation prevents invalid values
- Preview shows pending changes
- History shows all past changes
- Rollback restores previous config

**Testing**:
- Invalid sample rate → Validation error
- Valid config → Apply succeeds
- History shows all changes
- Rollback works correctly

**Documentation**:
- Document config UI in SESSION-STATUS.md
- Add config editor section to PHASE5.1-COMPLETION.md
- Update TODO.md task as [x] complete
- Document validation rules

---

## 🧪 Testing Strategy

### Testing Requirements

**For EACH task, you MUST**:
1. Write test plan BEFORE implementing
2. Execute all tests AFTER implementing
3. Document test results in SESSION-STATUS.md
4. Mark task as [x] ONLY if ALL tests pass

### Test Categories

**1. Unit Tests** (per component):
- FFT processor (spectrum_analyzer.py)
- Performance monitor (psutil integration)
- Watchdog logic (restart backoff)
- Config validation

**2. Integration Tests** (end-to-end):
- WebSocket connection + message flow
- Spectrum analyzer + dashboard rendering
- Performance graphs + database queries
- Watchdog + auto-restart
- Config editor + validation + apply

**3. Browser Tests** (manual verification):
- WebSocket reconnect on disconnect
- Spectrum waterfall scrolling
- Performance graphs updating
- Config editor validation
- Dashboard responsiveness

**4. Performance Tests**:
- WebSocket latency (< 500ms)
- FFT processing time (< 50ms)
- Performance monitoring overhead (< 1% CPU)
- Dashboard render FPS (> 30 FPS)

### Test Results Documentation Format

```markdown
## Test Results: [Task Name]

**Date**: 2025-11-23
**Tester**: Claude Code Gen 10

### Unit Tests
- [x] Test 1: Description - PASS
- [x] Test 2: Description - PASS
- [ ] Test 3: Description - FAIL (error details)

### Integration Tests
- [x] Test 1: Description - PASS
- [x] Test 2: Description - PASS

### Performance Tests
- WebSocket latency: 250ms (target: < 500ms) ✅
- FFT processing: 35ms (target: < 50ms) ✅
- Render FPS: 45 FPS (target: > 30 FPS) ✅

### Known Issues
- Issue 1: Description and workaround
- Issue 2: Description and workaround

**VERDICT**: [PASS/FAIL] (X/Y tests passed)
```

---

## 🎯 Success Criteria (Phase 5.1 Complete)

Phase 5.1 is COMPLETE when ALL of these are true:

### Functionality
- [ ] WebSocket endpoint working (real-time updates)
- [ ] Spectrum analyzer showing live FFT
- [ ] Performance graphs displaying CPU/memory
- [ ] Auto-restart watchdog recovering from crashes
- [ ] Advanced config UI validating and applying settings

### Testing
- [ ] All unit tests passing (100%)
- [ ] All integration tests passing (100%)
- [ ] All browser tests verified
- [ ] All performance targets met

### Documentation
- [ ] SESSION-STATUS-<date>-PHASE5.1.md complete
- [ ] PHASE5.1-COMPLETION.md created
- [ ] TODO.md updated (all tasks marked [x])
- [ ] WEB-SERVER-README.md updated (if API changed)
- [ ] SESSION-PROMPT.md updated with Phase 5.1 notes
- [ ] All architecture decisions documented
- [ ] All test results documented

### Code Quality
- [ ] No console errors in browser
- [ ] No Python exceptions in logs
- [ ] Performance targets met (latency, FPS, CPU)
- [ ] Code follows existing patterns (no duplication)

---

## 🔧 Development Workflow

### Step-by-Step Process

**1. Session Start** (FIRST thing!):
```bash
# Create session status document
# File: SESSION-STATUS-2025-11-23-PHASE5.1.md
# Contents: Start time, objectives, planned tasks
```

**2. For Each Task**:
```bash
# A. Read task description in this prompt
# B. Read relevant existing files
# C. Write implementation plan
# D. Implement code
# E. Test (unit + integration + browser)
# F. Document results in SESSION-STATUS.md
# G. Update TODO.md task as [x]
# H. Commit changes (git)
```

**3. After Each Task**:
```bash
# Update SESSION-STATUS.md with:
# - What was implemented
# - Files modified (with line counts)
# - Test results
# - Problems and solutions
```

**4. Session End**:
```bash
# A. Create PHASE5.1-COMPLETION.md (if phase complete)
# B. Final update to TODO.md (progress, status)
# C. Update WEB-SERVER-README.md (if API changed)
# D. Update SESSION-PROMPT.md (add Phase 5.1 notes)
# E. Verify documentation checklist (100% complete)
# F. Final git commit
```

---

## ⚠️ Common Pitfalls (Avoid These!)

### 1. Documentation Drift
**Problem**: Code changes but docs don't
**Solution**: Update docs IMMEDIATELY after code changes (not at end)

### 2. Incomplete Testing
**Problem**: "It works on my machine" but no formal tests
**Solution**: Write test plan BEFORE implementing, execute ALL tests

### 3. Architecture Decisions Not Documented
**Problem**: Future sessions don't understand WHY certain choices were made
**Solution**: Document WHY for every major decision (not just WHAT)

### 4. Line Counts Wrong
**Problem**: Documentation says "500 lines" but file is 800 lines
**Solution**: Use `wc -l` command to get EXACT line counts

### 5. Ignoring Existing Patterns
**Problem**: Building custom solution when standard pattern exists
**Solution**: Read SESSION-STATUS-2025-11-23-UI-FIXES.md lesson: "Gebruik wat er al bestaat!"

### 6. Forgetting Database Logging
**Problem**: New features don't log events to database
**Solution**: EVERY user action must be logged (activity_logs table)

### 7. Breaking Existing Features
**Problem**: WebSocket changes break REST API
**Solution**: Test BOTH WebSocket AND REST API after changes

---

## 📖 Reference Files

### File Locations

**Documentation**:
- `TODO.md` - Project status and task list
- `SESSION-PROMPT.md` - General session context
- `PHASE5-DESIGN.md` - Phase 5 architecture reference
- `PHASE5A-COMPLETION.md` - Database integration details
- `PHASE5B-COMPLETION.md` - Control API details
- `PHASE5C-COMPLETION.md` - Side Panel details
- `PHASE5D-COMPLETION.md` - Gateway dashboard details
- `SESSION-STATUS-2025-11-23-UI-FIXES.md` - Latest session notes

**Code** (sdr-gateway/src/):
- `gateway_service.py` - Main WebSocket server
- `hackrf_backend.py` - HackRF control
- `client_manager.py` - Client lifecycle
- `frequency_scheduler.py` - Smart scheduling
- `database_logger.py` - Database integration

**Web UI** (static/):
- `gateway-dashboard.html` - Gateway dashboard
- `gateway-dashboard.js` - Dashboard logic
- `unified-dashboard.html` - Main dashboard
- `unified-dashboard.js` - Dashboard framework
- `unified-styles.css` - Styles

**Web Server**:
- `sdr_web_server.py` - FastAPI server (port 5051)

### Key Code Patterns

**Database Logging** (use existing pattern):
```python
from src.database_logger import logger

logger.log_client_connected(
    client_id="abc123",
    app_id="adsb",
    frequency=1090000000,
    sample_rate=2000000
)
```

**API Endpoint** (FastAPI pattern):
```python
@app.get("/api/v1/gateway/status")
async def get_gateway_status(db: Session = Depends(get_db)):
    return {"status": "ok", "gateway": {...}}
```

**WebSocket** (FastAPI WebSocket pattern):
```python
@app.websocket("/ws/gateway")
async def gateway_websocket(websocket: WebSocket):
    await websocket.accept()
    try:
        while True:
            # Send updates
            await websocket.send_json({"type": "status", "data": {...}})
            await asyncio.sleep(1)
    except WebSocketDisconnect:
        pass
```

---

## 🎓 Lessons from Phase 5

### Critical Lessons (From SESSION-STATUS-2025-11-23-UI-FIXES.md)

**1. "Gebruik wat er al bestaat!" (Use what already exists!)**
- Don't build custom infrastructure when it already exists
- Check existing patterns FIRST before implementing
- Integration > Duplication

**2. Follow Existing Patterns**
- Gateway is just another app (like ADS-B, APRS-RX)
- Use app-registry.json pattern
- Settings modal for configuration (not custom panels)

**3. Platform-Specific Code**
- HackRF detection requires full path on Windows
- radioconda path: `C:\Users\stati\radioconda\Library\bin\hackrf_info.exe`
- Always test on target platform

**4. Documentation Is Critical**
- Future sessions depend on accurate documentation
- Document WHY not just WHAT
- Keep line counts accurate
- Update docs IMMEDIATELY after code changes

---

## 🚀 Ready to Start?

### Pre-flight Checklist

Before writing ANY code, verify:

- [ ] Read this entire prompt (all sections)
- [ ] Read TODO.md Phase 5.1 section
- [ ] Read SESSION-STATUS-2025-11-23-UI-FIXES.md (lessons learned)
- [ ] Read PHASE5-DESIGN.md (architecture reference)
- [ ] Understand documentation requirements
- [ ] Created SESSION-STATUS-<date>-PHASE5.1.md file
- [ ] Understand testing requirements
- [ ] Understand success criteria

### First Steps

1. Create `SESSION-STATUS-<date>-PHASE5.1.md`
2. Write session objectives
3. Choose first task (recommend: Task 1 - WebSocket)
4. Read existing code for that task
5. Write implementation plan
6. Start implementing

---

## 📞 Questions?

**If you're unsure about**:
- Architecture decisions → Check PHASE5-DESIGN.md
- Existing patterns → Check SESSION-STATUS-2025-11-23-UI-FIXES.md
- API endpoints → Check WEB-SERVER-README.md
- Database schema → Check PHASE5A-COMPLETION.md
- Current status → Check TODO.md

**If still unclear**:
- ASK Robin! (Don't guess on critical decisions)

---

**Document Version**: 1.0
**Author**: Claude Code Gen 10
**Date**: 2025-11-23
**Status**: Ready for Phase 5.1 Implementation

---

> "Documentation is not overhead - it's insurance against future confusion!" 📝
>
> "Test BEFORE marking complete - passing tests are the only truth!" ✅
>
> "When in doubt, follow existing patterns - they exist for good reasons!" 🎯
>
> **Remember**: Phase 5 took 2 sessions because documentation was maintained throughout.
> Phase 5.1 will be the same - DOCUMENT AS YOU GO!
