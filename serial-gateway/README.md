# PortaPack H2 Serial Gateway

**Centralized serial port manager for PortaPack H2 (COM3)**

## Overview

The Serial Gateway provides **exclusive** access to the PortaPack H2's serial console (COM3). Multiple applications can connect simultaneously via WebSocket without conflicts.

### Why a Gateway?

**Problem:** Only one process can open COM3 at a time. Multiple apps = serial port conflicts.

**Solution:** Gateway owns COM3, apps connect via WebSocket (ws://localhost:5052/portapack).

### Performance

- **App switching:** ~10.6s (consistent)
- **Button commands:** ~0.4s per command (18× faster than direct serial!)
- **Exit to menu:** 2.5-6.3s depending on app
- **Concurrent clients:** Unlimited (gateway handles serialization)

## Quick Start

### 1. Start the Gateway

```bash
python gateway_service.py
```

The gateway will:
- Connect to COM3 (115200 baud)
- Start WebSocket server on port 5052
- Handle all H2 communication

### 2. Connect Your App

**Python:**
```python
import asyncio
import websockets
import json

async def my_app():
    uri = "ws://localhost:5052/portapack"
    async with websockets.connect(uri) as ws:
        # Start an app
        await ws.send(json.dumps({
            "action": "start_app",
            "app_name": "adsbrx"
        }))
        response = json.loads(await ws.recv())
        print(response)

asyncio.run(my_app())
```

**JavaScript:**
```javascript
const ws = new WebSocket('ws://localhost:5052/portapack');

ws.onopen = () => {
    ws.send(JSON.stringify({
        action: 'start_app',
        app_name: 'adsbrx'
    }));
};

ws.onmessage = (event) => {
    const data = JSON.parse(event.data);
    console.log('Response:', data);
};
```

## Documentation

- [API Reference](docs/API_REFERENCE.md) - Complete API documentation
- [Getting Started Guide](docs/GETTING_STARTED.md) - Detailed tutorial
- [Examples](examples/) - Working code examples

## Architecture

```
┌─────────────┐  ┌─────────────┐  ┌─────────────┐
│   App 1     │  │   App 2     │  │   App 3     │
│  (Python)   │  │   (JS)      │  │  (Any lang) │
└─────┬───────┘  └─────┬───────┘  └─────┬───────┘
      │                │                │
      └────────────────┴────────────────┘
                       │
              WebSocket (port 5052)
                       │
          ┌────────────▼────────────┐
          │   Serial Gateway        │
          │   (gateway_service.py)  │
          └────────────┬────────────┘
                       │
              Serial (COM3, 115200)
                       │
          ┌────────────▼────────────┐
          │   PortaPack H2          │
          │   (Mayhem firmware)     │
          └─────────────────────────┘
```

## Key Features

- **Exclusive COM3 Access** - Only the gateway connects to serial port
- **Multi-Client Support** - Unlimited WebSocket connections
- **Thread-Safe** - Command queue ensures no conflicts
- **Auto-Recovery** - Reconnects on serial errors
- **Fast Timeout** - 0.1s for button commands (18× faster!)
- **Error Handling** - Graceful degradation on failures

## Available Actions

| Action | Description | Speed |
|--------|-------------|-------|
| `start_app` | Launch H2 app | ~10.6s |
| `raw_command` | Send any command | 0.4s-5s |
| `get_ui_state` | Read UI elements | ~2s |
| `set_aprs_region` | Set APRS region | ~1s |

See [API Reference](docs/API_REFERENCE.md) for complete list.

## Examples

### Start App
```python
await ws.send(json.dumps({
    "action": "start_app",
    "app_name": "adsbrx"
}))
```

### Send Button Press
```python
await ws.send(json.dumps({
    "action": "raw_command",
    "command": "button 4"  # UP button
}))
```

### Exit to Menu
```python
# ADS-B: UP, LEFT, ENTER, ENTER
# APRS: UP, LEFT×6, ENTER, ENTER
```

## Requirements

- Python 3.8+
- `websockets` - WebSocket library
- `pyserial` - Serial communication
- `fastapi` - REST API (optional)
- `uvicorn` - ASGI server (optional)

Install:
```bash
pip install websockets pyserial fastapi uvicorn
```

## Important

**⚠️ ONLY the gateway should connect to COM3!**

All apps MUST use the WebSocket interface. Direct serial access will cause conflicts.

## Status

✅ **Production Ready** (tested with ADS-B RX, APRS RX)

Last updated: 2025-11-22
