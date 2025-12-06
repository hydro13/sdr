# SDR Gateway - Phase 4 Design Document

**Phase**: 4 - Intelligence (Smart Scheduling)
**Created**: 2025-11-22
**Status**: Design Phase
**Hardware**: Single HackRF One (Phase 3 Multi-SDR skipped for now)

---

## 🎯 Design Goals

**Primary Goal**: Add intelligent scheduling and signal processing that optimizes single-SDR usage.

**Key Insight**: Phase 4 features work with ONE SDR! We don't need Phase 3 (Multi-SDR) to implement:
- Wideband capture (capture wide bandwidth, serve multiple clients from one capture)
- Spectrum analysis (FFT, signal detection, noise floor estimation)
- Smart scheduling (group nearby frequencies to reduce retuning)

**Philosophy**: "Door dit eerst te doen leer ik veel sneller" - Learn DSP deeply by implementing it!

---

## 📐 Architecture Overview

### Current State (Phase 2)

```
Client A (1090 MHz) ──┐
Client B (162 MHz)  ──┼─→ FrequencyScheduler ─→ HackRF Backend ─→ HackRF One
Client C (144 MHz)  ──┘        (Round-robin)       (Mutex)         (USB)
```

**Problem**: Each frequency change requires physical retuning (expensive!)

### Phase 4 Architecture

```
Client A (144.0 MHz) ──┐
Client B (162.0 MHz) ──┼─→ SmartScheduler ─→ WidebandCapture? ─→ HackRF Backend
                       │       ↓                    ↓
                       │   Nearby?              Capture
                       │   (< 20MHz)         144-164 MHz
                       │       │               (20 MHz)
                       │       ├─ YES ─→ DDC Filter A @ 144.0
                       │       │         DDC Filter B @ 162.0
                       │       │
                       └───────┴─ NO ──→ Dedicated retune (Phase 2 mode)

SpectrumAnalyzer ────────────────→ Auto-gain, signal detection, recommendations
```

**Key Features**:
1. **SmartScheduler** decides: Wideband mode or dedicated retune?
2. **WidebandCapture** captures wide bandwidth, filters per client
3. **SpectrumAnalyzer** analyzes captured spectrum for optimization

---

## 🧩 Component Design

### 1. WidebandCapture Class

**Purpose**: Capture wide frequency range (up to 20 MHz) and use Digital Down Conversion (DDC) to extract individual client channels.

**File**: `src/wideband_capture.py`

**Key Responsibilities**:
- Capture raw wideband IQ samples from HackRF
- Maintain per-client DDC (Digital Down Converter) filters
- Extract individual channels via software filtering
- Resample to client-requested sample rates

**Algorithm**:
```
1. HackRF captures center_freq ± 10 MHz (20 MHz total bandwidth)
2. For each client frequency within bandwidth:
   a. Calculate frequency offset from center
   b. Apply frequency shift (mix down to baseband)
   c. Low-pass filter to extract channel bandwidth
   d. Decimate/resample to client sample rate
   e. Return filtered IQ samples
```

**Example**:
```python
# Client A wants 144.0 MHz @ 2 MSPS
# Client B wants 162.0 MHz @ 2 MSPS
# Span: 18 MHz (fits in 20 MHz bandwidth!)

wideband = WidebandCapture(
    center_freq=153e6,     # Center at 153 MHz
    bandwidth=20e6,         # Capture 143-163 MHz
    sample_rate=20e6        # HackRF @ 20 MSPS
)

wideband.add_client('A', target_freq=144e6, channel_bw=2e6)
wideband.add_client('B', target_freq=162e6, channel_bw=2e6)

# Capture once
raw_samples = hackrf.read_samples(...)

# Process for both clients
client_samples = wideband.process_samples(raw_samples)
# → {'A': filtered_samples_144mhz, 'B': filtered_samples_162mhz}
```

**DSP Details**:
- **Frequency Shift**: Multiply by `exp(-2πj * freq_offset * t)` to shift to baseband
- **Low-pass Filter**: FIR filter with cutoff = channel_bandwidth / 2
- **Decimation**: Reduce sample rate by integer factor (e.g., 20 MSPS → 2 MSPS = 10x)
- **Libraries**: NumPy for DSP, SciPy for filter design (optional - can implement simple FIR)

**Performance Consideration**:
- CPU cost: DDC filtering is computationally intensive
- Trade-off: CPU cycles vs. fewer physical retunes (usually worth it!)
- **Optimization**: Use NumPy vectorization (fast on modern CPUs)

---

### 2. SmartScheduler Enhancement

**Purpose**: Enhance existing FrequencyScheduler to detect when wideband mode is beneficial.

**File**: `src/frequency_scheduler.py` (enhance existing)

**New Method**: `should_use_wideband() -> bool`

**Algorithm**:
```python
def should_use_wideband(self, client_ids: List[str]) -> Tuple[bool, float]:
    """
    Determine if wideband capture mode should be used

    Returns:
        (use_wideband, optimal_center_freq)
    """
    # Get all client frequencies
    frequencies = [self.client_configs[cid]['frequency'] for cid in client_ids]

    # Calculate span
    freq_min = min(frequencies)
    freq_max = max(frequencies)
    span = freq_max - freq_min

    # Wideband mode beneficial if:
    # 1. Multiple clients (2+)
    # 2. Frequencies within 20 MHz
    # 3. More than 1 unique frequency (otherwise no benefit)

    if len(set(frequencies)) > 1 and span <= 20e6:
        center_freq = (freq_min + freq_max) / 2
        return True, center_freq
    else:
        return False, None
```

**Integration with Gateway**:
- Gateway calls `should_use_wideband()` before scheduling
- If True: Use WidebandCapture
- If False: Use Phase 2 dedicated retune mode

---

### 3. SpectrumAnalyzer Class

**Purpose**: Analyze RF spectrum for signal detection, noise floor estimation, and optimization.

**File**: `src/spectrum_analyzer.py`

**Key Responsibilities**:
- Compute power spectrum (FFT)
- Detect signals above threshold
- Estimate noise floor (median power)
- Recommend optimal gain settings
- Identify quiet frequency bands

**Algorithm**:
```python
def compute_power_spectrum(iq_samples: np.ndarray) -> (freqs, power_db):
    # 1. Apply window (reduce spectral leakage)
    window = signal.windows.hann(len(iq_samples))
    windowed = iq_samples * window

    # 2. FFT
    spectrum = np.fft.fftshift(np.fft.fft(windowed, n=fft_size))

    # 3. Power in dB
    power = np.abs(spectrum) ** 2
    power_db = 10 * np.log10(power + 1e-10)  # Avoid log(0)

    # 4. Frequency axis
    freqs = np.fft.fftshift(np.fft.fftfreq(fft_size, d=1/sample_rate))

    return freqs, power_db

def detect_signals(power_db, threshold=-60):
    # Find peaks above threshold
    peaks, _ = signal.find_peaks(power_db, height=threshold)
    return [(idx, power_db[idx]) for idx in peaks]

def estimate_noise_floor(power_db):
    # Median power level (robust to outliers)
    return np.median(power_db)

def recommend_gain(power_db, target_power=-30):
    # Adjust gain to bring max signal to target
    max_power = np.max(power_db)
    gain_adjustment = target_power - max_power
    return int(np.clip(gain_adjustment, -20, 20))
```

**Use Cases**:
1. **Auto-gain adjustment**: Prevent clipping or underutilization
2. **Signal detection**: Find active transmissions in captured bandwidth
3. **Frequency recommendation**: Suggest quiet frequencies for new apps
4. **Monitoring**: Dashboard showing spectrum waterfall (future)

---

## 🔀 Integration with Gateway

### Gateway Service Changes

**File**: `src/gateway_service.py`

**New Initialization**:
```python
class SDRGateway:
    def __init__(self, ...):
        # Existing Phase 2 components
        self.client_manager = ClientManager()
        self.scheduler = FrequencyScheduler()
        self.hackrf_backend = HackRFBackend()
        self.hackrf_lock = asyncio.Lock()

        # Phase 4: Intelligence
        self.wideband_capture: Optional[WidebandCapture] = None
        self.spectrum_analyzer = SpectrumAnalyzer(fft_size=4096)
        self.smart_mode_enabled = True  # Enable smart scheduling
```

**Enhanced Request Handler**:
```python
async def handle_request_frequency(self, websocket, client_id, command):
    # ... existing validation ...

    # Phase 4: Check if wideband mode should be used
    if self.smart_mode_enabled and self.scheduler.get_client_count() > 1:
        use_wideband, center_freq = self.scheduler.should_use_wideband(
            list(self.scheduler.client_configs.keys())
        )

        if use_wideband:
            # Use wideband capture mode
            await self.handle_wideband_request(websocket, client_id, command, center_freq)
            return

    # Fallback: Phase 2 dedicated retune mode
    await self.handle_dedicated_request(websocket, client_id, command)
```

---

## 📊 Performance Expectations

### Wideband Mode Benefits

**Scenario**: 3 clients at 144 MHz, 162 MHz, 1090 MHz

**Phase 2 Behavior** (without wideband):
- Client A request → Retune to 144 MHz → Read samples → Send
- Client B request → Retune to 162 MHz → Read samples → Send
- Client C request → Retune to 1090 MHz → Read samples → Send
- **Total retunes**: 3 per round-robin cycle

**Phase 4 Behavior** (with wideband):
- Detect: 144 and 162 MHz are within 20 MHz → Wideband group!
- Wideband group:
  - Retune to 153 MHz (center)
  - Capture 143-163 MHz (20 MHz bandwidth)
  - DDC filter → Client A gets 144 MHz samples
  - DDC filter → Client B gets 162 MHz samples
- Client C:
  - Retune to 1090 MHz → Read samples → Send
- **Total retunes**: 2 per cycle (33% reduction!)

**Expected Improvements**:
- **Retune reduction**: 20-50% (depends on frequency distribution)
- **Latency**: Slightly higher (DDC processing overhead ~5-15ms)
- **CPU usage**: +10-20% (DDC filtering)
- **Overall**: Net benefit when retune cost > DDC cost (usually true!)

### Spectrum Analysis Benefits

- **Auto-gain**: Prevents clipping (signal too strong) or noise (too weak)
- **Signal detection**: Apps can query "what's active on this band?"
- **Frequency recommendation**: "Suggest a quiet frequency for my app"

---

## 🧪 Testing Strategy

### Test 1: Wideband Capture Validation

**Script**: `test_wideband.py`

**Scenario**: 2 clients at 144.0 MHz and 162.0 MHz

**Test Steps**:
1. Start gateway in smart mode
2. Connect Client A → Request 144.0 MHz @ 2 MSPS
3. Connect Client B → Request 162.0 MHz @ 2 MSPS
4. Verify both receive samples
5. Verify only 1 HackRF capture (wideband mode active)
6. Analyze samples:
   - Client A samples centered at 144 MHz
   - Client B samples centered at 162 MHz
   - Both have correct bandwidth (~2 MHz)

**Success Criteria**:
- Both clients receive IQ samples
- Samples are correctly filtered (frequency analysis shows correct center)
- No errors or crashes
- Latency acceptable (<100ms for both clients)

### Test 2: Frequency Grouping Optimization

**Script**: `test_frequency_grouping.py`

**Scenario**: 5 clients at various frequencies

**Frequencies**:
- Client 1: 144.0 MHz (APRS)
- Client 2: 162.0 MHz (AIS)
- Client 3: 433.92 MHz (ISM)
- Client 4: 1090 MHz (ADS-B)
- Client 5: 146.0 MHz (Ham 2m)

**Expected Grouping**:
- Group 1 (144-162 MHz): Clients 1, 2, 5 → Wideband @ 153 MHz
- Group 2 (433.92 MHz): Client 3 → Dedicated
- Group 3 (1090 MHz): Client 4 → Dedicated

**Verification**:
- Scheduler correctly identifies groups
- HackRF retunes = 3 (not 5)
- All clients receive correct samples

### Test 3: Spectrum Analysis

**Script**: `test_spectrum.py`

**Test Steps**:
1. Capture samples at 1090 MHz (ADS-B - known active frequency)
2. Run SpectrumAnalyzer.compute_power_spectrum()
3. Run SpectrumAnalyzer.detect_signals()
4. Run SpectrumAnalyzer.estimate_noise_floor()
5. Verify:
   - Power spectrum shape is reasonable
   - Signal detection finds ADS-B pulses (if aircraft present)
   - Noise floor is in expected range (-80 to -60 dBFS)

**Test Spectrum Data** (fallback if no live signals):
```python
# Generate test signal: tone at +2 MHz offset
t = np.arange(1000000) / 20e6  # 1M samples @ 20 MSPS
test_signal = np.exp(2j * np.pi * 2e6 * t) * 0.1  # Tone
test_signal += (np.random.randn(len(t)) + 1j * np.random.randn(len(t))) * 0.01  # Noise

# Run analyzer
freqs, power_db = spectrum_analyzer.compute_power_spectrum(test_signal)

# Should detect peak at +2 MHz offset
signals = spectrum_analyzer.detect_signals(power_db, threshold=-40)
assert len(signals) > 0  # Should find tone
```

### Test 4: Performance Measurement

**Script**: `test_performance.py`

**Comparison**: Phase 2 (dedicated retune) vs Phase 4 (wideband mode)

**Metrics to Measure**:
1. **Retune count**: Phase 2 vs Phase 4 (expect 20-50% reduction)
2. **Latency**: Phase 2 vs Phase 4 (expect +5-15ms for DDC)
3. **CPU usage**: Phase 2 vs Phase 4 (expect +10-20%)
4. **Throughput**: Samples/sec delivered to clients (should be similar)

**Test Duration**: 5 minutes per mode

**Output Format**:
```
Phase 2 (Dedicated Retune):
  Retunes: 450 (3 clients × 150 iterations)
  Latency: 85ms average
  CPU: 12% average
  Throughput: 6 MB/sec

Phase 4 (Wideband Mode):
  Retunes: 300 (2 groups × 150 iterations)
  Latency: 98ms average (+13ms)
  CPU: 18% average (+6%)
  Throughput: 6 MB/sec

Performance Improvement:
  Retune reduction: 33% ✅
  Latency penalty: +15% (acceptable)
  CPU penalty: +50% (acceptable trade-off)
  VERDICT: PASS - Fewer retunes worth the CPU cost!
```

---

## 🚧 Implementation Plan

### Step 1: Implement SpectrumAnalyzer (Easiest First!)

**Rationale**: Independent component, no integration complexity, useful for testing.

**Tasks**:
1. Create `src/spectrum_analyzer.py`
2. Implement FFT-based power spectrum calculation
3. Implement signal detection (peak finding)
4. Implement noise floor estimation (median)
5. Implement gain recommendation
6. Write unit tests (`test_spectrum.py`)

**Estimated Effort**: 20-30 minutes

### Step 2: Implement WidebandCapture

**Rationale**: Core Phase 4 feature, requires DSP knowledge.

**Tasks**:
1. Create `src/wideband_capture.py`
2. Implement WidebandCapture class
3. Implement DDC (Digital Down Conversion) per client:
   - Frequency shift (complex multiplication)
   - Low-pass filtering (FIR filter)
   - Decimation (downsample)
4. Add client management (add/remove clients)
5. Write tests (`test_wideband.py`)

**Estimated Effort**: 40-60 minutes

### Step 3: Enhance FrequencyScheduler

**Rationale**: Small enhancement to existing code.

**Tasks**:
1. Add `should_use_wideband()` method to `frequency_scheduler.py`
2. Add frequency grouping logic (already has `optimize_schedule()` - extend it!)
3. Write tests (`test_frequency_grouping.py`)

**Estimated Effort**: 15-20 minutes

### Step 4: Integrate with Gateway

**Rationale**: Bring it all together.

**Tasks**:
1. Update `gateway_service.py`:
   - Add WidebandCapture and SpectrumAnalyzer initialization
   - Add smart mode toggle
   - Enhance `handle_request_frequency()` with wideband decision logic
   - Create `handle_wideband_request()` method
2. Add WebSocket API for spectrum analysis (optional)
3. Update API documentation

**Estimated Effort**: 30-40 minutes

### Step 5: Testing & Validation

**Tasks**:
1. Run all test scripts (wideband, grouping, spectrum, performance)
2. Validate with live HackRF hardware
3. Measure performance improvements
4. Document test results

**Estimated Effort**: 30-40 minutes

### Step 6: Documentation

**Tasks**:
1. Update `README.md` - Phase 4 status and features
2. Update `TODO.md` - Mark Phase 4 complete
3. Create `PHASE4-COMPLETION.md` - Complete summary
4. Update `API_REFERENCE.md` if needed
5. Update `SESSION-PROMPT.md` with Phase 4 lessons

**Estimated Effort**: 20-30 minutes

**TOTAL ESTIMATED EFFORT**: 2.5-3.5 hours (human), likely ~45-90 minutes (Claude Code)

---

## ⚠️ Risks & Mitigations

### Risk 1: DDC Complexity

**Risk**: Digital Down Conversion is complex DSP - might not work correctly first try.

**Mitigation**:
- Start with simple test signal (generated tone)
- Validate each DSP step independently (shift → filter → decimate)
- Use SciPy for filter design (proven implementation)
- Test with known frequencies before live hardware

### Risk 2: CPU Performance

**Risk**: DDC filtering might be too slow (Python overhead).

**Mitigation**:
- Use NumPy vectorization (fast!)
- Profile with `cProfile` if needed
- If too slow: Implement decimation filters (more efficient than full filtering)
- Last resort: Use Cython or C extension (out of scope for Phase 4)

### Risk 3: HackRF Bandwidth Limitations

**Risk**: HackRF might not handle 20 MSPS reliably on all systems (USB bandwidth).

**Mitigation**:
- Start with lower bandwidth (10-15 MHz) if 20 MHz causes issues
- Test with different sample rates
- Monitor for dropped samples (USB errors)
- Document max reliable bandwidth for this hardware

### Risk 4: Filter Design

**Risk**: FIR filter design requires signal processing expertise.

**Mitigation**:
- Use SciPy `signal.firwin()` (simple and effective)
- Start with wide transition bands (easier to design)
- Test filter response before applying to real data
- Reference: GNU Radio filter design (proven approach)

---

## 🎓 Learning Outcomes

By implementing Phase 4, we will deeply understand:

1. **Digital Down Conversion** - How SDRs extract channels from wideband captures
2. **Filter Design** - FIR filters for channelization
3. **Spectrum Analysis** - FFT, power spectrum, signal detection
4. **Optimization Trade-offs** - CPU vs. retune cost
5. **DSP in Python** - NumPy/SciPy for real-time signal processing

**Robin's Philosophy**: "Door dit eerst te doen leer ik veel sneller" - This hands-on approach teaches DSP concepts faster than reading theory!

---

## 🔗 References

**DSP Resources**:
- [NumPy FFT Documentation](https://numpy.org/doc/stable/reference/routines.fft.html)
- [SciPy Signal Processing](https://docs.scipy.org/doc/scipy/reference/signal.html)
- [GNU Radio Filter Design](https://wiki.gnuradio.org/index.php/Filter_Design_Tool)

**HackRF Resources**:
- [pyhackrf2 Documentation](https://pypi.org/project/pyhackrf2/)
- [HackRF One Specifications](https://greatscottgadgets.com/hackrf/one/)

**Phase 1 & 2 Documentation** (this project):
- [SESSION-PROMPT.md](SESSION-PROMPT.md) - Phase 1 & 2 lessons
- [PHASE2-COMPLETION.md](PHASE2-COMPLETION.md) - Phase 2 completion notes
- [API_REFERENCE.md](docs/API_REFERENCE.md) - WebSocket API

---

**Document Status**: Design Complete
**Next Step**: Begin implementation (Step 1: SpectrumAnalyzer)
**Created**: 2025-11-22
**Author**: Claude Code + Robin (RetryR)

---

> "From basic SDR control to intelligent signal processing - learn DSP by doing!" 🧠📡
