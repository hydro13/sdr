# Gateway Spectrum Analysis Dashboard Integration

**Session Type**: Feature Enhancement (HIGH PRIORITY 🔴)
**Complexity**: 🟡 MEDIUM - Backend exists, UI integration needed
**Duration Estimate**: 2-3 hours (API endpoint + visualization + testing)
**Risk Level**: LOW - Pure additive feature, no breaking changes
**Prerequisites**: Phase 4 complete (backend analyzer exists), Phase 5 complete (dashboard exists)

---

## 🚨 CRITICAL CONTEXT

### This is NOT About Building a Spectrum Analyzer

**⚠️ READ THIS FIRST** to avoid confusion:

**Gateway ALREADY HAS a backend spectrum analyzer** (`src/spectrum_analyzer.py`, 368 lines, Phase 4 ✅):
- **Purpose**: Backend signal analysis for Gateway's own operations
- **Features**: FFT processing, signal detection, noise floor estimation, auto-gain recommendations
- **Status**: COMPLETE and integrated into Gateway operations
- **Usage**: Used internally by Gateway for smart scheduling and optimization

**Looking Glass IS the user-facing spectrum analyzer application** (separate app):
- **Location**: `apps/looking-glass/` directory
- **Purpose**: User-facing spectrum visualization with waterfall display
- **Features**: 30 FPS real-time scrolling, sample rate/dB range/color palette controls
- **Status**: Phase 2 IN PROGRESS - Core functionality complete

### What This Task Actually Is

**Goal**: Add visualization of Gateway's INTERNAL backend spectrum analysis to Gateway dashboard

**What you're doing**:
- ✅ Exposing Gateway's existing backend analysis data via API
- ✅ Adding UI components to Gateway dashboard to show this data
- ✅ Visualizing: signal peaks, noise floor, frequency recommendations
- ❌ NOT building a new spectrum analyzer from scratch
- ❌ NOT duplicating Looking Glass functionality

**Why this matters** (HIGH PRIORITY 🔴):
```
Gateway makes decisions based on spectrum analysis:
├─ Antenna optimizer → Which antenna is performing best?
├─ Smart scheduling → Why did Gateway choose this frequency?
├─ Auto-gain → Is the gain setting optimal?
└─ Frequency recommendations → Why suggest 145.8 MHz?

WITHOUT visualization: Gateway is a black box (decisions invisible)
WITH visualization: Users see WHY Gateway made each decision
```

**Blocking Features**:
- ⚠️ Antenna Optimizer monitoring (is optimizer working?)
- ⚠️ Signal quality feedback (is current antenna performing well?)
- ⚠️ Debugging smart scheduling (why this frequency?)
- ⚠️ Future adaptive features (auto-tuning, learning algorithms)

---

## 🎯 Mission Objectives

### Primary Goal
Add real-time visualization of Gateway's backend spectrum analysis data to the Gateway dashboard page.

### Success Criteria
- ✅ New API endpoint exposes spectrum analysis data (peaks, noise floor, recommendations)
- ✅ Gateway dashboard shows FFT visualization (simple power spectrum plot)
- ✅ Detected signal peaks marked on visualization
- ✅ Noise floor indicator displayed
- ✅ Frequency recommendations shown (quiet channels)
- ✅ Real-time updates via existing WebSocket connection
- ✅ Browser-tested and working
- ✅ Zero breaking changes to existing functionality

---

## 📋 PART 1: MANDATORY PRE-FLIGHT CHECK (Protocol 9)

### Before Writing ANY Code - INVESTIGATE EXISTING ARCHITECTURE

**🚨 CRITICAL**: Gateway may already expose spectrum data! Check FIRST before building!

### Step 1: Check Existing Spectrum Analyzer Usage

**Search for existing spectrum data exposure**:
```bash
# Check if spectrum data already exposed via API
grep -r "spectrum" sdr_web_server.py
grep -r "get_stats" sdr_web_server.py

# Check WebSocket messages
grep -r "spectrum" unified-dashboard.js
grep -r "fft" unified-dashboard.js

# Check gateway_service.py usage
grep -r "spectrum_analyzer" sdr-gateway/src/gateway_service.py
```

**Questions to answer**:
- [ ] Is spectrum data already in WebSocket messages?
- [ ] Does gateway_service.py already call spectrum analyzer?
- [ ] Are there existing API endpoints for spectrum data?
- [ ] Is spectrum data already in gateway status updates?

### Step 2: Analyze Backend Spectrum Analyzer API

**Read the backend analyzer** (`src/spectrum_analyzer.py`):
```bash
# Check available methods
grep -r "def " sdr-gateway/src/spectrum_analyzer.py

# Check what data is returned
grep -r "return" sdr-gateway/src/spectrum_analyzer.py
```

**Key methods to understand**:
- `compute_power_spectrum()` - Returns (frequencies, power_db)
- `detect_signals()` - Returns list of (bin_index, frequency_hz, power_db)
- `estimate_noise_floor()` - Returns noise floor in dBFS
- `find_quiet_frequencies()` - Returns list of (center_frequency, avg_power_db)
- `get_stats()` - Returns statistics dictionary

### Step 3: Check Gateway Dashboard Current State

**Analyze Gateway dashboard** (`unified-dashboard.html`):
```bash
# Find Gateway app section
grep -n "app-gateway" unified-dashboard.html

# Check existing sections
grep -n "Gateway" unified-dashboard.html | head -20
```

**Questions to answer**:
- [ ] Where should spectrum visualization go? (new section or existing?)
- [ ] What div IDs are available for spectrum display?
- [ ] Are there existing canvas elements for visualization?

### Step 4: Document Findings

**Create investigation summary** (in this prompt response):
```markdown
## Pre-Flight Check Results

### Existing Spectrum Data Exposure:
- Gateway WebSocket: [YES/NO - describe what's sent]
- API endpoints: [list any found]
- gateway_service.py integration: [describe current usage]

### Backend Analyzer Available Data:
- Methods found: [list]
- Data formats: [describe]
- Update frequency: [how often is analysis run?]

### Dashboard Integration Points:
- Target location: [which section?]
- Available elements: [list divs/canvas]
- WebSocket handler: [existing or needs creation?]
```

**🚨 If you find unexpected architecture**: STOP and ask Robin!

**Examples**:
- "Spectrum data already in WebSocket messages - should I enhance or replace?"
- "Found existing spectrum visualization code - should I update or rebuild?"
- "Gateway doesn't call spectrum analyzer yet - should I add integration first?"

---

## 📋 PART 2: IMPLEMENTATION STRATEGY

### Architecture Overview

**Data Flow**:
```
Gateway Backend (Phase 4)
    ↓
gateway_service.py → spectrum_analyzer.compute_power_spectrum()
    ↓
API Endpoint (NEW) → /api/v1/gateway/spectrum
    ↓
WebSocket Broadcast (EXISTING) → /ws/gateway
    ↓
Frontend (NEW) → updateGatewaySpectrum()
    ↓
Canvas Visualization → Show peaks, noise floor, recommendations
```

**Three-Layer Implementation**:

**Layer 1: Backend Integration** (gateway_service.py)
- Capture spectrum data periodically (every time slice?)
- Store latest analysis results
- Make available via accessor method

**Layer 2: API Exposure** (sdr_web_server.py)
- New endpoint: `GET /api/v1/gateway/spectrum`
- Add to existing WebSocket broadcast (gateway_update_loop)
- Return format: JSON with frequencies, power, peaks, noise floor

**Layer 3: Frontend Visualization** (unified-dashboard.js + .html)
- Add canvas element to Gateway dashboard
- Draw power spectrum (line chart)
- Mark detected peaks (vertical lines)
- Show noise floor (horizontal line)
- Display recommendations (text list)

---

## 📋 PART 3: IMPLEMENTATION CHECKLIST

### Backend: Gateway Service Integration

**Step 1: Integrate Spectrum Analyzer into Gateway Loop**

**File**: `sdr-gateway/src/gateway_service.py`

**Current state**: Gateway has `self.spectrum_analyzer` but may not be actively using it

**Add periodic analysis**:
```python
# @anchor: gateway-spectrum-capture
def _capture_spectrum_sample(self):
    """
    Capture spectrum sample for analysis during time slice

    Called periodically to analyze current spectrum conditions.
    Results available via get_spectrum_data().
    """
    if not self.is_running or not self.hackrf_backend:
        return

    # Capture wideband sample
    iq_samples = self.hackrf_backend.read_samples(sample_count=262144)  # 256K samples

    # Compute power spectrum
    freqs, power_db = self.spectrum_analyzer.compute_power_spectrum(
        iq_samples=iq_samples,
        sample_rate=self.sample_rate,
        apply_window=True
    )

    # Detect signals
    signals = self.spectrum_analyzer.detect_signals(
        power_db=power_db,
        threshold_db=-60,
        min_distance=10
    )

    # Estimate noise floor
    noise_floor = self.spectrum_analyzer.estimate_noise_floor(
        power_db=power_db,
        method='median'
    )

    # Find quiet frequencies (for recommendations)
    quiet_channels = self.spectrum_analyzer.find_quiet_frequencies(
        power_db=power_db,
        freqs=freqs,
        num_channels=5,
        channel_width=2e6
    )

    # Store results
    self.last_spectrum_data = {
        'timestamp': time.time(),
        'center_frequency': self.hackrf_backend.center_freq,
        'sample_rate': self.sample_rate,
        'frequencies': freqs.tolist(),  # Convert numpy to list
        'power_db': power_db.tolist(),
        'signals': [
            {'frequency': freq, 'power': pwr}
            for _, freq, pwr in signals
        ],
        'noise_floor': noise_floor,
        'quiet_channels': [
            {'frequency': freq, 'power': pwr}
            for freq, pwr in quiet_channels
        ]
    }

    logger.info(f"Spectrum captured: {len(signals)} signals, noise floor {noise_floor:.1f} dBFS")
```

**Add accessor method**:
```python
# @anchor: gateway-get-spectrum-data
def get_spectrum_data(self) -> Optional[Dict]:
    """
    Get latest spectrum analysis data

    Returns:
        Dictionary with spectrum data or None if not available
    """
    if not hasattr(self, 'last_spectrum_data'):
        return None

    return self.last_spectrum_data
```

**When to call?**
- Option A: Every time slice (periodic, may be expensive)
- Option B: On-demand via API call (only when dashboard open)
- Option C: Every N seconds (background thread)
- **Recommendation**: Option B (on-demand) - spectrum data only needed when dashboard visible

**Step 2: Expose via Web Server API**

**File**: `sdr_web_server.py`

**Add new endpoint**:
```python
# @anchor: gateway-get-spectrum
@app.get("/api/v1/gateway/spectrum")
async def get_gateway_spectrum(background_tasks: BackgroundTasks):
    """
    Get Gateway's internal spectrum analysis data

    Returns latest spectrum analysis from backend analyzer:
    - Power spectrum (FFT)
    - Detected signal peaks
    - Noise floor estimate
    - Frequency recommendations

    This is Gateway's INTERNAL analysis (not user-facing spectrum analyzer).
    For user-facing spectrum analyzer, see Looking Glass app.
    """
    global gateway_process, gateway_started_at

    if not gateway_process or gateway_process.poll() is not None:
        raise HTTPException(
            status_code=503,
            detail="Gateway not running - start Gateway first"
        )

    try:
        # Send command to Gateway to capture spectrum
        # (Implementation depends on Gateway's command interface)

        # For now, return cached data from Gateway service
        # (Assumes gateway_service has get_spectrum_data() method)

        # TODO: Implement proper IPC to get spectrum data from running Gateway

        return {
            "status": "success",
            "spectrum_data": {
                # Placeholder - replace with actual data from Gateway
                "center_frequency": 100e6,
                "sample_rate": 20e6,
                "frequencies": [],  # List of frequency bins
                "power_db": [],      # Power spectrum in dBFS
                "signals": [],       # Detected peaks
                "noise_floor": -70.0,
                "quiet_channels": []
            }
        }

    except Exception as e:
        logger.error(f"Failed to get spectrum data: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Spectrum analysis failed: {str(e)}"
        )
```

**Step 3: Add to WebSocket Broadcast**

**Update `gateway_update_loop()` function**:
```python
# In gateway_update_loop() function
# Add spectrum data to periodic updates

async def gateway_update_loop():
    # ... existing code ...

    # Every N updates, include spectrum data
    if update_counter % 10 == 0:  # Every 10th update
        # Get spectrum data (if available)
        spectrum_data = await get_gateway_spectrum_data()
        message["spectrum"] = spectrum_data

    # ... send WebSocket message ...
```

### Frontend: Visualization

**Step 1: Add Canvas Element to Dashboard**

**File**: `unified-dashboard.html`

**Add new section after Live Logs** (around line 230):
```html
<!-- Spectrum Analysis Section -->
<div class="dashboard-section">
    <h3>🌈 Spectrum Analysis</h3>
    <p class="section-description">Gateway's internal spectrum analysis (signal detection & optimization)</p>

    <div class="spectrum-container">
        <canvas id="gateway-spectrum-canvas" width="800" height="300"></canvas>

        <div class="spectrum-stats">
            <div class="stat-card">
                <div class="stat-label">Noise Floor</div>
                <div class="stat-value" id="spectrum-noise-floor">-- dBFS</div>
            </div>
            <div class="stat-card">
                <div class="stat-label">Signals Detected</div>
                <div class="stat-value" id="spectrum-signals-count">--</div>
            </div>
            <div class="stat-card">
                <div class="stat-label">Center Frequency</div>
                <div class="stat-value" id="spectrum-center-freq">-- MHz</div>
            </div>
        </div>

        <div class="spectrum-recommendations">
            <h4>Frequency Recommendations (Quiet Channels)</h4>
            <ul id="spectrum-quiet-channels">
                <li>Waiting for data...</li>
            </ul>
        </div>
    </div>
</div>
```

**Step 2: Add Visualization CSS**

**File**: `unified-styles.css`

```css
/* Spectrum Analysis Section */
.spectrum-container {
    margin-top: 1rem;
}

#gateway-spectrum-canvas {
    width: 100%;
    height: 300px;
    background: #1e1e1e;
    border: 1px solid #3e3e42;
    border-radius: 4px;
}

.spectrum-stats {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
    gap: 1rem;
    margin-top: 1rem;
}

.spectrum-recommendations {
    margin-top: 1rem;
    padding: 1rem;
    background: #2d2d30;
    border-radius: 4px;
}

.spectrum-recommendations h4 {
    margin-top: 0;
    color: #e0e0e0;
}

#spectrum-quiet-channels {
    list-style: none;
    padding: 0;
    margin: 0.5rem 0 0 0;
}

#spectrum-quiet-channels li {
    padding: 0.5rem;
    background: #1e1e1e;
    margin-bottom: 0.5rem;
    border-radius: 3px;
    font-family: 'Courier New', monospace;
}
```

**Step 3: Add Visualization JavaScript**

**File**: `unified-dashboard.js`

```javascript
// @anchor: gateway-spectrum-visualization
class GatewaySpectrumVisualizer {
    constructor(canvasId) {
        this.canvas = document.getElementById(canvasId);
        this.ctx = this.canvas.getContext('2d');
        this.data = null;
    }

    updateData(spectrumData) {
        this.data = spectrumData;
        this.draw();
    }

    draw() {
        if (!this.data || !this.data.power_db || this.data.power_db.length === 0) {
            this.drawPlaceholder();
            return;
        }

        const ctx = this.ctx;
        const width = this.canvas.width;
        const height = this.canvas.height;

        // Clear canvas
        ctx.fillStyle = '#1e1e1e';
        ctx.fillRect(0, 0, width, height);

        // Draw grid
        this.drawGrid(ctx, width, height);

        // Draw power spectrum
        this.drawSpectrum(ctx, width, height);

        // Draw noise floor line
        this.drawNoiseFloor(ctx, width, height);

        // Draw signal peaks
        this.drawSignalPeaks(ctx, width, height);
    }

    drawSpectrum(ctx, width, height) {
        const power = this.data.power_db;
        const n = power.length;

        // Find min/max for scaling
        const minPower = Math.min(...power);
        const maxPower = Math.max(...power);
        const range = maxPower - minPower;

        // Draw spectrum line
        ctx.strokeStyle = '#4ec9b0';
        ctx.lineWidth = 2;
        ctx.beginPath();

        for (let i = 0; i < n; i++) {
            const x = (i / n) * width;
            const y = height - ((power[i] - minPower) / range) * height;

            if (i === 0) {
                ctx.moveTo(x, y);
            } else {
                ctx.lineTo(x, y);
            }
        }

        ctx.stroke();
    }

    drawNoiseFloor(ctx, width, height) {
        if (!this.data.noise_floor) return;

        const power = this.data.power_db;
        const minPower = Math.min(...power);
        const maxPower = Math.max(...power);
        const range = maxPower - minPower;

        const y = height - ((this.data.noise_floor - minPower) / range) * height;

        ctx.strokeStyle = '#ce9178';
        ctx.lineWidth = 1;
        ctx.setLineDash([5, 5]);
        ctx.beginPath();
        ctx.moveTo(0, y);
        ctx.lineTo(width, y);
        ctx.stroke();
        ctx.setLineDash([]);

        // Label
        ctx.fillStyle = '#ce9178';
        ctx.font = '12px monospace';
        ctx.fillText(`Noise Floor: ${this.data.noise_floor.toFixed(1)} dBFS`, 10, y - 5);
    }

    drawSignalPeaks(ctx, width, height) {
        if (!this.data.signals || this.data.signals.length === 0) return;

        const power = this.data.power_db;
        const freqs = this.data.frequencies;
        const minPower = Math.min(...power);
        const maxPower = Math.max(...power);
        const range = maxPower - minPower;

        ctx.strokeStyle = '#f14c4c';
        ctx.lineWidth = 2;

        this.data.signals.forEach(signal => {
            // Find bin for this frequency
            const freqIndex = freqs.findIndex(f => Math.abs(f - signal.frequency) < 1000);
            if (freqIndex === -1) return;

            const x = (freqIndex / freqs.length) * width;
            const y = height - ((signal.power - minPower) / range) * height;

            // Draw vertical line
            ctx.beginPath();
            ctx.moveTo(x, y);
            ctx.lineTo(x, height);
            ctx.stroke();

            // Label
            ctx.fillStyle = '#f14c4c';
            ctx.font = '10px monospace';
            ctx.fillText(`${(signal.frequency / 1e6).toFixed(2)} MHz`, x + 3, y - 3);
        });
    }

    drawGrid(ctx, width, height) {
        ctx.strokeStyle = '#3e3e42';
        ctx.lineWidth = 1;

        // Horizontal lines
        for (let i = 0; i <= 5; i++) {
            const y = (i / 5) * height;
            ctx.beginPath();
            ctx.moveTo(0, y);
            ctx.lineTo(width, y);
            ctx.stroke();
        }

        // Vertical lines
        for (let i = 0; i <= 10; i++) {
            const x = (i / 10) * width;
            ctx.beginPath();
            ctx.moveTo(x, 0);
            ctx.lineTo(x, height);
            ctx.stroke();
        }
    }

    drawPlaceholder() {
        const ctx = this.ctx;
        const width = this.canvas.width;
        const height = this.canvas.height;

        ctx.fillStyle = '#1e1e1e';
        ctx.fillRect(0, 0, width, height);

        ctx.fillStyle = '#666';
        ctx.font = '16px sans-serif';
        ctx.textAlign = 'center';
        ctx.fillText('Waiting for spectrum data...', width / 2, height / 2);
    }
}

// Initialize visualizer
let spectrumVisualizer = null;

// @anchor: gateway-update-spectrum-display
function updateGatewaySpectrumDisplay(spectrumData) {
    if (!spectrumVisualizer) {
        spectrumVisualizer = new GatewaySpectrumVisualizer('gateway-spectrum-canvas');
    }

    // Update visualization
    spectrumVisualizer.updateData(spectrumData);

    // Update stats
    document.getElementById('spectrum-noise-floor').textContent =
        spectrumData.noise_floor ? `${spectrumData.noise_floor.toFixed(1)} dBFS` : '-- dBFS';

    document.getElementById('spectrum-signals-count').textContent =
        spectrumData.signals ? spectrumData.signals.length : '--';

    document.getElementById('spectrum-center-freq').textContent =
        spectrumData.center_frequency ? `${(spectrumData.center_frequency / 1e6).toFixed(2)} MHz` : '-- MHz';

    // Update quiet channels list
    const quietList = document.getElementById('spectrum-quiet-channels');
    if (spectrumData.quiet_channels && spectrumData.quiet_channels.length > 0) {
        quietList.innerHTML = spectrumData.quiet_channels.map(ch =>
            `<li>${(ch.frequency / 1e6).toFixed(2)} MHz (${ch.power.toFixed(1)} dBFS)</li>`
        ).join('');
    } else {
        quietList.innerHTML = '<li>No recommendations available</li>';
    }
}

// Add to WebSocket message handler
function updateGatewayStatusFromWebSocket(data) {
    // ... existing code ...

    // Update spectrum display if data available
    if (data.spectrum) {
        updateGatewaySpectrumDisplay(data.spectrum);
    }
}
```

---

## 📋 PART 4: TESTING PROTOCOL

### Test Checklist (ALL must pass before considering complete)

**Test 1: Backend Integration**
- [ ] Gateway captures spectrum samples
- [ ] Spectrum analyzer methods called correctly
- [ ] Data format matches expected structure
- [ ] No performance degradation (time slice not affected)

**Test 2: API Endpoint**
- [ ] Call `/api/v1/gateway/spectrum`
- [ ] Verify: Returns valid JSON
- [ ] Verify: Contains frequencies, power_db, signals, noise_floor
- [ ] Verify: 200 status code when Gateway running

**Test 3: WebSocket Integration**
- [ ] Start Gateway
- [ ] Open Gateway dashboard
- [ ] Verify: Spectrum data arrives via WebSocket
- [ ] Verify: Updates every N seconds
- [ ] Verify: No errors in browser console

**Test 4: Visualization**
- [ ] Canvas renders spectrum (blue line)
- [ ] Signal peaks marked (red vertical lines)
- [ ] Noise floor shown (orange dashed line)
- [ ] Stats update (noise floor, signal count, center freq)
- [ ] Quiet channels list populated

**Test 5: Browser Testing**
- [ ] Open `http://localhost:5051/dashboard/gateway`
- [ ] Start Gateway
- [ ] Verify: Spectrum visualization appears
- [ ] Verify: Updates in real-time
- [ ] Take screenshot for documentation

**Test 6: Edge Cases**
- [ ] Gateway stopped: Placeholder shown
- [ ] No signals detected: Spectrum shows but no peaks
- [ ] Weak signal: Noise floor visible
- [ ] Strong signals: Peaks clearly marked

---

## 🚨 CRITICAL PROTOCOLS TO FOLLOW

### Protocol 9: Code Volatility (MANDATORY CHECK!)

**BEFORE starting implementation**:
1. ✅ Check if spectrum data already exposed (WebSocket, API)
2. ✅ Check if gateway_service already calls spectrum analyzer
3. ✅ Verify dashboard structure (where to add visualization)
4. ✅ Ask Robin if findings don't match expectations

**DO NOT assume Gateway doesn't expose spectrum data!**
- Gateway may already have partial spectrum integration
- Check FIRST, then plan implementation accordingly

### Protocol 8: Database & Gateway Architecture

**NOT APPLICABLE**: This feature is visualization only (no config to persist)

### Protocol 7: Technical Blockers

**STOP and ask Robin if**:
- Gateway doesn't call spectrum analyzer yet (needs integration first?)
- Spectrum data format is unexpected (different than documented?)
- Performance impact too high (slows down time slicing?)
- WebSocket bandwidth concern (spectrum data too large?)

**Examples**:
- "Gateway doesn't capture spectrum yet - should I add periodic capture first?"
- "Spectrum data is 10MB per update - should I downsample before sending?"
- "Canvas rendering drops framerate - should I throttle updates?"

### Protocol 6: Feature Creep Prevention

**Stay focused**:
- ✅ Visualize existing backend spectrum data (primary goal)
- ✅ Show peaks, noise floor, recommendations (required)
- ✅ Real-time updates via WebSocket (required)
- ❌ Don't add spectrum controls (sample rate, FFT size) - use defaults
- ❌ Don't add waterfall display (that's Looking Glass!)
- ❌ Don't add recording/export (future enhancement)

**If you get ideas during work**:
1. Write to TODO.md (under "Phase 5.1 Future Ideas")
2. Return focus to visualization
3. Finish visualization FIRST
4. Discuss ideas with Robin AFTER

### Protocol 5: Git Commits

**NEVER commit autonomously!**

After completing visualization:
1. ✅ Tell Robin what you changed (files modified, tests passed)
2. ✅ **ASK**: "Spectrum visualization complete and tested. Should I commit?"
3. ✅ Wait for permission
4. ✅ Then commit with descriptive message

**Why**: Multiple sessions may be running. Robin controls git state.

### Protocol 1 & 2: Documentation

**When documenting**:
- ✅ Use function names (not line numbers)
- ✅ Add @anchor comments to new functions
- ✅ Reference by anchor in documentation

**Example**:
```javascript
// @anchor: gateway-spectrum-visualization
class GatewaySpectrumVisualizer {
    // Visualization logic
}
```

**In docs**: "See unified-dashboard.js @anchor: gateway-spectrum-visualization"

---

## 📚 Reference Documentation

**Protocol Reference**:
- `DEVELOPMENT-PROTOCOLS.md` - ALL protocols (read if needed)
- Protocol 2: Code Navigation (anchors)
- Protocol 6: Feature Creep Prevention
- Protocol 9: Code Volatility

**Gateway Backend**:
- `sdr-gateway/src/spectrum_analyzer.py` - Backend analyzer (Phase 4)
  - Methods: compute_power_spectrum, detect_signals, estimate_noise_floor, find_quiet_frequencies
  - Data format: numpy arrays (frequencies, power_db)
- `sdr-gateway/src/gateway_service.py` - Gateway main service
  - Has: self.spectrum_analyzer instance
  - Check: Does it call analyzer methods?

**Web Server**:
- `sdr_web_server.py` - Web server with Gateway API
  - Existing endpoints: /api/v1/gateway/status, /start, /stop, etc.
  - WebSocket: gateway_update_loop() function
- `app-registry.json` - App registration (Gateway entry)

**Frontend**:
- `unified-dashboard.html` - Gateway dashboard (lines 158-231)
  - Current sections: Status, Clients, Routing, Live Logs
  - Add spectrum section after Live Logs
- `unified-dashboard.js` - Gateway dashboard JavaScript
  - WebSocket handler: updateGatewayStatusFromWebSocket()
  - Add spectrum visualization function
- `unified-styles.css` - Dashboard styles

**Context Documentation**:
- `TODO.md` - Lines 14-46 (spectrum analyzer clarification)
- `TODO.md` - Lines 1154-1185 (Task 2 requirements)

---

## 🎯 Session Flow (Recommended)

### Phase 1: Investigation (~20-30 min)
1. Read `src/spectrum_analyzer.py` - Understand available methods and data formats
2. Check `src/gateway_service.py` - Does Gateway call spectrum analyzer?
3. Check `sdr_web_server.py` - Is spectrum data already exposed?
4. Check WebSocket messages - Does gateway_update_loop send spectrum?
5. Report findings (if unexpected, ask Robin)

### Phase 2: Backend Integration (~30-45 min)
1. Add spectrum capture to gateway_service.py (if not already present)
2. Create API endpoint `/api/v1/gateway/spectrum` (or enhance existing)
3. Add spectrum data to WebSocket broadcast
4. Test: Verify spectrum data flowing to frontend

### Phase 3: Frontend Visualization (~45-60 min)
1. Add canvas element to unified-dashboard.html
2. Create GatewaySpectrumVisualizer class in unified-dashboard.js
3. Wire up WebSocket updates
4. Add stats display (noise floor, signal count, center freq)
5. Add recommendations list (quiet channels)

### Phase 4: Testing (~20-30 min)
1. Run all 6 test scenarios
2. Browser test with screenshot
3. Fix any issues found
4. Document any blockers

### Phase 5: Documentation (~10-15 min)
1. Update TODO.md (mark Task 2 complete)
2. Add @anchor comments to all new functions
3. Document API endpoint in API_REFERENCE.md (if applicable)
4. Report results to Robin

**Total**: 2-3 hours (depending on complexity discovered)

---

## 🚨 DANGER SCENARIOS (Why This Matters)

### Scenario 1: Black Box Decisions

```
Gateway chooses 145.8 MHz for APRS
User asks: "Why 145.8 MHz?"
Without visualization: "Because Gateway decided so" (opaque)
With visualization: "See spectrum - 145.8 has -75 dBFS (quiet), 145.5 has signal at -45 dBFS"
```

**Impact**: Users trust Gateway decisions when they can SEE the reasoning

### Scenario 2: Antenna Optimizer Validation

```
User enables antenna optimizer
Gateway switches from ANT500 to Discone
User asks: "Did signal quality improve?"
Without visualization: Can't see if optimizer helped
With visualization: SNR improved from 15 dB to 25 dB (visible improvement)
```

**Impact**: Antenna optimizer is currently unverifiable (black box)

### Scenario 3: Debugging Smart Scheduling

```
Gateway refuses to accept 145.0 MHz request
User confused: "Why can't I use 145.0?"
Without visualization: Unknown reason
With visualization: Strong signal at 145.0 MHz (-35 dBFS) blocking frequency
```

**Impact**: Users can debug frequency conflicts themselves

### Scenario 4: Future Adaptive Features Blocked

```
Want to add: Auto-tuning, learning algorithms, adaptive gain
Problem: No visibility into current spectrum conditions
Result: Can't build adaptive features without baseline visibility
```

**Impact**: All future smart features depend on this visualization

---

## 💡 Expected Challenges & Solutions

### Challenge 1: Gateway Doesn't Call Spectrum Analyzer Yet
**Discovery**: gateway_service.py has analyzer but doesn't use it
**Solution**: Add periodic spectrum capture (every N seconds or on-demand)

### Challenge 2: Spectrum Data Too Large for WebSocket
**Discovery**: Full FFT is 4096 bins = 16KB per update
**Solution**: Downsample to 512 bins, or send only on request (not every update)

### Challenge 3: Canvas Rendering Performance
**Discovery**: Drawing 4096 points drops framerate
**Solution**: Throttle updates (1 FPS sufficient), use requestAnimationFrame

### Challenge 4: Frequency Axis Labeling
**Question**: How to show absolute frequencies (not relative to center)?
**Solution**: Add center_frequency to data, calculate absolute = center + relative

### Challenge 5: Visualization Too Technical
**Discovery**: dBFS confusing for users
**Solution**: Keep technical (this is for power users), add tooltips explaining dBFS

---

## ✅ Success Criteria (How to Know You're Done)

### Functional Requirements
- ✅ API endpoint returns spectrum data (frequencies, power, peaks, noise floor)
- ✅ WebSocket sends spectrum updates (real-time or periodic)
- ✅ Canvas visualization renders spectrum (line chart)
- ✅ Signal peaks marked (red vertical lines)
- ✅ Noise floor shown (orange dashed line)
- ✅ Stats display updated (noise floor, signal count, center freq)
- ✅ Recommendations list populated (quiet channels)

### Performance Requirements
- ✅ No impact on Gateway time slicing (< 100ms overhead)
- ✅ Visualization renders smoothly (>= 1 FPS)
- ✅ WebSocket bandwidth reasonable (< 20KB per update)

### Code Quality Requirements
- ✅ @anchor comments added to new functions
- ✅ Error handling (Gateway stopped, no data, etc.)
- ✅ Logging (info + error messages)
- ✅ Clean integration (no code duplication)

### Documentation Requirements
- ✅ TODO.md updated (Task 2 marked complete)
- ✅ Implementation notes added (files modified, design decisions)
- ✅ Test results recorded (which tests passed)
- ✅ Screenshot captured (browser verification)

---

## 📝 Deliverables

### Code Changes
1. **Backend**: gateway_service.py (spectrum capture + accessor)
2. **API**: sdr_web_server.py (new endpoint + WebSocket integration)
3. **Frontend HTML**: unified-dashboard.html (canvas + stats + recommendations)
4. **Frontend JS**: unified-dashboard.js (GatewaySpectrumVisualizer class + update handler)
5. **Frontend CSS**: unified-styles.css (spectrum section styling)

### Documentation
1. Pre-flight check results (architecture investigation)
2. Implementation summary (what was built)
3. Test results (6 test scenarios)
4. Screenshot (browser verification)

### Testing
1. All 6 tests passed
2. Browser-tested (screenshot)
3. Performance verified (no time slice impact)

---

## 🤝 Robin's Role

**You provide**: Technical execution, testing, documentation
**Robin decides**: Architecture choices, visualization style, commit timing
**You ask Robin when**: Blockers, architecture conflicts, unexpected discoveries

**Examples of when to ask**:
- "Gateway doesn't call spectrum analyzer - should I add periodic capture?"
- "Spectrum data is 16KB per update - should I downsample?"
- "Canvas performance poor - should I reduce update rate?"
- "Visualization complete and tested - ready to commit?"

---

## 🎓 Remember

**This is HIGH PRIORITY** 🔴:
- ⚠️ BLOCKS antenna optimizer monitoring
- ⚠️ BLOCKS signal quality feedback
- ⚠️ BLOCKS debugging smart scheduling
- ⚠️ BLOCKS future adaptive features

**Follow protocols STRICTLY**:
- Protocol 9: Check existing code FIRST
- Protocol 7: Stop on blockers
- Protocol 6: Stay focused (no feature creep)
- Protocol 5: Ask before committing

**Take your time**:
- This is 2-3 hour task (not quick fix)
- Investigation > Speed (understand architecture first)
- Test everything (all 6 scenarios)
- Ask when uncertain

**Key Distinction**:
- Gateway spectrum analysis = Backend monitoring (this task)
- Looking Glass = User-facing spectrum analyzer (separate app)
- Both exist, both serve different purposes

**You've got this!** 🚀

---

**Session Start**: When you're ready, begin with Protocol 9 Pre-Flight Check
**First Action**: Investigate existing spectrum analyzer usage in Gateway
**First Output**: Pre-flight check results (what exists now?)

Good luck! 💪

---

## 📌 Quick Reference Card

**What you're building**: Visualization of Gateway's internal spectrum analysis
**What you're NOT building**: New spectrum analyzer (Looking Glass already exists)
**Why it matters**: Makes Gateway decisions visible (antenna optimizer, scheduling, debugging)
**Priority**: 🔴 HIGH - Blocks multiple features
**Estimated time**: 2-3 hours (investigation + implementation + testing)
**Key file to read**: `src/spectrum_analyzer.py` (understand available data)
**Key protocol**: Protocol 9 (check existing architecture FIRST)
**Success measure**: Users can SEE why Gateway made each decision
