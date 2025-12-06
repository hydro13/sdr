# SDR Gateway - Manual UI Testing Checklist

**Test Date**: 2025-11-23 00:04 UTC
**Test Environment**: Windows 11, Browser (Chrome/Edge/Firefox)
**Web-Server**: http://localhost:5051
**Gateway**: localhost:5053

---

## Prerequisites

**Before Testing:**
- [x] Web-server running on port 5051
- [x] All API endpoints verified (5/5 GET endpoints working)
- [x] Encoding fix applied (UTF-8 for emoji support)
- [x] Database initialized (`data/sdr.db`)
- [ ] Browser opened to http://localhost:5051

---

## Test Suite 1: Side Panel (Phase 5C)

**URL**: http://localhost:5051/dashboard

### Test 1.1: Side Panel Visibility ⏳
**Steps:**
1. Open http://localhost:5051/dashboard in browser
2. Look at left sidebar
3. Locate "🔌 SDR Gateway" section

**Expected:**
- ✅ Section appears in sidebar (between Stats and Recent Activity)
- ✅ Status indicator visible (red dot = stopped)
- ✅ "Start" and "Stop" buttons visible
- ✅ Mini stats block visible (Clients, HackRF, Port)
- ✅ App permissions list visible (6 apps)
- ✅ "📊 View Details" link visible

**Notes:** ___________________________________________

---

### Test 1.2: Gateway Start from Sidebar ⏳
**Steps:**
1. Click "▶️ Start" button in sidebar
2. Wait 2-3 seconds for status update
3. Observe status indicator change

**Expected:**
- ✅ Status dot turns green
- ✅ Status text changes to "Running"
- ✅ Uptime appears (e.g., "3s", "1m 45s")
- ✅ "Start" button becomes disabled
- ✅ "Stop" button becomes enabled
- ✅ Mini stats update (Port: 5053, HackRF status)

**Notes:** ___________________________________________

---

### Test 1.3: Real-time Polling (2s interval) ⏳
**Steps:**
1. Keep sidebar visible with gateway running
2. Wait 10 seconds
3. Observe uptime counter

**Expected:**
- ✅ Uptime increments every 2 seconds
- ✅ No page refresh required
- ✅ Counter shows increasing time (10s → 12s → 14s...)

**Notes:** ___________________________________________

---

### Test 1.4: Gateway Stop from Sidebar ⏳
**Steps:**
1. Click "⏹️ Stop" button in sidebar
2. Wait 2-3 seconds for status update
3. Observe status indicator change

**Expected:**
- ✅ Status dot turns red
- ✅ Status text changes to "Stopped"
- ✅ Uptime disappears
- ✅ "Stop" button becomes disabled
- ✅ "Start" button becomes enabled

**Notes:** ___________________________________________

---

### Test 1.5: App Permissions Toggle ⏳
**Steps:**
1. Locate "App Permissions" list in sidebar
2. Find "rds" app toggle (should be disabled)
3. Click the toggle switch to enable
4. Wait 1 second

**Expected:**
- ✅ Toggle animates to "enabled" state (green)
- ✅ Label changes to "Enabled"
- ✅ API call succeeds (check browser DevTools Network tab)
- ✅ Next status poll reflects change

**Notes:** ___________________________________________

---

### Test 1.6: Navigation to Dedicated Dashboard ⏳
**Steps:**
1. Click "📊 View Details" link in sidebar
2. Observe browser navigation

**Expected:**
- ✅ Browser navigates to http://localhost:5051/gateway-dashboard
- ✅ Dedicated dashboard page loads
- ✅ No errors in browser console

**Notes:** ___________________________________________

---

## Test Suite 2: Dedicated Dashboard (Phase 5D)

**URL**: http://localhost:5051/gateway-dashboard

### Test 2.1: Dashboard Layout ⏳
**Steps:**
1. Open http://localhost:5051/gateway-dashboard
2. Observe page layout

**Expected:**
- ✅ Navbar with gateway status (center) and Start/Stop buttons (right)
- ✅ Two-column layout:
  - Left: Stats, App Permissions, Configuration (400px fixed)
  - Right: Clients, Routing, Logs (flexible width)
- ✅ All 6 cards visible:
  1. 📊 Gateway Stats
  2. 🔌 App Permissions
  3. ⚙️ Configuration
  4. 👥 Active Clients
  5. 🔀 Routing Information
  6. 📜 Gateway Logs
- ✅ VSCode Dark theme styling

**Notes:** ___________________________________________

---

### Test 2.2: Stats Card (6 stats) ⏳
**Steps:**
1. Locate "📊 Gateway Stats" card
2. Verify all 6 stats are visible

**Expected:**
- ✅ Status: "Stopped" (red) or "Running" (green)
- ✅ Uptime: "--" (stopped) or time format (running)
- ✅ Clients: "0" (no clients connected)
- ✅ HackRF: "✗ Disconnected" (red, expected)
- ✅ Port: "5053"
- ✅ Sample Rate: "20 MSPS"

**Notes:** ___________________________________________

---

### Test 2.3: Start Gateway from Navbar ⏳
**Steps:**
1. Click "▶️ Start" button in navbar (top-right)
2. Wait 2-3 seconds
3. Observe all stat updates

**Expected:**
- ✅ Button shows "Starting..." briefly
- ✅ Status changes to "Running" (green)
- ✅ Uptime appears and starts counting
- ✅ Navbar status indicator turns green
- ✅ "Start" button becomes disabled
- ✅ "Stop" button becomes enabled
- ✅ Log entry appears: "[00:XX:XX] Gateway started on port 5053"

**Notes:** ___________________________________________

---

### Test 2.4: Stats Real-time Updates (2s polling) ⏳
**Steps:**
1. Keep dashboard open with gateway running
2. Wait 10 seconds
3. Watch stats card

**Expected:**
- ✅ Uptime increments every 2 seconds
- ✅ All stats remain consistent
- ✅ No page flicker or reload

**Notes:** ___________________________________________

---

### Test 2.5: Clients Table (Empty State) ⏳
**Steps:**
1. Scroll to "👥 Active Clients" card
2. Observe table contents

**Expected:**
- ✅ Table headers visible: Client ID, App, Frequency, Sample Rate, Connected
- ✅ Empty state message: "No active clients"
- ✅ No errors

**Notes:** ___________________________________________

---

### Test 2.6: Routing Tabs ⏳
**Steps:**
1. Locate "🔀 Routing Information" card
2. Click "Wideband Groups" tab
3. Click "Frequency History" tab

**Expected:**
- ✅ Two tabs visible: "Frequency History" and "Wideband Groups"
- ✅ Tab switches smoothly
- ✅ Active tab has blue underline
- ✅ Both tabs show empty state messages:
  - Frequency History: "No frequency changes yet"
  - Wideband Groups: "No wideband grouping detected"

**Notes:** ___________________________________________

---

### Test 2.7: App Permissions Toggles ⏳
**Steps:**
1. Locate "🔌 App Permissions" card
2. Find all 6 apps with toggle switches
3. Toggle "pocsag" from disabled → enabled
4. Toggle it back to disabled

**Expected:**
- ✅ 6 apps visible: adsb, aprs-rx, rds, pocsag, ert, tpms
- ✅ Toggle switches animate smoothly
- ✅ Status label changes: "Disabled" → "Enabled"
- ✅ Green background when enabled
- ✅ API call succeeds (check Network tab)
- ✅ Log entry appears: "[00:XX:XX] App 'pocsag' enabled"

**Notes:** ___________________________________________

---

### Test 2.8: Configuration Panel ⏳
**Steps:**
1. Locate "⚙️ Configuration" card
2. Change "Time Slice (seconds)" from 1.0 to 2.5
3. Click "💾 Save" button
4. Observe response

**Expected:**
- ✅ Three fields visible:
  - Sample Rate (Hz): 20000000 (editable)
  - Time Slice (seconds): 1.0 (editable)
  - WebSocket Port: 5053 (read-only, grayed out)
- ✅ Save button responds with success
- ✅ Restart warning appears (if sample rate changed)
- ✅ Log entry: "[00:XX:XX] Configuration updated: time_slice_seconds=2.5"

**Notes:** ___________________________________________

---

### Test 2.9: Live Logs Viewer ⏳
**Steps:**
1. Scroll to "📜 Gateway Logs" card
2. Observe log entries from previous actions
3. Click "⏸️ Pause" button
4. Start/stop gateway (logs should not update)
5. Click "▶️ Resume" button
6. Click "🗑️ Clear" button

**Expected:**
- ✅ Logs display with timestamps: [HH:MM:SS]
- ✅ Color-coded messages:
  - Info: White
  - Success: Green
  - Warning: Orange
  - Error: Red
- ✅ Pause stops log updates
- ✅ Resume restarts log updates
- ✅ Clear removes all logs
- ✅ Auto-scroll to bottom for new logs
- ✅ Max 100 entries (older entries removed)

**Notes:** ___________________________________________

---

### Test 2.10: Stop Gateway from Navbar ⏳
**Steps:**
1. Click "⏹️ Stop" button in navbar
2. Wait 2-3 seconds
3. Observe all updates

**Expected:**
- ✅ Button shows "Stopping..." briefly
- ✅ Status changes to "Stopped" (red)
- ✅ Uptime disappears (shows "--")
- ✅ Navbar status indicator turns red
- ✅ "Stop" button becomes disabled
- ✅ "Start" button becomes enabled
- ✅ Log entry: "[00:XX:XX] Gateway stopped (uptime: XXs)"

**Notes:** ___________________________________________

---

### Test 2.11: Back to Dashboard Navigation ⏳
**Steps:**
1. Click "🏠 Dashboard" button in navbar
2. Observe navigation

**Expected:**
- ✅ Browser navigates back to http://localhost:5051/dashboard
- ✅ Unified dashboard loads
- ✅ Sidebar still shows gateway status

**Notes:** ___________________________________________

---

## Test Suite 3: Integration Tests

### Test 3.1: Sidebar ↔ Dashboard Sync ⏳
**Steps:**
1. Open http://localhost:5051/dashboard in one tab
2. Open http://localhost:5051/gateway-dashboard in second tab
3. Start gateway from sidebar (tab 1)
4. Switch to tab 2 (dedicated dashboard)

**Expected:**
- ✅ Dedicated dashboard reflects running state (within 2s)
- ✅ Both interfaces stay synchronized
- ✅ Status polls work independently

**Notes:** ___________________________________________

---

### Test 3.2: App Permissions Persistence ⏳
**Steps:**
1. Enable "rds" app from sidebar
2. Navigate to dedicated dashboard
3. Verify "rds" toggle is enabled
4. Refresh page (F5)
5. Verify "rds" still enabled

**Expected:**
- ✅ App state persists across navigation
- ✅ App state persists across page refresh
- ✅ Both interfaces show same app state

**Notes:** ___________________________________________

---

### Test 3.3: Configuration Persistence ⏳
**Steps:**
1. Change time_slice to 2.5 in configuration panel
2. Save configuration
3. Refresh page
4. Verify time_slice still 2.5

**Expected:**
- ✅ Config changes persist across refresh
- ✅ Routing info card shows "time_slice_seconds: 2.5"

**Notes:** ___________________________________________

---

## Test Suite 4: Browser DevTools Checks

### Test 4.1: Console Errors ⏳
**Steps:**
1. Open browser DevTools (F12)
2. Navigate to Console tab
3. Load both dashboards

**Expected:**
- ✅ No JavaScript errors
- ✅ No 404 errors for CSS/JS files
- ✅ Initialization messages visible:
  - `[GATEWAY DASHBOARD] Initializing...`
  - `[GATEWAY DASHBOARD] Initialized successfully`

**Notes:** ___________________________________________

---

### Test 4.2: Network Tab - API Polling ⏳
**Steps:**
1. Open DevTools → Network tab
2. Load gateway dashboard
3. Wait 10 seconds
4. Observe API calls

**Expected:**
- ✅ GET /api/v1/gateway/status every 2 seconds
- ✅ GET /api/v1/gateway/clients every 3 seconds
- ✅ GET /api/v1/gateway/routing every 5 seconds
- ✅ All return HTTP 200
- ✅ Response times < 50ms

**Notes:** ___________________________________________

---

### Test 4.3: Response Validation ⏳
**Steps:**
1. In Network tab, click on any `/api/v1/gateway/status` call
2. View Response tab
3. Verify JSON structure

**Expected:**
- ✅ Valid JSON response
- ✅ Contains all required fields:
  ```json
  {
    "status": "ok",
    "gateway": {
      "running": false,
      "uptime_seconds": 0,
      "started_at": null,
      "port": 5053,
      "hackrf_connected": false,
      "client_count": 0,
      "config": {...}
    }
  }
  ```

**Notes:** ___________________________________________

---

## Test Suite 5: Performance Tests

### Test 5.1: Page Load Time ⏳
**Steps:**
1. Open DevTools → Network tab
2. Reload gateway dashboard (Ctrl+F5)
3. Check "Load" time in bottom status bar

**Expected:**
- ✅ Page loads in < 500ms
- ✅ All resources (CSS, JS) load successfully
- ✅ No blocking resources

**Notes:** ___________________________________________

---

### Test 5.2: Memory Usage (10-minute test) ⏳
**Steps:**
1. Open DevTools → Memory tab
2. Take heap snapshot (baseline)
3. Let dashboard run for 10 minutes with gateway running
4. Take second heap snapshot
5. Compare sizes

**Expected:**
- ✅ Memory increase < 5 MB (logs auto-trim to 100 entries)
- ✅ No memory leaks
- ✅ DOM nodes remain stable

**Notes:** ___________________________________________

---

### Test 5.3: Polling Performance ⏳
**Steps:**
1. Let dashboard run for 5 minutes
2. Observe browser responsiveness
3. Check CPU usage in Task Manager

**Expected:**
- ✅ UI remains responsive
- ✅ No lag or stuttering
- ✅ CPU usage < 5% (polling is lightweight)

**Notes:** ___________________________________________

---

## Test Suite 6: Edge Cases

### Test 6.1: Rapid Start/Stop ⏳
**Steps:**
1. Click Start → immediately click Stop (< 1 second)
2. Repeat 3 times
3. Observe behavior

**Expected:**
- ✅ No errors or crashes
- ✅ Status updates correctly
- ✅ No zombie processes (check Task Manager)

**Notes:** ___________________________________________

---

### Test 6.2: Multiple Browser Tabs ⏳
**Steps:**
1. Open 3 tabs to http://localhost:5051/gateway-dashboard
2. Start gateway from tab 1
3. Observe tabs 2 and 3

**Expected:**
- ✅ All tabs sync within 2 seconds
- ✅ All show "Running" status
- ✅ No conflicts

**Notes:** ___________________________________________

---

### Test 6.3: Browser Refresh During Operation ⏳
**Steps:**
1. Start gateway
2. Wait for uptime to reach 30s
3. Refresh page (F5)
4. Observe status

**Expected:**
- ✅ Dashboard reloads successfully
- ✅ Status shows "Running" (not "Stopped")
- ✅ Uptime continues from 30s (not reset to 0)
- ✅ Gateway process still running (not restarted)

**Notes:** ___________________________________________

---

## Test Results Summary

**Completion Date**: ___________
**Tester**: ___________

**Test Suites:**
- [ ] Suite 1: Side Panel (6 tests)
- [ ] Suite 2: Dedicated Dashboard (11 tests)
- [ ] Suite 3: Integration Tests (3 tests)
- [ ] Suite 4: DevTools Checks (3 tests)
- [ ] Suite 5: Performance Tests (3 tests)
- [ ] Suite 6: Edge Cases (3 tests)

**Total Tests**: 29
**Passed**: ___ / 29
**Failed**: ___ / 29
**Success Rate**: ____%

---

## Known Issues

**Issue 1**: ___________
**Severity**: [ ] Critical [ ] High [ ] Medium [ ] Low
**Description**: ___________

**Issue 2**: ___________
**Severity**: [ ] Critical [ ] High [ ] Medium [ ] Low
**Description**: ___________

---

## Notes

(Add any additional observations, screenshots, or comments here)

---

**Document Version**: 1.0
**Created**: 2025-11-23 00:04 UTC
**Phase**: 5 (Production Deployment)
**Purpose**: Manual UI testing checklist for Phase 5C + 5D
