# Serial Gateway API Reference

Complete API documentation for the PortaPack H2 Serial Gateway.

## Connection

**WebSocket URL:** `ws://localhost:5052/portapack`

**Protocol:** JSON messages

```python
import websockets
import json

uri = "ws://localhost:5052/portapack"
async with websockets.connect(uri) as ws:
    # Send request
    await ws.send(json.dumps({
        "action": "start_app",
        "app_name": "adsbrx"
    }))

    # Receive response
    response = json.loads(await ws.recv())
```

## Message Format

### Request
```json
{
    "action": "<action_name>",
    "<param1>": "<value1>",
    "<param2>": "<value2>"
}
```

### Response
```json
{
    "status": "ok|error",
    "...": "action-specific fields"
}
```

---

## Actions

### 1. start_app

Start an application on the H2.

**Request:**
```json
{
    "action": "start_app",
    "app_name": "adsbrx"
}
```

**Parameters:**
- `app_name` (string) - App to start (e.g., "adsbrx", "aprsrx")

**Response:**
```json
{
    "status": "ok",
    "app": "adsbrx",
    "response": "appstart adsbrx\nok\nch>"
}
```

**Timing:** ~10.6s (app load time)

**Example:**
```python
await ws.send(json.dumps({
    "action": "start_app",
    "app_name": "adsbrx"
}))
```

---

### 2. raw_command

Send any raw command to the H2 serial console.

**Request:**
```json
{
    "action": "raw_command",
    "command": "button 4"
}
```

**Parameters:**
- `command` (string) - Any H2 command (see [Available Commands](#available-commands))

**Response:**
```json
{
    "status": "ok",
    "command": "button 4",
    "response": "button 4\nok\nch>"
}
```

**Timing:**
- Button/keyboard/touch: ~0.4s (fast timeout)
- Other commands: 0.5-5s (default timeout)

**Example:**
```python
# Button press
await ws.send(json.dumps({
    "action": "raw_command",
    "command": "button 4"  # UP button
}))

# Keyboard command
await ws.send(json.dumps({
    "action": "raw_command",
    "command": "keyboard ENTER"
}))

# Any other command
await ws.send(json.dumps({
    "action": "raw_command",
    "command": "help"
}))
```

---

### 3. get_ui_state

Retrieve current UI elements from the H2 screen.

**Request:**
```json
{
    "action": "get_ui_state"
}
```

**Response:**
```json
{
    "status": "ok",
    "element_count": 5,
    "elements": [
        {
            "name": "[OptionsField*] options",
            "value": "144 ,145 ,146; selected: 144"
        },
        {
            "name": "[Text]  78",
            "value": "13:37"
        }
    ],
    "raw_response": "..."
}
```

**Timing:** ~2s

**Example:**
```python
await ws.send(json.dumps({
    "action": "get_ui_state"
}))
response = json.loads(await ws.recv())
print(f"Found {response['element_count']} UI elements")
```

---

### 4. set_aprs_region

Set the APRS region (requires APRS app to be running).

**Request:**
```json
{
    "action": "set_aprs_region",
    "region_id": 0
}
```

**Parameters:**
- `region_id` (int) - Region index (0-9)

**Response:**
```json
{
    "status": "ok",
    "region_id": 0,
    "response": "..."
}
```

**Timing:** ~1s

**Region IDs:**
- 0: Manual
- 1: North America
- 2: New Zealand
- 3: Japan
- 4: Philippines
- 5: Europe
- 6: Thailand
- 7: Australia
- 8: Brazil
- 9: ISS

---

## Available Commands

The H2 supports 50+ serial commands. Here are the most useful:

### Button Commands
```
button 1  # RIGHT (physical button)
button 2  # LEFT (physical button)
button 3  # DOWN (physical button)
button 4  # UP (physical button)
button 5  # SELECT/ENTER (physical button)
button 6  # DFU (physical button)
```

### Keyboard Commands
```
keyboard UP
keyboard DOWN
keyboard LEFT
keyboard RIGHT
keyboard ENTER
keyboard ESC
```

### App Management
```
appstart <appname>  # Start app (e.g., "appstart adsbrx")
applist             # List all apps
```

### System Commands
```
help      # List all commands
version   # Show firmware version
ls        # List files
cd <dir>  # Change directory
```

### Touch Commands
```
touch <x> <y>  # Touch screen at coordinates
```

**Get complete list:**
```python
await ws.send(json.dumps({
    "action": "raw_command",
    "command": "help"
}))
```

---

## Exit Sequences

Different apps require different button sequences to exit:

### ADS-B RX
```
UP → LEFT → ENTER → ENTER
```

**Python:**
```python
for cmd in ["button 4", "button 2", "button 5", "button 5"]:
    await ws.send(json.dumps({"action": "raw_command", "command": cmd}))
    await ws.recv()
    await asyncio.sleep(0.3)
```

**Timing:** ~2.5s

### APRS RX
```
UP → LEFT (6×) → ENTER → ENTER
```

**Python:**
```python
# UP once
await ws.send(json.dumps({"action": "raw_command", "command": "button 4"}))
await ws.recv()

# LEFT six times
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

**Timing:** ~6.3s

---

## Error Handling

### Error Response Format
```json
{
    "status": "error",
    "error": "Error description",
    "...": "additional fields"
}
```

### Common Errors

**1. Not Connected**
```json
{
    "status": "error",
    "response": "ERROR: Not connected to PortaPack"
}
```

**Solution:** Check COM3 is available, restart gateway.

**2. Command Failed**
```json
{
    "status": "error",
    "response": "ERROR: Cannot configure port, something went wrong."
}
```

**Solution:** Gateway will auto-reconnect. Retry command.

**3. Unknown Action**
```json
{
    "status": "error",
    "error": "Unknown action: xyz"
}
```

**Solution:** Check action name spelling.

---

## Connection Management

### Auto-Reconnect

The gateway automatically reconnects on serial errors:

1. Detects serial failure
2. Closes old connection
3. Reopens COM3
4. Resumes operation

**No action needed from clients.**

### Client Lifecycle

**Connect:**
```python
ws = await websockets.connect('ws://localhost:5052/portapack')
```

**Send/Receive:**
```python
await ws.send(json.dumps(request))
response = json.loads(await ws.recv())
```

**Disconnect:**
```python
await ws.close()  # Or use async with context manager
```

**Context Manager (Recommended):**
```python
async with websockets.connect(uri) as ws:
    # Automatic cleanup on exit
    await ws.send(...)
    response = await ws.recv()
```

---

## Performance Tips

### 1. Batch Commands

**Bad** (slow):
```python
for i in range(10):
    await ws.send(json.dumps({"action": "raw_command", "command": f"button {i}"}))
    await ws.recv()
    await asyncio.sleep(1)  # Unnecessary delay
```

**Good** (fast):
```python
for i in range(10):
    await ws.send(json.dumps({"action": "raw_command", "command": f"button {i}"}))
    await ws.recv()
    await asyncio.sleep(0.3)  # Minimal delay
```

### 2. Use Fast Commands

Button/keyboard commands use 0.1s serial timeout (18× faster!).

### 3. Reuse Connections

**Bad:**
```python
for i in range(10):
    async with websockets.connect(uri) as ws:  # New connection each time!
        await ws.send(...)
```

**Good:**
```python
async with websockets.connect(uri) as ws:  # One connection
    for i in range(10):
        await ws.send(...)
```

---

## Complete Example

```python
import asyncio
import websockets
import json

async def main():
    uri = "ws://localhost:5052/portapack"

    async with websockets.connect(uri) as ws:
        # 1. Start ADS-B app
        print("Starting ADS-B...")
        await ws.send(json.dumps({
            "action": "start_app",
            "app_name": "adsbrx"
        }))
        response = json.loads(await ws.recv())
        print(f"Status: {response['status']}")

        await asyncio.sleep(2)  # Let app load

        # 2. Get UI state
        print("\nGetting UI state...")
        await ws.send(json.dumps({
            "action": "get_ui_state"
        }))
        response = json.loads(await ws.recv())
        print(f"UI elements: {response['element_count']}")

        # 3. Press UP button
        print("\nPressing UP...")
        await ws.send(json.dumps({
            "action": "raw_command",
            "command": "button 4"
        }))
        response = json.loads(await ws.recv())
        print(f"Button response: {response['response']}")

        # 4. Exit to menu
        print("\nExiting to menu...")
        for cmd in ["button 4", "button 2", "button 5", "button 5"]:
            await ws.send(json.dumps({
                "action": "raw_command",
                "command": cmd
            }))
            await ws.recv()
            await asyncio.sleep(0.3)

        print("\nDone!")

if __name__ == "__main__":
    asyncio.run(main())
```

---

## Troubleshooting

### Gateway Won't Start

**Error:** `PermissionError: Toegang geweigerd`

**Cause:** Another process has COM3 open.

**Solution:**
1. Close all apps using COM3
2. Restart gateway

### Slow Commands

**Symptom:** Commands take 5-10 seconds

**Cause:** Not using fast timeout

**Solution:** Use `button`/`keyboard`/`touch` commands (auto-optimized)

### Connection Refused

**Error:** `Connection refused on port 5052`

**Cause:** Gateway not running

**Solution:**
```bash
python gateway_service.py
```

### Unexpected Responses

**Symptom:** H2 returns "?" or error

**Cause:** Invalid command or wrong app state

**Solution:**
- Check command spelling
- Verify app is running (if needed)
- Use `help` to list valid commands

---

**Last updated:** 2025-11-22
**Gateway version:** 1.0
**Tested with:** PortaPack H2 + Mayhem firmware
