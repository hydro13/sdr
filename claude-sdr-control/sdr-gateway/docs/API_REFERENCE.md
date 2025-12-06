# SDR Gateway - API Reference

**WebSocket Protocol Specification**

**Version**: 2.0.0 (TANK Edition - IMPLEMENTED)
**Last Updated**: 2025-11-23 17:30
**Previous Version**: 1.0.0 (Phase 1 - 2025-11-22)

---

## Connection

**Endpoint**: `ws://localhost:5053`

**Protocol**: WebSocket (RFC 6455)

**Message Types**:
- **Text frames**: JSON commands and status messages
- **Binary frames**: IQ sample data

---

## Message Format

### Client → Gateway (Commands)

All commands are JSON objects sent as WebSocket text frames.

**General structure**:
```json
{
  "action": "command_name",
  "parameter1": value1,
  "parameter2": value2
}
```

### Gateway → Client (Responses)

**Status messages** (JSON text frames):
```json
{
  "type": "status",
  "status": "ok",
  "message": "Human-readable message",
  ...additional fields...
}
```

**Error messages** (JSON text frames):
```json
{
  "type": "error",
  "error_code": "ERROR_CODE",
  "message": "Human-readable error",
  "timestamp": "ISO8601 timestamp"
}
```

**IQ samples** (binary frames):
- Raw bytes: int8 format
- Structure: I, Q, I, Q, I, Q, ...
- Length: sample_rate * duration

---

## Commands (Phase 1)

### 1. request_frequency

**Purpose**: Tune HackRF to frequency and start receiving samples

**Request**:
```json
{
  "action": "request_frequency",
  "frequency": 1090000000,
  "sample_rate": 2000000,
  "lna_gain": 32,
  "vga_gain": 40
}
```

**Parameters**:
- `frequency` (required): Frequency in Hz (1 MHz - 6 GHz)
- `sample_rate` (optional): Sample rate in Hz (default: 2,000,000)
- `lna_gain` (optional): LNA gain in dB, 0-40, 8 dB steps (default: 32)
- `vga_gain` (optional): VGA gain in dB, 0-62, 2 dB steps (default: 40)

**Response** (status):
```json
{
  "type": "status",
  "status": "ok",
  "message": "Tuned to 1090.000 MHz",
  "frequency": 1090000000,
  "sample_rate": 2000000,
  "lna_gain": 32,
  "vga_gain": 40
}
```

**Response** (samples - binary frame):
- Binary WebSocket frame
- int8 IQ samples
- Length: sample_rate * 0.5 seconds (default)

**Errors**:
- `MISSING_FREQUENCY`: frequency parameter not provided
- `INVALID_FREQUENCY`: Frequency out of range (1 MHz - 6 GHz)
- `HACKRF_ERROR`: Hardware error during tuning

---

### 2. stop

**Purpose**: Stop receiving samples

**Request**:
```json
{
  "action": "stop"
}
```

**Parameters**: None

**Response**:
```json
{
  "type": "status",
  "status": "stopped",
  "message": "Stopped receiving samples"
}
```

---

### 3. get_status

**Purpose**: Get gateway and HackRF status

**Request**:
```json
{
  "action": "get_status"
}
```

**Parameters**: None

**Response**:
```json
{
  "type": "status",
  "gateway": {
    "uptime_seconds": 123.45,
    "clients_connected": 1,
    "total_clients_served": 5,
    "total_samples_sent": 1000000
  },
  "hackrf": {
    "connected": true,
    "serial": "0000000000000000a06063dc23e2a89f",
    "current_frequency": 1090000000,
    "sample_rate": 2000000,
    "lna_gain": 32,
    "vga_gain": 40
  }
}
```

---

## Error Codes

| Code | Meaning | Solution |
|------|---------|----------|
| `INVALID_JSON` | Message is not valid JSON | Check JSON syntax |
| `UNKNOWN_ACTION` | Action not recognized | Check action name spelling |
| `MISSING_FREQUENCY` | frequency parameter required | Add frequency to request |
| `INVALID_FREQUENCY` | Frequency out of range | Use 1 MHz - 6 GHz |
| `INVALID_SAMPLE_RATE` | Sample rate out of range | Use 2-20 MHz for HackRF |
| `INVALID_GAIN` | Gain value invalid | LNA: 0-40 dB, VGA: 0-62 dB |
| `HARDWARE_NOT_AVAILABLE` | HackRF hardware not connected | Install drivers and connect HackRF One |
| `HACKRF_ERROR` | HackRF hardware error | Check USB connection, try reconnect |
| `PROCESSING_ERROR` | Unexpected error | Check gateway logs |

---

## IQ Sample Format

### Binary Frame Structure

**Format**: int8 (signed byte)
**Order**: Interleaved I/Q
**Range**: -128 to 127

```
Byte 0: I[0]
Byte 1: Q[0]
Byte 2: I[1]
Byte 3: Q[1]
...
```

### Parsing in Python

```python
import numpy as np

# Receive binary frame
samples_bytes = await websocket.recv()

# Parse to numpy array
samples_raw = np.frombuffer(samples_bytes, dtype=np.int8)

# Split I and Q
i = samples_raw[::2]   # Even indices
q = samples_raw[1::2]  # Odd indices

# Convert to complex
iq = (i + 1j * q).astype(np.complex64)

# Normalize to -1...1
iq = iq / 128.0

# Compute power
power = np.abs(iq)**2
avg_power_dbm = 10 * np.log10(np.mean(power))
```

### Parsing in JavaScript

```javascript
// Receive binary frame
websocket.onmessage = (event) => {
  if (event.data instanceof Blob) {
    event.data.arrayBuffer().then(buffer => {
      const samples = new Int8Array(buffer);

      // Split I and Q
      const iq = [];
      for (let i = 0; i < samples.length; i += 2) {
        const I = samples[i] / 128.0;
        const Q = samples[i+1] / 128.0;
        iq.push({real: I, imag: Q});
      }

      // Compute power
      const power = iq.map(c => c.real**2 + c.imag**2);
      const avgPower = power.reduce((a,b) => a+b) / power.length;
      console.log(`Average power: ${10 * Math.log10(avgPower)} dBm`);
    });
  }
};
```

---

## Connection Lifecycle

```
Client                                Gateway
  │                                      │
  ├─ Connect ws://localhost:5053 ──────>│
  │                                      │
  │<─ Welcome message ───────────────────┤
  │  {type: "welcome", ...}              │
  │                                      │
  ├─ request_frequency ─────────────────>│
  │                                      ├─ Tune HackRF
  │<─ Status: ok ────────────────────────┤
  │<─ Binary samples ────────────────────┤
  │<─ Binary samples ────────────────────┤
  │                                      │
  ├─ stop ──────────────────────────────>│
  │<─ Status: stopped ───────────────────┤
  │                                      │
  ├─ get_status ─────────────────────────>│
  │<─ Status with info ──────────────────┤
  │                                      │
  ├─ Close connection ───────────────────>│
  │                                      ├─ Cleanup
  │<─ Connection closed ─────────────────┤
```

---

## Examples

### Example 1: ADS-B Reception (1090 MHz)

```python
import asyncio
import websockets
import json

async def adsb_client():
    uri = "ws://localhost:5053"
    async with websockets.connect(uri) as ws:
        # Tune to ADS-B frequency
        await ws.send(json.dumps({
            'action': 'request_frequency',
            'frequency': 1090e6,
            'sample_rate': 2e6,
            'lna_gain': 32,
            'vga_gain': 40
        }))

        # Get status
        status = await ws.recv()
        print(json.loads(status))

        # Receive samples
        samples = await ws.recv()
        print(f"Received {len(samples)} bytes of IQ data")

asyncio.run(adsb_client())
```

### Example 2: AIS Reception (162 MHz)

```python
async def ais_client():
    uri = "ws://localhost:5053"
    async with websockets.connect(uri) as ws:
        await ws.send(json.dumps({
            'action': 'request_frequency',
            'frequency': 162e6,  # AIS
            'sample_rate': 2e6
        }))

        status = await ws.recv()
        samples = await ws.recv()
        # Process AIS samples...
```

---

## Future Additions (Phase 2+)

### Planned Commands

**Phase 2**:
- `set_priority` - Set client priority for scheduling

**Phase 3**:
- `list_sdrs` - Get available HackRF devices
- `assign_sdr` - Request specific SDR device

**Phase 4**:
- `get_spectrum` - Request power spectrum
- `set_filter` - Software filtering parameters

**Phase 5**:
- `set_backend` - Switch backend (hackrf/dump1090/gnuradio)
- `configure` - Runtime configuration changes

---

## Notes

- **Phase 1**: Single client, single HackRF - no time-slicing yet
- **Binary frames**: WebSocket binary frames (opcode 2)
- **JSON frames**: WebSocket text frames (opcode 1)
- **Backpressure**: Client should consume samples quickly to avoid buffer overflow
- **Thread safety**: Gateway is single-threaded (asyncio event loop)

---

## TANK Edition Commands (v2.0.0 - Added 2025-11-23)

### Streaming Mode Commands

#### 4. start_stream

**Purpose**: Subscribe to continuous IQ sample stream (persistent connection)

**Request**:
```json
{
  "action": "start_stream",
  "frequency": 400000000,
  "sample_rate": 2000000,
  "lna_gain": 32,
  "vga_gain": 40
}
```

**Parameters**:
- `frequency` (required): Frequency in Hz (1 MHz - 6 GHz)
- `sample_rate` (optional): Sample rate in Hz (default: 2,000,000)
- `lna_gain` (optional): LNA gain in dB, 0-40, 8 dB steps (default: 32)
- `vga_gain` (optional): VGA gain in dB, 0-62, 2 dB steps (default: 40)

**Response**:
```json
{
  "type": "status",
  "status": "ok",
  "message": "Streaming started at 400.000 MHz",
  "mode": "streaming",
  "frequency": 400000000,
  "sample_rate": 2000000,
  "lna_gain": 32,
  "vga_gain": 40,
  "subscribers": 1
}
```

**Then**: Continuous binary sample frames (persistent stream until stop_stream)

**Conflict Detection**: Request may be REJECTED if conflicts with active stream. See error codes below.

---

#### 5. stop_stream

**Purpose**: Unsubscribe from streaming mode

**Request**:
```json
{
  "action": "stop_stream"
}
```

**Response**:
```json
{
  "type": "status",
  "status": "stopped",
  "message": "Streaming stopped",
  "remaining_subscribers": 0
}
```

---

#### 6. change_frequency

**Purpose**: Retune active stream to new frequency (all subscribers follow)

**Request**:
```json
{
  "action": "change_frequency",
  "frequency": 500000000
}
```

**Response**:
```json
{
  "type": "status",
  "status": "ok",
  "message": "Frequency changed to 500.000 MHz",
  "frequency": 500000000
}
```

**Broadcast to all subscribers**:
```json
{
  "type": "frequency_changed",
  "frequency": 500000000
}
```

---

### TX Safety Commands (Triple-Lock System)

#### 7. unlock_admin_tx

**Purpose**: Unlock admin lock (Lock 1/3) for TX mode

**Request**:
```json
{
  "action": "unlock_admin_tx",
  "admin_user_id": "user123",
  "reason": "Testing POCSAG transmission"
}
```

**Response**:
```json
{
  "type": "tx_lock_status",
  "lock_name": "admin",
  "locked": false,
  "unlocked_by": "user123",
  "unlocked_at": "2025-11-23T17:30:00Z",
  "message": "Lock 1/3 UNLOCKED: Admin authorization granted"
}
```

**Errors**:
- `TX_UNAUTHORIZED`: User not authorized for TX unlock

---

#### 8. confirm_antenna

**Purpose**: Confirm antenna connected (Lock 2/3) for TX mode

**Request**:
```json
{
  "action": "confirm_antenna",
  "user_id": "user123",
  "confirmation_text": "I CONFIRM ANTENNA CONNECTED",
  "antenna_type": "quarter-wave",
  "connection_verified": true
}
```

**Response**:
```json
{
  "type": "tx_lock_status",
  "lock_name": "antenna",
  "locked": false,
  "confirmation_text": "I CONFIRM ANTENNA CONNECTED",
  "expires_at": "2025-11-23T18:00:00Z",
  "message": "Lock 2/3 UNLOCKED: Antenna confirmation received (expires in 30 min)"
}
```

**Errors**:
- `TX_CONFIRMATION_INVALID`: Confirmation text must be exact: "I CONFIRM ANTENNA CONNECTED"

---

#### 9. request_tx

**Purpose**: Request TX permission for specific operation (Lock 3/3)

**Request**:
```json
{
  "action": "request_tx",
  "app_id": "pocsag-tx",
  "frequency": 433920000,
  "power_dbm": 10,
  "duration_sec": 5.0
}
```

**Response** (if all 3 locks unlocked):
```json
{
  "type": "tx_permission_granted",
  "app_id": "pocsag-tx",
  "frequency": 433920000,
  "power_dbm": 10,
  "duration_sec": 5.0,
  "granted_at": "2025-11-23T17:30:00Z",
  "message": "Lock 3/3 UNLOCKED: TX permission granted"
}
```

**Response** (if any lock still locked):
```json
{
  "type": "error",
  "error_code": "TX_DENIED",
  "message": "TX DENIED: Admin lock not unlocked (Lock 1/3 LOCKED)",
  "locks_status": {
    "admin": false,
    "antenna": false,
    "request": false
  }
}
```

---

#### 10. revoke_tx_locks

**Purpose**: Revoke all TX locks (emergency stop)

**Request**:
```json
{
  "action": "revoke_tx_locks",
  "user_id": "user123"
}
```

**Response**:
```json
{
  "type": "tx_locks_revoked",
  "message": "All TX locks revoked",
  "locks_status": {
    "admin": true,
    "antenna": true,
    "request": true
  }
}
```

---

### Antenna Advisor Commands

#### 11. get_antenna_list

**Purpose**: Get all antennas in database

**Request**:
```json
{
  "action": "get_antenna_list"
}
```

**Response**:
```json
{
  "type": "antenna_list",
  "antennas": [
    {
      "antenna_id": "hackrf-ant500",
      "name": "HackRF ANT500 (Stock)",
      "manufacturer": "Great Scott Gadgets",
      "model": "ANT500",
      "freq_min": 75,
      "freq_max": 1000,
      "gain_dbi": 0,
      "antenna_type": "telescopic",
      "polarization": "vertical",
      "connector_type": "SMA",
      "user_owned": true,
      "user_rating": null
    }
  ],
  "count": 4
}
```

---

#### 12. get_antenna_recommendation

**Purpose**: Get antenna recommendation for single frequency

**Request**:
```json
{
  "action": "get_antenna_recommendation",
  "frequency": 1090000000,
  "app_id": "adsb",
  "app_requirements": {
    "antenna_type": "omnidirectional",
    "gain_min": 3.0,
    "polarization": "vertical"
  }
}
```

**Response**:
```json
{
  "type": "antenna_recommendation",
  "recommendations": [
    {
      "antenna_id": "adsb-1090",
      "name": "ADS-B Collinear 1090 MHz",
      "score": 85.0,
      "reasons": [
        "Optimal frequency range (center: 1090 MHz)",
        "Perfect type match: omnidirectional",
        "Sufficient gain: 5.5 dBi"
      ],
      "warnings": []
    }
  ],
  "count": 2
}
```

**Scoring System** (0-100 points):
- Frequency coverage: 50-60 points
- User ownership: +20 points
- Type matching: +15 points
- Gain requirement: +10 points
- Multi-app bonus: +5 points
- User rating: +1-5 points

---

#### 13. get_multi_app_recommendations

**Purpose**: Optimize antenna selection for multiple apps

**Request**:
```json
{
  "action": "get_multi_app_recommendations",
  "frequency_requests": [
    {"app_id": "adsb", "frequency": 1090000000},
    {"app_id": "aprs-rx", "frequency": 144000000}
  ]
}
```

**Response**:
```json
{
  "type": "multi_app_antenna_recommendations",
  "strategy": "specialized",
  "reasoning": "Wide frequency span (946.0 MHz) requires multiple specialized antennas",
  "recommendations": [
    {
      "app_id": "adsb",
      "frequency_mhz": 1090.0,
      "antenna": "ADS-B Collinear 1090 MHz",
      "score": 85.0,
      "shared": false
    },
    {
      "app_id": "aprs-rx",
      "frequency_mhz": 144.0,
      "antenna": "HackRF ANT500 (Stock)",
      "score": 70.0,
      "shared": false
    }
  ]
}
```

**Strategies**:
- `wideband`: Single antenna for all apps (< 100 MHz span)
- `specialized`: Dedicated antenna per app (> 100 MHz span)

---

#### 14. update_antenna_inventory

**Purpose**: Update user antenna inventory (ownership, rating, notes)

**Request**:
```json
{
  "action": "update_antenna_inventory",
  "antenna_id": "discone-25-1300",
  "owned": true,
  "rating": 5,
  "notes": "Excellent wideband antenna"
}
```

**Response**:
```json
{
  "type": "antenna_inventory_updated",
  "antenna_id": "discone-25-1300",
  "owned": true,
  "rating": 5,
  "notes": "Excellent wideband antenna",
  "message": "Antenna inventory updated: discone-25-1300"
}
```

---

#### 15. calculate_telescopic_length

**Purpose**: Calculate optimal telescopic antenna length for frequency

**Request**:
```json
{
  "action": "calculate_telescopic_length",
  "frequency": 433000000,
  "antenna_id": "hackrf-ant500"
}
```

**Response**:
```json
{
  "type": "telescopic_length_calculation",
  "frequency_mhz": 433.0,
  "wavelength_cm": 69.2,
  "quarter_wave_cm": 17.3,
  "half_wave_cm": 34.6,
  "recommended_length_cm": 17.3,
  "instruction": "Schuif de antenne uit tot ongeveer 17 cm lengte (middenlengte voor VHF)",
  "note": "Dit is de quarter-wave lengte voor 433.0 MHz"
}
```

**Physics**: λ = c / f, where c = 299,792,458 m/s

---

#### 16. calculate_multi_app_telescopic_compromise

**Purpose**: Find compromise antenna length for multiple apps

**Request**:
```json
{
  "action": "calculate_multi_app_telescopic_compromise",
  "frequency_requests": [
    {"app_id": "adsb", "frequency": 1090000000},
    {"app_id": "aprs-rx", "frequency": 144000000}
  ],
  "antenna_id": "hackrf-ant500",
  "use_cache": true,
  "hardware_serial": "hackrf-001",
  "location": "home"
}
```

**Response**:
```json
{
  "type": "multi_app_telescopic_compromise",
  "strategy": "compromise",
  "apps": [
    {
      "app_id": "adsb",
      "frequency_mhz": 1090.0,
      "optimal_length_cm": 6.9
    },
    {
      "app_id": "aprs-rx",
      "frequency_mhz": 144.0,
      "optimal_length_cm": 52.0
    }
  ],
  "compromise_length_cm": 18.8,
  "instruction": "Stel de antenne in op 19 cm (compromis voor beide apps)",
  "reasoning": "Frequencies within compromise range",
  "trade_offs": [
    "adsb: 12 cm from optimal (acceptable)",
    "aprs-rx: 33 cm from optimal (degraded)"
  ],
  "cached": true
}
```

**Strategies**:
- `compromise`: Works well for both (< 10 cm difference)
- `compromise_with_warnings`: Possible but degraded (10-30 cm)
- `separate_antennas`: Not recommended, use 2 antennas (> 30 cm)

**Caching** (NEW - 2025-11-23):
- Hardware-specific: Different HackRF devices may have different optimal lengths
- Location-specific: RF environment varies (home vs office)
- Cache key: `antenna_id|freq1,freq2|hardware_serial|location`
- Speedup: 5-10x for cached requests

---

## Error Codes (TANK Edition)

### Conflict Detection Errors

| Code | Meaning | Alternative Actions |
|------|---------|-------------------|
| `STREAM_CONFLICT_FREQUENCY` | Requested frequency conflicts with active stream | Wait, increase priority, or use wideband |
| `STREAM_CONFLICT_PRIORITY` | Request priority too low to preempt | Increase priority above current stream |
| `WIDEBAND_NOT_POSSIBLE` | Frequencies too far apart for wideband | Wait or use separate session |

**Conflict Error Response**:
```json
{
  "type": "error",
  "error_code": "STREAM_CONFLICT_FREQUENCY",
  "message": "Frequency conflict: Requested 1090.000 MHz, but H2 active @ 400.000 MHz (690.0 MHz apart)",
  "alternatives": [
    {
      "type": "wait",
      "description": "Wait until current stream ends (app: looking-glass)",
      "estimated_wait_sec": null
    },
    {
      "type": "increase_priority",
      "description": "Increase priority above 5 to preempt current stream",
      "required_priority": 6
    },
    {
      "type": "wideband_not_possible",
      "description": "Wideband capture NOT possible (frequencies 690.0 MHz apart, max: 20.0 MHz)",
      "max_bandwidth_mhz": 20.0
    }
  ]
}
```

### TX Safety Errors

| Code | Meaning | Solution |
|------|---------|----------|
| `TX_DENIED` | TX request denied (locks not unlocked) | Unlock all 3 locks |
| `TX_UNAUTHORIZED` | User not authorized for TX | Contact admin |
| `TX_CONFIRMATION_INVALID` | Antenna confirmation text invalid | Use exact text: "I CONFIRM ANTENNA CONNECTED" |
| `TX_LOCK_EXPIRED` | Antenna lock expired (30 min timeout) | Re-confirm antenna |

### Antenna Advisor Errors

| Code | Meaning | Solution |
|------|---------|----------|
| `MISSING_FREQUENCY` | frequency parameter required | Provide frequency field |
| `MISSING_ANTENNA_ID` | antenna_id parameter required | Provide antenna_id |
| `MISSING_REQUESTS` | frequency_requests parameter required | Provide list of frequency requests |

---

**Last Updated**: 2025-11-23 17:30
**Version**: 2.0.0 (TANK Edition)
**Status**: PRODUCTION READY - All TANK features tested and working

**Changes from v1.0.0**:
- ✅ Added 3 streaming mode commands (start_stream, stop_stream, change_frequency)
- ✅ Added 4 TX safety commands (unlock_admin_tx, confirm_antenna, request_tx, revoke_tx_locks)
- ✅ Added 6 antenna advisor commands (list, recommend, multi-app, inventory, telescopic, compromise)
- ✅ Added conflict detection error responses
- ✅ Added configuration caching support (hardware + location specific)

**Total**: 16 WebSocket commands (3 Phase 1 + 13 TANK Edition)

**See Also**:
- [ANTENNA-ADVISOR-API.md](../ANTENNA-ADVISOR-API.md) - Detailed antenna advisor documentation
- [STREAMING-MODE-SUCCESS.md](../STREAMING-MODE-SUCCESS.md) - Streaming mode architecture
- [STREAMING-V2-PLAN.md](../STREAMING-V2-PLAN.md) - TANK edition conflict detection

---

> "API designed for humans AND AI - clear, consistent, extensible!" 🚀
> **TANK Edition**: Robust, intelligent, safe - production ready! 🛡️
