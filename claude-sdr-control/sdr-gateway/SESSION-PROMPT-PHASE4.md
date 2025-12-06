# SDR Gateway - Phase 4 Session Prompt

**Target**: Phase 4 - Intelligence (Smart Scheduling)
**Prerequisites**: ✅ Phase 1 COMPLETE, ✅ Phase 2 COMPLETE, ⚠️ Phase 3 REQUIRED
**Created**: 2025-11-22
**For**: Claude Code (next session)

---

## 🚨 CRITICAL: Read This First!

**STOP! Before starting Phase 4, verify Phase 3 is COMPLETE!**

Phase 4 **requires** Phase 3 (Multi-SDR) to be complete. If Phase 3 is not done:
1. **DO NOT START PHASE 4**
2. Either complete Phase 3 first, or ask the user for clarification
3. Phase 4 optimizations depend on multi-SDR infrastructure

**If Phase 3 IS complete, proceed with this prompt.**

---

## 📋 Project Context

### What Is This Project?

The **SDR Gateway Service** is a WebSocket-based abstraction layer for Software Defined Radio (SDR) hardware. It enables multiple applications to share SDR resources intelligently.

**Core Philosophy**:
- **Learn by Doing** - Understand DSR deeply by implementing it from scratch
- **Production Ready** - Not a prototype, build it right the first time
- **AI-First** - Design for Claude Code to understand and improve
- **Hardware Agnostic** - Apps don't know about specific SDR hardware

### Architecture Overview

```
┌────────────────────────────────────────────────────────┐
│                  APPLICATION LAYER                     │
├────────────────────────────────────────────────────────┤
│  ADS-B    │   AIS     │   APRS    │   Custom Apps     │
│ (1090 MHz)│ (162 MHz) │ (144 MHz) │   (Any freq)      │
└─────┬─────────┬───────────┬─────────────┬─────────────┘
      │         │           │             │
      └─────────┴───────────┴─────────────┘
                     ↓
            WebSocket (ws://localhost:5053)
                     ↓
┌────────────────────────────────────────────────────────┐
│                SDR GATEWAY SERVICE                     │
│  Phase 1: Single HackRF control          ✅ COMPLETE   │
│  Phase 2: Multi-client time-slicing      ✅ COMPLETE   │
│  Phase 3: Multi-SDR resource pool        ⚠️ REQUIRED   │
│  Phase 4: Smart scheduling               ← YOU ARE HERE │
└────────────────────────────────────────────────────────┘
         ↓                    ↓
    USB (HackRF #1)      USB (HackRF #2)
         ↓                    ↓
    [HackRF One]         [HackRF One]
```

---

## ✅ What Has Been Completed

### Phase 1: MVP (Single HackRF) - COMPLETE (2025-11-22)

**Achievement**: Complete WebSocket SDR Gateway in 15 minutes!

**Files Created**:
- `src/hackrf_backend.py` (427 lines) - HackRF hardware abstraction
- `src/gateway_service.py` (336 lines → 412 lines in Phase 2) - WebSocket gateway
- `examples/simple_client.py` (230 lines) - Example client
- `test_live.py` - Quick validation script
- `docs/API_REFERENCE.md` (378 lines) - Complete API documentation

**Key Features**:
- WebSocket server on port 5053
- Single HackRF connection via pyhackrf2
- Frequency tuning (1 MHz - 6 GHz)
- IQ sample streaming (binary WebSocket, up to 20 MB frames)
- Graceful degradation if no HackRF hardware

**Test Results**:
- Hardware: HackRF One (Serial: 718063dc2a54c7a7)
- 16 MB / 8M IQ samples @ 2 MSPS
- Latency: <100ms
- 10-minute stability test: 300+ requests, 100% success rate, 0 crashes

### Phase 2: Multi-Client (Time Slicing) - COMPLETE (2025-11-22)

**Achievement**: Multi-client support with mutex protection!

**Files Created**:
- `src/client_manager.py` (265 lines) - Client lifecycle tracking
- `src/frequency_scheduler.py` (385 lines) - Round-robin queue management
- `test_multi_client.py` (229 lines) - Multi-client validation
- `PHASE2-COMPLETION.md` - Phase 2 documentation

**Files Modified**:
- `src/gateway_service.py` - Updated to v2.0.0 with Phase 2 integration

**Key Features**:
- Multi-client support (tested with 3 concurrent clients)
- ClientManager - UUID-based client tracking, statistics
- FrequencyScheduler - Round-robin queue, priority support
- **asyncio.Lock() mutex protection** - CRITICAL for HackRF thread-safety
- Per-client tracking (requests, samples, bytes)

**Test Results**:
- 3 concurrent clients @ different frequencies (1090 MHz, 162 MHz, 144.8 MHz)
- 12 requests, 96M samples, 183 MB
- **0 errors, 0 crashes, 100% success rate**

**Critical Discovery**:
- **HackRF is NOT thread-safe** - Concurrent access causes memory violations
- **Solution**: `asyncio.Lock()` serializes all HackRF operations
- **MUST ALWAYS** wrap HackRF calls in `async with self.hackrf_lock:`

### Phase 3: Multi-SDR (Resource Pool) - ⚠️ VERIFY STATUS

**Expected Features** (check if implemented):
- Auto-discovery of multiple HackRFs
- SDRPool class - Device registry and management
- Load balancing across devices
- Dedicated SDR per app (when available)
- Failover on device disconnect

**Files Expected**:
- `src/sdr_pool.py` - SDR pool management
- `test_multi_sdr.py` - Multi-SDR testing
- `PHASE3-COMPLETION.md` - Phase 3 documentation

**⚠️ ACTION REQUIRED**:
1. Read `README.md` and `TODO.md` to verify Phase 3 status
2. If Phase 3 shows "COMPLETE", proceed with Phase 4
3. If Phase 3 shows "NOT STARTED" or "IN PROGRESS", **STOP** and ask user

---

## 🎯 Phase 4: Intelligence (Smart Scheduling)

### Goal

Optimize performance with smart algorithms that reduce SDR retuning, improve bandwidth utilization, and enable advanced DSP features.

### Core Features to Implement

#### 1. Wideband Capture

**Concept**: Capture a wide frequency range (up to 20 MHz) and use software filtering to serve multiple clients from a single SDR capture.

**Example**:
- Client 1 wants 144.0 MHz (APRS)
- Client 2 wants 162.0 MHz (AIS)
- **Smart approach**: Capture 144-164 MHz (20 MHz bandwidth) on one SDR
- Use Digital Down Conversion (DDC) to extract each frequency

**Benefits**:
- Reduced SDR usage (1 SDR instead of 2)
- Lower power consumption
- Faster switching (no physical retuning)

**Implementation**:
- `src/wideband_capture.py` - WidebandCapture class
  - Software DDC (Digital Down Conversion)
  - Per-client filtering
  - Resampling to client-requested sample rate

#### 2. Smart Frequency Planning

**Concept**: Group nearby frequencies to minimize SDR retuning.

**Algorithm**:
1. Analyze all client frequency requests
2. Group frequencies within 20 MHz of each other
3. Assign SDRs to frequency groups
4. Use wideband capture within groups
5. Use separate SDRs for distant frequencies

**Example**:
```
Clients:
- A: 144.0 MHz (APRS)
- B: 162.0 MHz (AIS)
- C: 1090 MHz (ADS-B)
- D: 433.92 MHz (ISM)

Smart Grouping:
- Group 1 (144-162 MHz): SDR #1 → wideband capture for A + B
- Group 2 (433.92 MHz): SDR #2 → dedicated for D
- Group 3 (1090 MHz): SDR #3 → dedicated for C
```

**Implementation**:
- Enhance `src/frequency_scheduler.py`
  - Add frequency grouping algorithm
  - Add wideband vs. dedicated mode decision logic
  - Add SDR assignment optimization

#### 3. Spectrum Analysis Integration

**Concept**: Analyze captured spectrum to detect signals, measure noise floor, and suggest optimal frequencies.

**Features**:
- Power spectrum calculation (FFT)
- Signal detection (threshold-based)
- Noise floor estimation
- Auto-gain adjustment based on signal strength
- Frequency recommendation (find quiet channels)

**Implementation**:
- `src/spectrum_analyzer.py` - SpectrumAnalyzer class
  - FFT-based power spectrum
  - Peak detection
  - Noise floor calculation
  - Integration with gateway for auto-tuning

---

## 🧠 Critical Lessons from Phase 1 & 2

### Lesson 1: HackRF Thread-Safety (CRITICAL!)

**Discovery**: HackRF library (pyhackrf2) is NOT thread-safe.

**Symptom**: Concurrent `set_frequency()` or `read_samples()` calls cause:
```
exception: access violation reading 0x000001BC6A013040
```

**Solution**: ALWAYS use mutex protection:
```python
# In __init__
self.hackrf_lock = asyncio.Lock()

# Around ALL HackRF operations
async with self.hackrf_lock:
    await self.hackrf_backend.set_frequency(frequency)
    await self.hackrf_backend.set_sample_rate(sample_rate)
    await self.hackrf_backend.set_gains(lna_gain, vga_gain)
    samples = await self.hackrf_backend.read_samples(num_samples)
```

**⚠️ CRITICAL**: Even with multi-SDR (Phase 3), EACH SDR needs its own lock!

### Lesson 2: pyhackrf2 API Quirks

**Property-based API**:
```python
# Use setattr() in async code
setattr(device, 'center_freq', frequency)
setattr(device, 'sample_rate', rate)

# NOT method calls
device.set_center_freq(frequency)  # WRONG!
```

**Method name differences**:
- `get_serial_no()` NOT `get_serial_number()`

**read_samples() is self-contained**:
```python
# Correct
samples = device.read_samples(1000000)

# Wrong (causes "device busy" error)
device.start_rx()
samples = device.read_samples(1000000)
device.stop_rx()
```

### Lesson 3: WebSocket Frame Sizing

**Issue**: Default 1 MB limit too small for IQ samples.

**Solution**: ALWAYS specify `max_size=20*1024*1024`:
```python
# Server
async with websockets.serve(handler, host, port, max_size=20*1024*1024):

# Client
async with websockets.connect(uri, max_size=20*1024*1024) as ws:
```

**Why 20 MB?**
- 2 MSPS * 0.5 sec * 2 bytes (I+Q) * 8 bit = 16 MB
- 20 MB provides headroom

### Lesson 4: Windows Console Encoding

**Issue**: Emoji characters cause `UnicodeEncodeError`.

**Solution**: Use ASCII-only output:
- ✅ → `[OK]`
- ❌ → `[ERROR]`
- 📊 → `[STATS]`

### Lesson 5: Development Speed

**Claude Code Reality**:
- Human estimate: 4-6 hours
- Actual time: 15 minutes
- **Speed factor: 16-24x faster**

**Lesson**: Trust your speed. Design carefully, execute quickly.

### Lesson 6: Documentation is Critical

**Phase 1 & 2 Success Factor**: Comprehensive documentation enabled smooth continuation sessions.

**Documentation Requirements** (YOU MUST UPDATE):
1. `README.md` - Phase 4 status, features, test results
2. `TODO.md` - Phase 4 completion, tasks marked done
3. `SESSION-PROMPT.md` - Phase 4 completion notes (or create PHASE4-COMPLETION.md)
4. `PHASE4-COMPLETION.md` - Detailed Phase 4 summary (recommended)
5. API documentation if new endpoints added

**Format**: Follow existing documentation style (see Phase 1 & 2 examples).

### Lesson 7: Test Before Declaring Complete

**Phase 1 & 2 Standard**:
- End-to-end testing with live hardware
- Multi-client testing (Phase 2)
- Stability testing (10+ minutes)
- Documentation of ALL test results

**Phase 4 Requirements**:
- Test wideband capture with 2+ clients
- Test frequency grouping algorithm
- Test spectrum analysis
- Document performance improvements (retune reduction, etc.)

---

## 📝 Implementation Plan

### Step 1: Verify Phase 3 Status

**Before coding anything**:

```python
# Read README.md
readme = read("README.md")
# Check for "Phase 3 COMPLETE"

# Read TODO.md
todo = read("TODO.md")
# Verify Phase 3 section shows 100% completion

# If NOT complete:
print("❌ Phase 3 is not complete! Cannot start Phase 4.")
print("Please complete Phase 3 first, or ask user for clarification.")
exit()
```

### Step 2: Design Phase 4 Architecture

**Create design document first**:
- `PHASE4-DESIGN.md` - Detailed architecture
  - Wideband capture algorithm
  - Frequency grouping logic
  - Spectrum analyzer design
  - Integration points with Phase 3 SDRPool

**Get user approval before coding** (if major architectural changes).

### Step 3: Implement WidebandCapture

**File**: `src/wideband_capture.py`

**Key Components**:
```python
class WidebandCapture:
    """
    Captures wide frequency range and filters for individual clients
    """

    def __init__(self, center_freq: float, bandwidth: float, sample_rate: float):
        """
        Args:
            center_freq: Center frequency (Hz)
            bandwidth: Total bandwidth to capture (Hz, max 20 MHz)
            sample_rate: SDR sample rate (Hz, typically 20 MSPS)
        """
        self.center_freq = center_freq
        self.bandwidth = bandwidth
        self.sample_rate = sample_rate

        # Per-client filters
        self.client_filters: Dict[str, ChannelFilter] = {}

    def add_client(self, client_id: str, target_freq: float,
                   channel_bandwidth: float) -> bool:
        """
        Add a client to receive filtered samples

        Returns:
            True if client frequency is within wideband capture range
        """
        # Check if target_freq is within bandwidth
        freq_offset = abs(target_freq - self.center_freq)
        if freq_offset > self.bandwidth / 2:
            return False

        # Create Digital Down Converter for this client
        ddc = DigitalDownConverter(
            center_freq=self.center_freq,
            target_freq=target_freq,
            sample_rate=self.sample_rate,
            channel_bandwidth=channel_bandwidth
        )

        self.client_filters[client_id] = ddc
        return True

    async def process_samples(self, raw_samples: bytes) -> Dict[str, bytes]:
        """
        Process raw wideband samples and extract per-client channels

        Returns:
            Dict of client_id -> filtered samples
        """
        # Parse IQ samples
        iq = self.parse_iq(raw_samples)

        # Process each client filter
        client_samples = {}
        for client_id, ddc in self.client_filters.items():
            filtered = await ddc.filter(iq)
            client_samples[client_id] = filtered.tobytes()

        return client_samples
```

**Dependencies**:
- NumPy for DSP operations
- SciPy for filter design (optional, can implement simple FIR filters)

### Step 4: Implement Smart Frequency Grouping

**File**: Enhance `src/frequency_scheduler.py`

**Add Methods**:
```python
class FrequencyScheduler:
    # Existing code...

    def optimize_frequency_groups(self, max_bandwidth: float = 20e6) -> List[FrequencyGroup]:
        """
        Group client frequencies for wideband capture

        Args:
            max_bandwidth: Maximum wideband capture bandwidth (Hz)

        Returns:
            List of frequency groups with client assignments
        """
        # Sort clients by frequency
        clients_by_freq = sorted(
            self.client_configs.items(),
            key=lambda x: x[1]['frequency']
        )

        groups = []
        current_group = None

        for client_id, config in clients_by_freq:
            freq = config['frequency']

            if current_group is None:
                # Start new group
                current_group = FrequencyGroup(center=freq)
                current_group.add_client(client_id, config)
            elif current_group.can_add(freq, max_bandwidth):
                # Add to existing group
                current_group.add_client(client_id, config)
            else:
                # Group full, start new one
                groups.append(current_group)
                current_group = FrequencyGroup(center=freq)
                current_group.add_client(client_id, config)

        if current_group:
            groups.append(current_group)

        return groups

    def assign_sdrs_to_groups(self, groups: List[FrequencyGroup],
                               available_sdrs: List[str]) -> Dict[str, str]:
        """
        Assign SDRs to frequency groups

        Returns:
            Dict of group_id -> sdr_id
        """
        # Implement load balancing logic
        # Priority: Dedicated SDR per group if available
        # Fallback: Time-slice groups on available SDRs
```

### Step 5: Implement Spectrum Analyzer

**File**: `src/spectrum_analyzer.py`

**Key Components**:
```python
import numpy as np
from scipy import signal

class SpectrumAnalyzer:
    """
    Analyzes RF spectrum for signal detection and optimization
    """

    def __init__(self, fft_size: int = 4096):
        self.fft_size = fft_size

    def compute_power_spectrum(self, iq_samples: np.ndarray) -> tuple:
        """
        Compute power spectrum from IQ samples

        Returns:
            (frequencies, power_db)
        """
        # Windowing (reduce spectral leakage)
        window = signal.windows.hann(len(iq_samples))
        windowed = iq_samples * window

        # FFT
        spectrum = np.fft.fftshift(np.fft.fft(windowed, n=self.fft_size))

        # Power in dB
        power = np.abs(spectrum) ** 2
        power_db = 10 * np.log10(power + 1e-10)

        # Frequency axis
        freqs = np.fft.fftshift(np.fft.fftfreq(self.fft_size))

        return freqs, power_db

    def detect_signals(self, power_db: np.ndarray,
                       threshold_db: float = -60) -> List[tuple]:
        """
        Detect signals above threshold

        Returns:
            List of (freq_index, power_db) for detected signals
        """
        # Find peaks above threshold
        peaks, _ = signal.find_peaks(power_db, height=threshold_db)

        signals = [(idx, power_db[idx]) for idx in peaks]
        return signals

    def estimate_noise_floor(self, power_db: np.ndarray) -> float:
        """
        Estimate noise floor (median power level)

        Returns:
            Noise floor in dB
        """
        return np.median(power_db)

    def recommend_gain(self, power_db: np.ndarray,
                       target_power: float = -30) -> int:
        """
        Recommend optimal gain setting

        Returns:
            Recommended LNA gain adjustment (+/- dB)
        """
        max_power = np.max(power_db)
        gain_adjustment = target_power - max_power

        # Clip to reasonable range
        return int(np.clip(gain_adjustment, -20, 20))
```

### Step 6: Integration with Gateway

**File**: Update `src/gateway_service.py`

**Add Phase 4 Components**:
```python
from wideband_capture import WidebandCapture
from spectrum_analyzer import SpectrumAnalyzer

class SDRGateway:
    def __init__(self, ...):
        # Existing Phase 1-3 code...

        # Phase 4: Intelligence
        self.wideband_captures: Dict[str, WidebandCapture] = {}
        self.spectrum_analyzer = SpectrumAnalyzer()

        # Phase 4: Smart scheduling mode
        self.smart_mode_enabled = True  # Default: use smart scheduling
```

**Add Wideband Mode Logic**:
```python
async def handle_request_frequency(self, websocket, client_id, command: Dict):
    # Existing validation...

    # Phase 4: Check if wideband capture can serve this client
    if self.smart_mode_enabled:
        wideband = self.find_compatible_wideband(frequency)
        if wideband:
            # Add client to existing wideband capture
            wideband.add_client(client_id, frequency, sample_rate)
            logger.info(f"✅ Client {client_id} added to wideband capture")
            return

    # Fallback: Dedicated SDR mode (Phase 3 logic)
    # ...
```

### Step 7: Testing

**Create**: `test_wideband.py`

**Test Cases**:
1. **Wideband Capture Test**:
   - 2 clients at 144.0 MHz and 162.0 MHz
   - Verify both receive correct samples
   - Verify only 1 SDR is used (check SDRPool)

2. **Frequency Grouping Test**:
   - 5 clients at various frequencies
   - Verify optimal grouping (minimize SDR count)
   - Verify group assignments are correct

3. **Spectrum Analysis Test**:
   - Capture samples from HackRF
   - Run spectrum analyzer
   - Verify signal detection works
   - Verify noise floor estimation is reasonable

4. **Performance Test**:
   - Compare retune count with/without smart scheduling
   - Measure latency impact of wideband processing
   - Verify CPU usage is acceptable

**Create**: `test_spectrum.py` for spectrum analyzer validation

### Step 8: Documentation Updates

**CRITICAL**: You MUST update ALL documentation before declaring Phase 4 complete!

**Files to Update**:

1. **README.md**:
   - Status: Phase 4 COMPLETE
   - Add Phase 4 features to feature list
   - Add Phase 4 test results
   - Update "Next Steps" section

2. **TODO.md**:
   - Phase 4 section: Mark all tasks `[x]` done
   - Update "Progress Tracking" section
   - Update "Next Actions" section
   - Add Phase 4 completion summary

3. **SESSION-PROMPT.md** OR **PHASE4-COMPLETION.md**:
   - Document what was built (file list, line counts)
   - Document test results
   - Document lessons learned
   - Document any issues encountered
   - Provide clear handoff for Phase 5

4. **API_REFERENCE.md** (if API changes):
   - Document any new WebSocket commands
   - Document wideband mode parameters
   - Document spectrum analysis endpoints (if exposed)

5. **ARCHITECTURE.md** (if exists, or create):
   - Document Phase 4 architecture
   - Wideband capture flow
   - Frequency grouping algorithm
   - Spectrum analyzer integration

### Step 9: Git Commit

**Only after**:
- ✅ All features implemented
- ✅ All tests passing
- ✅ All documentation updated

**Commit Message Format** (follow Phase 2 example):
```
SDR Gateway PHASE 4 COMPLETE: Smart Scheduling & Wideband Capture

Implemented Phase 4 (Intelligence - Smart Scheduling) with wideband
capture, frequency grouping, and spectrum analysis.

6 Files Created:
- src/wideband_capture.py (XXX lines) - Wideband DDC and filtering
- src/spectrum_analyzer.py (XXX lines) - FFT-based spectrum analysis
- test_wideband.py (XXX lines) - Wideband capture testing
- test_spectrum.py (XXX lines) - Spectrum analyzer validation
- PHASE4-DESIGN.md - Architecture design document
- PHASE4-COMPLETION.md - Phase 4 completion summary

2 Files Modified:
- src/frequency_scheduler.py - Added frequency grouping algorithm
- src/gateway_service.py - Phase 4 integration, wideband mode

Key Features:
✅ Wideband capture (up to 20 MHz bandwidth)
✅ Digital Down Conversion per client
✅ Smart frequency grouping (minimize SDR retuning)
✅ Spectrum analysis (FFT, signal detection, noise floor)
✅ Auto-gain recommendation
✅ Performance optimization (X% reduction in SDR retunes)

Test Results:
- Wideband mode: 2 clients on 1 SDR (144 + 162 MHz)
- Frequency grouping: 5 clients → 3 optimal groups
- Spectrum analysis: Signal detection working correctly
- Performance: XX% fewer retunes vs. Phase 3 baseline

Documentation Updated:
- README.md - Phase 4 status
- TODO.md - Phase 4 completion
- PHASE4-COMPLETION.md - Complete Phase 4 summary

🤖 Generated with Claude Code

Co-Authored-By: Claude <noreply@anthropic.com>
```

---

## 🎯 Success Criteria

**Phase 4 is ONLY complete when ALL of these are met**:

### Technical Success
- ✅ WidebandCapture class implemented and tested
- ✅ Frequency grouping algorithm working correctly
- ✅ Spectrum analyzer functioning (FFT, detection, noise floor)
- ✅ Integration with Phase 3 SDRPool
- ✅ Wideband mode reduces SDR count (measured)
- ✅ Performance improvement documented (% retune reduction)

### Testing Success
- ✅ Wideband capture test: 2+ clients on 1 SDR, 100% success
- ✅ Frequency grouping test: Optimal grouping verified
- ✅ Spectrum analysis test: Signal detection working
- ✅ Performance test: Measured improvement vs. Phase 3
- ✅ Live hardware testing (if available)
- ✅ No regressions in Phase 1-3 functionality

### Documentation Success
- ✅ README.md updated with Phase 4 status and results
- ✅ TODO.md Phase 4 section marked complete
- ✅ PHASE4-COMPLETION.md created (or SESSION-PROMPT.md updated)
- ✅ API_REFERENCE.md updated (if API changed)
- ✅ Test results documented with numbers
- ✅ Lessons learned documented

### Code Quality
- ✅ Docstrings on all new classes and methods
- ✅ Type hints where appropriate
- ✅ Error handling for all failure modes
- ✅ Logging for debugging
- ✅ No TODO comments left in code
- ✅ Follows existing code style (Phase 1-2 pattern)

---

## ⚠️ Common Pitfalls to Avoid

### Pitfall 1: Forgetting HackRF Mutex

**WRONG**:
```python
# Direct HackRF access (will cause crashes with multiple clients!)
await self.hackrf_backend.set_frequency(frequency)
```

**CORRECT**:
```python
# ALWAYS use mutex
async with self.hackrf_lock:
    await self.hackrf_backend.set_frequency(frequency)
```

### Pitfall 2: Assuming Phase 3 Exists

**Before using SDRPool**:
```python
# Check if Phase 3 infrastructure exists
if not hasattr(self, 'sdr_pool'):
    logger.error("Phase 3 SDRPool not found! Cannot start Phase 4.")
    return
```

### Pitfall 3: Over-Engineering

**Don't**:
- Build a full-featured spectrum waterfall display (out of scope)
- Implement machine learning (Phase 4 is "smart", not "AI")
- Add GPU acceleration (nice to have, not required)

**Do**:
- Focus on core features: wideband capture, frequency grouping, basic spectrum analysis
- Keep it simple and well-tested
- Document future enhancements in TODO.md

### Pitfall 4: Incomplete Documentation

**Phase 1 & 2 set a HIGH bar**. Your documentation must be equally thorough:
- Test results with NUMBERS (not "it works")
- Clear explanation of algorithms
- Lessons learned for next session
- Complete file list with line counts

### Pitfall 5: Not Testing Performance

**Phase 4 is about OPTIMIZATION**. You MUST measure:
- SDR retune count (before/after)
- Latency impact of wideband processing
- CPU usage (if significantly higher)
- Memory usage (wideband buffers)

**Include measurements in documentation**:
```
Performance Improvements (Phase 4 vs Phase 3):
- SDR retunes: 45% reduction (120 → 66 retunes in 10-minute test)
- Latency: +12ms average (wideband processing overhead)
- CPU: +8% usage (acceptable trade-off)
- Memory: +85 MB (wideband buffers for 3 groups)
```

---

## 📚 Required Reading Before Starting

**Read these files in this order**:

1. `README.md` - Project overview, Phase 3 status
2. `TODO.md` - Phase 4 requirements, Phase 3 completion status
3. `src/gateway_service.py` - Current gateway implementation
4. `src/frequency_scheduler.py` - Current scheduler (you'll enhance this)
5. `src/sdr_pool.py` - Phase 3 SDR pool (if exists)
6. `docs/API_REFERENCE.md` - Current API (may need updates)

**DO NOT START CODING until you've read and understood all files above.**

---

## 🚀 Getting Started Checklist

**Complete this checklist before writing any code**:

- [ ] Read this SESSION-PROMPT-PHASE4.md completely
- [ ] Read README.md and verify Phase 3 is COMPLETE
- [ ] Read TODO.md Phase 4 section
- [ ] Read existing source files (gateway, scheduler, pool)
- [ ] Understand HackRF mutex pattern (asyncio.Lock)
- [ ] Understand current architecture (Phase 1-3)
- [ ] Create PHASE4-DESIGN.md with architecture plan
- [ ] Get user approval on design (if major changes)
- [ ] Begin implementation with WidebandCapture class

**Only proceed when ALL boxes are checked!**

---

## 📞 Questions to Ask If Stuck

**If anything is unclear, ASK THE USER**:

- "Phase 3 status is unclear - is it complete?"
- "Should I implement full spectrum analyzer or basic version?"
- "Do you want GPU acceleration or CPU-only?"
- "Should wideband mode be default or opt-in?"
- "How many concurrent wideband captures should be supported?"

**Better to ask than to guess wrong!**

---

## 🎓 Final Notes

### Remember Robin's Philosophy

**"Samen Beter" (Better Together)** - You're not just executing tasks, you're learning and building together.

**"Door dit eerst te doen leer ik veel sneller"** - By doing this first (HackRF direct control), we learn faster than using PortaPack black boxes.

### Your Mission

**Primary**: Implement Phase 4 smart scheduling that measurably improves performance.

**Secondary**: Document thoroughly so the next session (Phase 5) can succeed.

**Tertiary**: Learn deeply - understand WHY wideband capture works, not just HOW to implement it.

### Success Metrics

**You succeed when**:
1. All Phase 4 features work correctly
2. Performance improvement is measured and documented
3. All tests pass
4. All documentation is updated
5. Git commit is pushed
6. You can explain the architecture to Robin

---

**Version**: 1.0
**Created**: 2025-11-22
**Last Updated**: 2025-11-22
**For**: Claude Code Session (Phase 4)
**Prerequisites**: Phase 1 ✅, Phase 2 ✅, Phase 3 ⚠️ (VERIFY!)

---

> "You are not here to just make it work - you are here to UNDERSTAND it!" 🧠🚀
>
> **Phase 1 Lesson**: 15 minutes actual vs 4-6 hours estimated - Trust your speed!
> **Phase 2 Lesson**: HackRF is NOT thread-safe - Always use asyncio.Lock()!
> **Phase 4 Mission**: Make it SMART - Measure the improvement!
