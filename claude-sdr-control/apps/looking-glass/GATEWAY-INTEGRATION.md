# Gateway Integration - How To Get H2 Data

## Connect & Stream (3 lines)

```python
ws = await websockets.connect("ws://localhost:5053")
await ws.send(json.dumps({'action': 'start_stream', 'frequency': 100_700_000, 'sample_rate': 2_000_000, 'client_id': 'my-app'}))
samples_bytes = await ws.recv()  # Binary IQ data
```

## Parse IQ Samples

```python
samples_raw = np.frombuffer(samples_bytes, dtype=np.int8)
i = samples_raw[::2]
q = samples_raw[1::2]
iq = (i + 1j * q).astype(np.complex64) / 128.0
```

## Documentation

- **API**: `SDR/claude-sdr-control/sdr-gateway/docs/API_REFERENCE.md` - section "Streaming Mode Commands"
- **Example**: `SDR/claude-sdr-control/sdr_web_server.py` - function `lookingglass_capture_loop()`

## Critical Rules

1. **Use persistent connection** (no reconnects!)
2. **Binary = samples, JSON = config**
3. **Max size: 50 MB** (`max_size=50*1024*1024`)

---

Created: 2025-11-24
