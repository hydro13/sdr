# Code Analysis Report - Phase 5.1 WebSocket Implementation

**Date**: 2025-11-23
**Time**: 2:15
**Analysis Type**: Pre-implementation code analysis
**Purpose**: Understand existing patterns before implementing Phase 5.1 Task 1 (WebSocket)

---

## 🔍 Existing WebSocket Infrastructure

### ✅ WebSocket Support Already Present

**File**: `sdr_web_server.py`

**Imports** (line 9-10):
```python
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Body, Request, status, Depends
```

**Existing WebSocket Endpoints** (lines 571-619):
1. `/ws` - Legacy ADS-B endpoint
2. `/ws/{app_id}` - App-specific routing (adsb, aprs)

**Pattern Analysis:**

```python
# Global client list (line 142-143)
connected_websockets: List[WebSocket] = []  # ADS-B clients
connected_aprs_websockets: List[WebSocket] = []  # APRS clients

# WebSocket handler (lines 591-604)
@app.websocket("/ws/{app_id}")
async def websocket_app(websocket: WebSocket, app_id: str):
    if app_id == "adsb":
        await websocket_adsb(websocket)
    # ... routing logic

async def websocket_adsb(websocket: WebSocket):
    await websocket.accept()  # 1. Accept connection
    connected_websockets.append(websocket)  # 2. Add to client list
    logger.info(f"[OK] WebSocket connected (ADS-B). Total clients: {len(connected_websockets)}")

    try:
        while True:
            # 3. Keep-alive loop (receive to prevent disconnect)
            await websocket.receive_text()
    except WebSocketDisconnect:
        # 4. Remove on disconnect
        if websocket in connected_websockets:
            connected_websockets.remove(websocket)
        logger.info(f"[OK] WebSocket disconnected (ADS-B). Total clients: {len(connected_websockets)}")
```

**Broadcasting Pattern** (lines 387-395):
```python
# In background task (aircraft_update_loop)
if connected_websockets:
    for ws in connected_websockets[:]:  # Copy list to avoid modification during iteration
        try:
            await ws.send_text(json.dumps(data))
        except:
            # Remove disconnected websocket
            if ws in connected_websockets:
                connected_websockets.remove(ws)
```

**✅ Conclusion**: We can REUSE this exact pattern for Gateway WebSocket!

---

## 📊 Current REST API Polling (gateway-dashboard.html)

### Polling Implementation (lines 330-427)

**Inline JavaScript** (embedded in HTML, not separate .js file):

```javascript
// Line 330-332: Polling intervals
setInterval(updateStatus, 2000);   // Every 2s
setInterval(updateClients, 3000);  // Every 3s
setInterval(updateRouting, 5000);  // Every 5s

// Line 334-357: Status polling
async function updateStatus() {
    try {
        const response = await fetch('/api/v1/gateway/status');
        const data = await response.json();

        if (data.status === 'ok') {
            const gw = data.gateway;
            // Update DOM elements
            document.getElementById('stat-status').textContent = gw.running ? 'Running' : 'Stopped';
            // ... more DOM updates
        }
    } catch (error) {
        addLog('error', 'Failed to fetch gateway status');
    }
}

// Line 359-383: Clients polling
async function updateClients() {
    const response = await fetch('/api/v1/gateway/clients');
    const data = await response.json();
    // ... update clients table
}

// Line 385-427: Routing polling
async function updateRouting() {
    const response = await fetch('/api/v1/gateway/routing');
    const data = await response.json();
    // ... update routing tabs
}
```

**addLog() Function** (lines 445-466):
```javascript
function addLog(level, message) {
    if (logsPaused) return;

    const time = new Date().toLocaleTimeString();
    const entry = document.createElement('div');
    entry.className = `log-entry ${level}`;
    entry.innerHTML = `
        <span class="log-time">[${time}]</span>
        <span class="log-message">${message}</span>
    `;

    const container = document.getElementById('logs-container');
    container.appendChild(entry);

    // Keep only last 100 entries
    while (container.children.length > 100) {
        container.removeChild(container.firstChild);
    }

    container.scrollTop = container.scrollHeight;  // Auto-scroll
}
```

**✅ Conclusion**: We need to REPLACE setInterval() calls with WebSocket message handlers!

---

## 🏗️ Gateway Control API (Existing Endpoints)

### 8 REST API Endpoints (lines 2037-2546)

**1. GET /api/v1/gateway/status** (line 2037):
```python
@app.get("/api/v1/gateway/status")
async def get_gateway_status(db: Session = Depends(get_db)):
    # Returns: running, uptime_seconds, hackrf_connected, client_count, config
    return {
        'status': 'ok',
        'gateway': {
            'running': is_running,
            'uptime_seconds': uptime_seconds,
            'started_at': gateway_started_at.isoformat() if gateway_started_at else None,
            'port': gateway_config['port'],
            'hackrf_connected': hackrf_connected,
            'client_count': recent_clients,
            'config': gateway_config
        }
    }
```

**2. GET /api/v1/gateway/clients** (line 2303):
```python
@app.get("/api/v1/gateway/clients")
async def get_gateway_clients(db: Session = Depends(get_db)):
    # Query database for connected clients (last 5 min)
    # Algorithm:
    # 1. Get all sdr_gateway_client_connected events (last 5 min)
    # 2. Get all sdr_gateway_client_disconnected events (last 5 min)
    # 3. Filter: connected but not disconnected = active clients
    return {
        'status': 'ok',
        'client_count': len(active_clients),
        'clients': [...]  # List of client dicts
    }
```

**3. GET /api/v1/gateway/routing** (line 2374):
```python
@app.get("/api/v1/gateway/routing")
async def get_gateway_routing(db: Session = Depends(get_db)):
    # Returns frequency history + wideband groups
    return {
        'status': 'ok',
        'routing': {
            'frequency_history': [...],  # Last 10 frequency changes
            'wideband_groups': [...],    # Last 5 wideband groups
            'time_slice_seconds': gateway_config['time_slice_seconds']
        }
    }
```

**Other Endpoints**:
- POST /api/v1/gateway/start (line 2119) - Start subprocess
- POST /api/v1/gateway/stop (line 2222) - Stop subprocess
- GET /api/v1/gateway/apps (line 2446) - Get enabled apps
- POST /api/v1/gateway/apps (line 2467) - Update enabled apps
- GET /api/v1/gateway/config (line 2524) - Get config
- POST /api/v1/gateway/config (line 2546) - Update config

**✅ Conclusion**: We can REUSE these functions in WebSocket background task!

---

## 📐 Gateway Configuration & Globals

### Global Variables (found throughout file)

**Gateway Process Management** (lines ~2050+):
```python
gateway_process = None  # subprocess.Popen instance
gateway_started_at = None  # datetime of start
gateway_config = {
    'port': 5053,
    'hackrf_sample_rate': 20000000,
    'time_slice_seconds': 1.0,
    'enabled_apps': ['adsb', 'aprs-rx']
}
```

**WebSocket Client Lists** (lines 142-143):
```python
connected_websockets: List[WebSocket] = []  # ADS-B clients
connected_aprs_websockets: List[WebSocket] = []  # APRS clients
```

**Background Task** (line 329):
```python
async def aircraft_update_loop():
    """Continuously read aircraft data and broadcast to all clients"""
    while True:
        # ... read data
        # Broadcast to all connected clients
        if connected_websockets:
            for ws in connected_websockets[:]:
                try:
                    await ws.send_text(json.dumps(data))
                except:
                    connected_websockets.remove(ws)
        await asyncio.sleep(2.0)  # Update interval
```

**✅ Conclusion**: We need to add gateway-specific global variables!

---

## 🎯 Implementation Plan - Task 1: WebSocket Real-time Updates

### Step 1: Add Global Variables (sdr_web_server.py)

**Location**: After line 143 (after existing WebSocket client lists)

```python
connected_gateway_websockets: List[WebSocket] = []  # Gateway WebSocket clients
```

### Step 2: Create WebSocket Endpoint (sdr_web_server.py)

**Location**: After line 619 (after existing WebSocket handlers)

```python
@app.websocket("/ws/gateway")
async def websocket_gateway(websocket: WebSocket):
    """WebSocket endpoint for SDR Gateway real-time updates"""
    await websocket.accept()
    connected_gateway_websockets.append(websocket)
    logger.info(f"[OK] Gateway WebSocket connected. Total clients: {len(connected_gateway_websockets)}")

    try:
        while True:
            # Keep connection alive (client will receive data from broadcast)
            await websocket.receive_text()
    except WebSocketDisconnect:
        if websocket in connected_gateway_websockets:
            connected_gateway_websockets.remove(websocket)
        logger.info(f"[OK] Gateway WebSocket disconnected. Total clients: {len(connected_gateway_websockets)}")
```

**Pattern**: EXACT COPY of websocket_adsb() pattern (lines 591-604)

### Step 3: Create Background Task (sdr_web_server.py)

**Location**: After aircraft_update_loop() (~line 430)

```python
async def gateway_update_loop():
    """Continuously push gateway status/clients/routing to all WebSocket clients"""
    while True:
        try:
            if connected_gateway_websockets:
                # Get status data (reuse existing function logic)
                db = next(get_db())

                # 1. Get status (from get_gateway_status logic)
                status_data = await get_gateway_status_data(db)

                # 2. Get clients (from get_gateway_clients logic)
                clients_data = await get_gateway_clients_data(db)

                # 3. Get routing (from get_gateway_routing logic)
                routing_data = await get_gateway_routing_data(db)

                # Broadcast combined data
                message = {
                    'type': 'update',
                    'timestamp': datetime.now().isoformat(),
                    'status': status_data,
                    'clients': clients_data,
                    'routing': routing_data
                }

                # Broadcast to all connected clients
                for ws in connected_gateway_websockets[:]:
                    try:
                        await ws.send_text(json.dumps(message))
                    except:
                        if ws in connected_gateway_websockets:
                            connected_gateway_websockets.remove(ws)

        except Exception as e:
            logger.error(f"[ERROR] Gateway update loop: {e}")

        await asyncio.sleep(1.0)  # Push every 1 second
```

**Pattern**: EXACT COPY of aircraft_update_loop() pattern (lines 329-430)

### Step 4: Start Background Task (sdr_web_server.py)

**Location**: In startup event (find @app.on_event("startup"))

```python
@app.on_event("startup")
async def startup_event():
    # ... existing startup code

    # Start gateway update loop
    asyncio.create_task(gateway_update_loop())
```

### Step 5: Update gateway-dashboard.html JavaScript

**Location**: Replace setInterval() calls (lines 330-332)

**OLD CODE** (REMOVE):
```javascript
setInterval(updateStatus, 2000);
setInterval(updateClients, 3000);
setInterval(updateRouting, 5000);
```

**NEW CODE**:
```javascript
// WebSocket connection
let gatewayWs = null;
let reconnectInterval = null;

function connectWebSocket() {
    gatewayWs = new WebSocket('ws://localhost:5051/ws/gateway');

    gatewayWs.onopen = () => {
        addLog('success', 'WebSocket connected');
        clearInterval(reconnectInterval);
        reconnectInterval = null;
    };

    gatewayWs.onmessage = (event) => {
        const data = JSON.parse(event.data);

        // Update DOM based on message type
        if (data.status) {
            updateStatusFromWebSocket(data.status);
        }
        if (data.clients) {
            updateClientsFromWebSocket(data.clients);
        }
        if (data.routing) {
            updateRoutingFromWebSocket(data.routing);
        }
    };

    gatewayWs.onerror = (error) => {
        addLog('error', 'WebSocket error');
    };

    gatewayWs.onclose = () => {
        addLog('warning', 'WebSocket disconnected - reconnecting...');
        // Auto-reconnect every 2 seconds
        if (!reconnectInterval) {
            reconnectInterval = setInterval(connectWebSocket, 2000);
        }
    };
}

// Connect on page load
connectWebSocket();
```

**MODIFY EXISTING FUNCTIONS** (keep same names, change implementation):
```javascript
// OLD: async function updateStatus() { await fetch(...) }
// NEW: function updateStatusFromWebSocket(statusData) { ... }

function updateStatusFromWebSocket(statusData) {
    // SAME DOM update logic, but data comes from WebSocket instead of fetch
    const gw = statusData.gateway;
    document.getElementById('stat-status').textContent = gw.running ? 'Running' : 'Stopped';
    // ... rest of DOM updates
}

function updateClientsFromWebSocket(clientsData) {
    // SAME logic as old updateClients(), but data parameter instead of fetch
    const tbody = document.getElementById('clients-tbody');
    // ... rest of DOM updates
}

function updateRoutingFromWebSocket(routingData) {
    // SAME logic as old updateRouting(), but data parameter instead of fetch
    const routing = routingData.routing;
    // ... rest of DOM updates
}
```

### Step 6: Keep REST Endpoints for Control Actions

**IMPORTANT**: Keep POST endpoints for user actions (Start/Stop buttons)

**Keep as-is**:
- POST /api/v1/gateway/start
- POST /api/v1/gateway/stop
- POST /api/v1/gateway/apps
- POST /api/v1/gateway/config

**Reason**: Control actions should remain REST POST, only MONITORING data moves to WebSocket

---

## 📊 Performance Comparison

### Current (REST Polling)

**Requests per minute**:
- Status: 30 requests/min (every 2s)
- Clients: 20 requests/min (every 3s)
- Routing: 12 requests/min (every 5s)
- **Total**: 62 requests/min = 3,720 requests/hour

**Latency**: 2-5 seconds (polling interval)

**Bandwidth**: ~5KB/second (JSON responses)

### Future (WebSocket Push)

**Requests per minute**:
- WebSocket push: 60 messages/min (every 1s)
- Control actions: 1-2 requests/min (user-initiated)
- **Total**: ~62 messages/min (similar to polling)

**Latency**: <500ms (instant push)

**Bandwidth**: ~3KB/second (JSON messages, no HTTP overhead)

**Improvement**:
- ✅ Latency: 4-10x faster (500ms vs 2-5s)
- ✅ Bandwidth: ~40% reduction (no HTTP headers on every request)
- ✅ Server load: Lower (push vs poll = no wasted requests)

---

## ✅ Code Reuse Opportunities

### 1. WebSocket Pattern (100% Reusable)

**From**: `websocket_adsb()` (lines 591-604)
**To**: `websocket_gateway()` (new)
**Reuse**: Exact same pattern (accept, append, keep-alive, remove on disconnect)

### 2. Background Task Pattern (100% Reusable)

**From**: `aircraft_update_loop()` (lines 329-430)
**To**: `gateway_update_loop()` (new)
**Reuse**: Exact same pattern (while True, broadcast to all clients, asyncio.sleep)

### 3. Data Fetching Logic (90% Reusable)

**From**: Existing REST endpoint functions
**To**: Background task helper functions
**Changes**: Extract data logic into reusable functions

**Example**:
```python
# OLD (REST endpoint):
@app.get("/api/v1/gateway/status")
async def get_gateway_status(db: Session = Depends(get_db)):
    # ... data logic
    return {'status': 'ok', 'gateway': {...}}

# NEW (extract data logic):
async def get_gateway_status_data(db: Session):
    # Same logic, return data dict only
    return {'running': ..., 'uptime': ..., ...}

# REST endpoint becomes wrapper:
@app.get("/api/v1/gateway/status")
async def get_gateway_status(db: Session = Depends(get_db)):
    data = await get_gateway_status_data(db)
    return {'status': 'ok', 'gateway': data}

# Background task uses data function:
async def gateway_update_loop():
    db = next(get_db())
    status_data = await get_gateway_status_data(db)
    # ... broadcast status_data
```

### 4. DOM Update Logic (100% Reusable)

**From**: Current `updateStatus()`, `updateClients()`, `updateRouting()`
**To**: Renamed functions with data parameter
**Reuse**: Exact same DOM manipulation, just rename and change data source

---

## 🧪 Testing Strategy

### Unit Tests

1. **WebSocket Connection Test**:
   - Connect to ws://localhost:5051/ws/gateway
   - Verify accepted
   - Verify added to connected_gateway_websockets list

2. **WebSocket Disconnect Test**:
   - Connect, then disconnect
   - Verify removed from connected_gateway_websockets list

3. **Message Broadcast Test**:
   - Connect 3 clients
   - Trigger gateway_update_loop()
   - Verify all 3 clients receive message

### Integration Tests

1. **End-to-end Status Update**:
   - Start gateway via POST /api/v1/gateway/start
   - Connect WebSocket
   - Wait for status message
   - Verify status.gateway.running === true

2. **Reconnect Test**:
   - Connect WebSocket
   - Restart web-server
   - Verify client auto-reconnects within 2s

### Browser Tests

1. **DevTools Network Tab**:
   - Open gateway-dashboard.html
   - Check Network → WS tab
   - Verify ws://localhost:5051/ws/gateway active
   - Verify no polling requests (no GET /api/v1/gateway/status every 2s)

2. **Latency Test**:
   - Start gateway
   - Measure time from start to "Running" status in dashboard
   - Verify < 500ms

---

## 🚨 Potential Issues & Solutions

### Issue 1: Database Session in Background Task

**Problem**: Background task needs database session, but no request context

**Solution**: Use `next(get_db())` to get session manually

```python
async def gateway_update_loop():
    while True:
        db = next(get_db())
        try:
            # ... use db
        finally:
            db.close()  # Clean up session
```

### Issue 2: Circular Import (if extracting data functions)

**Problem**: Moving data logic to separate functions might cause imports

**Solution**: Keep all code in sdr_web_server.py (no new files)

### Issue 3: WebSocket Message Size

**Problem**: Large routing history might exceed message size

**Solution**: Limit data (already done: last 10 frequency changes, last 5 wideband groups)

### Issue 4: Browser WebSocket Auto-close on Idle

**Problem**: Some browsers close idle WebSocket connections

**Solution**: Server sends ping/keep-alive (already handled by receive_text() loop)

---

## 📝 Files to Modify

### 1. sdr_web_server.py

**Changes**:
- Add `connected_gateway_websockets` global (1 line)
- Add `@app.websocket("/ws/gateway")` endpoint (~15 lines)
- Add `async def gateway_update_loop()` background task (~50 lines)
- Add task start in startup event (1 line)
- Extract data logic from REST endpoints to helper functions (~30 lines)

**Total**: ~97 lines added/modified

### 2. static/gateway-dashboard.html

**Changes**:
- Remove setInterval() calls (3 lines removed)
- Add WebSocket connection code (~40 lines)
- Rename updateStatus/updateClients/updateRouting functions (~10 lines changed)
- Add WebSocket message handlers (~20 lines)

**Total**: ~70 lines added/modified, 3 lines removed

---

## ⏱️ Estimated Implementation Time

**Traditional Estimate**: 2-3 hours
**Claude Code Reality**: 15-20 minutes (10-12x faster)

**Breakdown**:
1. Add WebSocket endpoint (5 min)
2. Add background task (5 min)
3. Update HTML JavaScript (5 min)
4. Test in browser (5 min)

**Total**: ~20 minutes

---

## ✅ Ready to Implement

**Pre-flight Checklist**:
- ✅ Existing WebSocket pattern understood
- ✅ Current polling implementation analyzed
- ✅ Gateway API endpoints documented
- ✅ Implementation plan created
- ✅ Testing strategy defined
- ✅ Potential issues identified
- ✅ Code reuse opportunities mapped

**Next Step**: Begin implementation (Optie 1: Start Phase 5.1)

---

**Document Version**: 1.0
**Author**: Claude Code Gen 10
**Date**: 2025-11-23
**Time**: 2:15
**Status**: Analysis Complete - Ready for Implementation
