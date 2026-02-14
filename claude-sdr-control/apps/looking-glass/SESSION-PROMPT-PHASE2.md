# Looking Glass App - Phase 2 Session Prompt

**Purpose**: Start a new Claude Code session to continue Phase 2 development of the Looking Glass spectrum analyzer app.

**Last Updated**: 2025-11-24

---

## 🎯 Quick Context

**Current Status**: ✅ Phase 1 COMPLETE, 🔧 Phase 2 IN PROGRESS (Session 1 complete)

**Your Mission**: Continue Phase 2 development - add remaining visualization features (spectrum plot, peak markers, power scale) from [TODO.md](TODO.md).

**What Already Works**:
- ✅ 30 FPS waterfall display (hardware-accelerated)
- ✅ Gateway streaming integration (TANK Edition API)
- ✅ Sample rate selector (2-20 MSPS zoom)
- ✅ dB range controls (user-adjustable color scale)
- ✅ Color palettes (4 options)
- ✅ Frequency scale labels

**What Needs Building** (Phase 2 remaining):
- [ ] Spectrum plot (line graph showing current frequency vs amplitude)
- [ ] Peak markers (auto-identify strongest signals)
- [ ] Frequency markers (click to mark frequencies of interest)
- [ ] Power scale (vertical dBm axis on left side of waterfall)

---

## 📡 What is Looking Glass?

A **real-time spectrum analyzer** that displays RF spectrum activity as a waterfall plot, showing frequency occupancy and signal strength over time.

**Key Features**:
- Waterfall display (time-frequency visualization)
- 30 FPS smooth scrolling
- 2-20 MSPS bandwidth (user selectable)
- On-the-fly frequency changes
- Multiple color palettes

**Use Cases**:
- Find clear frequencies for communication
- Identify interference sources
- Monitor band activity
- Discover unknown transmitters

---

## 🏗️ Current Architecture

### Gateway Streaming (TANK Edition)

**Architecture**: WebSocket streaming from `sdr-gateway` service (port 5053)

**Data Flow**:
```
HackRF One → sdr-gateway → sdr_web_server → Browser
           (port 5053)    (port 5051)      (WebSocket)
```

**Key Files**:
- `sdr-gateway/src/spectrum_analyzer.py` - FFT processing (EXISTS)
- `sdr_web_server.py` - WebSocket relay + FFT batch processing (function `lookingglass_capture_loop()`)
- `static/unified-dashboard.html` - UI with waterfall canvas (integrated as app tab)
- `static/unified-dashboard.js` - Canvas rendering + WebSocket handling

**Integration Guide**: See [GATEWAY-INTEGRATION.md](GATEWAY-INTEGRATION.md)

---

## ✅ What Exists (Phase 1 Complete)

### Backend (`sdr_web_server.py`)

**Working Functions**:
- `lookingglass_capture_loop()` - Gateway WebSocket streaming
- FFT batch processing (10 FFTs per batch)
- Browser WebSocket broadcasting

**FFT Data Format** (sent to browser):
```javascript
{
  "frequency": 100700000,        // Center frequency (Hz)
  "sample_rate": 20000000,       // Sample rate (Hz)
  "fft": [float, ...],           // Power spectrum (dBFS, 4096 bins)
  "timestamp": "2025-11-24T..."
}
```

### Frontend (`static/unified-dashboard.js`)

**Working Features**:
- Waterfall canvas rendering (30 FPS, hardware-accelerated with `drawImage()`)
- Global color normalization (signals visible against noise floor)
- Sample rate selector dropdown (2-20 MSPS)
- Min/Max dB controls (user-adjustable color scale)
- Color palette selector (Blue→Red, Hot, Cool, Grayscale)
- Frequency scale labels (left/center/right MHz)
- On-the-fly frequency changes

**Key Functions**:
- `renderWaterfall()` - Canvas rendering loop
- `handleLookingGlassMessage()` - WebSocket data handler
- `renderFFTLine()` - Draw single waterfall line

**Canvas ID**: `lg-waterfall-canvas`

---

## 🔨 What Needs Building (Phase 2 Remaining)

### 1. Spectrum Plot (Current Frequency vs Amplitude)

**Purpose**: Line graph showing the **current** FFT scan (most recent power spectrum).

**UI Location**: Below waterfall canvas

**Implementation**:
```html
<!-- In unified-dashboard.html, Looking Glass tab -->
<div id="lg-spectrum-container" style="margin-top: 10px;">
    <canvas id="lg-spectrum-canvas" width="1200" height="200"></canvas>
</div>
```

**Rendering** (in `unified-dashboard.js`):
```javascript
function renderSpectrumPlot(fftData) {
    const canvas = document.getElementById('lg-spectrum-canvas');
    const ctx = canvas.getContext('2d');
    const width = canvas.width;
    const height = canvas.height;

    // Clear canvas
    ctx.fillStyle = '#000000';
    ctx.fillRect(0, 0, width, height);

    // Draw grid lines (horizontal dB levels)
    ctx.strokeStyle = '#333333';
    ctx.lineWidth = 1;
    for (let dbLevel = -120; dbLevel <= 0; dbLevel += 20) {
        const y = height - ((dbLevel + 120) / 120) * height;
        ctx.beginPath();
        ctx.moveTo(0, y);
        ctx.lineTo(width, y);
        ctx.stroke();

        // Label
        ctx.fillStyle = '#888888';
        ctx.font = '10px monospace';
        ctx.fillText(`${dbLevel} dB`, 5, y - 2);
    }

    // Draw spectrum line
    ctx.strokeStyle = '#4ec9b0'; // Turquoise
    ctx.lineWidth = 2;
    ctx.beginPath();
    for (let i = 0; i < fftData.length; i++) {
        const x = (i / fftData.length) * width;
        const dbValue = fftData[i];
        const y = height - ((dbValue + 120) / 120) * height; // Map -120 to 0 dB → 0 to height
        if (i === 0) {
            ctx.moveTo(x, y);
        } else {
            ctx.lineTo(x, y);
        }
    }
    ctx.stroke();
}

// Call from handleLookingGlassMessage()
function handleLookingGlassMessage(data) {
    // ... existing waterfall rendering ...
    renderSpectrumPlot(data.fft); // Add this line
}
```

### 2. Peak Markers (Auto-Identify Strongest Signals)

**Purpose**: Highlight strongest signals on spectrum plot and waterfall.

**Detection** (use existing `spectrum_analyzer.py`):
```javascript
function detectPeaks(fftData, threshold = -60, minDistance = 10) {
    const peaks = [];
    for (let i = minDistance; i < fftData.length - minDistance; i++) {
        if (fftData[i] > threshold) {
            // Check if local maximum
            let isMax = true;
            for (let j = i - minDistance; j <= i + minDistance; j++) {
                if (j !== i && fftData[j] > fftData[i]) {
                    isMax = false;
                    break;
                }
            }
            if (isMax) {
                peaks.push({
                    binIndex: i,
                    power: fftData[i],
                    frequency: calculateFrequency(i, fftData.length)
                });
            }
        }
    }
    return peaks.sort((a, b) => b.power - a.power).slice(0, 5); // Top 5 peaks
}

function renderPeakMarkers(ctx, peaks, width, height) {
    ctx.fillStyle = '#ff0000'; // Red
    peaks.forEach(peak => {
        const x = (peak.binIndex / totalBins) * width;
        const y = height - ((peak.power + 120) / 120) * height;

        // Draw circle marker
        ctx.beginPath();
        ctx.arc(x, y, 4, 0, 2 * Math.PI);
        ctx.fill();

        // Label with frequency
        ctx.fillStyle = '#ffffff';
        ctx.font = '10px monospace';
        ctx.fillText(`${(peak.frequency / 1e6).toFixed(3)} MHz`, x + 6, y - 6);
        ctx.fillStyle = '#ff0000';
    });
}
```

### 3. Frequency Markers (User-Clicked Bookmarks)

**Purpose**: Let users click on spectrum/waterfall to mark frequencies of interest.

**Implementation**:
```javascript
let userMarkers = []; // {frequency: Hz, label: string, color: string}

// Add click handler to spectrum canvas
document.getElementById('lg-spectrum-canvas').addEventListener('click', (e) => {
    const rect = e.target.getBoundingClientRect();
    const x = e.clientX - rect.left;
    const width = e.target.width;
    const binIndex = Math.floor((x / width) * currentFFTData.length);
    const frequency = calculateFrequency(binIndex, currentFFTData.length);

    // Prompt user for label
    const label = prompt(`Mark ${(frequency / 1e6).toFixed(3)} MHz as:`, 'Signal');
    if (label) {
        userMarkers.push({
            frequency: frequency,
            label: label,
            color: '#ffff00' // Yellow
        });
        renderSpectrumPlot(currentFFTData); // Re-render with new marker
    }
});

function renderUserMarkers(ctx, markers, width, height) {
    markers.forEach(marker => {
        const relativeFreq = (marker.frequency - currentCenterFreq) / currentSampleRate;
        const x = (relativeFreq + 0.5) * width; // Convert -0.5 to +0.5 → 0 to width

        // Draw vertical line
        ctx.strokeStyle = marker.color;
        ctx.lineWidth = 2;
        ctx.setLineDash([5, 5]); // Dashed line
        ctx.beginPath();
        ctx.moveTo(x, 0);
        ctx.lineTo(x, height);
        ctx.stroke();
        ctx.setLineDash([]); // Reset

        // Label
        ctx.fillStyle = marker.color;
        ctx.font = '12px monospace';
        ctx.fillText(marker.label, x + 5, 15);
    });
}
```

### 4. Power Scale (Vertical dBm Axis)

**Purpose**: Show dB scale on left side of waterfall for reference.

**Implementation**:
```javascript
function renderPowerScale() {
    const canvas = document.getElementById('lg-waterfall-canvas');
    const ctx = canvas.getContext('2d');
    const height = canvas.height;
    const minDB = parseInt(document.getElementById('lg-min-db').value); // e.g., -100
    const maxDB = parseInt(document.getElementById('lg-max-db').value); // e.g., -20

    // Draw scale on left side (overlay on waterfall)
    ctx.fillStyle = 'rgba(0, 0, 0, 0.7)'; // Semi-transparent black background
    ctx.fillRect(0, 0, 50, height);

    // Draw tick marks and labels
    ctx.strokeStyle = '#ffffff';
    ctx.fillStyle = '#ffffff';
    ctx.font = '10px monospace';
    ctx.lineWidth = 1;

    const dbRange = maxDB - minDB;
    const dbStep = 20; // Label every 20 dB
    for (let db = minDB; db <= maxDB; db += dbStep) {
        const y = height - ((db - minDB) / dbRange) * height;

        // Tick mark
        ctx.beginPath();
        ctx.moveTo(45, y);
        ctx.lineTo(50, y);
        ctx.stroke();

        // Label
        ctx.fillText(`${db}`, 5, y + 4);
    }

    // Unit label
    ctx.fillStyle = '#888888';
    ctx.font = '11px monospace';
    ctx.fillText('dBFS', 5, height - 5);
}

// Call after rendering waterfall
function renderWaterfall() {
    // ... existing waterfall rendering ...
    renderPowerScale(); // Add this line
}
```

---

## 📂 File Locations

```
dev/SDR/claude-sdr-control/
├── sdr-gateway/
│   └── src/
│       └── spectrum_analyzer.py       (FFT processing - EXISTS)
├── sdr_web_server.py                 (WebSocket server - EXISTS)
├── static/
│   ├── unified-dashboard.html        (UI - EXISTS, modify Looking Glass tab)
│   └── unified-dashboard.js          (Canvas rendering - EXISTS, add spectrum plot)
└── apps/looking-glass/
    ├── TODO.md                       (Task tracking - source of truth)
    ├── ROADMAP.md                    (Phase overview - synced with TODO)
    ├── GATEWAY-INTEGRATION.md        (Gateway integration guide)
    ├── SESSION-PROMPT.md             (Phase 0-1 guide - DEPRECATED)
    └── SESSION-PROMPT-PHASE2.md      (This file - current)
```

---

## 🎨 UI Theme & Colors

**Existing VSCode Dark Theme**:
- Background: `#1e1e1e`
- Canvas background: `#000000`
- Grid lines: `#333333`
- Frequency labels: `#569cd6` (blue)
- Spectrum line: `#4ec9b0` (turquoise)
- Peak markers: `#ff0000` (red)
- User markers: `#ffff00` (yellow)

**Waterfall Color Palettes** (already implemented):
- Blue→Red (default)
- Hot (black → red → yellow)
- Cool (black → blue → cyan)
- Grayscale (black → white)

---

## ⚠️ Critical Constraints

### 1. Don't Break Existing Functionality
- **Waterfall must keep working** (30 FPS, smooth scrolling)
- **Sample rate selector must keep working**
- **Color palette selector must keep working**
- **dB range controls must keep working**

### 2. Canvas Performance
- Target 30-60 FPS for both waterfall AND spectrum plot
- Use `requestAnimationFrame` for smooth rendering
- Don't block main thread with heavy processing

### 3. Coordinate System Alignment
**CRITICAL**: Spectrum plot and waterfall must have **same X-axis** (frequency bins must line up):
- Both canvases should have same width (1200px)
- Same FFT bin count (4096)
- Same frequency mapping (bin index → Hz)

### 4. State Management
Track current state for rendering:
```javascript
let currentCenterFreq = 100700000; // Hz
let currentSampleRate = 20000000;  // Hz
let currentFFTData = [];           // Most recent FFT (for spectrum plot)
let userMarkers = [];              // User-added frequency markers
```

### 5. Documentation Practices

**CRITICAL - NO LINE NUMBER REFERENCES!**

When documenting code or updating docs:
- ❌ **NEVER** reference line numbers: "See line 42" or "lines 100-150"
- ✅ **ALWAYS** reference functions/sections: "See function `renderWaterfall()`" or "section 'Streaming Mode Commands'"

**Why**: Line numbers change when code changes → documentation becomes WRONG and MISLEADING.

**Examples**:
```markdown
❌ BAD:  "See sdr_web_server.py lines 812-970"
✅ GOOD: "See sdr_web_server.py function lookingglass_capture_loop()"

❌ BAD:  "Modified unified-dashboard.js lines 1482-1533"
✅ GOOD: "Modified unified-dashboard.js - added event handlers for sample rate selector"

❌ BAD:  "API_REFERENCE.md lines 375-592"
✅ GOOD: "API_REFERENCE.md section 'Streaming Mode Commands'"
```

**Applies to**:
- TODO.md updates
- ROADMAP.md updates
- Session reports/documentation
- Code comments referencing other files
- Any documentation you write

**Principle**: References should stay valid when code evolves. Function/section names are stable; line numbers are fragile.

### 6. Critical Development Protocols

**CRITICAL**: All development sessions MUST follow universal protocols.

**See**: [DEVELOPMENT-PROTOCOLS.md](../../DEVELOPMENT-PROTOCOLS.md) for complete details.

**Quick Summary** (7 protocols):

1. **Documentation Stability** - NO line number references, use function/section names
2. **Code Navigation Markers** - Add `// @anchor: feature-name` to new code
3. **TODO & ROADMAP Synchronization** - Keep both updated, flag conflicts
4. **NEVER Delete TODO/ROADMAP** - These are Robin's external memory (biological memory unreliable)
5. **Git Commits - Ask Permission** - NEVER commit autonomously, always ask first
6. **Feature Creep Prevention** - Capture ideas in TODO, stay focused, finish original task
7. **Technical Blockers** - STOP and ask Robin, don't workaround autonomously

**Why these protocols exist**:
- Robin's biological memory is "aan flarden" (unreliable)
- TODO/ROADMAP/Git are external memory backups
- Development is creative - new ideas constantly emerge
- Autonomous decisions can break bigger picture

**Read the full document before starting work!** The protocols include detailed examples, rationale, and failure modes to avoid.

---

## 🔗 Key Documentation

**This App**:
- [TODO.md](TODO.md) - Current tasks (HIGH PRIORITY section)
- [ROADMAP.md](ROADMAP.md) - Phase overview
- [GATEWAY-INTEGRATION.md](GATEWAY-INTEGRATION.md) - Gateway streaming API
- [SESSION-STATUS-2025-11-24-LOOKINGGLASS-STREAMING.md](../../SESSION-STATUS-2025-11-24-LOOKINGGLASS-STREAMING.md) - Phase 1 completion details

**Gateway**:
- `sdr-gateway/docs/API_REFERENCE.md` - section "Streaming Mode Commands"
- `sdr-gateway/src/spectrum_analyzer.py` - FFT processing API

**External**:
- [Canvas API Reference](https://developer.mozilla.org/en-US/docs/Web/API/Canvas_API)
- [HackRF Spectrum Analysis](https://greatscottgadgets.com/sdr/)

---

## 🤖 Your First Steps (Phase 2 Continuation)

1. **Read this document completely**
2. **Read [TODO.md](TODO.md)** - Focus on "HIGH PRIORITY (Phase 2)" section
3. **Test existing waterfall** - Verify it still works (http://localhost:5051)
4. **Review current code**:
   - `static/unified-dashboard.html` - Looking Glass tab section
   - `static/unified-dashboard.js` - Functions starting with `lg-` or `LookingGlass`
5. **Add spectrum plot canvas** - Below waterfall in HTML
6. **Implement renderSpectrumPlot()** - Line graph of current FFT
7. **Add peak detection** - Use existing `spectrum_analyzer.py` or implement in JS
8. **Render peak markers** - Red dots on spectrum plot
9. **Add click handler** - Let users mark frequencies
10. **Render power scale** - Vertical dB axis on waterfall
11. **Test integration** - Verify all features work together
12. **Update TODO.md** - Mark completed features

---

## 📝 Testing Checklist

Before marking Phase 2 features complete:

- [ ] Waterfall still renders at 30 FPS
- [ ] Spectrum plot updates with each FFT (smooth animation)
- [ ] Peak markers show top 5 strongest signals
- [ ] Click on spectrum plot adds user marker
- [ ] User markers persist across FFT updates
- [ ] Power scale shows correct dB range (matches Min/Max dB controls)
- [ ] All controls still work (sample rate, dB range, color palette, frequency)
- [ ] No console errors
- [ ] Performance acceptable (no lag/stutter)

---

## 🎯 Success Criteria (Phase 2 Complete)

When you can answer **YES** to all:

- ✅ Spectrum plot displayed below waterfall?
- ✅ Spectrum plot shows current FFT as line graph?
- ✅ Peak markers highlight strongest signals?
- ✅ User can click to add frequency markers?
- ✅ Power scale visible on left side of waterfall?
- ✅ All existing features still work?
- ✅ Performance still smooth (30 FPS)?

**Then**: Phase 2 is COMPLETE! Update TODO.md and celebrate 🎉

---

**Created**: 2025-11-24
**For**: Claude Code Gen 12+ continuing Phase 2 development
**Context**: Phase 1 complete (streaming + waterfall working), Phase 2 Session 1 complete (controls added), now build remaining visualization features
