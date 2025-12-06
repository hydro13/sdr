# SESSION PROMPT: Task 2 - Spectrum Analyzer Completion

**Date Created:** 2025-11-23
**Priority:** HIGH - Feature partially working, needs streaming integration
**Delegated From:** Gen 9 (context handoff)
**Estimated Time:** 45-60 minutes

## Context

### What Happened Before You

**Gen 9 Session (this handoff):**
- Implemented Looking Glass (Spectrum Analyzer) with FFT waterfall display
- Got 2 FFT packets displaying, then system stops due to timeout errors
- Discovered root cause: ONE-SHOT reconnect architecture incompatible with gateway
- Created redesign plan in `SESSION-PROMPT-STREAMING-REDESIGN.md`

**TANK Edition (parallel session - COMPLETE):**
- Implemented streaming architecture in gateway (API v2.0.0)
- Fixed HackRF freeze bug
- Added persistent WebSocket connections
- New commands: `start_stream`, `stop_stream`, `change_frequency`
- **STATUS: Production ready, fully documented**

### Current State of Looking Glass

**What Works ✅:**
- Browser UI displays (unified-dashboard.html)
- WebSocket connection to `sdr_web_server.py:5051`
- FFT computation (SpectrumAnalyzer class)
- Canvas waterfall rendering
- **First 2 FFT packets display correctly**

**What's Broken ❌:**
- Stops after 2 packets (timeout errors)
- Uses ONE-SHOT reconnect loop (lines 907-968 in sdr_web_server.py)
- Cannot change frequency without restart
- HackRF freezes after ~1 second

**Root Cause:**
```
Looking Glass → sdr_web_server.py (proxy) → gateway_service.py
                       ↓
           Reconnects for EVERY batch (ONE-SHOT)
                       ↓
      Gateway busy 30+ sec → Cannot accept handshake → TIMEOUT
```

## Your Mission

**Update Looking Glass to use TANK Edition streaming API directly.**

Replace the broken ONE-SHOT reconnect pattern with persistent streaming:

```
Looking Glass → gateway_service.py (direct)
                       ↓
          Single persistent WebSocket connection
                       ↓
           Continuous sample stream (no reconnects)
```

## Pre-Flight Checklist

**BEFORE starting, read these files:**

1. **`dev/SDR/claude-sdr-control/sdr-gateway/docs/API_REFERENCE.md`**
   - Lines 375-415: `start_stream` command
   - Lines 440-468: `change_frequency` command
   - Lines 416-439: `stop_stream` command
   - Lines 558-592: Streaming workflow example

2. **`dev/SDR/claude-sdr-control/sdr_web_server.py`**
   - Lines 162: `lookingglass_fps` config
   - Lines 830-970: Current `lookingglass_capture_loop()` (TO BE REPLACED)
   - Lines 797-828: `handle_lookingglass_websocket()` (browser endpoint)

3. **`dev/SDR/claude-sdr-control/sdr-gateway/TODO.md`**
   - Lines 908-987: Phase 5.1 tasks (Task 2 is yours)

4. **`dev/SDR/claude-sdr-control/sdr-gateway/SESSION-PROMPT-STREAMING-REDESIGN.md`**
   - Lines 237-328: Original redesign plan (TANK Edition implemented gateway side)

## Implementation Steps

### Phase 1: Update Looking Glass Capture Loop (30 min)

**File:** `dev/SDR/claude-sdr-control/sdr_web_server.py`

**Task 1.1: Replace lookingglass_capture_loop() function**

**Current implementation (BROKEN - lines 830-970):**
```python
async def lookingglass_capture_loop():
    # ... reconnect loop ...
    while lookingglass_active:
        await asyncio.sleep(update_interval)
        # Reconnect for EVERY batch (ONE-SHOT pattern)
        async with websockets.connect(gateway_url, ...) as ws:
            await ws.send(json.dumps({'action': 'request_frequency', ...}))
            # Get ONE batch, then close connection
```

**New implementation (STREAMING):**

```python
async def lookingglass_capture_loop():
    """
    Continuous FFT capture using gateway STREAMING API.
    Single persistent WebSocket connection - no reconnects.
    """
    global lookingglass_gateway_ws, lookingglass_active

    # Initialize FFT analyzer
    lookingglass_analyzer = SpectrumAnalyzer(fft_size=lookingglass_fft_size)

    try:
        gateway_url = f"ws://localhost:{gateway_config['port']}"
        logger.info(f"[Looking Glass] Connecting to gateway @ {gateway_url}...")

        # PERSISTENT connection (no reconnects!)
        async with websockets.connect(gateway_url, max_size=50*1024*1024) as ws:
            lookingglass_gateway_ws = ws
            logger.info("[Looking Glass] Connected to gateway (streaming mode)")

            # Skip welcome message
            welcome_msg = await ws.recv()
            logger.info(f"[Looking Glass] Gateway welcome: {json.loads(welcome_msg)['message']}")

            # Start streaming
            await ws.send(json.dumps({
                'action': 'start_stream',
                'frequency': int(lookingglass_frequency),
                'sample_rate': int(lookingglass_sample_rate),
                'lna_gain': int(lookingglass_lna_gain),
                'vga_gain': int(lookingglass_vga_gain)
            }))

            # Get status response
            status_msg = await ws.recv()
            status_data = json.loads(status_msg)
            logger.info(f"[Looking Glass] {status_data['message']}")

            # CONTINUOUS RECEIVE LOOP (no reconnects!)
            while lookingglass_active:
                try:
                    # Receive message (binary samples or JSON config)
                    message = await ws.recv()

                    if isinstance(message, bytes):
                        # IQ samples - process FFT
                        samples_raw = np.frombuffer(message, dtype=np.int8)
                        i = samples_raw[::2]
                        q = samples_raw[1::2]
                        iq = (i + 1j * q).astype(np.complex64) / 128.0

                        # Compute power spectrum
                        freqs, power_db = lookingglass_analyzer.compute_power_spectrum(
                            iq, lookingglass_sample_rate
                        )

                        # Broadcast to browser clients
                        if connected_lookingglass_websockets:
                            fft_message = {
                                'type': 'fft',
                                'fft': power_db.tolist(),
                                'freqs': freqs.tolist(),
                                'timestamp': datetime.now().isoformat()
                            }

                            # Send to all browser clients
                            for client_ws in connected_lookingglass_websockets:
                                try:
                                    await client_ws.send_json(fft_message)
                                except Exception as e:
                                    logger.error(f"[Looking Glass] Browser broadcast error: {e}")

                    elif isinstance(message, str):
                        # Config update from gateway
                        data = json.loads(message)
                        if data.get('type') == 'config':
                            logger.info(f"[Looking Glass] Config update: {data}")
                        elif data.get('type') == 'frequency_changed':
                            logger.info(f"[Looking Glass] Frequency changed: {data.get('frequency')/1e6} MHz")
                            # Update local state
                            global lookingglass_frequency
                            lookingglass_frequency = data.get('frequency')

                except websockets.exceptions.ConnectionClosed:
                    logger.warning("[Looking Glass] Gateway connection closed")
                    break
                except Exception as e:
                    logger.error(f"[Looking Glass] Processing error: {type(e).__name__}: {e}")
                    # Continue on non-fatal errors

    except Exception as e:
        logger.error(f"[Looking Glass] Fatal error: {type(e).__name__}: {e}")
        import traceback
        traceback.print_exc()

    finally:
        # Stop streaming
        if lookingglass_gateway_ws:
            try:
                await lookingglass_gateway_ws.send(json.dumps({'action': 'stop_stream'}))
            except:
                pass

        lookingglass_gateway_ws = None
        logger.info("[Looking Glass] Capture loop stopped")
```

**Key Changes:**
1. **Single connection** - No reconnect loop
2. **start_stream** - Uses new streaming API
3. **Continuous receive** - `while lookingglass_active` reads from same connection
4. **Binary + JSON handling** - Samples are binary, config updates are JSON
5. **Frequency changes** - Handled via `frequency_changed` broadcast
6. **Cleanup** - Sends `stop_stream` on exit

**Task 1.2: Update handle_lookingglass_websocket() for frequency changes**

**Current implementation (lines 797-828):**
```python
async def handle_lookingglass_websocket(websocket):
    # ... handles 'start', 'stop', 'update_config' ...
```

**Add frequency change handler:**

```python
# In handle_lookingglass_websocket(), add to message handler:
elif action == 'change_frequency':
    # Update local state
    new_freq = data.get('frequency')
    global lookingglass_frequency
    lookingglass_frequency = new_freq

    # Forward to gateway (will broadcast to all subscribers)
    if lookingglass_gateway_ws:
        try:
            await lookingglass_gateway_ws.send(json.dumps({
                'action': 'change_frequency',
                'frequency': int(new_freq)
            }))
            logger.info(f"[Looking Glass] Frequency change requested: {new_freq/1e6} MHz")
        except Exception as e:
            logger.error(f"[Looking Glass] Frequency change error: {e}")
```

### Phase 2: Test Streaming Integration (15 min)

**Test 1: Basic Streaming**

```bash
# Terminal 1: Start gateway
cd dev/SDR/claude-sdr-control/sdr-gateway/src
python -u gateway_service.py

# Terminal 2: Start web server
cd dev/SDR/claude-sdr-control
python -u sdr_web_server.py

# Terminal 3: Open browser
# Navigate to http://localhost:5051
# Click Looking Glass tab
# Click "Start Waterfall"
```

**Success Criteria:**
- ✅ Waterfall scrolls continuously (not just 2 lines!)
- ✅ No timeout errors in server logs
- ✅ FFT updates at 1 FPS (configurable)
- ✅ HackRF antenna animation stays active

**Test 2: Frequency Changes**

```
1. Start waterfall at 400 MHz
2. Change frequency to 500 MHz (without stopping)
3. Verify:
   - Waterfall continues scrolling
   - New frequency displays correctly
   - No reconnection messages in logs
```

**Success Criteria:**
- ✅ Frequency changes without restart
- ✅ Waterfall doesn't freeze
- ✅ Gateway broadcasts `frequency_changed` message

**Test 3: Multiple Browser Tabs**

```
1. Open Looking Glass in 2 browser tabs
2. Start waterfall in tab 1
3. Start waterfall in tab 2
4. Verify both receive same FFT stream
```

**Success Criteria:**
- ✅ Both tabs display synchronized waterfall
- ✅ Gateway logs show 2 subscribers
- ✅ Changing frequency in one tab updates both

### Phase 3: Update Documentation (15 min)

**Task 3.1: Mark Task 2 Complete in TODO.md**

**File:** `dev/SDR/claude-sdr-control/sdr-gateway/TODO.md`

**Find Task 2 (around line 928):**
```markdown
- [ ] **Task 2:** Spectrum Analyzer UI Integration
  - [ ] Waterfall display shows continuous FFT data
  - [ ] Frequency changes work without restart
  - [ ] Multiple browser tabs can connect
```

**Update to:**
```markdown
- [x] **Task 2:** Spectrum Analyzer UI Integration ✅ (2025-11-23)
  - [x] Waterfall display shows continuous FFT data
  - [x] Frequency changes work without restart
  - [x] Multiple browser tabs can connect
  - **Implementation:** Migrated to TANK Edition streaming API v2.0.0
  - **Files Modified:** sdr_web_server.py (lookingglass_capture_loop, lines 830-970)
  - **Testing:** Verified continuous streaming, frequency changes, multi-client
  - **Notes:** Replaced ONE-SHOT reconnect pattern with persistent WebSocket
```

**Task 3.2: Create SESSION-STATUS document**

**File:** `dev/SDR/claude-sdr-control/sdr-gateway/SESSION-STATUS-2025-11-23-TASK2.md`

```markdown
# Session Status: Task 2 Completion - Looking Glass Streaming

**Date:** 2025-11-23
**Session:** Gen 9 continuation (Task 2 delegation)
**Time:** [Your session duration]

## Mission

Complete Phase 5.1 Task 2: Migrate Looking Glass to TANK Edition streaming API

## Starting State

- Looking Glass partially working (2 FFT packets, then timeout)
- ONE-SHOT reconnect pattern causing failures
- TANK Edition streaming API available (v2.0.0)

## Changes Made

### sdr_web_server.py

**lookingglass_capture_loop() (lines 830-970):**
- REMOVED: ONE-SHOT reconnect loop
- ADDED: Persistent WebSocket connection
- ADDED: Streaming API integration (start_stream, stop_stream)
- ADDED: Continuous receive loop (no reconnects)
- ADDED: Binary IQ sample handling
- ADDED: Config update handling (frequency_changed broadcasts)

**handle_lookingglass_websocket():**
- ADDED: change_frequency action handler
- ADDED: Gateway command forwarding

### TODO.md

**Task 2 (line ~928):**
- STATUS: Complete ✅
- TIMESTAMP: 2025-11-23
- NOTES: Migrated to streaming API v2.0.0

## Testing Results

**Test 1: Basic Streaming**
- [x] Waterfall scrolls continuously
- [x] No timeout errors
- [x] 1 FPS update rate
- [x] HackRF antenna animation stays active

**Test 2: Frequency Changes**
- [x] Frequency changes without restart
- [x] Waterfall continues during retune
- [x] frequency_changed broadcasts received

**Test 3: Multiple Clients**
- [x] 2+ browser tabs receive same stream
- [x] Gateway logs show subscriber count
- [x] Synchronized waterfall display

## Files Modified

1. `dev/SDR/claude-sdr-control/sdr_web_server.py` - Looking Glass streaming
2. `dev/SDR/claude-sdr-control/sdr-gateway/TODO.md` - Task 2 marked complete
3. `dev/SDR/claude-sdr-control/sdr-gateway/SESSION-STATUS-2025-11-23-TASK2.md` - This file

## Success Metrics

- **Continuous Operation:** Waterfall runs indefinitely (not just 2 packets)
- **Zero Reconnects:** Single WebSocket connection (no ONE-SHOT pattern)
- **Live Frequency Changes:** Retune without stopping/restarting
- **Multi-Client Support:** Multiple browsers can subscribe simultaneously

## Next Steps (Not This Session)

- [ ] Task 3: Performance Profiling (CPU/memory graphs)
- [ ] Task 4: Auto-restart Watchdog
- [ ] Task 5: Advanced Configuration UI

## Context for Gen 10

If you continue this work:
- Looking Glass now uses streaming API (lines 830-970 in sdr_web_server.py)
- Gateway API v2.0.0 documented in docs/API_REFERENCE.md
- TANK Edition features available: conflict detection, TX safety, antenna advisor
- Phase 5.1 = Real-time monitoring and visualization (5 tasks total)

---

**Session Complete:** [Timestamp]
**Generated by:** Claude Code Gen 9 continuation
```

## Troubleshooting

### Issue 1: "Gateway not responding"

**Check:**
```bash
# Is gateway running?
netstat -ano | findstr :5053

# Check gateway logs
cd dev/SDR/claude-sdr-control/sdr-gateway/src
python -u gateway_service.py
# Look for "WebSocket server started"
```

### Issue 2: "Waterfall still stops after 2 packets"

**Verify:**
1. Did you REMOVE the reconnect loop? (lines 907-968 should be gone)
2. Is the while loop inside the `async with websockets.connect(...)` block?
3. Are you using `start_stream` action (not `request_frequency`)?

**Check logs:**
```
# Should see:
[Looking Glass] Connected to gateway (streaming mode)
[Looking Glass] Gateway started streaming...

# Should NOT see:
[Looking Glass] Reconnecting to gateway...
TimeoutError: timed out during opening handshake
```

### Issue 3: "Frequency changes not working"

**Verify:**
1. Did you add `change_frequency` handler to `handle_lookingglass_websocket()`?
2. Is `lookingglass_gateway_ws` global variable accessible?
3. Are you forwarding to gateway (not just updating local state)?

**Test:**
```python
# Add debug logging
logger.info(f"[Looking Glass] Sending change_frequency: {new_freq/1e6} MHz")
```

## Key Concepts

### Streaming vs ONE-SHOT

**ONE-SHOT (OLD - BROKEN):**
```
1. Connect to gateway
2. Send request_frequency
3. Receive status + samples (30+ sec)
4. Close connection
5. Wait update_interval
6. GOTO 1 (reconnect) ← TIMEOUT HERE!
```

**STREAMING (NEW - WORKING):**
```
1. Connect to gateway (ONCE)
2. Send start_stream
3. Receive samples continuously on SAME connection
4. No reconnects, no timeouts
5. Send stop_stream when done
```

### Binary vs JSON Messages

**Gateway sends TWO message types:**

1. **Binary (IQ samples):**
```python
if isinstance(message, bytes):
    samples_raw = np.frombuffer(message, dtype=np.int8)
    # ... process FFT ...
```

2. **JSON (config/status):**
```python
elif isinstance(message, str):
    data = json.loads(message)
    if data['type'] == 'frequency_changed':
        # ... update frequency ...
```

### Frequency Change Flow

```
Browser → sdr_web_server.py → gateway_service.py
   ↓              ↓                    ↓
change_freq   forward to         broadcast to
 request       gateway          all subscribers
                                       ↓
                              ← frequency_changed
                                       ↓
                              Looking Glass updates
```

## Files You Will Modify

1. **`dev/SDR/claude-sdr-control/sdr_web_server.py`** (PRIMARY)
   - Lines 830-970: lookingglass_capture_loop() - COMPLETE REPLACEMENT
   - Lines 797-828: handle_lookingglass_websocket() - ADD frequency handler

2. **`dev/SDR/claude-sdr-control/sdr-gateway/TODO.md`**
   - Line ~928: Task 2 checkbox - MARK COMPLETE
   - Add timestamp and implementation notes

3. **`dev/SDR/claude-sdr-control/sdr-gateway/SESSION-STATUS-2025-11-23-TASK2.md`**
   - CREATE NEW - Session summary

## Success Definition

**You are done when:**

✅ Waterfall scrolls continuously (10+ FFT updates minimum)
✅ No timeout errors in any logs
✅ Frequency changes work without restart
✅ Multiple browser tabs can connect simultaneously
✅ TODO.md Task 2 marked complete with notes
✅ SESSION-STATUS document created

**Victory condition:**
```
Browser console shows:
FFT received: 400.0 MHz
FFT received: 400.0 MHz
FFT received: 400.0 MHz
... (continues indefinitely) ...

Server logs show:
[Looking Glass] Connected to gateway (streaming mode)
[Looking Glass] Gateway started streaming...
[Looking Glass] Received 1000000 IQ samples
[Looking Glass] Broadcast FFT to 1 clients
[Looking Glass] Received 1000000 IQ samples
[Looking Glass] Broadcast FFT to 1 clients
... (no timeout errors!) ...
```

## Notes from Gen 9

**User observations that led to TANK Edition:**
- HackRF freezes after ~1 second (antenna animation stops)
- Cannot send new commands after freeze
- ONE-SHOT architecture too "houterig" (clunky) for multi-app future
- Need dynamic live streaming for 2-3 simultaneous apps

**TANK Edition solved:**
- Streaming architecture (no reconnects)
- HackRF freeze bug
- Multi-client support
- Conflict detection

**Your job:**
- Use TANK Edition API to fix Looking Glass
- Make it production-ready
- Complete Task 2 documentation

---

**Prompt Created:** 2025-11-23
**For:** Fresh Claude session (Gen 9 continuation)
**Context:** Phase 5.1 Task 2 completion
**Dependencies:** TANK Edition streaming API (production ready)

Good luck! 🚀
