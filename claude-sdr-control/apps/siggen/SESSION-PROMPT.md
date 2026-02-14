# SigGen App - Claude Code Session Prompt

**Purpose**: This document provides complete context for starting a new Claude Code session to work on the Signal Generator app.

**Last Updated**: 2025-11-22

---

## 🎯 Quick Context

You're working on the **SigGen app** for the Claude SDR Control project. This app generates RF test signals via a PortaPack H2 SDR device.

**Current Status**: 🔴 Phase 0 (Not Started - Planning Phase)
**Your Mission**: Implement Phase 1 from [TODO.md](TODO.md) and [ROADMAP.md](ROADMAP.md)

---

## ⚠️ CRITICAL SAFETY & LEGAL WARNINGS

**READ THIS FIRST - NON-NEGOTIABLE REQUIREMENTS**

### 1. Legal Transmission Requirements
**⚠️ ILLEGAL TRANSMISSION IS A SERIOUS OFFENSE**

- **YOU MUST HAVE AN AMATEUR RADIO LICENSE** to transmit on amateur bands
- **TRANSMITTING ON UNAUTHORIZED FREQUENCIES IS ILLEGAL** in virtually all countries
- **FINES AND PROSECUTION** can result from unauthorized transmissions
- **INTERFERENCE** with licensed services (aviation, emergency, commercial) is a federal offense

**Legal Options for Testing**:
- ✅ Use a **50Ω dummy load** (RF terminator, no antenna)
- ✅ Use a **shielded enclosure** (Faraday cage)
- ✅ Transmit only on **authorized amateur radio bands** if licensed
- ✅ Use extremely low power in controlled environment
- ❌ NEVER transmit on frequencies you're not authorized to use

### 2. RF Safety
**⚠️ RADIO FREQUENCY ENERGY CAN CAUSE HARM**

- **RF burns**: High power RF can cause burns (even without feeling heat)
- **Eye damage**: RF energy near eyes can cause cataracts
- **Cardiac pacemakers**: RF can interfere with pacemakers and medical devices
- **Heating effects**: RF energy causes tissue heating at high power levels

**Safety Practices**:
- ✅ Maintain **safe distance** from antennas during transmission
- ✅ Use **minimum necessary power** for testing
- ✅ **Never touch antenna** during transmission
- ✅ Use **dummy load** for testing (prevents radiation)
- ✅ Turn off transmitter before **connecting/disconnecting** antenna
- ❌ NEVER point antenna at people during transmission

### 3. Equipment Protection
**⚠️ IMPROPER USE CAN DAMAGE EXPENSIVE EQUIPMENT**

- **Transmitting without antenna** (into open circuit) can damage PA (Power Amplifier)
- **Exceeding duty cycle** can overheat and destroy components
- **Wrong frequency** can damage filters or amplifiers
- **Excessive power** can damage antenna or feed line

**Equipment Protection Practices**:
- ✅ Always use **50Ω termination** (antenna or dummy load)
- ✅ Use **SWR meter** to verify proper antenna match
- ✅ Respect **duty cycle limits** (continuous transmission time)
- ✅ Monitor **temperature** during extended operation
- ✅ Use **attenuators** when testing sensitive receivers
- ❌ NEVER transmit into open circuit (no antenna/load)

---

## 📡 What is Signal Generation?

**Signal generators** produce RF signals for testing and experimentation.

**Common Signal Types**:
- **CW** (Continuous Wave) - Unmodulated carrier
- **Tone** - Carrier modulated with sine wave (audio frequency)
- **AFSK** (Audio Frequency Shift Keying) - Digital data via audio tones
- **FSK** (Frequency Shift Keying) - Digital data via frequency shifts
- **AM** (Amplitude Modulation) - Audio modulated onto carrier
- **FM** (Frequency Modulation) - Audio modulated via frequency deviation
- **SSB** (Single Sideband) - Suppressed carrier, one sideband

**Use Cases**:
1. **Receiver Testing**
   - Sensitivity measurement (minimum detectable signal)
   - Selectivity testing (adjacent channel rejection)
   - AGC (Automatic Gain Control) testing

2. **Antenna Testing**
   - SWR sweep (antenna resonance)
   - Impedance measurement
   - Pattern testing

3. **Frequency Calibration**
   - Transmitter frequency accuracy
   - Receiver frequency accuracy
   - Oscillator drift measurement

4. **Propagation Testing**
   - Radio wave propagation studies
   - Signal path loss measurement
   - Ionospheric reflection studies

**PortaPack H2 / HackRF One Specifications**:
- **Frequency range**: 1 MHz - 6 GHz (with gaps)
  - **Coverage**: 1-6000 MHz (full range)
  - **Gaps**: None (continuous coverage)
- **Output power**: -10 dBm to +10 dBm (approx 0.1 - 10 mW)
- **Frequency resolution**: 1 Hz
- **Modulation bandwidth**: Up to 20 MHz
- **Sample rate**: Up to 20 MSPS

---

## 📂 Critical File Locations

```
dev/SDR/claude-sdr-control/
├── sdr_web_server.py              (FastAPI server, port 5051)
├── static/
│   └── siggen-dashboard.html      (TO BE CREATED)
├── src/claude_sdr/
│   ├── controllers/
│   │   └── portapack.py           (Serial control - REUSE)
│   └── generators/
│       └── siggen.py              (TO BE CREATED)
└── apps/siggen/
    ├── TODO.md                    (This app's tasks)
    ├── ROADMAP.md                 (This app's mini-roadmap)
    └── SESSION-PROMPT.md          (This file)
```

---

## ✅ What Exists (REUSE THIS!)

**Working Infrastructure**:
- ✅ PortaPack Serial Console API integration
- ✅ FastAPI server
- ✅ Web dashboard template
- ✅ VSCode dark theme styling

---

## 🔨 What Needs Building (Phase 1)

### 1. Signal Generator Controller (`src/claude_sdr/generators/siggen.py`)

**Signal Configuration**:
```python
@dataclass
class SignalConfig:
    frequency_mhz: float      # Frequency in MHz
    mode: str                 # "CW", "Tone", "FM", "AM", "SSB"
    power_dbm: int            # Output power in dBm
    tone_hz: int | None       # Tone frequency for modulation
    duty_cycle: float         # 0.0-1.0 (for pulse mode)
    duration_sec: int         # Max transmission duration
```

**Safety Limits**:
```python
# Enforce maximum continuous transmission time
MAX_CONTINUOUS_TX_SEC = 300  # 5 minutes

# Enforce duty cycle limits (prevent overheating)
MAX_DUTY_CYCLE = 0.8  # 80% max

# Warn if frequency outside amateur bands
AMATEUR_BANDS = [
    (1.8, 2.0),      # 160m
    (3.5, 4.0),      # 80m
    (7.0, 7.3),      # 40m
    (10.1, 10.15),   # 30m
    (14.0, 14.35),   # 20m
    (18.068, 18.168),# 17m
    (21.0, 21.45),   # 15m
    (24.89, 24.99),  # 12m
    (28.0, 29.7),    # 10m
    (50.0, 54.0),    # 6m
    (144.0, 148.0),  # 2m
    (420.0, 450.0),  # 70cm
    (1240.0, 1300.0),# 23cm
    # ... more bands
]

def is_in_amateur_band(freq_mhz: float) -> bool:
    """Check if frequency is in amateur radio band"""
    for (start, end) in AMATEUR_BANDS:
        if start <= freq_mhz <= end:
            return True
    return False
```

### 2. Web Dashboard (`static/siggen-dashboard.html`)

**UI Sections**:

1. **⚠️ Safety Warning Panel** (prominent, red border):
   ```
   ⚠️ WARNING: RF TRANSMISSION ⚠️

   - Use dummy load or shielded environment
   - Only transmit on authorized frequencies
   - Maintain safe distance from antennas
   - Transmission will auto-stop after 5 minutes

   [x] I understand the safety and legal requirements
   ```

2. **Signal Configuration Panel**:
   - **Frequency**: Input field (MHz) + validation
   - **Mode**: Dropdown (CW, Tone, FM, AM)
   - **Power**: Slider (-10 to +10 dBm)
   - **Tone**: Input field (Hz, for Tone mode)
   - **Duration**: Input field (seconds, max 300)

3. **Amateur Band Checker**:
   - Show if frequency is in amateur band
   - Warn if outside amateur bands
   - Color-code: Green (amateur), Yellow (ISM), Red (other)

4. **Transmission Control**:
   - **START** button (green, requires safety checkbox)
   - **STOP** button (red, always enabled)
   - **Status indicator**: "IDLE" / "TRANSMITTING" (with countdown)

5. **Presets**:
   - Save/load frequently used configurations
   - Example presets:
     - "2m FM Test" - 146.52 MHz, FM, -5 dBm
     - "70cm CW" - 432.1 MHz, CW, 0 dBm
     - "Dummy Load Test" - 14.250 MHz, CW, -10 dBm

### 3. Server Integration (`sdr_web_server.py`)

**Add endpoints**:
```python
@app.post("/api/siggen/start")
async def start_signal_generation(config: SignalConfig):
    """Start signal generation"""
    # Validate configuration
    # Check safety limits
    # Verify frequency
    # Send commands to PortaPack
    # Start transmission
    # Return status

@app.post("/api/siggen/stop")
async def stop_signal_generation():
    """Stop signal generation"""
    # Send stop command to PortaPack
    # Return status

@app.get("/api/siggen/status")
async def get_siggen_status():
    """Get current transmission status"""
    # Return: idle/transmitting, frequency, power, elapsed time

@app.get("/api/siggen/validate_frequency")
async def validate_frequency(freq_mhz: float):
    """Check if frequency is in amateur band"""
    # Return: in_amateur_band, band_name, warning_message
```

**PortaPack commands** (check Serial Console API docs for exact commands):
```python
# Start Signal Generator app
controller.send_command("appstart siggen")

# Set frequency (example - verify actual command)
controller.send_command(f"freq {frequency_hz}")

# Set mode (example - verify actual command)
controller.send_command(f"mode {mode}")

# Start transmission (example - verify actual command)
controller.send_command("tx 1")

# Stop transmission
controller.send_command("tx 0")
```

---

## ⚠️ IMPLEMENTATION WARNINGS

### 1. Safety Checkbox Enforcement
**CRITICAL**: Start button MUST be disabled until safety checkbox is checked!

```javascript
const safetyCheckbox = document.getElementById('safety-checkbox');
const startButton = document.getElementById('start-button');

safetyCheckbox.addEventListener('change', (e) => {
    startButton.disabled = !e.target.checked;
});
```

### 2. Automatic Transmission Timeout
**CRITICAL**: ALWAYS auto-stop transmission after max duration!

```javascript
let transmissionTimer = null;

function startTransmission(config) {
    // Start transmission
    fetch('/api/siggen/start', { method: 'POST', body: JSON.stringify(config) });

    // Set timeout for auto-stop
    transmissionTimer = setTimeout(() => {
        stopTransmission();
        alert('Transmission auto-stopped after maximum duration');
    }, config.duration_sec * 1000);
}

function stopTransmission() {
    fetch('/api/siggen/stop', { method: 'POST' });
    if (transmissionTimer) {
        clearTimeout(transmissionTimer);
        transmissionTimer = null;
    }
}
```

### 3. Frequency Validation
**IMPORTANT**: Warn user if frequency is outside amateur bands!

```javascript
async function validateFrequency(freq_mhz) {
    const response = await fetch(`/api/siggen/validate_frequency?freq_mhz=${freq_mhz}`);
    const result = await response.json();

    if (!result.in_amateur_band) {
        // Show warning (yellow or red)
        showWarning(`⚠️ Frequency ${freq_mhz} MHz is NOT in an amateur radio band! ${result.warning_message}`);
    } else {
        // Show OK (green)
        showSuccess(`✅ Frequency ${freq_mhz} MHz is in ${result.band_name} amateur band`);
    }
}
```

### 4. Emergency Stop
**CRITICAL**: Provide obvious emergency stop mechanism!

- Large red STOP button always visible
- Keyboard shortcut (e.g., ESC key)
- Auto-stop on page close/refresh

---

## 🎨 UI Theme & Colors

**VSCode Dark Theme**:
- Background: `#1e1e1e`
- Headers: `#569cd6`

**Safety Warning Panel**:
- Border: `#e74c3c` (red)
- Background: `#2c1e1e` (dark red tint)
- Text: `#ff6b6b` (light red)

**Frequency Validation**:
- Amateur band: `#2ecc71` (green)
- ISM band: `#f39c12` (yellow)
- Other: `#e74c3c` (red)

**Buttons**:
- START: `#2ecc71` (green)
- STOP: `#e74c3c` (red, always prominent)

---

## 📖 Documentation Links

**This App**:
- [TODO.md](TODO.md)
- [ROADMAP.md](ROADMAP.md)

**Project-Wide**:
- [../../README.md](../../README.md)
- [../../research/portapack-serial-console.md](../../research/portapack-serial-console.md)

**External**:
- [HackRF One Specs](https://greatscottgadgets.com/hackrf/one/)
- [Amateur Radio Bands](https://www.arrl.org/band-plan)
- [PortaPack SignalGen Wiki](https://github.com/portapack-mayhem/mayhem-firmware/wiki/Signal-Generator)
- [RF Safety Guidelines](https://www.fcc.gov/general/radio-frequency-safety-0)

---

## 🏗️ Infrastructure Integration

**How This App Integrates with Infrastructure**:

Your app is part of a **unified multi-app dashboard**. The infrastructure provides:
- **Unified layout** - Navbar with app switcher tabs
- **WebSocket routing** - `/ws/siggen` for real-time updates
- **API routing** - `/api/v1/siggen/*` for REST endpoints
- **Theme** - Shared VSCode dark theme

**What Your App Provides**:
1. **Dashboard HTML** - `static/siggen-dashboard.html` (app-specific content only, NO navbar)
2. **REST API endpoints** - Implement `/api/v1/siggen/*` endpoints
3. **WebSocket handler** - Implement `/ws/siggen` WebSocket endpoint
4. **Processor module** - `src/claude_sdr/processors/siggen.py`

**Dashboard Structure**:
```
Unified Dashboard (infrastructure)
├── Navbar with app switcher tabs
├── App Container
│   └── YOUR APP LOADS HERE
│       (static/siggen-dashboard.html)
└── Footer
```

**Your dashboard should**:
- ❌ NOT include navbar (infrastructure provides it)
- ❌ NOT include theme toggle (infrastructure provides it)
- ✅ ONLY include app-specific content (signal controls, safety warnings)
- ✅ Connect to `/ws/siggen` (not `/ws`)
- ✅ Call `/api/v1/siggen/*` (not `/api/*`)

**App Registry** (`static/app-registry.json`):
Your app is registered in the app registry with:
```json
{
  "id": "siggen",
  "name": "SigGen",
  "icon": "📡",
  "description": "Signal generator",
  "html": "siggen-dashboard.html",
  "api": "/api/v1/siggen",
  "ws": "/ws/siggen",
  "status": "development"
}
```

**Example Integration**:
```javascript
// In your dashboard HTML, connect to app-specific WebSocket:
const ws = new WebSocket('ws://localhost:5051/ws/siggen');

// Call app-specific API:
fetch('/api/v1/siggen/start', {
    method: 'POST',
    body: JSON.stringify({frequency: 433920000, power: -10})
})
    .then(response => response.json())
    .then(data => console.log('Signal started:', data));
```

**See Also**: [../../infrastructure/SESSION-PROMPT.md](../../infrastructure/SESSION-PROMPT.md) for complete infrastructure documentation.

---

## 🤖 Your First Steps

1. **Read this entire document** - ESPECIALLY safety warnings!
2. **Read [TODO.md](TODO.md) and [ROADMAP.md](ROADMAP.md)**
3. **Understand infrastructure** - Read [../../infrastructure/SESSION-PROMPT.md](../../infrastructure/SESSION-PROMPT.md)
4. **Research PortaPack SignalGen commands** - Check Serial Console API
5. **Understand amateur radio bands** - Frequency allocation for your region
6. **Create siggen.py** - Signal generator controller (`src/claude_sdr/processors/siggen.py`) with safety limits
7. **Create dashboard** (`static/siggen-dashboard.html` - app content only, NO navbar) - With prominent safety warnings
8. **Implement safety features**:
   - Safety checkbox enforcement
   - Automatic timeout
   - Frequency validation
   - Emergency stop
9. **Integrate server** (WebSocket `/ws/siggen`, API `/api/v1/siggen/*`)
10. **Register app** in `static/app-registry.json`
11. **Test with dummy load** - NEVER test with antenna without license!
12. **Verify safety limits** - Test auto-stop, validation, warnings

---

## 🎉 Good Luck!

**Remember**:
- **SAFETY FIRST** - Always use dummy load for testing
- **LEGAL COMPLIANCE** - Only transmit on authorized frequencies
- **EQUIPMENT PROTECTION** - Never transmit without proper load
- **AUTO-STOP** - Always implement transmission timeout
- **WARNINGS** - Make safety warnings prominent and unavoidable

---

**Created**: 2025-11-22
**For**: Claude Code sessions working on SigGen app
**Context**: ADS-B Phase 2.7 complete, infrastructure Phase 2 planning, SigGen Phase 1 to start. This app involves RF transmission - safety and legal compliance are CRITICAL!
