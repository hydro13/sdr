# SESSION PROMPT: Streaming Architecture Redesign

**Date Created:** 2025-11-23
**Priority:** HIGH - Blocking Looking Glass functionality
**Estimated Time:** 1-2 hours

## Problem Statement

### Current Architecture Issues

1. **HackRF Freeze After 2 Packets**
   - HackRF shows antenna animation for ~1 second then freezes
   - No further commands accepted until gateway restart
   - Prevents continuous spectrum analyzer operation

2. **ONE-SHOT Reconnect Pattern is Inefficient**
   - Looking Glass reconnects to gateway for EVERY sample batch
   - Gateway timeout: 30+ seconds during sample capture
   - Cannot accept new WebSocket handshakes while busy
   - Not scalable for multiple apps (ADS-B + Looking Glass + Recon simultaneously)

### Evidence from Logs

```
INFO: [Looking Glass] Received FIRST batch: 8000000 IQ samples
INFO: [Looking Glass] Broadcast FIRST FFT to 1 clients
INFO: [Looking Glass] Received 8000000 IQ samples
INFO: [Looking Glass] Broadcast FFT to 1 clients
ERROR: [Looking Glass] Capture error: TimeoutError: timed out during opening handshake
```

**Pattern:** Works for 2 packets, then timeout even with 30 sec `open_timeout`.

## Required Solution: STREAMING ARCHITECTURE

### New Architecture Diagram

```
┌─────────────────────────────────────────────────────────────┐
│                      SDR GATEWAY                             │
│                                                              │
│  ┌──────────────┐         ┌─────────────────────┐          │
│  │   HackRF     │ samples │  Broadcast Stream   │          │
│  │ Capture Loop │────────>│  (Persistent WS)    │          │
│  │ (Continuous) │         │                     │          │
│  └──────────────┘         └──────┬──────────────┘          │
│                                   │                          │
└───────────────────────────────────┼──────────────────────────┘
                                    │
                    ┌───────────────┼───────────────┐
                    │               │               │
                    ▼               ▼               ▼
            ┌──────────────┐ ┌──────────────┐ ┌──────────────┐
            │  Looking      │ │   ADS-B      │ │    Recon     │
            │  Glass App    │ │   Decoder    │ │   Scanner    │
            │ (subscribes)  │ │ (subscribes) │ │ (subscribes) │
            └──────────────┘ └──────────────┘ └──────────────┘
```

### Key Design Principles

1. **Single Capture Loop** - Gateway captures samples continuously
2. **Persistent WebSocket** - Apps connect ONCE, stay connected
3. **Publish/Subscribe Pattern** - Multiple apps can subscribe to same stream
4. **No Reconnects** - Eliminates timeout issues completely

## Implementation Steps

### Phase 1: Debug HackRF Freeze (30 min)

**File:** `dev/SDR/claude-sdr-control/sdr-gateway/src/gateway_service.py`

**Task 1.1:** Add detailed logging to identify freeze point

```python
# In handle_client() around line 100-150
logger.info(f"[GATEWAY] About to start HackRF RX at {frequency/1e6} MHz")
hackrf.start_rx()
logger.info(f"[GATEWAY] HackRF RX started successfully")

logger.info(f"[GATEWAY] Reading {total_samples} samples...")
samples = hackrf.read_samples(total_samples)
logger.info(f"[GATEWAY] Read {len(samples)} samples successfully")

logger.info(f"[GATEWAY] Stopping HackRF RX...")
hackrf.stop_rx()
logger.info(f"[GATEWAY] HackRF stopped successfully")
```

**Task 1.2:** Check if `hackrf.stop_rx()` is being called

- If NOT called → samples hang in buffer → freeze
- If called but still freezes → firmware/hardware issue

**Potential Fix:** Ensure cleanup happens even on exception:

```python
try:
    hackrf.start_rx()
    samples = hackrf.read_samples(total_samples)
finally:
    hackrf.stop_rx()  # ALWAYS stop, even on error
```

### Phase 2: Redesign Gateway for Streaming (60 min)

**File:** `dev/SDR/claude-sdr-control/sdr-gateway/src/gateway_service.py`

**Task 2.1:** Create Subscriber Management

```python
# At top of file
subscribers: List[WebSocket] = []  # Active WebSocket clients
current_frequency: float = 1090e6  # Default frequency
current_sample_rate: float = 2e6
capture_active: bool = False

async def register_subscriber(websocket: WebSocket):
    """Register a new subscriber for the stream."""
    subscribers.append(websocket)
    logger.info(f"[GATEWAY] Subscriber registered (total: {len(subscribers)})")

    # Send current config
    await websocket.send(json.dumps({
        'type': 'config',
        'frequency': current_frequency,
        'sample_rate': current_sample_rate
    }))

async def unregister_subscriber(websocket: WebSocket):
    """Remove subscriber from stream."""
    if websocket in subscribers:
        subscribers.remove(websocket)
        logger.info(f"[GATEWAY] Subscriber removed (total: {len(subscribers)})")
```

**Task 2.2:** Create Continuous Capture Loop

```python
async def continuous_capture_loop():
    """
    Continuously capture samples from HackRF and broadcast to all subscribers.
    Runs as background task.
    """
    global capture_active

    logger.info("[GATEWAY] Starting continuous capture loop")

    while capture_active:
        try:
            # Capture samples
            hackrf.start_rx()
            samples = hackrf.read_samples(int(current_sample_rate * 0.5))  # 0.5 sec batch
            hackrf.stop_rx()

            # Broadcast to all subscribers
            if subscribers:
                # Convert to bytes
                samples_bytes = samples.tobytes()

                # Send to all
                disconnected = []
                for ws in subscribers:
                    try:
                        await ws.send(samples_bytes)
                    except Exception as e:
                        logger.error(f"[GATEWAY] Broadcast error: {e}")
                        disconnected.append(ws)

                # Remove disconnected
                for ws in disconnected:
                    await unregister_subscriber(ws)

            # Small delay to control rate
            await asyncio.sleep(0.1)

        except Exception as e:
            logger.error(f"[GATEWAY] Capture error: {e}")
            await asyncio.sleep(1)

    logger.info("[GATEWAY] Continuous capture loop stopped")
```

**Task 2.3:** Modify WebSocket Handler

```python
async def handle_client(websocket):
    """
    Handle WebSocket client connection.
    Now supports streaming mode instead of ONE-SHOT.
    """
    await websocket.send(json.dumps({'message': 'Connected to SDR Gateway (Streaming Mode)'}))

    # Register subscriber
    await register_subscriber(websocket)

    try:
        # Listen for commands
        async for message in websocket:
            data = json.loads(message)
            action = data.get('action')

            if action == 'start_stream':
                global capture_active, current_frequency, current_sample_rate
                current_frequency = data.get('frequency', 1090e6)
                current_sample_rate = data.get('sample_rate', 2e6)

                if not capture_active:
                    capture_active = True
                    asyncio.create_task(continuous_capture_loop())

                await websocket.send(json.dumps({
                    'type': 'status',
                    'message': f'Stream started at {current_frequency/1e6} MHz'
                }))

            elif action == 'stop_stream':
                capture_active = False
                await websocket.send(json.dumps({
                    'type': 'status',
                    'message': 'Stream stopped'
                }))

            elif action == 'change_frequency':
                current_frequency = data.get('frequency', current_frequency)
                # Notify all subscribers
                for ws in subscribers:
                    await ws.send(json.dumps({
                        'type': 'config',
                        'frequency': current_frequency
                    }))

    finally:
        await unregister_subscriber(websocket)
```

### Phase 3: Update Looking Glass Client (30 min)

**File:** `dev/SDR/claude-sdr-control/sdr_web_server.py`

**Task 3.1:** Remove Reconnect Loop

Delete lines 907-968 (the `while lookingglass_active:` reconnect loop).

**Task 3.2:** Use Persistent Connection

```python
async def lookingglass_capture_loop():
    """
    Continuous FFT capture from gateway (STREAMING MODE).
    """
    global lookingglass_gateway_ws, lookingglass_active

    # Initialize FFT analyzer
    lookingglass_analyzer = SpectrumAnalyzer(fft_size=lookingglass_fft_size)

    try:
        gateway_url = f"ws://localhost:{gateway_config['port']}"
        logger.info(f"[Looking Glass] Connecting to gateway @ {gateway_url}...")

        async with websockets.connect(gateway_url, max_size=50*1024*1024) as ws:
            lookingglass_gateway_ws = ws
            logger.info("[Looking Glass] Connected to gateway_service")

            # Skip welcome
            welcome_msg = await ws.recv()

            # Send START command
            await ws.send(json.dumps({
                'action': 'start_stream',
                'frequency': int(lookingglass_frequency),
                'sample_rate': int(lookingglass_sample_rate)
            }))

            # Get status
            status_msg = await ws.recv()
            logger.info(f"[Looking Glass] {json.loads(status_msg)['message']}")

            # CONTINUOUS RECEIVE LOOP
            while lookingglass_active:
                try:
                    # Receive samples (binary or JSON)
                    message = await ws.recv()

                    if isinstance(message, bytes):
                        # IQ samples
                        samples_raw = np.frombuffer(message, dtype=np.int8)
                        i = samples_raw[::2]
                        q = samples_raw[1::2]
                        iq = (i + 1j * q).astype(np.complex64) / 128.0

                        # Compute FFT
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

                            for client_ws in connected_lookingglass_websockets:
                                try:
                                    await client_ws.send_json(fft_message)
                                except Exception as e:
                                    logger.error(f"[Looking Glass] Broadcast error: {e}")

                    elif isinstance(message, str):
                        # Config update
                        data = json.loads(message)
                        if data.get('type') == 'config':
                            logger.info(f"[Looking Glass] Config update: {data}")

                except websockets.exceptions.ConnectionClosed:
                    logger.warning("[Looking Glass] Gateway connection closed")
                    break

    except Exception as e:
        logger.error(f"[Looking Glass] Fatal error: {type(e).__name__}: {e}")

    finally:
        lookingglass_gateway_ws = None
        logger.info("[Looking Glass] Capture loop stopped")
```

## Testing Steps

### Test 1: Gateway Streaming

```bash
# Terminal 1: Start gateway
cd dev/SDR/claude-sdr-control/sdr-gateway/src
python -u gateway_service.py

# Terminal 2: Test streaming
cd dev/SDR/claude-sdr-control/sdr-gateway
python test_streaming.py  # Create this test script
```

**Test script** (`test_streaming.py`):

```python
import asyncio
import websockets
import json

async def test_streaming():
    uri = "ws://localhost:5053"

    async with websockets.connect(uri, max_size=50*1024*1024) as ws:
        # Skip welcome
        await ws.recv()

        # Start stream
        await ws.send(json.dumps({
            'action': 'start_stream',
            'frequency': 400e6,
            'sample_rate': 2e6
        }))

        # Receive status
        status = await ws.recv()
        print(f"Status: {status}")

        # Receive 10 batches
        for i in range(10):
            samples = await ws.recv()
            print(f"Batch {i+1}: {len(samples)} bytes")

        print("\n[SUCCESS] Received 10 continuous batches!")

        # Stop stream
        await ws.send(json.dumps({'action': 'stop_stream'}))

asyncio.run(test_streaming())
```

### Test 2: Looking Glass End-to-End

1. Start gateway
2. Start web server
3. Open Looking Glass in browser
4. Verify continuous waterfall (should scroll indefinitely)
5. Change frequency - should update without restart

## Success Criteria

- ✅ HackRF does NOT freeze after 2 packets
- ✅ Gateway streams continuously without timeouts
- ✅ Looking Glass receives FFT data at 1-2 FPS indefinitely
- ✅ Multiple browser tabs can connect simultaneously
- ✅ Frequency changes work without reconnecting

## Rollback Plan

If streaming fails:
1. Keep current ONE-SHOT code in `gateway_service.py.backup`
2. Document issues in `STREAMING-ISSUES.md`
3. Implement quick workaround: Restart gateway every N seconds

## Files to Modify

1. `dev/SDR/claude-sdr-control/sdr-gateway/src/gateway_service.py` (60%)
2. `dev/SDR/claude-sdr-control/sdr_web_server.py` (30%)
3. Create `dev/SDR/claude-sdr-control/sdr-gateway/test_streaming.py` (10%)

## Context Files to Read

Before starting:
- [dev/SDR/claude-sdr-control/sdr-gateway/ARCHITECTURE.md](../ARCHITECTURE.md) - Current architecture
- [dev/SDR/claude-sdr-control/sdr-gateway/PHASE4-COMPLETION.md](../PHASE4-COMPLETION.md) - Latest phase docs
- [dev/SDR/claude-sdr-control/sdr_web_server.py](../sdr_web_server.py) - Lines 800-970 (Looking Glass implementation)

## Notes

- This is a **fundamental redesign** - not a quick fix
- Enables future features: multi-app support, wideband scanning, etc.
- May need HackRF firmware debugging if freeze persists
- Consider adding health checks to detect/restart frozen HackRF

---

**Generated:** 2025-11-23 by Claude Code Gen 9
**Session:** Phase 5.1 - Task 2 (Spectrum Analyzer debugging)
