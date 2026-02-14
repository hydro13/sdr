# Looking Glass App - Claude Code Session Prompt

**Purpose**: This document provides complete context for starting a new Claude Code session to work on the Looking Glass (Spectrum Analyzer) app.

**Last Updated**: 2025-11-22

---

## 🎯 Quick Context

You're working on the **Looking Glass app** for the Claude SDR Control project. This app displays real-time RF spectrum as a waterfall plot via a PortaPack H2 SDR device.

**Current Status**: 🔴 Phase 0 (Not Started - Planning Phase)
**Your Mission**: Implement Phase 1 from [TODO.md](TODO.md) and [ROADMAP.md](ROADMAP.md)

---

## 📡 What is Looking Glass?

**Looking Glass** is a fast spectrum analyzer that visualizes RF spectrum activity in real-time.

**What is a Spectrum Analyzer?**
- Shows **frequency vs signal strength** across a range
- Like an oscilloscope but for the frequency domain (not time domain)
- Displays which frequencies have signals and how strong they are

**Waterfall Plot**:
- **X-axis**: Frequency (MHz)
- **Y-axis**: Time (scrolls down, history)
- **Color**: Signal strength (blue=weak, red=strong)
- **Purpose**: See spectrum activity over time at a glance

**Use Cases**:
- Find unused frequencies for communication
- Identify interference sources
- Monitor band activity (who's transmitting where?)
- Discover unknown signals
- Verify antenna/transmitter performance

**Technical Details**:
- **FFT** (Fast Fourier Transform): Converts time-domain samples to frequency-domain spectrum
- **RBW** (Resolution Bandwidth): Frequency resolution (smaller=more detail, slower scan)
- **Scan rate**: Speed at which spectrum is updated (several GHz/second possible)
- **Dynamic range**: Ratio of strongest to weakest signal visible (~60-70 dB)

---

## 📂 Critical File Locations

```
dev/SDR/claude-sdr-control/
├── sdr_web_server.py              (FastAPI server, port 5051)
├── static/
│   └── looking-glass-dashboard.html (TO BE CREATED)
├── src/claude_sdr/
│   ├── controllers/
│   │   └── portapack.py           (Serial control - REUSE)
│   └── processors/
│       └── spectrum.py            (TO BE CREATED)
└── apps/looking-glass/
    ├── TODO.md                    (This app's tasks)
    ├── ROADMAP.md                 (This app's mini-roadmap)
    └── SESSION-PROMPT.md          (This file)
```

---

## ✅ What Exists (REUSE THIS!)

**Working Infrastructure**:
- ✅ PortaPack Serial Console API integration
- ✅ FastAPI server with WebSocket support
- ✅ VSCode dark theme styling

---

## 🔨 What Needs Building (Phase 1)

### 1. Spectrum Processor (`src/claude_sdr/processors/spectrum.py`)

**FFT Data Structure**:
```python
@dataclass
class SpectrumScan:
    start_freq_mhz: float     # Start frequency
    stop_freq_mhz: float      # Stop frequency
    rbw_khz: float            # Resolution bandwidth
    fft_bins: list[float]     # Signal strength per frequency bin (dBm)
    peak_frequencies: list[tuple[float, float]]  # [(freq_mhz, strength_dbm), ...]
    timestamp: datetime
```

**Processing**:
- Receive FFT data from PortaPack
- Identify peaks (top N strongest signals)
- Convert bin indices to frequencies
- Calculate span, center frequency
- Apply smoothing/averaging (optional)

### 2. Web Dashboard (`static/looking-glass-dashboard.html`)

**This is the most complex dashboard - requires Canvas rendering!**

**UI Sections**:

1. **Waterfall Canvas** (primary display):
   ```html
   <canvas id="waterfall" width="1200" height="600"></canvas>
   ```

   **Rendering approach**:
   - Use 2D Canvas context
   - Each row = one FFT scan (array of dBm values)
   - Map dBm values to colors (blue → green → yellow → red)
   - Scroll waterfall down as new scans arrive
   - Draw frequency labels on X-axis
   - Draw time labels on Y-axis

2. **Spectrum Plot Canvas** (current scan):
   ```html
   <canvas id="spectrum" width="1200" height="200"></canvas>
   ```

   **Rendering approach**:
   - Line graph of current FFT scan
   - X-axis: Frequency (MHz)
   - Y-axis: Signal strength (dBm)
   - Draw grid lines
   - Mark peaks with red dots

3. **Controls Panel**:
   - **Frequency Range**:
     - Start frequency (MHz)
     - Stop frequency (MHz)
     - Span (calculated)
     - Center frequency (calculated)
   - **RBW Selector**: Dropdown (1 kHz, 10 kHz, 100 kHz, 1 MHz)
   - **Scan Mode**: Dropdown (Continuous, Single)
   - **Color Palette**: Dropdown (Standard, High Contrast, Monochrome)

4. **Peak List Table**:
   - Frequency (MHz)
   - Strength (dBm)
   - Click to center on peak

**Canvas Rendering Code** (example):

```javascript
const canvas = document.getElementById('waterfall');
const ctx = canvas.getContext('2d');
const imageData = ctx.createImageData(canvas.width, 1);

// Color mapping function (dBm to RGB)
function dbmToColor(dbm) {
    // Map dBm range (-100 to -20) to color gradient
    const normalized = (dbm + 100) / 80;  // 0.0 to 1.0
    const clamped = Math.max(0, Math.min(1, normalized));

    let r, g, b;
    if (clamped < 0.25) {
        // Blue to Cyan
        r = 0;
        g = Math.floor(clamped * 4 * 255);
        b = 255;
    } else if (clamped < 0.5) {
        // Cyan to Green
        r = 0;
        g = 255;
        b = Math.floor((0.5 - clamped) * 4 * 255);
    } else if (clamped < 0.75) {
        // Green to Yellow
        r = Math.floor((clamped - 0.5) * 4 * 255);
        g = 255;
        b = 0;
    } else {
        // Yellow to Red
        r = 255;
        g = Math.floor((1.0 - clamped) * 4 * 255);
        b = 0;
    }

    return [r, g, b];
}

// Render FFT scan as waterfall row
function renderFFTRow(fftBins) {
    // Scroll existing waterfall down by 1 row
    const existingData = ctx.getImageData(0, 0, canvas.width, canvas.height - 1);
    ctx.putImageData(existingData, 0, 1);

    // Draw new FFT scan at top (row 0)
    const imageData = ctx.createImageData(canvas.width, 1);
    for (let x = 0; x < canvas.width; x++) {
        const binIndex = Math.floor((x / canvas.width) * fftBins.length);
        const dbm = fftBins[binIndex];
        const [r, g, b] = dbmToColor(dbm);
        const idx = x * 4;
        imageData.data[idx] = r;
        imageData.data[idx + 1] = g;
        imageData.data[idx + 2] = b;
        imageData.data[idx + 3] = 255; // Alpha
    }
    ctx.putImageData(imageData, 0, 0);
}

// WebSocket handler
websocket.onmessage = (event) => {
    const scanData = JSON.parse(event.data);
    renderFFTRow(scanData.fft_bins);
    updateSpectrumPlot(scanData.fft_bins);
    updatePeakList(scanData.peak_frequencies);
};
```

### 3. Server Integration (`sdr_web_server.py`)

**Add endpoints**:
```python
@app.post("/api/spectrum/configure")
async def configure_spectrum(config: dict):
    """Configure Looking Glass parameters"""
    # Set start/stop frequencies
    # Set RBW
    # Return status

@app.get("/api/spectrum/current")
async def get_current_spectrum():
    """Return current FFT scan"""
    # Return SpectrumScan object

@app.websocket("/ws/spectrum")
async def spectrum_websocket(websocket: WebSocket):
    """Broadcast FFT scans in real-time"""
    # Send FFT data as fast as PortaPack produces it
    # Target: 10-30 scans/second for smooth waterfall
```

**PortaPack commands**:
```python
# Start Looking Glass app
controller.send_command("appstart looking_glass")

# Configure frequency range (example - verify actual command)
controller.send_command(f"freq_start {start_freq_hz}")
controller.send_command(f"freq_stop {stop_freq_hz}")

# Set RBW (example - verify actual command)
controller.send_command(f"rbw {rbw_hz}")

# Read FFT data stream
# (Continuous stream via serial - parse binary or text format)
```

---

## ⚠️ CRITICAL WARNINGS

### 1. Canvas Performance
**WARNING**: Waterfall rendering can be CPU-intensive!
- Use `requestAnimationFrame` for smooth rendering
- Limit update rate (30-60 fps max)
- Consider downsampling FFT bins for wide spans
- Use WebGL for very high-performance rendering (advanced)

### 2. Data Rate
FFT scans can arrive very fast (10-100/second):
- Buffer incoming scans
- Render at display refresh rate (60 fps)
- Don't render every single scan if they arrive faster than display can update

### 3. Frequency Accuracy
Ensure frequency labels match actual frequencies:
- Calculate frequency per pixel correctly
- Account for FFT bin width
- Label major divisions (MHz) and minor divisions (kHz)

### 4. Color Mapping
dBm range varies by environment:
- Auto-scale color mapping based on actual signal range
- Provide manual gain control
- Use logarithmic scale (dB is already logarithmic)

---

## 🎨 UI Theme & Colors

**VSCode Dark Theme**:
- Background: `#1e1e1e`
- Canvas background: `#000000` (black for waterfall)
- Grid lines: `#333333` (dark gray)
- Frequency labels: `#569cd6` (blue)
- Spectrum line: `#4ec9b0` (turquoise)
- Peak markers: `#ff0000` (red)

**Waterfall Color Gradient** (Standard Palette):
- **-100 dBm** (weak): Blue `#0000ff`
- **-80 dBm**: Cyan `#00ffff`
- **-60 dBm**: Green `#00ff00`
- **-40 dBm**: Yellow `#ffff00`
- **-20 dBm** (strong): Red `#ff0000`

---

## 📖 Documentation Links

**This App**:
- [TODO.md](TODO.md)
- [ROADMAP.md](ROADMAP.md)

**Project-Wide**:
- [../../README.md](../../README.md)
- [../../research/portapack-serial-console.md](../../research/portapack-serial-console.md)

**External**:
- [PortaPack Looking Glass Wiki](https://github.com/portapack-mayhem/mayhem-firmware/wiki/Looking-Glass)
- [HackRF Spectrum Analysis](https://greatscottgadgets.com/sdr/)
- [Canvas API](https://developer.mozilla.org/en-US/docs/Web/API/Canvas_API)
- [Waterfall Visualization](https://www.rtl-sdr.com/waterfall-display/)

---

## 🏗️ Infrastructure Integration

**How This App Integrates with Infrastructure**:

Your app is part of a **unified multi-app dashboard**. The infrastructure provides:
- **Unified layout** - Navbar with app switcher tabs
- **WebSocket routing** - `/ws/spectrum` for real-time updates
- **API routing** - `/api/v1/spectrum/*` for REST endpoints
- **Theme** - Shared VSCode dark theme

**What Your App Provides**:
1. **Dashboard HTML** - `static/looking-glass-dashboard.html` (app-specific content only, NO navbar)
2. **REST API endpoints** - Implement `/api/v1/spectrum/*` endpoints
3. **WebSocket handler** - Implement `/ws/spectrum` WebSocket endpoint
4. **Processor module** - `src/claude_sdr/processors/spectrum.py`

**Dashboard Structure**:
```
Unified Dashboard (infrastructure)
├── Navbar with app switcher tabs
├── App Container
│   └── YOUR APP LOADS HERE
│       (static/looking-glass-dashboard.html)
└── Footer
```

**Your dashboard should**:
- ❌ NOT include navbar (infrastructure provides it)
- ❌ NOT include theme toggle (infrastructure provides it)
- ✅ ONLY include app-specific content (waterfall canvas, controls)
- ✅ Connect to `/ws/spectrum` (not `/ws`)
- ✅ Call `/api/v1/spectrum/*` (not `/api/*`)

**App Registry** (`static/app-registry.json`):
Your app is registered in the app registry with:
```json
{
  "id": "looking-glass",
  "name": "Looking Glass",
  "icon": "📊",
  "description": "Spectrum analyzer",
  "html": "looking-glass-dashboard.html",
  "api": "/api/v1/spectrum",
  "ws": "/ws/spectrum",
  "status": "development"
}
```

**Example Integration**:
```javascript
// In your dashboard HTML, connect to app-specific WebSocket:
const ws = new WebSocket('ws://localhost:5051/ws/spectrum');

// Call app-specific API:
fetch('/api/v1/spectrum/range')
    .then(response => response.json())
    .then(data => updateFrequencyRange(data));
```

**See Also**: [../../infrastructure/SESSION-PROMPT.md](../../infrastructure/SESSION-PROMPT.md) for complete infrastructure documentation.

---

## 🤖 Your First Steps

1. **Read this entire document**
2. **Read [TODO.md](TODO.md) and [ROADMAP.md](ROADMAP.md)**
3. **Understand infrastructure** - Read [../../infrastructure/SESSION-PROMPT.md](../../infrastructure/SESSION-PROMPT.md)
4. **Study waterfall visualization examples** - Understand how waterfalls work
5. **Learn Canvas API** - Practice rendering with Canvas 2D context
6. **Create spectrum.py** - FFT data processor (`src/claude_sdr/processors/spectrum.py`)
7. **Create dashboard** (`static/looking-glass-dashboard.html` - app content only, NO navbar) - Build Canvas-based waterfall
8. **Implement color mapping** - dBm to RGB conversion
9. **Test rendering performance** - Verify smooth 30-60 fps
10. **Integrate server** (WebSocket `/ws/spectrum`, API `/api/v1/spectrum/*`)
11. **Register app** in `static/app-registry.json`
12. **Test end-to-end** - Verify with real spectrum data

---

**Created**: 2025-11-22
**For**: Claude Code sessions working on Looking Glass app
**Context**: ADS-B Phase 2.7 complete, infrastructure Phase 2 planning, Looking Glass Phase 1 to start. Most complex visualization - requires Canvas rendering expertise
