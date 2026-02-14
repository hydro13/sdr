# Getting Started with PortaPack H2 Serial Gateway

Step-by-step guide to get you up and running with the gateway service.

---

## Prerequisites

**Hardware**:
- PortaPack H2 connected via USB (COM3 on Windows)
- PortaPack running Mayhem firmware

**Software**:
- Python 3.7+
- `websockets` library: `pip install websockets`
- `pyserial` library: `pip install pyserial`

---

## Step 1: Start the Gateway

The gateway MUST be running before any app can communicate with the PortaPack H2.

**Start the service**:
```bash
cd dev/SDR/serial-gateway
python gateway_service.py
```

**You should see**:
```
🚀 PortaPack H2 WebSocket Gateway
📡 Connecting to COM3...
✅ Connected to PortaPack H2
🌐 WebSocket server started on ws://localhost:5052/portapack
```

**Leave this terminal open** - the gateway needs to stay running!

---

## Step 2: Test the Connection

Open a **new terminal** and try the simple connection example:

```bash
cd dev/SDR/serial-gateway/examples
python simple_connection.py
```

**Expected output**:
```
Connected to gateway!

Starting ADS-B app...
✅ Success! App started: adsbrx
```

**Success!** Your app can now communicate with the H2 through the gateway.

---

## Step 3: Build Your Own App

Create a new Python file (e.g., `my_app.py`):

```python
#!/usr/bin/env python3
import asyncio
import websockets
import json


async def main():
    uri = "ws://localhost:5052/portapack"

    async with websockets.connect(uri) as ws:
        # Start ADS-B app
        await ws.send(json.dumps({
            "action": "start_app",
            "app_name": "adsbrx"
        }))
        response = json.loads(await ws.recv())
        print(f"Start app: {response['status']}")

        # Wait for app to load
        await asyncio.sleep(2)

        # Get UI state
        await ws.send(json.dumps({
            "action": "get_ui_state"
        }))
        response = json.loads(await ws.recv())
        print(f"UI elements: {response['element_count']}")

        # Press UP button
        await ws.send(json.dumps({
            "action": "raw_command",
            "command": "button 4"
        }))
        response = json.loads(await ws.recv())
        print(f"Button press: {response['status']}")


if __name__ == "__main__":
    asyncio.run(main())
```

---

## Available Actions

### 1. start_app
Start a PortaPack application.

**Request**:
```json
{
    "action": "start_app",
    "app_name": "adsbrx"
}
```

**Apps**: `adsbrx`, `aprsrx`, `pocsagtx`, `rds`, `sonde`, etc.

---

### 2. raw_command
Send any raw command to the H2.

**Request**:
```json
{
    "action": "raw_command",
    "command": "button 4"
}
```

**Common commands**:
- `button 1-6` - Physical buttons (1=RIGHT, 2=LEFT, 3=DOWN, 4=UP, 5=SELECT, 6=DFU)
- `keyboard ENTER` - Keyboard input
- `help` - List all commands
- `applist` - List all apps

---

### 3. get_ui_state
Read current screen elements.

**Request**:
```json
{
    "action": "get_ui_state"
}
```

**Response**:
```json
{
    "status": "ok",
    "element_count": 5,
    "elements": [...]
}
```

---

### 4. set_aprs_region
Set APRS region (requires APRS app running).

**Request**:
```json
{
    "action": "set_aprs_region",
    "region_id": 1
}
```

**Regions**: 0=Manual, 1=North America, 2=New Zealand, 3=Japan, etc.

---

## Exit Sequences

Different apps require different button sequences to exit:

### ADS-B RX
```python
# UP → LEFT → ENTER → ENTER
await ws.send(json.dumps({"action": "raw_command", "command": "button 4"}))
await ws.recv()
await asyncio.sleep(0.3)

await ws.send(json.dumps({"action": "raw_command", "command": "button 2"}))
await ws.recv()
await asyncio.sleep(0.3)

# ENTER twice
for _ in range(2):
    await ws.send(json.dumps({"action": "raw_command", "command": "button 5"}))
    await ws.recv()
    await asyncio.sleep(0.3)
```

### APRS RX
```python
# UP → LEFT 6× → ENTER → ENTER
await ws.send(json.dumps({"action": "raw_command", "command": "button 4"}))
await ws.recv()
await asyncio.sleep(0.3)

for _ in range(6):
    await ws.send(json.dumps({"action": "raw_command", "command": "button 2"}))
    await ws.recv()
    await asyncio.sleep(0.3)

# ENTER twice
for _ in range(2):
    await ws.send(json.dumps({"action": "raw_command", "command": "button 5"}))
    await ws.recv()
    await asyncio.sleep(0.3)
```

---

## Error Handling

**Connection refused**:
```
ConnectionRefusedError: [WinError 10061] No connection could be made
```
→ Gateway is not running. Start `gateway_service.py` first!

**Permission denied**:
```
PermissionError: Toegang geweigerd
```
→ Another process has COM3 open. Close it, or restart gateway.

**Timeout**:
```
asyncio.TimeoutError
```
→ Command took too long. H2 may be busy or in wrong app.

---

## Next Steps

- **Read the [API Reference](API_REFERENCE.md)** - Complete documentation
- **Check [examples/](../examples/)** - More code examples
- **See [README.md](../README.md)** - Architecture overview

---

## Tips

1. **Keep gateway running** - All apps share one gateway instance
2. **Use fast commands** - Button/keyboard commands are optimized (0.1s timeout)
3. **Wait after app start** - Apps take ~10s to load fully
4. **Reuse connections** - Keep WebSocket open, don't reconnect for every command
5. **Check H2 screen** - Visual confirmation helps debug issues

---

**Questions?** See [API_REFERENCE.md](API_REFERENCE.md) for complete documentation.

**Last updated**: 2025-11-22
**Gateway version**: 1.0
