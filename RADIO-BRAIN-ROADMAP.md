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
# New: SDR Device Manager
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
        # Run hackrf_info, parse serial numbers
        # Match against known device configs

    def assign_role(serial: str, role: str)
        # "monitor": fixed frequency, continuous capture
        # "scanner": sweep mode, frequency hopping

    def tune(serial: str, freq: float, sample_rate: float)
        # Tune specific device independently
```

#### 1.2 API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/sdr/devices` | List all connected HackRFs with serial, role, status |
| `POST` | `/api/sdr/assign` | Assign role to device `{serial, role}` |
| `POST` | `/api/sdr/tune` | Tune device `{serial, freq_hz, sample_rate, gain}` |
| `GET` | `/api/sdr/status` | Real-time status of all devices |
| `WebSocket` | `/ws/iq/{serial}` | IQ stream from specific device |
| `WebSocket` | `/ws/iq/all` | Multiplexed IQ from all active devices |

#### 1.3 Device Roles

**The Monitor** — Stays on a single frequency for continuous decoding:
- ADS-B on 1090 MHz
- APRS on 144.800 MHz
- Any frequency the AI decides needs sustained attention

**The Scanner** — Roams the spectrum looking for activity:
- Sweep mode: cycle through frequency ranges
- Dwell mode: park on a frequency when activity is detected
- Can be redirected by AI when something interesting is found

#### 1.4 Air Traffic Scanner (First New Use Case)

Aviation AM voice on 118–137 MHz — using SDR #2:

```python
class AviationScanner:
    freq_range = (118_000_000, 137_000_000)  # Hz
    channel_spacing = 25_000                  # 25 kHz (legacy)
    modulation = "AM"
    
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

### Estimated Complexity
- Device discovery & management: **Medium** (libhackrf supports multi-device)
- Independent IQ streaming: **Medium** (thread per device, shared WebSocket server)
- Aviation scanner module: **Low** (AM demod is simpler than most existing decoders)

---

## Phase 2 — Spectrum Intelligence

> **Goal:** See everything. Build a continuous picture of the radio environment.

### 2.1 Wideband Spectrum Sweep

The Scanner SDR cycles through frequency bands, capturing FFT snapshots:

```python
class SpectrumSweep:
    # Each HackRF captures ~20 MHz bandwidth at once
    # To cover 0-1100 MHz: ~55 steps at 20 MHz each
    # Full sweep time: ~5.5 seconds (100ms dwell per step)

    bands = [
        BandConfig(start=87_500_000,  stop=108_000_000, label="FM Broadcast"),
        BandConfig(start=118_000_000, stop=137_000_000, label="Aviation"),
        BandConfig(start=144_000_000, stop=146_000_000, label="Amateur 2m"),
        BandConfig(start=156_000_000, stop=162_000_000, label="Marine VHF"),
        BandConfig(start=169_000_000, stop=170_000_000, label="Smart Meters"),
        BandConfig(start=430_000_000, stop=440_000_000, label="ISM 433"),
        BandConfig(start=446_000_000, stop=446_200_000, label="PMR446"),
        BandConfig(start=862_000_000, stop=875_000_000, label="ISM 868"),
        BandConfig(start=1085_000_000, stop=1095_000_000, label="ADS-B"),
    ]
```

### 2.2 Signal Detection

```python
class SignalDetector:
    """FFT-based signal detection"""

    def detect_signals(iq_data: np.ndarray, 
                       center_freq: float, 
                       sample_rate: float,
                       noise_floor_offset_db: float = 10.0
                       ) -> List[DetectedSignal]:
        # 1. Compute FFT (numpy.fft)
        # 2. Convert to power spectrum (dB)
        # 3. Estimate noise floor (median of spectrum)
        # 4. Find peaks above noise_floor + offset
        # 5. Measure bandwidth of each peak (-3dB points)
        # 6. Return list of DetectedSignal objects

@dataclass
class DetectedSignal:
    center_freq: float       # Hz
    bandwidth: float         # Hz
    power_db: float          # dBFS
    snr_db: float            # Above noise floor
    timestamp: datetime
    duration_ms: float       # How long the signal was present
    band_label: str          # "ISM 433", "Aviation", etc.
    classification: str      # Filled in by Phase 3 classifier
```

### 2.3 Signal Database

```sql
CREATE TABLE signals (
    id INTEGER PRIMARY KEY,
    first_seen TIMESTAMP NOT NULL,
    last_seen TIMESTAMP NOT NULL,
    center_freq_hz REAL NOT NULL,
    bandwidth_hz REAL NOT NULL,
    power_dbfs REAL,
    snr_db REAL,
    duration_ms REAL,
    occurrence_count INTEGER DEFAULT 1,
    interval_ms REAL,              -- average interval between bursts
    band_label TEXT,
    classification TEXT,           -- "OOK weather sensor", "LoRa uplink", etc.
    modulation TEXT,               -- "AM", "FM", "OOK", "FSK", "LoRa"
    protocol TEXT,                 -- "Oregon Scientific v3", "ADS-B", etc.
    notes TEXT                     -- AI annotations
);

CREATE TABLE signal_history (
    id INTEGER PRIMARY KEY,
    signal_id INTEGER REFERENCES signals(id),
    timestamp TIMESTAMP NOT NULL,
    power_dbfs REAL,
    snr_db REAL,
    decoded_data TEXT              -- JSON blob of decoded content
);
```

### 2.4 API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/spectrum/current` | Latest FFT data per band |
| `GET` | `/api/spectrum/signals` | Active signals list |
| `GET` | `/api/spectrum/history?freq=433.92e6&hours=24` | Signal history |
| `WebSocket` | `/ws/spectrum` | Real-time FFT waterfall stream |
| `GET` | `/api/spectrum/anomalies` | New/unusual signals |

### 2.5 Waterfall Dashboard

Real-time spectrum waterfall visualization:
- X axis: frequency
- Y axis: time (scrolling)
- Color: signal strength (blue → green → yellow → red)
- Clickable peaks: show signal details
- Overlay: known frequency allocations as labeled bands

### Estimated Complexity
- FFT sweep engine: **Medium** (numpy handles the math, timing is the challenge)
- Signal detection: **Medium** (peak finding + noise floor estimation)
- Signal database: **Low** (SQLite, straightforward schema)
- Waterfall dashboard: **High** (real-time canvas rendering, large data volume)

---

## Phase 3 — Classification & Recognition

> **Goal:** Know what every signal is.

### 3.1 Modulation Classifier

Determine signal modulation type from IQ data characteristics:

```python
class ModulationClassifier:
    """Classify modulation type from IQ samples"""

    def classify(iq_data: np.ndarray, 
                 bandwidth: float) -> ModulationResult:
        features = extract_features(iq_data)
        # Features used:
        # - Amplitude variance (high = AM/OOK, low = FM/PSK)
        # - Instantaneous frequency variance (high = FM)
        # - Zero-crossing rate
        # - Spectral flatness
        # - Kurtosis of amplitude distribution
        # - Cyclostationary features (symbol rate detection)
        return match_modulation(features)

class ModulationResult:
    modulation: str       # "AM", "FM", "OOK", "2-FSK", "4-FSK", "GFSK", "LoRa", "PSK"
    confidence: float     # 0.0 - 1.0
    symbol_rate: float    # Estimated symbols/sec (if applicable)
    details: dict         # Modulation-specific parameters
```

### 3.2 Frequency Allocation Database

Region-specific knowledge base (Belgium/Netherlands):

```python
FREQ_ALLOCATIONS = [
    # Commercial broadcast
    FreqAlloc(87_500_000,  108_000_000, "FM Broadcast", "Commercial radio stations"),
    FreqAlloc(174_000_000, 230_000_000, "DAB+", "Digital Audio Broadcasting"),

    # Aviation
    FreqAlloc(108_000_000, 118_000_000, "VOR/ILS", "Navigation aids"),
    FreqAlloc(118_000_000, 137_000_000, "Airband AM", "Air traffic control voice"),
    FreqAlloc(1_090_000_000, 1_090_000_000, "ADS-B", "Aircraft transponders"),

    # Amateur
    FreqAlloc(144_000_000, 146_000_000, "Amateur 2m", "Ham radio, APRS on 144.800"),
    FreqAlloc(430_000_000, 440_000_000, "Amateur 70cm", "Ham radio, APRS, ATV"),

    # Marine
    FreqAlloc(156_000_000, 162_025_000, "Marine VHF", "Ship-to-ship/shore, AIS"),

    # Utility / IoT
    FreqAlloc(169_400_000, 169_475_000, "Smart Meters", "Utility meter reading (Fluvius/Enexis)"),
    FreqAlloc(433_050_000, 434_790_000, "ISM 433", "Weather sensors, remotes, doorbells, car keys"),
    FreqAlloc(446_000_000, 446_200_000, "PMR446", "License-free walkie-talkies, 16 channels"),
    FreqAlloc(863_000_000, 870_000_000, "ISM 868", "LoRa, IoT, alarm systems, smart home"),

    # Emergency / Government
    FreqAlloc(380_000_000, 400_000_000, "TETRA/C2000", "Emergency services (encrypted)"),
    FreqAlloc(450_000_000, 470_000_000, "TETRA ext", "Public safety, rail"),

    # Paging
    FreqAlloc(466_000_000, 466_100_000, "POCSAG", "Hospital/fire pagers"),

    # Mobile (for reference, mostly encrypted/unusable)
    FreqAlloc(791_000_000, 821_000_000, "LTE 800", "4G mobile"),
    FreqAlloc(925_000_000, 960_000_000, "GSM 900", "2G/3G mobile"),
]
```

### 3.3 Protocol Fingerprint Library

Match detected signals against known protocol signatures:

```python
PROTOCOL_FINGERPRINTS = [
    Protocol(
        name="ADS-B",
        freq=1_090_000_000,
        modulation="PPM",
        bandwidth=2_000_000,
        burst_duration_us=120,
        pattern="1 µs pulses, 112-bit frames, 8 µs preamble"
    ),
    Protocol(
        name="Oregon Scientific v2/v3",
        freq=433_920_000,
        modulation="OOK",
        bandwidth=4_000,
        burst_duration_us=90_000,
        interval_s=30,
        pattern="Manchester encoded, sync word 0xA, repeated 2x"
    ),
    Protocol(
        name="LoRa",
        freq_range=(867_000_000, 869_500_000),
        modulation="CSS",  # Chirp Spread Spectrum
        bandwidth_options=[125_000, 250_000, 500_000],
        pattern="Up-chirp preamble (8+), sync word, down-chirp"
    ),
    Protocol(
        name="POCSAG",
        freq_range=(466_000_000, 466_100_000),
        modulation="2-FSK",
        baud_rates=[512, 1200, 2400],
        pattern="576-bit preamble (101010...), sync codeword 0x7CD215D8"
    ),
    Protocol(
        name="PMR446",
        freq=446_006_250,  # Channel 1
        modulation="FM",
        bandwidth=12_500,
        channel_spacing=12_500,
        channels=16,
        pattern="Analog FM voice, optional CTCSS/DCS subtones"
    ),
    Protocol(
        name="AIS",
        freq_options=[161_975_000, 162_025_000],
        modulation="GMSK",
        baud_rate=9600,
        pattern="HDLC framing, NRZI encoding, 256-bit slots"
    ),
    Protocol(
        name="APRS",
        freq=144_800_000,
        modulation="AFSK",
        baud_rate=1200,
        pattern="AX.25 framing, 1200/2200 Hz tones"
    ),
]
```

### 3.4 Auto-Decoder Activation

When a signal is classified, automatically route IQ data to the appropriate decoder:

```
Signal detected at 433.92 MHz, OOK modulation, 30s interval
  → Match: Oregon Scientific weather sensor
  → Activate: WeatherStation decoder
  → Output: temperature=18.3°C, humidity=62%, battery=OK
```

### API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/classify/{signal_id}` | Classification result for a signal |
| `GET` | `/api/protocols` | List all known protocol fingerprints |
| `GET` | `/api/frequencies` | Frequency allocation database |
| `POST` | `/api/identify` | Submit IQ data for manual classification |

### Estimated Complexity
- Modulation classifier: **High** (DSP feature extraction, statistical classification)
- Frequency database: **Low** (static lookup table)
- Protocol fingerprinting: **High** (pattern matching on signal characteristics)
- Auto-decoder routing: **Medium** (plumbing between classifier and existing decoders)

---

## Phase 4 — AI Radio Brain

> **Goal:** Claude becomes an autonomous radio intelligence analyst.

### 4.1 Architecture

```
┌────────────────────────────────────────────────────────┐
│                  AI Radio Brain                        │
│                                                        │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐ │
│  │   Situation   │  │   Pattern    │  │   Decision   │ │
│  │   Awareness   │  │   Learning   │  │   Engine     │ │
│  │              │  │              │  │              │ │
│  │ "What's      │  │ "What's      │  │ "What should │ │
│  │  happening    │  │  normal vs   │  │  I tune to   │ │
│  │  right now?"  │  │  unusual?"   │  │  next?"      │ │
│  └──────┬───────┘  └──────┬───────┘  └──────┬───────┘ │
│         │                 │                  │         │
│         └─────────────────┼──────────────────┘         │
│                           │                            │
│                    ┌──────▼───────┐                     │
│                    │   Natural    │                     │
│                    │   Language   │                     │
│                    │   Reports    │                     │
│                    └──────────────┘                     │
└────────────────────────────────────────────────────────┘
```

### 4.2 Data Feed to AI

The AI receives a structured snapshot every N seconds:

```json
{
  "timestamp": "2026-02-17T08:30:00Z",
  "devices": {
    "HackRF-A1B2": {"role": "monitor", "freq": 1090000000, "status": "active"},
    "HackRF-C3D4": {"role": "scanner", "freq": 433920000, "status": "active"}
  },
  "active_signals": [
    {
      "freq": 1090000000,
      "type": "ADS-B",
      "details": "12 aircraft tracked, closest: RYR1234 at FL350, 15km NE"
    },
    {
      "freq": 433920000,
      "type": "OOK weather sensor",
      "details": "Oregon Scientific, temp=4.2°C, humidity=89%, interval=36s"
    },
    {
      "freq": 446006250,
      "type": "PMR446 Ch1",
      "details": "Voice activity detected, 3 transmissions in last 5 min"
    }
  ],
  "anomalies": [
    {
      "freq": 169450000,
      "description": "New signal, not seen in previous 24h",
      "power": -45.2,
      "modulation": "FSK",
      "suggested_action": "Investigate — possible smart meter or IoT device"
    }
  ],
  "spectrum_summary": {
    "busiest_bands": ["ISM 433", "ADS-B", "FM Broadcast"],
    "quiet_bands": ["Marine VHF", "PMR446"],
    "total_active_signals": 47
  }
}
```

### 4.3 AI Capabilities

**Situation Awareness:**
- "There are 12 aircraft in range. BEL471 is on final approach to runway 25L at BRU."
- "Two weather sensors active on 433 MHz. Your outdoor sensor reports 4°C, dropping from 6°C an hour ago."
- "PMR446 channel 1 has had 3 short transmissions — likely someone nearby using walkie-talkies."

**Pattern Learning:**
- Track signal presence over days/weeks
- Build a "normal" baseline for each frequency at each time of day
- Seasonal patterns (more aviation in summer, more heating IoT in winter)
- "The signal on 868.1 MHz appears every weekday at 07:00 — probably a smart home automation trigger."

**Anomaly Detection:**
- New signals not in the historical baseline
- Signals at unusual times or power levels
- Unusual protocol behavior (malformed packets, unexpected frequencies)
- "New continuous signal on 434.0 MHz since 14:00 — not matching any known device pattern."

**Active Control Decisions:**
- "Heavy aviation activity detected — switching Scanner to 118.6 MHz (BRU Tower) for ATC voice."
- "Burst on 868 MHz — parking Scanner on that frequency to capture full exchange."
- "It's quiet across all bands — running full spectrum sweep to update baseline."

**Cross-Signal Correlation:**
- "Signal A on 433 MHz and Signal B on 868 MHz always appear within 200ms of each other — likely the same IoT device using dual-band."
- "ADS-B shows aircraft on approach → ATC voice activity increases on 118.6 MHz — correlated."

### 4.4 API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/brain/status` | Current AI situation report |
| `GET` | `/api/brain/signals` | AI-annotated signal list |
| `GET` | `/api/brain/anomalies` | AI-detected anomalies |
| `GET` | `/api/brain/suggestions` | Recommended actions |
| `POST` | `/api/brain/command` | Natural language command ("tune to aviation") |
| `WebSocket` | `/ws/brain` | Real-time AI commentary stream |

### 4.5 Natural Language Interface

```
User: "What's happening right now?"
AI:   "It's a busy morning. 14 aircraft in range — 3 on approach to BRU,
       one heavy (cargo, likely DHL A330). Your weather sensor reads 4.2°C
       and dropping. I'm picking up LoRa traffic on 868 MHz, probably your
       neighbor's smart home. And there's a new signal on 169.4 MHz I haven't
       seen before — want me to investigate?"

User: "Yes, check that 169 signal."
AI:   "Tuning Scanner to 169.45 MHz... Got it. FSK modulation, 2400 baud,
       transmits a 50-byte burst every 60 seconds. Pattern matches a Fluvius
       smart electricity meter. Probably the one on your street — they roll
       these out in Belgium. Harmless utility telemetry."
```

### Estimated Complexity
- Data feed pipeline: **Medium** (aggregation from all subsystems)
- Situation awareness: **Low** (structured data → natural language)
- Pattern learning: **High** (time series analysis, baseline building)
- Anomaly detection: **Medium** (deviation from learned baseline)
- Active control: **Medium** (decision logic + SDR Manager commands)
- Natural language: **Low** (Claude handles this natively)

---

## Implementation Order

```
NOW                                                    FUTURE
 │                                                       │
 │  Phase 1          Phase 2          Phase 3    Phase 4 │
 │  Multi-SDR ──────► Spectrum ──────► Classify ──► Brain│
 │                    Intelligence     & Recognize       │
 │  ┌────────────┐   ┌────────────┐  ┌──────────┐ ┌───┐ │
 │  │ 2 HackRFs  │   │ FFT sweep  │  │ Mod type │ │AI │ │
 │  │ SDR Manager│   │ Peak detect│  │ Protocol │ │   │ │
 │  │ Aviation   │   │ Signal DB  │  │ Freq DB  │ │   │ │
 │  │ scanner    │   │ Waterfall  │  │ Auto-dec │ │   │ │
 │  └────────────┘   └────────────┘  └──────────┘ └───┘ │
 │  ~1 week           ~2 weeks        ~2 weeks   ~1 week│
```

Each phase is **independently useful** — you don't need Phase 4 to benefit from Phase 2's spectrum monitoring.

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
│   │   └── models.py              # Shared data models
│   ├── static/
│   │   ├── spectrum-dashboard.html # Phase 2: Waterfall UI
│   │   ├── brain-dashboard.html   # Phase 4: AI status UI
│   │   └── ...                    # Existing dashboards
│   └── apps/                      # Existing app modules
└── RADIO-BRAIN-ROADMAP.md         # This document
```

---

*Part of [Claude SDR Control](https://github.com/hydro13/sdr) by Robin Waslander*
