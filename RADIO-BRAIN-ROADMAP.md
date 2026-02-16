# AI Radio Brain — Roadmap

> From manual SDR control to an autonomous AI-powered radio intelligence system.

## Vision

Transform Claude SDR Control into a **signals intelligence platform** where an AI continuously monitors the radio spectrum, identifies signals, classifies protocols, detects anomalies, and actively controls multiple SDR devices to investigate what's happening in the airwaves.

Not just "here's a signal" — but *"this is your neighbor's Acurite weather sensor transmitting temperature and humidity every 36 seconds on 433.92 MHz using OOK modulation."*

## What We Have Now

| Capability | Status |
|---|---|
| PortaPack H2 serial control | ✅ Working |
| HackRF Gateway (IQ over WebSocket) | ✅ Working |
| ADS-B aircraft tracking + replay | ✅ Working |
| APRS-RX decoding | ✅ Working |
| RDS decoder | ✅ Working |
| Weather station decoder | ✅ Working |
| SubGHz analyzer | ✅ Working |
| Recon scanner | ✅ Working |
| FM radio (browser audio) | ✅ Working |
| Web dashboards (per module) | ✅ Working |
| Multi-SDR support | ❌ Single device only |
| Automatic signal detection | ❌ Manual tuning |
| Signal classification | ❌ Not implemented |
| AI-driven analysis | ❌ Not implemented |
| Direction finding | ❌ Not implemented |

## Hardware Setup

```
┌─────────────────────────────────────────────────────────┐
│                    Host Computer                        │
│                                                         │
│   ┌───────────────────────────────────────────────┐     │
│   │          Radio Intelligence Server            │     │
│   │  ┌─────────────┐  ┌────────────────────┐     │     │
│   │  │ SDR Manager │  │ Spectrum Analyzer  │     │     │
│   │  │ (multi-dev) │  │ (FFT, detection)   │     │     │
│   │  └──────┬──────┘  └────────┬───────────┘     │     │
│   │         │                  │                  │     │
│   │  ┌──────▼──────────────────▼───────────┐     │     │
│   │  │       Signal Classifier             │     │     │
│   │  │  modulation · protocol · frequency  │     │     │
│   │  └──────────────────┬──────────────────┘     │     │
│   │                     │                        │     │
│   │  ┌──────────────────▼──────────────────┐     │     │
│   │  │        AI Radio Brain (Claude)      │     │     │
│   │  │  analyze · correlate · decide · act │     │     │
│   │  └─────────────────────────────────────┘     │     │
│   └───────────────────────────────────────────────┘     │
│        │ USB                         │ USB              │
│   ┌────▼──────────┐           ┌─────▼─────────┐        │
│   │  HackRF #1    │           │  HackRF #2    │        │
│   │  "The Monitor"│           │  "The Scanner"│        │
│   │  Fixed freq   │           │  Sweep/roam   │        │
│   │  (e.g. 1090)  │           │  (spectrum)   │        │
│   └───────────────┘           └───────────────┘        │
└─────────────────────────────────────────────────────────┘
```

Both HackRF devices are identified by their **USB serial numbers** (`hackrf_info` output), allowing deterministic assignment to roles even across reboots.

---

## Phase 1 — Multi-SDR Gateway

> **Priority: HIGH** — Foundation for everything else.

### Goal
Control 2+ HackRF devices simultaneously, each with an independent role.

### Technical Requirements

#### 1.1 Device Discovery & Management

```python
class SDRDevice:
    serial: str          # HackRF USB serial number
    role: str            # "monitor" | "scanner" | "idle"
    center_freq: float   # Current center frequency (Hz)
    sample_rate: float   # Current sample rate (Hz)
    lna_gain: int        # LNA gain (0-40 dB, 8 dB steps)
    vga_gain: int        # VGA gain (0-62 dB, 2 dB steps)
    status: str          # "active" | "idle" | "error"

class SDRManager:
    devices: Dict[str, SDRDevice]  # serial -> device

    def discover() -> List[SDRDevice]
    def assign_role(serial: str, role: str)
    def tune(serial: str, freq: float, sample_rate: float)
```

#### 1.2 API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/sdr/devices` | List all connected HackRFs with serial, role, status |
| `POST` | `/api/sdr/assign` | Assign role to device `{serial, role}` |
| `POST` | `/api/sdr/tune` | Tune device `{serial, freq_hz, sample_rate, gain}` |
| `GET` | `/api/sdr/status` | Real-time status of all devices |
| `WebSocket` | `/ws/iq/{serial}` | IQ stream from specific device |

#### 1.3 Device Roles

**The Monitor** — Fixed frequency for continuous decoding (ADS-B, APRS, etc.)

**The Scanner** — Roams the spectrum looking for activity, can be redirected by AI.

#### 1.4 Air Traffic Scanner (First New Use Case)

Aviation AM voice on 118–137 MHz:

```python
# Key frequencies for BRU (Brussels Airport)
channels = {
    "BRU Tower":     118_600_000,
    "BRU Ground":    121_875_000,
    "BRU Approach":  127_150_000,
    "BRU Departure": 126_625_000,
    "ATIS":          114_350_000,
    "Emergency":     121_500_000,
}
```

### Estimated Complexity: **Medium** (~1 week)

---

## Phase 2 — Spectrum Intelligence

> **Goal:** See everything. Build a continuous picture of the radio environment.

### 2.1 Wideband Spectrum Sweep

The Scanner SDR cycles through frequency bands, capturing FFT snapshots. Each HackRF captures ~20 MHz at once → ~55 steps to cover 0–1100 MHz → full sweep in ~5.5 seconds.

### 2.2 Signal Detection

FFT-based peak detection above noise floor:

```python
@dataclass
class DetectedSignal:
    center_freq: float       # Hz
    bandwidth: float         # Hz
    power_db: float          # dBFS
    snr_db: float            # Above noise floor
    timestamp: datetime
    duration_ms: float
    band_label: str          # "ISM 433", "Aviation", etc.
    classification: str      # Filled by Phase 3
```

### 2.3 Signal Database

SQLite logging of every detected signal: frequency, power, time, duration, classification, recurrence interval, decoded data. Historical queries for pattern analysis.

### 2.4 Waterfall Dashboard

Real-time spectrum waterfall: frequency × time × power (color). Clickable peaks show signal details. Overlay with known frequency allocations.

### Estimated Complexity: **High** (~2 weeks)

---

## Phase 3 — Classification & Recognition

> **Goal:** Know what every signal is.

### 3.1 Modulation Classifier

Determine modulation type from IQ data features: amplitude variance, instantaneous frequency, zero-crossing rate, spectral flatness, kurtosis. Outputs: AM, FM, OOK, 2-FSK, 4-FSK, GFSK, LoRa, PSK.

### 3.2 Frequency Allocation Database (Belgium/Netherlands)

| Band | Allocation | Interesting? |
|---|---|---|
| 87.5–108 MHz | FM Broadcast | ✅ Already decoding |
| 108–118 MHz | VOR/ILS Navigation | Niche |
| 118–137 MHz | Aviation AM (ATC) | ✅ Robin's domain |
| 144–146 MHz | Amateur 2m (APRS) | ✅ Already decoding |
| 156–162 MHz | Marine VHF (AIS) | Ship tracking |
| 169 MHz | Smart meters, IoT | Interesting |
| 174–240 MHz | DAB+ Digital Radio | Complex |
| 380–400 MHz | TETRA/C2000 | Emergency (encrypted) |
| 433.05–434.79 MHz | ISM 433 | ✅ Most active band |
| 446 MHz | PMR446 walkie-talkies | Unencrypted voice |
| 863–870 MHz | ISM 868 (LoRa, IoT) | Growing fast |
| 1090 MHz | ADS-B | ✅ Already decoding |

### 3.3 Protocol Fingerprint Library

Match signal characteristics against known signatures: ADS-B (PPM, 1µs pulses), Oregon Scientific (OOK, 30s interval, Manchester), LoRa (chirp spread spectrum), POCSAG (FSK, 576-bit preamble), PMR446 (FM, 12.5 kHz), AIS (GMSK, 9600 baud), APRS (AFSK, 1200 baud).

### 3.4 Auto-Decoder Activation

Signal classified → route IQ to matching decoder → output decoded data. Example: 433.92 MHz + OOK + 30s interval → WeatherStation decoder → temperature 18.3°C.

### Estimated Complexity: **High** (~2 weeks)

---

## Phase 4 — AI Radio Brain

> **Goal:** Claude becomes an autonomous radio intelligence analyst.

### 4.1 Data Feed

The AI receives structured snapshots every 30 seconds:

```json
{
  "devices": {"HackRF-A1B2": {"role": "monitor", "freq": 1090e6}},
  "active_signals": [
    {"freq": 1090e6, "type": "ADS-B", "details": "12 aircraft, closest RYR1234 FL350"},
    {"freq": 433.92e6, "type": "OOK weather", "details": "4.2°C, 89% humidity, 36s interval"}
  ],
  "anomalies": [
    {"freq": 169.45e6, "description": "New FSK signal, not seen in 24h"}
  ]
}
```

### 4.2 AI Capabilities

**Situation Awareness** — "12 aircraft in range, BEL471 on final to 25L at BRU."

**Pattern Learning** — Track signals over days/weeks, build "normal" baselines per frequency and time of day.

**Anomaly Detection** — Flag new signals, unusual timing, unexpected power levels.

**Active Control** — "Heavy air traffic → switching Scanner to BRU Tower 118.6 MHz."

**Cross-Signal Correlation** — "Signal A (433 MHz) and Signal B (868 MHz) always appear within 200ms → same IoT device, dual-band."

**Natural Language** — "It's a quiet Tuesday evening. 3 aircraft visible, your weather sensor reads 4°C. There's a new LoRa device on 868.1 MHz transmitting every 10 minutes — probably a neighbor's smart home sensor."

### 4.3 API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/brain/status` | Current AI situation report |
| `POST` | `/api/brain/command` | Natural language command ("tune to aviation") |
| `WebSocket` | `/ws/brain` | Real-time AI commentary stream |

### Estimated Complexity: **Medium** (~1 week, leverages existing AI integration)

---

## Phase 5 — Direction Finding & Mobile AR

> **Goal:** Determine where signals come from. See the invisible world through AR.

### 5.1 The Concept

Two HackRFs with antennas at known spacing (60–70 cm) can determine the **angle of arrival** of any signal using the phase difference between receivers. Combined with GPS from an iPhone and AR overlay, you walk through the world and *see* every radio source around you.

```
                    incoming signal
                         │ θ
                         │╱
    ┌──────────┐         │         ┌──────────┐
    │ HackRF A │◄────────┼────────►│ HackRF B │
    │ Antenna  │    d = 60cm       │ Antenna  │
    └──────────┘                   └──────────┘

    θ = arcsin(Δt × c / d)

    Δt = time difference of arrival between A and B
    c  = speed of light (3×10⁸ m/s)
    d  = antenna spacing (0.6 m)
```

### 5.2 What Works Well

- **Frequencies above ~400 MHz** (433, 868, WiFi, 5G) — antenna spacing > half wavelength → good angular resolution
- **Strong burst signals** — clear phase measurement
- **Open areas** — minimal multipath reflections

### 5.3 What's Challenging

- **Low frequencies** (FM, aviation) — wavelength >> antenna spacing → poor resolution
- **Urban multipath** — signals bounce off buildings, multiple apparent directions
- **Clock synchronization** — the two HackRFs have independent oscillators, microseconds of drift ruins the phase measurement

### 5.4 Solving the Sync Problem

The HackRFs need to be **precisely time-synchronized** for phase comparison to work. Three approaches:

1. **Hardware: shared external clock** — feed one reference oscillator to both HackRFs. Requires hardware modification, but guarantees sync.

2. **Software: FM reference calibration** — use a known FM transmitter at a known location as continuous calibration source. Compute clock offset from the phase difference on a signal with known direction. **No hardware mod needed.** This is our preferred approach.

3. **KerberosSDR approach** — purpose-built coherent SDR array (4× RTL-SDR with shared clock board). Same concept can be adapted for HackRFs.

### 5.5 Mobile AR Setup

```
┌────────────────────────────────────────┐
│         AR Radio Vision Kit            │
│                                        │
│   iPhone ──────► GPS position          │
│     │            + AR display           │
│     │                                  │
│   HackRF A ──► signal + phase ──┐     │
│   HackRF B ──► signal + phase ──┤     │
│   FM reference ──► clock sync ──┘     │
│                      │                 │
│              ┌───────▼───────┐         │
│              │  Direction    │         │
│              │  Engine       │         │
│              │  θ per signal │         │
│              └───────┬───────┘         │
│                      │                 │
│              ┌───────▼───────┐         │
│              │  AR Overlay   │         │
│              │  on iPhone    │         │
│              │               │         │
│              │ "WiFi → 15m ←"│         │
│              │ "5G tower NW" │         │
│              │ "IoT → bldg"  │         │
│              └───────────────┘         │
│                                        │
│  Walk past a building and see:         │
│  • WiFi access points + direction      │
│  • IoT sensors + what they transmit    │
│  • Cell towers + signal strength       │
│  • Unknown signals flagged in red      │
└────────────────────────────────────────┘
```

### 5.6 Practical Applications

- **Security audits** — walk a perimeter, map all RF emissions
- **IoT discovery** — find every transmitting device in a building
- **Signal hunting** — locate interference sources
- **Education** — literally see the electromagnetic spectrum
- **Fun** — walk through your neighborhood and discover the invisible world

### 5.7 Technical Requirements

| Component | Implementation |
|---|---|
| Phase difference measurement | Cross-correlate IQ streams from both HackRFs |
| Clock calibration | Continuous FM reference signal correction |
| GPS integration | iPhone GPS via API (CoreLocation) |
| Bearing calculation | TDOA → angle of arrival per detected signal |
| AR rendering | WebXR or native ARKit on iPhone |
| Signal mapping | Combine GPS track + bearings → triangulate positions |

### Honest Limitations

- This is **not** military-grade DF equipment. Angular accuracy will be ±10-20° at best with consumer hardware.
- Works best for nearby, strong signals. Distant weak signals are harder.
- Urban environments with heavy multipath may give misleading directions.
- You get a **bearing** (direction), not a **distance**. Triangulation requires walking and taking measurements from multiple positions.
- Still — for consumer hardware costing a few hundred euros? Impressive.

### Estimated Complexity: **Very High** (~3-4 weeks)

---

## Implementation Order

```
NOW                                                          FUTURE
 │                                                             │
 │  Phase 1       Phase 2        Phase 3      Phase 4  Phase 5│
 │  Multi-SDR ──► Spectrum ────► Classify ──► Brain ──► DF/AR │
 │                Intelligence    & Recognize                  │
 │  ┌──────────┐ ┌────────────┐ ┌──────────┐ ┌─────┐ ┌──────┐│
 │  │2 HackRFs │ │FFT sweep   │ │Mod type  │ │ AI  │ │Phase ││
 │  │SDR Mgr   │ │Peak detect │ │Protocol  │ │     │ │diff  ││
 │  │Aviation  │ │Signal DB   │ │Freq DB   │ │     │ │AR    ││
 │  │scanner   │ │Waterfall   │ │Auto-dec  │ │     │ │GPS   ││
 │  └──────────┘ └────────────┘ └──────────┘ └─────┘ └──────┘│
 │  ~1 week       ~2 weeks       ~2 weeks    ~1 week  ~3 weeks│
```

Each phase is **independently useful** — you don't need Phase 5 to benefit from Phase 2's spectrum monitoring.

## File Structure (Planned)

```
sdr/
├── claude-sdr-control/
│   ├── sdr_web_server.py          # Main server (existing)
│   ├── sdr-gateway/               # HackRF Gateway (existing)
│   ├── radio_brain/               # NEW: AI Radio Brain package
│   │   ├── __init__.py
│   │   ├── sdr_manager.py         # Phase 1: Multi-device management
│   │   ├── spectrum_analyzer.py   # Phase 2: FFT, detection, waterfall
│   │   ├── signal_database.py     # Phase 2: Signal logging & history
│   │   ├── classifier.py          # Phase 3: Modulation classification
│   │   ├── freq_allocations.py    # Phase 3: Frequency database (BE/NL)
│   │   ├── protocol_library.py    # Phase 3: Protocol fingerprints
│   │   ├── brain.py               # Phase 4: AI analysis engine
│   │   ├── direction_finder.py    # Phase 5: TDOA direction finding
│   │   └── models.py              # Shared data models
│   ├── static/
│   │   ├── spectrum-dashboard.html # Phase 2: Waterfall UI
│   │   ├── brain-dashboard.html   # Phase 4: AI status UI
│   │   ├── ar-radio-vision.html   # Phase 5: AR overlay UI
│   │   └── ...                    # Existing dashboards
│   └── apps/                      # Existing app modules
└── RADIO-BRAIN-ROADMAP.md         # This document
```

---

*Part of [Claude SDR Control](https://github.com/hydro13/sdr) by Robin Waslander*
