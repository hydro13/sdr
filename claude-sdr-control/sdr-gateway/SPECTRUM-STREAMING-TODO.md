# Gateway Spectrum Analyzer - Live Streaming Implementation TODO

**Status**: Currently uses single captures (1 hit per 2 seconds), needs to become live streaming like Looking Glass

**Priority**: HIGH - Required for antenna tuning (cannot tune with 1 hit per 2-10 seconds)

## Current Architecture (PROBLEMATIC)

**Web Server** (`sdr_web_server.py`):
- Frontend polls `/api/v1/gateway/spectrum` every 2 seconds
- Each request triggers a NEW single capture on Gateway
- Result: HackRF LED flashes 1x per request (not continuous)

**Gateway Service** (`gateway_service.py`):
- `handle_get_spectrum()` does single capture via `capture_spectrum_sample()`
- Calls `read_samples()` once and stops
- Result: NO continuous stream

**Problem**: User sees only 1 "hit" on HackRF antenna per capture. Cannot tune antenna effectively.

---

## Target Architecture (WORKING - Like Looking Glass)

**Looking Glass** already has working live streaming:

1. **Streaming Mode** (`handle_start_stream()` in `gateway_service.py` line 598):
   - Starts continuous HackRF capture loop
   - HackRF LED blinks continuously (EXACTLY what we need!)
   - Multiple clients can subscribe to same stream

2. **Stream Task** (`streaming_task` background loop):
   - Continuously reads HackRF samples
   - Broadcasts to all subscribers via WebSocket
   - Result: Real-time continuous data flow

3. **Frequency Change** (`handle_change_frequency()` line 726):
   - Can change frequency WHILE streaming (no stop/restart needed)
   - Updates `streaming_frequency` variable
   - HackRF re-tunes without interrupting stream

---

## Implementation Plan

### Phase 1: Copy Looking Glass Streaming Architecture

**File**: `sdr-gateway/src/gateway_service.py`

**Add to Spectrum Analyzer**:
1. Reuse `handle_start_stream()` for spectrum visualization
2. Reuse `streaming_task` background loop
3. Modify to compute spectrum analysis in real-time
4. Broadcast spectrum data instead of raw IQ samples

**Key Variables** (already exist):
```python
self.streaming_active = False  # Line 102
self.streaming_frequency = 100e6  # Line 98
self.streaming_subscribers = []  # Line 103
self.streaming_task: Optional[asyncio.Task] = None  # Line 104
```

### Phase 2: Frontend Changes

**File**: `static/unified-dashboard.js`

**Change from HTTP polling to WebSocket streaming**:

**Current (REMOVE)**:
```javascript
// Lines 1981-1983
spectrumUpdateInterval = setInterval(fetchGatewaySpectrumData, 2000);
```

**New (ADD)**:
```javascript
// Create WebSocket connection to Gateway
const gatewayWS = new WebSocket('ws://localhost:5053');

// Send start_stream command with spectrum analysis mode
gatewayWS.send(JSON.stringify({
    action: 'start_stream',
    frequency: selectedFreqMHz * 1e6,
    mode: 'spectrum_analysis'  // New parameter
}));

// Receive continuous spectrum updates
gatewayWS.onmessage = (event) => {
    const data = JSON.parse(event.data);
    if (data.type === 'spectrum_data') {
        updateSpectrumVisualization(data);
    }
};
```

### Phase 3: Frequency Change Support

**Once streaming is implemented**, frequency changes become TRIVIAL:

```javascript
// Frontend: Change frequency dropdown
document.getElementById('spectrum-freq-select').addEventListener('change', (e) => {
    const newFreqMHz = parseFloat(e.target.value);
    gatewayWS.send(JSON.stringify({
        action: 'change_frequency',
        frequency: newFreqMHz * 1e6
    }));
    // Stream continues, HackRF re-tunes, no interruption!
});
```

**Gateway**: Already implemented in `handle_change_frequency()` - NO CHANGES NEEDED!

---

## What's Already Done ✅

1. **Database-backed frequency presets** (`SpectrumPreset` model)
   - 6 default presets (FM Radio, APRS, ADS-B, LoRa, ISM bands)
   - API endpoints: `/api/v1/spectrum/presets` (GET/POST/init)
   - Frontend loads presets from database

2. **Start/Stop buttons** (UI controls)
   - Green "▶️ Start" button
   - Red "⏹️ Stop" button
   - Status indicator (⏸️ Stopped / ▶️ Running)

3. **Frequency parameter plumbing** (partial)
   - Frontend sends `frequency_mhz` parameter
   - Web server receives and forwards to Gateway
   - Gateway `capture_spectrum_sample()` accepts `frequency_hz` parameter
   - **BUT**: Only works for single captures, not streaming!

---

## What's NOT Working ❌

1. **No live streaming** - Only single captures every 2 seconds
2. **Frequency changes don't work** - Because no streaming mode active
3. **Cannot tune antenna** - Need continuous HackRF activity (LED must blink constantly)

---

## Technical References

**Looking Glass Streaming** (WORKING EXAMPLE):
- `handle_start_stream()` - See `gateway_service.py` function handle_start_stream
- `handle_stop_stream()` - See `gateway_service.py` function handle_stop_stream
- `handle_change_frequency()` - See `gateway_service.py` function handle_change_frequency (frequency change while streaming)
- Frontend: `unified-dashboard.js` @anchor: looking-glass-streaming (WebSocket connection)

**Spectrum Analyzer** (NEEDS CONVERSION):
- `handle_get_spectrum()` - See `gateway_service.py` @anchor: gateway-handle-get-spectrum (single capture)
- `capture_spectrum_sample()` - See `gateway_service.py` @anchor: gateway-spectrum-capture (single capture implementation)
- Frontend: `unified-dashboard.js` @anchor: gateway-fetch-spectrum-data (HTTP polling)

---

## Estimated Effort

**If reusing Looking Glass streaming**: ~2-3 hours
- Copy/adapt streaming loop
- Modify to compute spectrum analysis
- Update frontend to use WebSocket
- Test frequency changes

**Without reusing**: 1-2 days
- Reimplement entire streaming architecture from scratch
- Reinvent the wheel

---

## User Requirement

> "ik heb die stream gewoon nodig hoe kan ik ander mijn antenna tunen?
> daat heb ik live stream voor nodig en niet 1 hit per 10 of 2 secoden"

**Translation**: User needs LIVE STREAMING to tune antenna. Cannot tune with 1 hit every 2-10 seconds.

**Critical**: This is blocking antenna tuning workflow. High priority feature.

---

## Next Session Action Items

1. Read Looking Glass streaming code (`handle_start_stream`, `streaming_task`)
2. Understand how it maintains continuous HackRF connection
3. Adapt for spectrum analysis (compute power spectrum in loop)
4. Update frontend from HTTP polling → WebSocket streaming
5. Test: HackRF LED should blink continuously (like Looking Glass)
6. Add frequency change support (trivial once streaming works)

---

**Document created**: 2025-11-25
**Session**: Spectrum Visualization Implementation
**Status**: Phase 1 complete (database presets + UI), Phase 2 needed (live streaming)
