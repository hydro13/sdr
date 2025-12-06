# Gateway Spectrum Analyzer - Live Streaming Conversion (Phase 2)

**Session Type**: Architecture Conversion (HIGH PRIORITY 🔴)
**Complexity**: 🟡 MEDIUM - Copying proven pattern from Looking Glass
**Duration Estimate**: 2-3 hours (copy + adapt + test)
**Risk Level**: LOW - Proven pattern exists (Looking Glass streaming)
**Prerequisites**: Phase 1 complete (database presets + UI), Looking Glass streaming WORKING

---

## 🚨 CRITICAL: SDR PROJECT BACKGROUND & VISION

### THIS IS A REVOLUTIONARY PROJECT

**What You're Building**: The world's **first AI-driven SDR (Software Defined Radio) platform** where Claude Code has full control over SDR hardware and applications.

### The Vision

**Traditional SDR**: Hardware + firmware + standalone apps (limited by device UI/memory)

**This Project**: `SDR + Apps + Claude Code = AI-Driven Next Generation SDR`

- **Hardware**: HackRF One + PortaPack H2 (SDR platform)
- **Apps**: Web-based (Python backend + JavaScript frontend)
- **AI**: Claude Code with **full control** over development, configuration, and operation

**This is GAME-CHANGING**: First SDR generation **completely controlled and enhanced by AI**.

### Project Scope & Boundaries

**CRITICAL - STAY WITHIN dev/SDR/ AT ALL TIMES!**

```
TotalRecallV4 repo/
├── dev/
│   └── SDR/           ← YOU ARE HERE - THIS IS THE SDR PROJECT
│       ├── claude-sdr-control/
│       ├── mayhem-firmware/  (reference source code)
│       └── ... (all SDR-related code)
├── docs/              ← NOT SDR - TotalRecall project
├── scripts/           ← NOT SDR - TotalRecall project
└── ... (rest of TotalRecall)
```

**🚫 NEVER CROSS THE BOUNDARY**:
- ❌ Do NOT create files outside `dev/SDR/`
- ❌ Do NOT modify TotalRecall code outside `dev/SDR/`
- ❌ Do NOT reference TotalRecall code (EVER - including CLAUDE.md!)
- ✅ SDR must be 100% self-contained (future: own repo)
- ✅ All SDR protocols live in DEVELOPMENT-PROTOCOLS.md (within dev/SDR/)
- ✅ EVERYTHING SDR-related stays in `dev/SDR/`

**If You Need to Go Outside dev/SDR/**: 🚨 **STOP and ask Robin!**

### Reference Source Code: Mayhem Firmware

**Location**: `D:\AI-DEV\mayhem-firmware\`

**What It Is**: Complete source code for PortaPack H2 firmware and standalone apps.

**Why It Matters**: "We hoeven niet alles opnieuw uit te vinden" (We don't need to reinvent everything)

**How to Use It**:
- Need FFT implementation? → Check `mayhem-firmware/firmware/application/apps/ui_looking_glass.cpp`
- Need antenna switching logic? → Check `mayhem-firmware/firmware/application/hw/`
- Need frequency scanning? → Check `mayhem-firmware/firmware/application/apps/ui_scanner.cpp`

**Philosophy**: H2 apps = **reference implementations** (proven algorithms, tested logic)

---

## 🚨 CRITICAL: DEVELOPMENT PROTOCOLS COMPLIANCE

**⚠️ THIS SESSION MUST FOLLOW ALL PROTOCOLS 100% STRICTLY!**

**Protocols Location**: `D:\AI-DEV\TotalRecallV4\TotalRecallv4-repo\dev\SDR\claude-sdr-control\DEVELOPMENT-PROTOCOLS.md`

### Complete Protocol List (ALL MANDATORY!)

**PART 1: WORKFLOW DISCIPLINE (Focus & Control)**
- ✅ **Protocol 6**: Feature Creep Prevention
- ✅ **Protocol 7**: Technical Blockers - Stop and Ask
- ✅ **Protocol 5**: Git Commits - Always Ask Permission

**PART 2: ARCHITECTURE RULES (Database & Gateway)**
- ✅ **Protocol 8**: Database & Gateway Architecture
- ✅ **Protocol 9**: Code Volatility & Duplication Prevention

**PART 3: DOCUMENTATION HYGIENE (Keep Info Valid)**
- ✅ **Protocol 1**: Documentation Stability (NO line numbers!)
- ✅ **Protocol 2**: Code Navigation Markers (@anchor comments!)
- ✅ **Protocol 3**: TODO & ROADMAP Synchronization
- ✅ **Protocol 4**: NEVER Delete TODO/ROADMAP Items

### Protocol Compliance Checklist (READ THIS FIRST!)

**Before starting ANY work, you MUST**:

- [ ] ✅ **Protocol 9**: Pre-flight check (check existing code FIRST!)
- [ ] ✅ **Protocol 8**: Looking Glass = reference (copy, don't reinvent!)
- [ ] ✅ **Protocol 7**: Stop on ANY blocker (don't work around!)
- [ ] ✅ **Protocol 6**: NO feature creep (ONLY streaming, nothing extra!)
- [ ] ✅ **Protocol 5**: ASK before commit (NEVER commit autonomously!)
- [ ] ✅ **Protocol 4**: NEVER delete TODO items without asking!
- [ ] ✅ **Protocol 3**: Update TODO.md as you work!
- [ ] ✅ **Protocol 2**: Add @anchor comments to ALL new code
- [ ] ✅ **Protocol 1**: NO line numbers in documentation

**🚨 IF YOU VIOLATE ANY PROTOCOL → SESSION WILL BE STOPPED AND CORRECTED!**

**Robin had to correct the previous session multiple times** - this session MUST be disciplined!

---

## 🎯 CRITICAL CONTEXT

### What You're Doing

**Current Architecture** (PROBLEMATIC ❌):
- Frontend polls `/api/v1/gateway/spectrum` every 2 seconds via HTTP
- Each request triggers NEW single capture on Gateway
- HackRF LED flashes ONCE per request (not continuous!)
- Result: User sees only 1 "hit" per 2 seconds → **CANNOT tune antenna!**

**Target Architecture** (WORKING ✅):
- Frontend connects to Gateway via WebSocket (persistent connection)
- Gateway streams CONTINUOUSLY (HackRF LED blinks constantly!)
- Frontend receives spectrum data in real-time (10-30 FPS)
- Result: User can tune antenna with continuous RF feedback

**User Requirement** (CRITICAL):
> "ik heb die stream gewoon nodig hoe kan ik ander mijn antenna tunen?
> daat heb ik live stream voor nodig en niet 1 hit per 10 of 2 secoden"

**Translation**: User NEEDS live streaming to tune antenna. 1 hit per 2-10 seconds is USELESS!

**Why This Matters**: Antenna tuning requires CONTINUOUS HackRF activity to see signal strength changes in real-time. Single captures = blind tuning = IMPOSSIBLE!

---

## 📋 MANDATORY PRE-FLIGHT CHECK (Protocol 9)

### 🚨 CRITICAL: CHECK EXISTING CODE FIRST!

**BEFORE writing ANY code, you MUST investigate**:

### Step 1: Verify Looking Glass Streaming Works

**Looking Glass IS the reference implementation!**

**Check these files** (MANDATORY):
```bash
# Gateway service - Looking Glass streaming functions
grep -n "handle_start_stream" sdr-gateway/src/gateway_service.py
grep -n "handle_stop_stream" sdr-gateway/src/gateway_service.py
grep -n "handle_change_frequency" sdr-gateway/src/gateway_service.py
grep -n "streaming_task" sdr-gateway/src/gateway_service.py

# Frontend - Looking Glass WebSocket integration
grep -n "@anchor.*looking-glass.*stream" static/unified-dashboard.js
grep -n "looking.*glass.*websocket" static/unified-dashboard.js
```

**What you're looking for**:
- [ ] Does `handle_start_stream()` exist in gateway_service.py?
- [ ] Does `streaming_task` background loop exist?
- [ ] Does `handle_change_frequency()` allow frequency changes while streaming?
- [ ] Does Looking Glass frontend use WebSocket for streaming?

**If ANY of these are missing → 🚨 STOP and ask Robin!**

### Step 2: Verify Gateway Spectrum Code

**Check spectrum analyzer integration**:
```bash
# Current spectrum implementation
grep -n "handle_get_spectrum" sdr-gateway/src/gateway_service.py
grep -n "capture_spectrum_sample" sdr-gateway/src/gateway_service.py
grep -n "@anchor.*gateway.*spectrum" sdr-gateway/src/gateway_service.py

# Spectrum analyzer module
ls -la sdr-gateway/src/spectrum_analyzer.py
grep -n "class SpectrumAnalyzer" sdr-gateway/src/spectrum_analyzer.py
```

**What you're looking for**:
- [ ] Does `handle_get_spectrum()` exist? (single capture command)
- [ ] Does `capture_spectrum_sample()` exist? (single capture implementation)
- [ ] Does `SpectrumAnalyzer` class exist in spectrum_analyzer.py?
- [ ] What methods does SpectrumAnalyzer have? (compute_power_spectrum, etc.)

### Step 3: Verify Frontend HTTP Polling

**Check current frontend implementation**:
```bash
# Gateway spectrum frontend
grep -n "@anchor.*gateway.*spectrum" static/unified-dashboard.js
grep -n "fetchGatewaySpectrumData" static/unified-dashboard.js
grep -n "spectrumUpdateInterval" static/unified-dashboard.js
```

**What you're looking for**:
- [ ] Where is HTTP polling implemented? (function name?)
- [ ] How often does it poll? (2 seconds?)
- [ ] Which @anchor comments exist?

### Step 4: Document Findings

**🚨 MANDATORY**: Create investigation summary BEFORE coding:

```markdown
## Pre-Flight Check Results

### Looking Glass Streaming (Reference):
- handle_start_stream: [EXISTS / NOT FOUND] at [describe location]
- streaming_task: [EXISTS / NOT FOUND] at [describe location]
- handle_change_frequency: [EXISTS / NOT FOUND] at [describe location]
- WebSocket usage: [describe frontend implementation]

### Gateway Spectrum (Current):
- handle_get_spectrum: [EXISTS / NOT FOUND] at [describe location]
- capture_spectrum_sample: [EXISTS / NOT FOUND] at [describe location]
- SpectrumAnalyzer module: [describe available methods]

### Frontend Polling (Current):
- HTTP polling function: [describe location and implementation]
- Polling interval: [X seconds]
- @anchor comments found: [list them]

### Architecture Mismatch Analysis:
- [Describe differences between Looking Glass streaming vs Gateway spectrum]
- [Identify what needs to change]
```

**If findings don't match expectations → 🚨 STOP and ask Robin BEFORE proceeding!**

---

## 📋 IMPLEMENTATION STRATEGY (Protocol 8: Copy Looking Glass)

### The Golden Rule: COPY, DON'T REINVENT!

**Looking Glass streaming is PROVEN and WORKING** ✅

**Your job**: Copy Looking Glass pattern, adapt for spectrum analysis

**NOT your job**: Design new streaming architecture from scratch!

### Architecture Overview

**Data Flow** (AFTER conversion):
```
Frontend (Browser)
    ↓
WebSocket Connection (ws://localhost:5053)
    ↓
Gateway: handle_start_stream(mode='spectrum_analysis')
    ↓
Gateway: streaming_task background loop
    ↓
  - Read HackRF samples continuously
  - Compute spectrum analysis (SpectrumAnalyzer)
  - Broadcast spectrum data via WebSocket
    ↓
Frontend: onmessage handler
    ↓
Update spectrum visualization
```

**Key Components** (copy from Looking Glass):
1. ✅ WebSocket command: `start_stream` (already exists!)
2. ✅ Background loop: `streaming_task` (already exists!)
3. ✅ Frequency change: `handle_change_frequency` (already exists!)
4. ❌ Spectrum mode: Needs adaptation (compute spectrum in loop)

---

## 📋 IMPLEMENTATION CHECKLIST

### Phase 1: Backend - Adapt Looking Glass Streaming

**File**: `sdr-gateway/src/gateway_service.py`

#### Task 1.1: Modify handle_start_stream()

**Current**: Sends raw IQ samples to Looking Glass

**Needed**: Add `mode` parameter to support spectrum analysis

**Implementation** (copy Looking Glass pattern!):
```python
# @anchor: gateway-handle-start-stream
async def handle_start_stream(self, data: dict) -> dict:
    """
    Start streaming mode (Looking Glass OR spectrum analysis)

    Args:
        data: {
            'frequency': int (Hz),
            'mode': str ('iq_samples' | 'spectrum_analysis')  # NEW parameter
        }

    Returns:
        Success/failure response
    """
    # Extract parameters
    frequency = data.get('frequency', 100e6)
    mode = data.get('mode', 'iq_samples')  # Default: Looking Glass mode

    # Validate mode
    if mode not in ['iq_samples', 'spectrum_analysis']:
        return {
            'type': 'error',
            'message': f'Invalid mode: {mode}. Use iq_samples or spectrum_analysis'
        }

    # Store streaming mode
    self.streaming_mode = mode  # NEW: Track which mode we're in
    self.streaming_frequency = frequency
    self.streaming_active = True

    # Start background streaming task (REUSE EXISTING!)
    if self.streaming_task is None or self.streaming_task.done():
        self.streaming_task = asyncio.create_task(self.streaming_task_loop())

    logger.info(f"Streaming started: {mode} mode at {frequency/1e6:.2f} MHz")

    return {
        'type': 'stream_started',
        'mode': mode,
        'frequency': frequency
    }
```

**CRITICAL**: This is COPY of Looking Glass pattern + `mode` parameter!

#### Task 1.2: Modify streaming_task_loop()

**Current**: Broadcasts raw IQ samples

**Needed**: Compute spectrum when mode='spectrum_analysis'

**Implementation** (adapt Looking Glass loop!):
```python
# @anchor: gateway-streaming-task-loop
async def streaming_task_loop(self):
    """
    Background streaming loop

    Handles TWO modes:
    - 'iq_samples': Looking Glass (raw IQ data)
    - 'spectrum_analysis': Gateway Spectrum (FFT data)
    """
    while self.streaming_active:
        try:
            # Read samples from HackRF (SAME for both modes!)
            if not self.hackrf_backend or not self.hackrf_backend.is_streaming:
                await asyncio.sleep(0.1)
                continue

            samples = self.hackrf_backend.read_samples(sample_count=262144)  # 256K samples

            # Mode-specific processing
            if self.streaming_mode == 'iq_samples':
                # Looking Glass mode: Send raw IQ samples
                message = {
                    'type': 'iq_samples',
                    'samples': samples.tobytes().hex(),  # Binary data
                    'sample_rate': self.sample_rate,
                    'frequency': self.streaming_frequency
                }

            elif self.streaming_mode == 'spectrum_analysis':
                # Spectrum mode: Compute FFT and send spectrum data
                freqs, power_db = self.spectrum_analyzer.compute_power_spectrum(
                    iq_samples=samples,
                    sample_rate=self.sample_rate,
                    apply_window=True
                )

                signals = self.spectrum_analyzer.detect_signals(
                    power_db=power_db,
                    threshold_db=-60,
                    min_distance=10
                )

                noise_floor = self.spectrum_analyzer.estimate_noise_floor(
                    power_db=power_db,
                    method='median'
                )

                message = {
                    'type': 'spectrum_data',
                    'center_frequency': self.streaming_frequency,
                    'sample_rate': self.sample_rate,
                    'frequencies': freqs.tolist(),  # Convert numpy to list
                    'power_db': power_db.tolist(),
                    'signals': [
                        {'frequency': freq, 'power': pwr}
                        for _, freq, pwr in signals
                    ],
                    'noise_floor': noise_floor
                }

            # Broadcast to all subscribers (SAME for both modes!)
            for websocket in self.streaming_subscribers:
                try:
                    await websocket.send(json.dumps(message))
                except Exception as e:
                    logger.error(f"Failed to send to subscriber: {e}")

            # Rate limiting (30 FPS = 33ms delay)
            await asyncio.sleep(0.033)

        except Exception as e:
            logger.error(f"Streaming error: {e}")
            await asyncio.sleep(0.1)

    logger.info("Streaming task stopped")
```

**CRITICAL**: This is ADAPTED Looking Glass loop (mode branching added)!

#### Task 1.3: Verify handle_stop_stream() and handle_change_frequency()

**These already exist from Looking Glass** - NO CHANGES NEEDED!

**Just verify they work**:
```bash
# Check existing functions
grep -A 20 "def handle_stop_stream" sdr-gateway/src/gateway_service.py
grep -A 20 "def handle_change_frequency" sdr-gateway/src/gateway_service.py
```

**Expected**: Both functions already implemented for Looking Glass

**Action**: REUSE AS-IS (no changes needed!)

---

### Phase 2: Frontend - Convert HTTP to WebSocket

**File**: `static/unified-dashboard.js`

#### Task 2.1: Remove HTTP Polling

**Find and REMOVE** (search for @anchor comments!):
```javascript
// Current HTTP polling (REMOVE THIS!)
// @anchor: gateway-fetch-spectrum-data
async function fetchGatewaySpectrumData() {
    // ... HTTP fetch code ...
}

// Stop interval polling (REMOVE THIS!)
clearInterval(spectrumUpdateInterval);
```

#### Task 2.2: Add WebSocket Connection (Copy Looking Glass!)

**COPY Looking Glass WebSocket pattern**:
```javascript
// @anchor: gateway-spectrum-websocket
let gatewaySpectrumWS = null;

function startGatewaySpectrumStream(frequencyMhz) {
    // Close existing connection if any
    if (gatewaySpectrumWS) {
        gatewaySpectrumWS.close();
    }

    // Create WebSocket connection to Gateway
    // COPY: This is EXACT pattern from Looking Glass!
    gatewaySpectrumWS = new WebSocket('ws://localhost:5053');

    gatewaySpectrumWS.onopen = () => {
        console.log('[Gateway Spectrum] WebSocket connected');

        // Send start_stream command with spectrum_analysis mode
        const command = {
            action: 'start_stream',
            frequency: frequencyMhz * 1e6,  // Convert MHz to Hz
            mode: 'spectrum_analysis'  // NEW parameter
        };

        gatewaySpectrumWS.send(JSON.stringify(command));
        console.log('[Gateway Spectrum] Streaming started:', command);

        // Update UI status
        updateSpectrumStatus('Running', true);
    };

    gatewaySpectrumWS.onmessage = (event) => {
        try {
            const data = JSON.parse(event.data);

            // Handle spectrum data
            if (data.type === 'spectrum_data') {
                updateGatewaySpectrumDisplay(data);
            }
            // Handle errors
            else if (data.type === 'error') {
                console.error('[Gateway Spectrum] Error:', data.message);
                updateSpectrumStatus('Error', false);
            }
        } catch (error) {
            console.error('[Gateway Spectrum] Failed to parse message:', error);
        }
    };

    gatewaySpectrumWS.onerror = (error) => {
        console.error('[Gateway Spectrum] WebSocket error:', error);
        updateSpectrumStatus('Error', false);
    };

    gatewaySpectrumWS.onclose = () => {
        console.log('[Gateway Spectrum] WebSocket closed');
        updateSpectrumStatus('Stopped', false);
        gatewaySpectrumWS = null;
    };
}
```

**CRITICAL**: This is COPIED Looking Glass pattern + `mode` parameter!

#### Task 2.3: Add Stop Function

```javascript
// @anchor: gateway-spectrum-stop-stream
function stopGatewaySpectrumStream() {
    if (!gatewaySpectrumWS) {
        console.log('[Gateway Spectrum] Not streaming');
        return;
    }

    // Send stop_stream command (COPY Looking Glass!)
    const command = {
        action: 'stop_stream'
    };

    gatewaySpectrumWS.send(JSON.stringify(command));
    gatewaySpectrumWS.close();
    gatewaySpectrumWS = null;

    console.log('[Gateway Spectrum] Streaming stopped');
    updateSpectrumStatus('Stopped', false);
}
```

#### Task 2.4: Add Frequency Change Function

```javascript
// @anchor: gateway-spectrum-change-frequency
function changeGatewaySpectrumFrequency(frequencyMhz) {
    if (!gatewaySpectrumWS || gatewaySpectrumWS.readyState !== WebSocket.OPEN) {
        console.error('[Gateway Spectrum] WebSocket not connected');
        return;
    }

    // Send change_frequency command (COPY Looking Glass!)
    const command = {
        action: 'change_frequency',
        frequency: frequencyMhz * 1e6  // Convert MHz to Hz
    };

    gatewaySpectrumWS.send(JSON.stringify(command));
    console.log('[Gateway Spectrum] Frequency changed:', frequencyMhz, 'MHz');
}
```

#### Task 2.5: Wire Up UI Events

```javascript
// @anchor: gateway-spectrum-ui-events
function setupGatewaySpectrumEvents() {
    // Start button
    document.getElementById('btn-spectrum-start').addEventListener('click', () => {
        const freqSelect = document.getElementById('spectrum-freq-select');
        const frequencyMhz = parseFloat(freqSelect.value);
        startGatewaySpectrumStream(frequencyMhz);
    });

    // Stop button
    document.getElementById('btn-spectrum-stop').addEventListener('click', () => {
        stopGatewaySpectrumStream();
    });

    // Frequency change (WHILE streaming!)
    document.getElementById('spectrum-freq-select').addEventListener('change', (e) => {
        const frequencyMhz = parseFloat(e.target.value);

        // If streaming, change frequency immediately (NO restart!)
        if (gatewaySpectrumWS && gatewaySpectrumWS.readyState === WebSocket.OPEN) {
            changeGatewaySpectrumFrequency(frequencyMhz);
        }
    });
}

// Initialize on page load
document.addEventListener('DOMContentLoaded', () => {
    setupGatewaySpectrumEvents();
});
```

---

### Phase 3: Testing Protocol

**Test Checklist** (ALL must pass!):

#### Test 1: WebSocket Connection
- [ ] Click "Start" button
- [ ] Browser console: "WebSocket connected" message?
- [ ] Browser console: "Streaming started" message?

#### Test 2: Continuous Streaming
- [ ] HackRF LED blinks CONTINUOUSLY (not just once!)
- [ ] Spectrum updates at ~30 FPS (smooth, not choppy)
- [ ] No errors in browser console

#### Test 3: Frequency Change While Streaming
- [ ] Start streaming at 100 MHz
- [ ] Change frequency dropdown to 145 MHz
- [ ] HackRF LED continues blinking (NO interruption!)
- [ ] Spectrum updates to new frequency
- [ ] Browser console: "Frequency changed: 145 MHz"

#### Test 4: Stop Streaming
- [ ] Click "Stop" button
- [ ] HackRF LED stops blinking
- [ ] Browser console: "WebSocket closed"
- [ ] Spectrum visualization shows placeholder

#### Test 5: Antenna Tuning (USER REQUIREMENT!)
- [ ] Start streaming at APRS frequency (145.800 MHz)
- [ ] Adjust telescopic antenna length
- [ ] Signal strength changes IMMEDIATELY visible on spectrum
- [ ] **User can tune antenna with real-time feedback!** ✅

**If ANY test fails → 🚨 STOP and ask Robin!**

---

## 🚨 PROTOCOL COMPLIANCE REQUIREMENTS

### Protocol 9: Code Volatility - CHECK FIRST!

**BEFORE writing code** (MANDATORY):
- ✅ Run Pre-Flight Check (Step 1-4 above)
- ✅ Document findings
- ✅ Ask Robin if mismatch found

**Example**:
```markdown
❌ BAD: "Prompt says build streaming, I'll start coding."
✅ GOOD: "Checking if Looking Glass streaming exists first..." [runs grep commands]
```

### Protocol 8: Database & Gateway - Copy Looking Glass!

**Looking Glass = Reference Implementation**:
- ✅ Copy Looking Glass WebSocket pattern (don't reinvent!)
- ✅ Reuse existing Gateway commands (start_stream, stop_stream, change_frequency)
- ✅ Adapt for spectrum analysis (mode parameter + FFT computation)

**Example**:
```markdown
❌ BAD: "I'll design my own streaming architecture."
✅ GOOD: "Copying Looking Glass streaming pattern and adapting for spectrum mode."
```

### Protocol 7: Technical Blockers - STOP AND ASK!

**If you encounter ANY blocker**:
- 🚨 STOP immediately
- ✅ Explain problem to Robin
- ✅ Ask how to proceed
- ❌ DON'T work around autonomously!

**Example blockers**:
- Looking Glass streaming doesn't exist
- Gateway doesn't have streaming_task
- WebSocket connection fails
- Performance issues (lag, dropped frames)

**Example**:
```markdown
❌ BAD: "WebSocket fails, I'll use polling instead."
✅ GOOD: "WebSocket connection fails with error X. Should I debug or different approach?"
```

### Protocol 6: Feature Creep - STAY FOCUSED!

**ONLY implement**:
- ✅ Convert HTTP polling → WebSocket streaming
- ✅ Adapt Looking Glass pattern for spectrum mode
- ✅ Wire up frequency change

**DO NOT add** (without asking Robin):
- ❌ Peak hold feature
- ❌ Average mode
- ❌ Recording/export
- ❌ Waterfall visualization
- ❌ Settings persistence

**If you get ideas**: Write to TODO.md under "FUTURE IDEAS" section, then return focus!

**Example**:
```markdown
✅ GOOD: "Streaming works! I have idea for peak hold - added to TODO.md FUTURE IDEAS. Should I continue with testing or implement peak hold?"
```

### Protocol 5: Git Commits - ASK PERMISSION!

**After completing work**:
- ✅ Tell Robin what you changed
- ✅ **ASK**: "Streaming conversion complete and tested. May I commit?"
- ✅ Wait for permission
- ✅ Then commit with descriptive message

**NEVER commit autonomously!**

**Example**:
```markdown
✅ CORRECT:
"I've converted HTTP polling to WebSocket streaming:
 - Modified gateway_service.py (handle_start_stream, streaming_task_loop)
 - Modified unified-dashboard.js (WebSocket connection functions)
 - All tests passed (HackRF LED blinks continuously!)

 May I commit this to git?"

[Wait for Robin's response]
```

### Protocol 4: NEVER Delete TODO Items Without Permission!

**TODO & ROADMAP are Robin's External Memory**

**CRITICAL**: Robin's biological memory is unreliable. TODO/ROADMAP are backup. **Deleting = data loss.**

**What You CAN Do**:
- ✅ Mark items complete: `- [x]`
- ✅ Add new items (new features discovered, future ideas)
- ✅ Update descriptions (clarify, add details)
- ✅ Reorganize sections (if it improves clarity)

**What You CANNOT Do Without Asking**:
- ❌ Delete/remove items (even if they seem obsolete)
- ❌ Move items to different priority level (HIGH → LOW)
- ❌ Change status (COMPLETE → IN PROGRESS)
- ❌ Merge items together (losing information)

**If Something Seems Wrong**:
```markdown
❌ BAD: "This item is obsolete, I'll remove it."

✅ GOOD: "I see 'Implement PortaPack Serial' in TODO, but we're using Gateway now.
         Is this item obsolete? Should I remove it or mark it deprecated?"
```

**Principle**: When in doubt, ask Robin. NEVER delete autonomously.

### Protocol 3: TODO & ROADMAP Synchronization

**ALWAYS Keep TODO.md Up-to-Date**

**Your responsibility**:
- ✅ Check TODO.md at start of session
- ✅ Update as you complete tasks (mark `[x]`)
- ✅ Add new items if you discover missing requirements
- ✅ Flag conflicts or inconsistencies

**When You Find Conflicts or Ambiguity**:
- 🚨 **STOP and ask Robin** - "I see TODO says X but code shows Y. Which is correct?"
- ❌ **DON'T** silently resolve conflicts yourself
- ❌ **DON'T** assume which document is authoritative

**Example**:
```markdown
❌ BAD: "TODO says 'Phase 2 complete' but I see incomplete code.
         I'll update TODO to match code."

✅ GOOD: "I see TODO.md marks Phase 2 complete, but code has missing features.
         Which is correct? Should I sync them?"
```

**CRITICAL**: Update TODO.md as you work! Mark completed tasks, document changes, add discoveries!

### Protocol 2: Code Navigation - @anchor Comments!

**Add @anchor to ALL new functions**:
- ✅ Backend: `@anchor: gateway-handle-start-stream`
- ✅ Backend: `@anchor: gateway-streaming-task-loop`
- ✅ Frontend: `@anchor: gateway-spectrum-websocket`
- ✅ Frontend: `@anchor: gateway-spectrum-stop-stream`
- ✅ Frontend: `@anchor: gateway-spectrum-change-frequency`
- ✅ Frontend: `@anchor: gateway-spectrum-ui-events`

**Example**:
```javascript
// @anchor: gateway-spectrum-websocket
function startGatewaySpectrumStream(frequencyMhz) {
    // ... code ...
}
```

### Protocol 1: Documentation - NO Line Numbers!

**When documenting changes**:
- ✅ Use function names
- ✅ Use @anchor comments
- ❌ NEVER use line numbers!

**Example**:
```markdown
❌ BAD:  "Modified gateway_service.py lines 598-650"
✅ GOOD: "Modified gateway_service.py function handle_start_stream() (see @anchor: gateway-handle-start-stream)"
```

---

## 📚 Reference Documentation

**Development Protocols** (CRITICAL!):
- `DEVELOPMENT-PROTOCOLS.md` - **READ THIS FIRST!**
- All 9 protocols explained with examples

**Looking Glass** (Reference Implementation):
- `apps/looking-glass/` - Working streaming implementation
- `gateway_service.py` - Search for "handle_start_stream", "streaming_task"
- `unified-dashboard.js` - Search for "@anchor: looking-glass-stream"

**Gateway**:
- `sdr-gateway/docs/API_REFERENCE.md` - WebSocket commands (start_stream, stop_stream, change_frequency)
- `sdr-gateway/src/gateway_service.py` - Gateway service implementation
- `sdr-gateway/src/spectrum_analyzer.py` - Spectrum analyzer module

**Implementation Plan**:
- `SPECTRUM-STREAMING-TODO.md` - Complete analysis and plan

---

## 🎯 Session Flow (Recommended)

### Phase 0: Protocol Compliance (~10 min)
1. ✅ Read DEVELOPMENT-PROTOCOLS.md (refresh memory!)
2. ✅ Read Protocol 9 (Code Volatility) carefully
3. ✅ Read Protocol 8 (Looking Glass Reference) carefully
4. ✅ Read Protocol 3 & 4 (TODO.md synchronization!)
5. ✅ Understand: NO protocol violations allowed!

### Phase 1: Pre-Flight Check (~15-20 min)
1. ✅ Run all grep commands (verify Looking Glass streaming exists)
2. ✅ Document findings (create investigation summary)
3. ✅ Report to Robin if mismatch found
4. ✅ Get permission to proceed

### Phase 2: Backend Adaptation (~30-45 min)
1. ✅ Copy Looking Glass handle_start_stream() pattern
2. ✅ Add `mode` parameter ('iq_samples' | 'spectrum_analysis')
3. ✅ Adapt streaming_task_loop() for spectrum mode
4. ✅ Add @anchor comments
5. ✅ Test: HackRF LED blinks continuously

### Phase 3: Frontend Conversion (~45-60 min)
1. ✅ Remove HTTP polling code
2. ✅ Copy Looking Glass WebSocket pattern
3. ✅ Add mode='spectrum_analysis' parameter
4. ✅ Wire up Start/Stop/Frequency Change buttons
5. ✅ Add @anchor comments
6. ✅ Test: WebSocket connects, streaming works

### Phase 4: Testing (~20-30 min)
1. ✅ Run all 5 test scenarios
2. ✅ Fix issues found
3. ✅ Verify antenna tuning works (user requirement!)
4. ✅ Document results

### Phase 5: Documentation & Commit (~10-15 min)
1. ✅ Update TODO.md (mark streaming conversion complete) - **PROTOCOL 3!**
2. ✅ Document changes (function names, @anchor references)
3. ✅ Ask Robin for commit permission - **PROTOCOL 5!**
4. ✅ Commit with descriptive message

**Total**: 2-3 hours

---

## 🚨 DANGER SCENARIOS (Protocol Violations!)

### Danger 1: Building Without Checking (Protocol 9 Violation)

```
❌ WRONG:
"Prompt says build streaming. I'll start coding WebSocket from scratch."
[Wastes hours building what Looking Glass already has]

✅ CORRECT:
"Checking if Looking Glass streaming exists first..."
[Finds handle_start_stream, streaming_task]
"Found reference implementation! Copying pattern instead of reinventing."
```

### Danger 2: Working Around Blockers (Protocol 7 Violation)

```
❌ WRONG:
"WebSocket fails. I'll use HTTP long-polling instead as workaround."
[Autonomous architectural decision!]

✅ CORRECT:
"WebSocket connection fails with error: [error message].
 Should I debug WebSocket or use different approach?"
[Waits for Robin's decision]
```

### Danger 3: Feature Creep (Protocol 6 Violation)

```
❌ WRONG:
"Streaming works! Now I'll add peak hold, average mode, and recording."
[Scope creep - doing more than asked!]

✅ CORRECT:
"Streaming works! I have ideas for peak hold, average mode.
 Added to TODO.md FUTURE IDEAS. Should I continue with testing?"
[Stays focused on original task]
```

### Danger 4: Autonomous Commits (Protocol 5 Violation)

```
❌ WRONG:
"Streaming complete. Committing to git now..."
[Commits without asking!]

✅ CORRECT:
"Streaming conversion complete and tested. May I commit to git?"
[Waits for permission]
```

### Danger 5: Line Numbers in Docs (Protocol 1 Violation)

```
❌ WRONG:
"Modified gateway_service.py lines 598-650 for streaming."

✅ CORRECT:
"Modified gateway_service.py function handle_start_stream() (see @anchor: gateway-handle-start-stream)"
```

### Danger 6: Deleting TODO Items (Protocol 4 Violation)

```
❌ WRONG:
"This TODO item seems obsolete, I'll delete it."
[Deletes external memory!]

✅ CORRECT:
"This TODO item seems obsolete. Should I delete it or mark it differently?"
[Asks Robin first]
```

### Danger 7: Not Updating TODO (Protocol 3 Violation)

```
❌ WRONG:
"Streaming complete! Moving to next task."
[Doesn't update TODO.md - loses tracking!]

✅ CORRECT:
"Streaming complete! Updating TODO.md to mark task complete..."
[Updates TODO.md as part of completion]
```

---

## ✅ Success Criteria (How to Know You're Done)

### Functional Requirements
- ✅ HackRF LED blinks CONTINUOUSLY (not just once!)
- ✅ Spectrum updates at ~30 FPS (smooth streaming)
- ✅ Frequency changes while streaming (no restart needed!)
- ✅ Start/Stop buttons work correctly
- ✅ WebSocket connection stable (no disconnects)

### User Requirement (CRITICAL!)
- ✅ **User can tune antenna with real-time feedback!**
- ✅ Signal strength changes visible IMMEDIATELY
- ✅ Continuous HackRF activity (LED blinks constantly)

### Protocol Compliance
- ✅ Pre-flight check completed and documented
- ✅ Looking Glass pattern copied (not reinvented!)
- ✅ All @anchor comments added
- ✅ NO line numbers in documentation
- ✅ NO feature creep (only streaming conversion)
- ✅ TODO.md updated (marked task complete)
- ✅ Asked permission before commit

### Code Quality
- ✅ Error handling (WebSocket errors, connection failures)
- ✅ Logging (console.log for debugging)
- ✅ Clean code (no duplication, clear function names)
- ✅ Comments (explain non-obvious logic)

---

## 📝 Deliverables

### Code Changes
1. **Backend**: gateway_service.py
   - Modified: handle_start_stream() (add mode parameter)
   - Modified: streaming_task_loop() (add spectrum_analysis branch)
   - Added: @anchor comments

2. **Frontend**: unified-dashboard.js
   - Removed: HTTP polling (fetchGatewaySpectrumData, setInterval)
   - Added: WebSocket connection (startGatewaySpectrumStream)
   - Added: Stop function (stopGatewaySpectrumStream)
   - Added: Frequency change (changeGatewaySpectrumFrequency)
   - Added: UI event handlers (setupGatewaySpectrumEvents)
   - Added: @anchor comments

### Documentation
1. Pre-flight check results (investigation summary)
2. Implementation summary (what was changed, using function names)
3. Test results (5 scenarios)
4. **TODO.md update** (mark streaming conversion complete) - **PROTOCOL 3 MANDATORY!**

### Testing
1. All 5 tests passed
2. HackRF LED blinks continuously (verified)
3. Antenna tuning works (user requirement met!)

---

## 🤝 Robin's Role

**You provide**: Technical execution, testing, documentation
**Robin decides**: Architecture choices, when to commit, next priorities
**You ask Robin when**:
- Pre-flight check findings don't match expectations
- Blockers encountered
- Architecture conflicts
- Ready to commit
- Unsure about TODO items (delete, update, reorganize)

**Examples of when to ask**:
- "Looking Glass streaming not found - is reference implementation elsewhere?"
- "WebSocket fails with error X - debug or different approach?"
- "Streaming works, but performance poor (5 FPS) - acceptable or optimize?"
- "Conversion complete and tested - may I commit?"
- "This TODO item seems obsolete - delete or mark deprecated?"

---

## 🎓 Remember

**This session MUST follow ALL protocols 100% strictly!**

**Previous session had protocol violations** - Robin had to correct multiple times!

**ALL 9 Protocols MANDATORY**:
- ✅ **Protocol 9**: Check existing code FIRST (don't rebuild what exists!)
- ✅ **Protocol 8**: Copy Looking Glass (proven pattern, don't reinvent!)
- ✅ **Protocol 7**: Stop on blockers (don't work around!)
- ✅ **Protocol 6**: Stay focused (only streaming conversion!)
- ✅ **Protocol 5**: Ask before commit (never autonomous!)
- ✅ **Protocol 4**: NEVER delete TODO items without asking!
- ✅ **Protocol 3**: Update TODO.md as you work!
- ✅ **Protocol 2**: Add @anchor comments (navigation!)
- ✅ **Protocol 1**: No line numbers (function names!)

**When in doubt → ASK ROBIN!**

**Better to ask and save hours than violate protocol and waste time!**

---

**Session Start**: When you're ready, begin with Protocol 9 Pre-Flight Check
**First Action**: Run all grep commands (verify Looking Glass streaming exists)
**First Output**: Investigation summary (document findings)

Good luck! 💪 And remember: **ALL 9 PROTOCOLS - NO EXCEPTIONS!** 🚨

---

## 📌 Quick Reference Card

**What you're doing**: Convert HTTP polling → WebSocket streaming (copy Looking Glass pattern)
**What you're NOT doing**: Building new streaming architecture from scratch
**Why it matters**: User needs continuous HackRF activity to tune antenna
**Priority**: 🔴 HIGH - User cannot tune antenna without this!
**Estimated time**: 2-3 hours (pre-flight + copy + adapt + test)
**Key reference**: Looking Glass streaming (handle_start_stream, streaming_task)
**Success measure**: HackRF LED blinks continuously + user can tune antenna
**CRITICAL**: Follow ALL 9 PROTOCOLS 100% strictly (no violations!)
**CRITICAL**: Update TODO.md as you work (Protocol 3!)
**CRITICAL**: Never delete TODO items without asking (Protocol 4!)
