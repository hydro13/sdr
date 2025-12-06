# SDR Gateway - Phase 5.1 Task 2-5 Session Prompt

**Session Type**: Phase 5.1 Continuation (Task 2-5 Implementation)
**Date**: 2025-11-23+ (Ready to start when needed)
**Prerequisites**: Task 1 complete (WebSocket real-time updates + Live logs ✅)
**Estimated Duration**: 4-6 hours for all remaining tasks (Tasks 2-5)

---

## 🎯 Session Goal

Continue Phase 5.1 implementation with the remaining advanced features:
- **Task 2**: Spectrum Analyzer Visualization (FFT waterfall display)
- **Task 3**: Performance Profiling (CPU/memory graphs)
- **Task 4**: Auto-restart Watchdog (automatic recovery)
- **Task 5**: Advanced Configuration UI (rich config editor)

**Success Criteria**: All 5 Phase 5.1 tasks complete, full documentation, browser-tested and user-confirmed.

---

## ✅ What's Already Done (Task 1)

### WebSocket Real-time Updates - COMPLETE ✅

**Implementation Date**: 2025-11-23 (Session duration: ~105 minutes)
**Status**: Browser-tested and user-confirmed working ("werkt perfect nu")

**What Was Built:**
1. **SPA Architecture Refactor**
   - Removed iframe pattern (gateway-dashboard.html deleted)
   - Gateway HTML embedded in unified-dashboard.html (lines 162-237)
   - Show/hide navigation using `.hidden` CSS class
   - App-registry.json updated (removed `html` field, added `ws` field)

2. **WebSocket Infrastructure**
   - Server-side: `/ws/gateway` endpoint (sdr_web_server.py)
   - Background loop: `gateway_update_loop()` (lines 484-630, broadcasts every 1s)
   - WebSocket handler: `websocket_gateway()` (lines 760-777)
   - Global list: `connected_gateway_websockets` (line 144)

3. **Real-time Client Updates**
   - JavaScript: `connectGatewayWebSocket()` (unified-dashboard.js lines 913-973)
   - Update functions: `updateGatewayStatusFromWebSocket()`, `updateGatewayClientsFromWebSocket()`
   - Auto-reconnect on disconnect (2 second interval)
   - Connection status logging in console

4. **Live Logs Feature** (Extension)
   - Server: Database query for last 50 `sdr_gateway_%` events (sdr_web_server.py lines 602-624)
   - Client: Incremental log rendering (unified-dashboard.js lines 1163-1251)
   - Color-coded log levels (success=green, warning=orange, info=blue)
   - Dutch time format (`nl-NL`, 24h)
   - Auto-scroll to bottom on new entries
   - Empty state message

5. **UI Cleanup**
   - Removed obsolete PortaPack status indicator (navbar)
   - Removed obsolete WebSocket status indicator (Gateway page)

**Performance Metrics:**
- WebSocket latency: < 500ms ✅
- Message size: ~1-2KB (JSON format) ✅
- CPU overhead: < 1% ✅
- Reconnect time: 2s ✅
- Log rendering: Incremental (only new entries appended) ✅

**Files Modified:**
- sdr_web_server.py (+WebSocket endpoint, background loop, log query)
- unified-dashboard.html (Gateway HTML embedded, obsolete indicators removed)
- unified-dashboard.js (WebSocket client, real-time update functions, log rendering)
- unified-styles.css (log color classes)
- app-registry.json (Gateway entry updated)

**Files Deleted:**
- static/gateway-dashboard.html (obsolete)
- static/gateway-dashboard.css (obsolete)
- static/gateway-dashboard.js (obsolete)

**Documentation:**
- SESSION-STATUS-2025-11-23-PHASE5.1.md (complete with Task 1 + extension)
- TODO.md (Task 1 marked complete)

---

## 🔨 What Needs To Be Built (Tasks 2-5)

### Task 2: Spectrum Analyzer Visualization

**Goal**: Real-time FFT waterfall display showing frequency spectrum

**Requirements:**
1. **Server-Side FFT Processing**
   - Calculate FFT from IQ samples (NumPy or SciPy)
   - Configurable FFT size (1024, 2048, 4096 bins)
   - Power spectrum calculation (magnitude in dBm)
   - Send FFT data via WebSocket

2. **Client-Side Waterfall Display**
   - HTML5 Canvas-based waterfall visualization
   - Color gradient (blue=weak, green=medium, yellow=strong, red=very strong)
   - Scrolling waterfall (time on vertical axis)
   - Frequency axis labels (MHz)
   - Power axis scale (dBm)
   - Configurable update rate (10-60 FPS)

3. **Controls**
   - FFT size selector (dropdown)
   - Update rate slider (1-60 FPS)
   - Color palette selector (dropdown)
   - Pause/Resume button
   - Screenshot button (save waterfall as PNG)

**Implementation Files:**
- sdr_web_server.py - FFT calculation in `gateway_update_loop()`
- unified-dashboard.js - Canvas rendering logic
- unified-styles.css - Waterfall container styling

**Estimated Time**: 60-90 minutes

**Reference:**
- Look at existing APRS/ADS-B visualization code for Canvas patterns
- FFT size should match HackRF sample rate for best results

---

### Task 3: Performance Profiling

**Goal**: Monitor Gateway service performance (CPU, memory, throughput)

**Requirements:**
1. **Server-Side Metrics Collection**
   - CPU usage (`psutil.cpu_percent()`)
   - Memory usage (`psutil.Process().memory_info()`)
   - Throughput (samples/second, MB/second)
   - Client count history
   - HackRF lock time (average time per client request)

2. **Historical Data Storage**
   - SQLite table: `performance_metrics`
   - Fields: timestamp, cpu_percent, memory_mb, throughput_mbps, client_count, lock_time_ms
   - Retention: Last 24 hours (auto-cleanup old data)
   - 1-minute granularity (60 datapoints per hour)

3. **Visualization**
   - Chart.js line graphs (CPU, Memory, Throughput over time)
   - Real-time updates via WebSocket
   - Time range selector (1h, 6h, 24h)
   - Export CSV button

**Implementation Files:**
- sdr_web_server.py - Metrics collection, database table
- unified-dashboard.js - Chart.js integration
- unified-dashboard.html - Chart canvas elements

**Estimated Time**: 60-90 minutes

**Dependencies:**
- `pip install psutil` (if not already installed)
- `pip install chart.js` or use CDN

---

### Task 4: Auto-restart Watchdog

**Goal**: Automatic recovery from Gateway service crashes

**Requirements:**
1. **Health Check Mechanism**
   - Heartbeat endpoint: `/api/v1/gateway/heartbeat`
   - Returns: `{"status": "ok", "uptime": seconds, "last_request": timestamp}`
   - Timeout: No heartbeat for 10 seconds = service down

2. **Watchdog Loop**
   - Background task in sdr_web_server.py
   - Polls heartbeat every 5 seconds
   - If timeout detected: restart Gateway subprocess
   - Log restart events to database (`sdr_gateway_auto_restart`)

3. **UI Indicators**
   - Restart count badge (e.g., "Restarted 3x today")
   - Last restart timestamp
   - Auto-restart toggle (enable/disable in settings)

**Implementation Files:**
- sdr_web_server.py - Watchdog loop, restart logic
- unified-dashboard.js - Restart count display
- unified-dashboard.html - Restart indicators

**Estimated Time**: 30-45 minutes

**Note**: This builds on existing subprocess management (Phase 5B)

---

### Task 5: Advanced Configuration UI

**Goal**: Rich configuration editor for Gateway settings

**Requirements:**
1. **Editable Settings**
   - HackRF sample rate (dropdown: 2, 4, 8, 10, 20 MSPS)
   - Multi-client time slice (slider: 0.1-10 seconds)
   - Wideband grouping threshold (slider: 1-20 MHz)
   - Log retention days (input: 1-365 days)
   - Enabled apps (checkboxes - already exists, enhance)
   - Auto-restart watchdog (toggle)

2. **Configuration Validation**
   - Sample rate must match HackRF capabilities
   - Time slice must be reasonable (warn if < 0.5s)
   - Threshold must be positive
   - Show validation errors inline (red text)

3. **Apply/Revert**
   - Apply button (updates config, restarts Gateway if needed)
   - Revert button (reload last saved config)
   - Dirty state indicator ("Unsaved changes")

**Implementation Files:**
- sdr_web_server.py - Config validation, apply endpoint
- unified-dashboard.js - Config form logic, validation
- unified-dashboard.html - Config form UI (extend existing Settings modal)

**Estimated Time**: 45-60 minutes

---

## 📋 Pre-Flight Checklist

**BEFORE starting ANY coding, read these documents:**

1. ✅ **Current Status**
   - [ ] Read [SESSION-STATUS-2025-11-23-PHASE5.1.md](SESSION-STATUS-2025-11-23-PHASE5.1.md) (complete Task 1 documentation)
   - [ ] Read [TODO.md](TODO.md) Phase 5.1 section (lines 598-625)

2. ✅ **Understand Task 1**
   - [ ] Review WebSocket implementation (sdr_web_server.py lines 484-630, 760-782)
   - [ ] Review live logs rendering (unified-dashboard.js lines 1163-1251)
   - [ ] Understand SPA architecture (no iframes, embedded divs)

3. ✅ **Architecture Reference**
   - [ ] Read [PHASE5-DESIGN.md](PHASE5-DESIGN.md) (1,106 lines) - Architecture overview
   - [ ] Read [WEB-SERVER-README.md](../WEB-SERVER-README.md) Gateway section (lines 946-1175)

4. ✅ **Lessons from Previous Sessions**
   - [ ] Read [SESSION-STATUS-2025-11-23-UI-FIXES.md](SESSION-STATUS-2025-11-23-UI-FIXES.md) (305 lines)
   - [ ] Key lesson: Check for existing code before building
   - [ ] Key lesson: Test in browser frequently (don't batch changes)
   - [ ] Key lesson: Kill old server processes before testing

5. ✅ **Create Session Status Document**
   - [ ] Create `SESSION-STATUS-2025-11-<date>-PHASE5.1-TASK2-5.md`
   - [ ] Document: Task selection, implementation, bugs, fixes, test results
   - [ ] Update TODO.md after EACH task completion

---

## 🎯 Recommended Workflow

### Option 1: All Tasks in One Session (Aggressive)

**If you have 4-6 hours available:**
1. Implement Task 2 (Spectrum Analyzer) → Test → Document
2. Implement Task 3 (Performance Profiling) → Test → Document
3. Implement Task 4 (Auto-restart Watchdog) → Test → Document
4. Implement Task 5 (Advanced Configuration) → Test → Document
5. Create PHASE5.1-COMPLETION.md
6. Update all documentation
7. Browser test all features end-to-end

### Option 2: One Task Per Session (Conservative, RECOMMENDED)

**If you prefer shorter sessions (60-90 min each):**

**Session 1 - Spectrum Analyzer:**
1. Read pre-flight documents
2. Implement Task 2 (server FFT + client waterfall)
3. Browser test waterfall display
4. Document in SESSION-STATUS
5. Mark Task 2 complete in TODO.md

**Session 2 - Performance Profiling:**
1. Review Session 1 status
2. Implement Task 3 (metrics + charts)
3. Browser test graphs
4. Document and mark complete

**Session 3 - Watchdog + Config UI:**
1. Review Sessions 1-2
2. Implement Task 4 (watchdog)
3. Implement Task 5 (config UI)
4. Browser test auto-restart and config
5. Create PHASE5.1-COMPLETION.md
6. Final documentation update

---

## 🧪 Testing Strategy

### Unit Testing (Optional - Recommended for Complex Tasks)

**Task 2 (Spectrum Analyzer):**
- Test FFT calculation with known signal
- Test Canvas rendering with mock data

**Task 3 (Performance Profiling):**
- Test metrics collection (CPU, memory)
- Test database writes
- Test Chart.js rendering

**Task 4 (Watchdog):**
- Test heartbeat detection
- Test restart logic (use mock subprocess)

**Task 5 (Config UI):**
- Test validation rules
- Test apply/revert logic

### Integration Testing (REQUIRED)

**After Each Task:**
1. Start Gateway service: `python sdr_web_server.py`
2. Open browser: `http://localhost:5051/dashboard/gateway`
3. Test new feature works as expected
4. Check DevTools console for errors
5. Verify WebSocket messages (DevTools Network → WS)

**Before Completion:**
- Test all 5 features together
- Check for performance regressions
- Verify database logs
- Test with real HackRF hardware (if available)

---

## 📖 Key References

**Architecture:**
- [PHASE5-DESIGN.md](PHASE5-DESIGN.md) - Complete architecture (1,106 lines)
- [ARCHITECTURE.md](../ARCHITECTURE.md) - Gateway service architecture

**API Documentation:**
- [WEB-SERVER-README.md](../WEB-SERVER-README.md) - Gateway Control API (lines 946-1175)

**Session History:**
- [SESSION-STATUS-2025-11-23-PHASE5.1.md](SESSION-STATUS-2025-11-23-PHASE5.1.md) - Task 1 complete
- [SESSION-STATUS-2025-11-23-UI-FIXES.md](SESSION-STATUS-2025-11-23-UI-FIXES.md) - UI integration session

**Task Management:**
- [TODO.md](TODO.md) - Project status (Phase 5.1 section: lines 598-625)

**Session Prompts:**
- [PHASE5.1-SESSION-PROMPT.md](PHASE5.1-SESSION-PROMPT.md) - Original Phase 5.1 prompt (851 lines)

---

## 💭 Important Notes

### Lessons from Task 1 Implementation

1. **Kill Old Server Processes**
   - Multiple Python instances can run simultaneously
   - Client may connect to old instance without new code
   - **Solution**: `tasklist | findstr python` → `taskkill /PID <pid> /F`

2. **WebSocket Debugging**
   - Use DevTools Network tab → WS filter
   - Check connection status (pending, open, closed)
   - Verify message payloads in Frames tab

3. **Incremental Rendering**
   - DOM manipulation is expensive
   - Only append NEW elements (don't re-render entire list)
   - Use tracking variables (e.g., `lastLogCount`)

4. **User Feedback Loop**
   - Test in browser frequently
   - Show progress to user
   - Ask for feedback before moving to next feature

5. **Documentation is Critical**
   - Update SESSION-STATUS after EVERY implementation
   - Mark tasks complete in TODO.md immediately
   - Don't wait until end to document

### Code Patterns to Follow

**WebSocket Broadcasting:**
```python
# Server-side (sdr_web_server.py)
message = {
    'type': 'update',
    'timestamp': datetime.now().isoformat(),
    'data': {...}
}
for ws in connected_gateway_websockets:
    await ws.send_json(message)
```

**Client-side Update Functions:**
```javascript
// unified-dashboard.js
function updateFeatureFromWebSocket(data) {
    if (data.status === 'ok') {
        // Update DOM elements
        document.getElementById('element').textContent = data.value;
    }
}
```

**Incremental DOM Updates:**
```javascript
let lastCount = 0;
function updateList(items) {
    const newItems = items.slice(lastCount);
    newItems.forEach(item => {
        container.appendChild(createItemElement(item));
    });
    lastCount = items.length;
}
```

---

## 🎯 Success Criteria

**Phase 5.1 is COMPLETE when:**

- [x] Task 1: WebSocket real-time updates (DONE ✅)
- [ ] Task 2: Spectrum Analyzer visualization (FFT waterfall working)
- [ ] Task 3: Performance Profiling (CPU/memory graphs displayed)
- [ ] Task 4: Auto-restart Watchdog (automatic recovery tested)
- [ ] Task 5: Advanced Configuration UI (settings apply/revert working)
- [ ] All features browser-tested and user-confirmed
- [ ] PHASE5.1-COMPLETION.md created (documenting all tasks)
- [ ] TODO.md updated (all tasks marked complete)
- [ ] No regressions in existing features (Gateway still works)

---

## 🚀 Ready to Start!

**When you begin:**
1. Create SESSION-STATUS document (date in filename)
2. Read all pre-flight documents
3. Choose workflow (all tasks vs. one task per session)
4. Start with Task 2 (Spectrum Analyzer) or pick highest priority
5. Document as you go (not at the end!)
6. Test in browser after EVERY implementation
7. Ask user for feedback before moving to next task

**Good luck! The foundation from Task 1 is solid - build on it!** 🎉

---

> "Test BEFORE marking complete - passing tests are the only truth!" ✅
>
> "Kill old server processes - client connects to newest code only!" 🔄
>
> "Document as you go - don't trust future memory!" 📝
