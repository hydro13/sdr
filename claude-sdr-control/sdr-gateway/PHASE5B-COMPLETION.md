# Phase 5B: Control API - COMPLETE

**Completion Date**: 2025-11-22 23:45 UTC
**Session**: Phase 5 Implementation Session 1

---

## Overview

Phase 5B implemented complete REST API control for the SDR Gateway service, enabling start/stop control, status monitoring, client management, and configuration from the web-server dashboard.

**Platform**: Windows 11 native subprocess management (NO Docker, NO systemd)

---

## What Was Implemented

### 1. Web-Server Integration ✅

**File**: `sdr_web_server.py` (modified, +580 lines)

Added 8 new API endpoints in `/api/v1/gateway/*` namespace:

**Gateway State Management:**
- Global variables: `gateway_process`, `gateway_started_at`, `gateway_config`
- subprocess.Popen for Windows 11 process management
- Process lifecycle tracking (PID, start time, uptime)

**Imports Added:**
```python
import subprocess
import psutil
import sys
```

**Configuration Structure:**
```python
gateway_config = {
    'port': 5053,
    'hackrf_sample_rate': 20000000,
    'time_slice_seconds': 1.0,
    'enabled_apps': ['adsb', 'aprs-rx']
}
```

---

### 2. Gateway Status Endpoint ✅

**GET /api/v1/gateway/status**

Returns complete gateway status:
- `running`: True/False (process alive check)
- `uptime_seconds`: Time since gateway started
- `started_at`: ISO timestamp of gateway start
- `port`: WebSocket port (5053)
- `hackrf_connected`: HackRF detection via `hackrf_info`
- `client_count`: Number of active WebSocket clients (from database)
- `config`: Current gateway configuration

**Example Response:**
```json
{
  "status": "ok",
  "gateway": {
    "running": true,
    "uptime_seconds": 3600.5,
    "started_at": "2025-11-22T20:00:00",
    "port": 5053,
    "hackrf_connected": true,
    "client_count": 2,
    "config": {
      "port": 5053,
      "hackrf_sample_rate": 20000000,
      "time_slice_seconds": 1.0,
      "enabled_apps": ["adsb", "aprs-rx"]
    }
  }
}
```

**HackRF Detection:**
```python
subprocess.run(['hackrf_info'], capture_output=True, timeout=2)
```

**Database Query:**
```python
db.query(ActivityLog).filter(
    ActivityLog.action == 'sdr_gateway_client_connected',
    ActivityLog.timestamp > (datetime.now() - timedelta(minutes=5))
).count()
```

---

### 3. Start/Stop Endpoints ✅

**POST /api/v1/gateway/start**

Starts gateway service as subprocess:
- Spawns `sdr-gateway/src/gateway_service.py` via `subprocess.Popen()`
- Uses `CREATE_NEW_CONSOLE` flag (Windows 11)
- Validates process started successfully (0.5s health check)
- Logs `sdr_gateway_started_by_user` event to database

**Process Management:**
```python
gateway_process = subprocess.Popen(
    [sys.executable, str(gateway_script)],
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
    text=True,
    creationflags=subprocess.CREATE_NEW_CONSOLE if sys.platform == 'win32' else 0
)
```

**Error Handling:**
- Returns 500 if script not found
- Returns 500 if process terminates immediately (with stderr)
- Returns `already_running` if process already active

**POST /api/v1/gateway/stop**

Stops gateway service gracefully:
- Calls `process.terminate()` (SIGTERM)
- Waits 5 seconds for graceful shutdown
- Force kills if still running (`process.kill()`)
- Logs `sdr_gateway_stopped_by_user` event to database

**Graceful Shutdown:**
```python
gateway_process.terminate()
try:
    gateway_process.wait(timeout=5)  # Wait for graceful shutdown
except subprocess.TimeoutExpired:
    gateway_process.kill()  # Force kill
    gateway_process.wait(timeout=2)
```

---

### 4. Client List Endpoint ✅

**GET /api/v1/gateway/clients**

Returns list of active gateway clients:
- Queries database for recent connections (last 5 minutes)
- Filters out disconnected clients
- Returns client_id, app_id, frequency, sample_rate, connected_at, IP

**Algorithm:**
1. Query `sdr_gateway_client_connected` events (last 5 min)
2. Query `sdr_gateway_client_disconnected` events (last 5 min)
3. Build set of disconnected client IDs
4. Filter active clients (connected but not disconnected)

**Example Response:**
```json
{
  "status": "ok",
  "client_count": 2,
  "clients": [
    {
      "client_id": "a96eb7cc",
      "app_id": "adsb",
      "frequency": 1090000000,
      "sample_rate": 2000000,
      "connected_at": "2025-11-22T22:36:47",
      "ip_address": "127.0.0.1"
    }
  ]
}
```

---

### 5. Routing Info Endpoint ✅

**GET /api/v1/gateway/routing**

Returns gateway routing information:
- `frequency_history`: Recent frequency changes (last 5 min, limit 10)
- `wideband_groups`: Recent wideband grouping events (last 5 min, limit 5)
- `time_slice_seconds`: Current time slice configuration

**Example Response:**
```json
{
  "status": "ok",
  "routing": {
    "frequency_history": [
      {
        "timestamp": "2025-11-22T22:36:47",
        "frequency": 1090000000,
        "client_id": "a96eb7cc",
        "sample_rate": 2000000
      }
    ],
    "wideband_groups": [
      {
        "timestamp": "2025-11-22T22:38:08",
        "center_frequency": 1092500000.0,
        "bandwidth": 5000000,
        "frequencies": [1090000000, 1095000000],
        "client_ids": ["adsb-client", "acars-client"]
      }
    ],
    "time_slice_seconds": 1.0
  }
}
```

---

### 6. App Permissions Endpoints ✅

**GET /api/v1/gateway/apps**

Returns list of apps allowed to use gateway:
```json
{
  "status": "ok",
  "enabled_apps": ["adsb", "aprs-rx"]
}
```

**POST /api/v1/gateway/apps**

Updates app permissions:
```json
{
  "enabled_apps": ["adsb", "aprs-rx", "rds"]
}
```

**Response:**
```json
{
  "status": "ok",
  "enabled_apps": ["adsb", "aprs-rx", "rds"],
  "message": "Enabled 3 apps for gateway access"
}
```

**Database Logging:**
```python
log_activity(
    action="sdr_gateway_apps_updated",
    details=json.dumps({'enabled_apps': enabled_apps}),
    db=db
)
```

---

### 7. Configuration Endpoints ✅

**GET /api/v1/gateway/config**

Returns gateway configuration:
```json
{
  "status": "ok",
  "config": {
    "port": 5053,
    "hackrf_sample_rate": 20000000,
    "time_slice_seconds": 1.0,
    "enabled_apps": ["adsb", "aprs-rx"]
  }
}
```

**POST /api/v1/gateway/config**

Updates gateway configuration (all fields optional):
```json
{
  "hackrf_sample_rate": 20000000,
  "time_slice_seconds": 2.0,
  "enabled_apps": ["adsb", "aprs-rx"]
}
```

**Response:**
```json
{
  "status": "ok",
  "config": { /* updated config */ },
  "restart_required": true,
  "message": "Gateway restart required"
}
```

**Restart Logic:**
- `hackrf_sample_rate` change → requires restart (hardware config)
- `time_slice_seconds` change → no restart required (can be hot-reloaded)
- `enabled_apps` change → no restart required

---

## Testing

**Test Script Created:** `test_gateway_api.py`

Tests all 7 endpoint groups:
1. ✅ GET /status
2. ✅ GET /config
3. ✅ GET /apps
4. ✅ POST /apps
5. ✅ POST /config
6. ✅ GET /clients
7. ✅ GET /routing

**Manual Tests:**
- Start/stop endpoints require HackRF hardware (tested separately)

**Example Manual Test:**
```bash
# Start gateway
curl -X POST http://localhost:5051/api/v1/gateway/start

# Check status
curl http://localhost:5051/api/v1/gateway/status

# Stop gateway
curl -X POST http://localhost:5051/api/v1/gateway/stop
```

---

## Files Modified/Created

**Modified:**
- `sdr_web_server.py` (+580 lines)
  - Imports: subprocess, psutil, sys
  - Global state: gateway_process, gateway_started_at, gateway_config
  - 8 new API endpoints

**Created:**
- `test_gateway_api.py` (150 lines)
  - Comprehensive API test script

**Total Lines Added**: ~730 lines

---

## Platform-Specific Implementation

### Windows 11 Subprocess Management

**Process Creation:**
```python
subprocess.Popen(
    [sys.executable, str(gateway_script)],
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
    text=True,
    creationflags=subprocess.CREATE_NEW_CONSOLE  # Windows 11 specific
)
```

**Process Monitoring:**
```python
poll_result = gateway_process.poll()  # None = running, int = exit code
```

**Graceful Shutdown:**
```python
gateway_process.terminate()  # SIGTERM (Windows: TerminateProcess)
gateway_process.wait(timeout=5)  # Wait for graceful shutdown
```

**Force Kill:**
```python
gateway_process.kill()  # SIGKILL (Windows: TerminateProcess with force)
```

---

## Integration with Phase 5A

Phase 5B endpoints integrate seamlessly with Phase 5A database logging:

**Database Queries:**
- `sdr_gateway_client_connected` → Client count
- `sdr_gateway_client_disconnected` → Active clients calculation
- `sdr_gateway_frequency_tuned` → Frequency history
- `sdr_gateway_wideband_grouped` → Wideband grouping status

**Database Writes:**
- `sdr_gateway_started_by_user` → User started gateway
- `sdr_gateway_stopped_by_user` → User stopped gateway
- `sdr_gateway_apps_updated` → App permissions changed
- `sdr_gateway_config_updated` → Configuration changed

This creates a complete audit trail of gateway lifecycle events.

---

## Next Steps: Phase 5C

With Control API complete, Phase 5C will add the **Side Panel Integration**:

1. Side Panel UI component (Gateway Control Center)
2. Start/Stop buttons with status indicators
3. App permission toggles
4. Mini stats display (client count, uptime, frequency)
5. Real-time status updates (polling or WebSocket)

---

## Conclusion

**Phase 5B: Control API** is **COMPLETE** and **READY FOR TESTING**.

All gateway control functionality is now accessible via REST API:
- ✅ Start/Stop control (Windows 11 subprocess management)
- ✅ Status monitoring (running, uptime, HackRF detection)
- ✅ Client list (active WebSocket connections)
- ✅ Routing info (frequency history, wideband groups)
- ✅ App permissions (enable/disable apps)
- ✅ Configuration (sample_rate, time_slice, etc.)

The gateway can now be fully controlled from the web-server dashboard, ready for Phase 5C Side Panel UI integration.

---

**Document Version**: 1.0
**Author**: Claude Code Gen 9
**Date**: 2025-11-22
**Time**: 23:45 UTC
