# SDR Web Server - Live Aircraft Dashboard

**Version:** 2.7.0 (Production Ready) + Unified Dashboard v3.0
**Created:** 2025-11-22 (00:15 - 02:25)
**Status:** ✅ **PRODUCTION READY - Phase 2.7 Complete + Phase 3 Unified Dashboard**
**Purpose:** Web interface for PortaPack H2 aircraft tracking, optimized for AR glasses

**New (Evening Session 2025-11-22):** Unified multi-app dashboard with settings panel, home page, and app switcher

## Architecture

```
AR Glasses (3 Screens via Tailscale)
├─ Screen 1 (port 5051): Aircraft table + stats
├─ Screen 2 (port 5050): Claude Code terminal
└─ Screen 3 (port 5051): Live map with aircraft
```

## Features

### Backend (FastAPI + WebSocket)
- **Real-time updates** - 2-second refresh from PortaPack
- **WebSocket broadcast** - Live data to all connected clients
- **REST API** - Control endpoints for apps and status
- **PortaPack integration** - Direct serial communication
- **Parser integration** - ADS-B log parsing with Aircraft dataclass

### Frontend (Dashboard)
- **Aircraft table** - ICAO, callsign, altitude, speed, heading, position
- **Live map** - Leaflet.js with rotating aircraft icons
- **Statistics panel** - Connection status, aircraft count, update counter
- **Auto-reconnect** - WebSocket resilience
- **Matrix theme** - Green-on-black for AR readability

### AR View (3-Screen Container)
- **Triple split** - Three iframes side-by-side
- **Service health** - Automatic connectivity check
- **Loading states** - Spinners while loading
- **Labeled screens** - Clear identification of each view

## Files

```
dev/SDR/claude-sdr-control/
├─ sdr_web_server.py        - FastAPI server (port 5051)
├─ static/
│  ├─ dashboard.html         - Main dashboard UI
│  └─ ar-view.html           - 3-screen AR container
├─ src/
│  └─ claude_sdr/
│     ├─ controllers/
│     │  └─ portapack.py     - Serial control
│     └─ parsers/
│        └─ adsb.py          - Log parser
└─ WEB-SERVER-README.md      - This file
```

## Usage

### 1. Start SDR Web Server (port 5051)

```bash
cd dev/SDR/claude-sdr-control
python sdr_web_server.py
```

Server starts on `http://0.0.0.0:5051`

### 2. Start Claude Terminal (port 5050)

```bash
cd dev/claude-web-interface
python web-terminal-server.py
```

Server starts on `http://0.0.0.0:5050`

### 3. Access Interfaces

**Single Dashboard:**
```
http://localhost:5051
```

**AR View (3 screens):**
```
http://localhost:5051/static/ar-view.html
```

**Via Tailscale (remote access):**
```
http://MAIN:5051/static/ar-view.html
```

## API Endpoints

### GET /api/status
Returns system status:
```json
{
  "connected": true,
  "aircraft_count": 3,
  "clients": 2
}
```

### GET /api/apps
List available PortaPack apps:
```json
{
  "status": "ok",
  "apps": [
    {
      "short_name": "adsbrx",
      "full_name": "ADS-B",
      "category": "RX"
    }
  ]
}
```

### POST /api/start_app/{app_name}
Start a PortaPack app:
```bash
curl -X POST http://localhost:5051/api/start_app/adsbrx
```

### GET /api/settings/update-interval
Get current update interval:
```json
{
  "status": "ok",
  "interval_ms": 2000
}
```

### POST /api/settings/update-interval
Set update interval (1000-10000ms):
```bash
curl -X POST http://localhost:5051/api/settings/update-interval \
  -H "Content-Type: application/json" \
  -d '{"interval_ms": 5000}'
```

Response:
```json
{
  "status": "ok",
  "interval_ms": 5000,
  "interval_s": 5.0
}
```

### GET /health
Health check endpoint for monitoring (Docker, Kubernetes, uptime services):
```bash
curl http://localhost:5051/health
```

Response:
```json
{
  "status": "healthy",
  "timestamp": "2025-11-22T04:56:03.713430",
  "services": {
    "portapack": {
      "status": "up",
      "connected": true
    },
    "websocket": {
      "status": "up",
      "clients": 1
    },
    "parser": {
      "status": "up",
      "aircraft_count": 40
    }
  },
  "config": {
    "replay_mode": true,
    "update_interval_s": 2.0,
    "port": 5051
  },
  "issues": null
}
```

**Status values:**
- `healthy` - All services operational
- `degraded` - PortaPack disconnected or other issues

**Use cases:**
- Docker health checks: `HEALTHCHECK CMD curl -f http://localhost:5051/health || exit 1`
- Kubernetes liveness probe: `livenessProbe.httpGet.path: /health`
- Uptime monitoring: UptimeRobot, StatusCake, etc.

### GET /api/stats
Server statistics and analytics:
```bash
curl http://localhost:5051/api/stats
```

Response:
```json
{
  "status": "ok",
  "uptime_seconds": 29.904876,
  "uptime_formatted": "0h 0m 29s",
  "total_requests": 5,
  "total_errors": 0,
  "error_rate": 0.0,
  "requests_per_minute": 10.03,
  "requests_by_method": {
    "GET": 5
  },
  "top_10_paths": [
    {
      "path": "/api/status",
      "count": 4
    },
    {
      "path": "/api/stats",
      "count": 1
    }
  ],
  "websocket_clients": 1,
  "aircraft_count": 40,
  "timestamp": "2025-11-22T05:03:45.489276"
}
```

**Features:**
- Server uptime tracking
- Request counting (total, per-minute, by method)
- Error rate monitoring
- Top API endpoints ranking
- Live WebSocket client count
- Current aircraft being tracked

**Use cases:**
- Performance monitoring dashboards
- Analytics and usage tracking
- Capacity planning
- Debugging traffic patterns

### WebSocket /ws
Live aircraft data updates (JSON):
```json
{
  "timestamp": "2025-11-22T00:15:30",
  "aircraft_count": 3,
  "aircraft": [
    {
      "icao": "40804E",
      "callsign": null,
      "altitude": 36025,
      "latitude": 50.9545,
      "longitude": 4.3915,
      "speed": 407,
      "heading": 302,
      "vertical_rate": 0,
      "squawk": "3126",
      "frames": 87,
      "last_seen": "2025-11-22T00:15:29"
    }
  ]
}
```

---

## Database & Settings API (v1.0 - NEW!)

**Added:** 2025-11-22 (Evening - Database Layer Implementation)

The server now includes a SQLite database for persistent settings, activity logging, and backup management.

### Database Location
- **File:** `dev/SDR/claude-sdr-control/data/sdr.db`
- **Type:** SQLite 3
- **ORM:** SQLAlchemy 2.0
- **Migration:** Alembic

### GET /api/v1/settings
Get all user settings:
```bash
curl http://localhost:5051/api/v1/settings
```

Response:
```json
{
  "status": "ok",
  "settings": {
    "theme": "dark",
    "fontSize": "medium",
    "layout": "hidden",
    "customColors": {
      "accent": "#007acc",
      "keyword": "#569cd6",
      "turquoise": "#4ec9b0"
    }
  },
  "count": 4
}
```

### GET /api/v1/settings/{key}
Get a specific setting:
```bash
curl http://localhost:5051/api/v1/settings/theme
```

Response:
```json
{
  "status": "ok",
  "key": "theme",
  "value": "dark",
  "updated_at": "2025-11-22T06:34:00.123456"
}
```

### POST /api/v1/settings/{key}
Update or create a setting:
```bash
curl -X POST http://localhost:5051/api/v1/settings/theme \
  -H "Content-Type: application/json" \
  -d '{"value": "light"}'
```

Response:
```json
{
  "status": "ok",
  "key": "theme",
  "value": "light",
  "action": "setting_updated",
  "updated_at": "2025-11-22T06:35:00.123456"
}
```

### POST /api/v1/settings/migrate
Migrate settings from localStorage to database:
```bash
curl -X POST http://localhost:5051/api/v1/settings/migrate \
  -H "Content-Type: application/json" \
  -d '{"settings": {"theme": "dark", "fontSize": "medium"}}'
```

Response:
```json
{
  "status": "ok",
  "migrated_count": 2,
  "message": "Successfully migrated 2 settings"
}
```

### GET /api/v1/activity-logs
Get activity logs with pagination and filtering:
```bash
# Get last 100 logs
curl http://localhost:5051/api/v1/activity-logs

# Get logs for specific action
curl http://localhost:5051/api/v1/activity-logs?action=backup_created&limit=50
```

Response:
```json
{
  "status": "ok",
  "logs": [
    {
      "id": 1,
      "timestamp": "2025-11-22T06:34:00.123456",
      "action": "server_started",
      "details": {"version": "2.0.0", "port": 5051},
      "ip_address": null,
      "user_agent": null
    }
  ],
  "total_count": 1,
  "limit": 100,
  "offset": 0,
  "returned_count": 1
}
```

**Query parameters:**
- `limit` - Max records to return (default: 100, max: 1000)
- `offset` - Skip N records (default: 0)
- `action` - Filter by action type (optional)

**Common action types:**
- `server_started` - Server startup
- `settings_retrieved` - Settings accessed
- `setting_created` / `setting_updated` - Setting modifications
- `backup_created` / `backup_restored` - Backup operations
- `database_initialized` - Database initialization

### GET /api/v1/database/info
Get database information and statistics:
```bash
curl http://localhost:5051/api/v1/database/info
```

Response:
```json
{
  "status": "ok",
  "database": {
    "database_url": "D:\\...\\data\\sdr.db",
    "database_size_bytes": 4096,
    "database_size_mb": 0.0,
    "database_exists": true,
    "pool_class": "StaticPool",
    "tables": {
      "settings": 8,
      "activity_logs": 15,
      "backup_config": 1
    }
  }
}
```

---

## Backup System API (v1.0 - NEW!)

**Added:** 2025-11-22 (Evening - Backup System Implementation)

Automated backup system for database and configuration files.

### GET /api/v1/backup/config
Get current backup configuration:
```bash
curl http://localhost:5051/api/v1/backup/config
```

Response:
```json
{
  "status": "ok",
  "config": {
    "backup_location": "D:\\AI-DEV\\TotalRecallV4\\TotalRecallv4-repo\\dev\\SDR\\backups",
    "schedule_enabled": true,
    "schedule_time": "03:00",
    "retention_days": 30,
    "last_backup": "2025-11-22T06:36:00.123456",
    "last_backup_status": "success"
  }
}
```

### POST /api/v1/backup/config
Update backup configuration:
```bash
curl -X POST http://localhost:5051/api/v1/backup/config \
  -H "Content-Type: application/json" \
  -d '{
    "backup_location": "D:\\MyBackups",
    "schedule_enabled": true,
    "schedule_time": "02:00",
    "retention_days": 60
  }'
```

Response:
```json
{
  "status": "ok",
  "config": {
    "backup_location": "D:\\MyBackups",
    "schedule_enabled": true,
    "schedule_time": "02:00",
    "retention_days": 60
  },
  "message": "Backup configuration updated successfully"
}
```

### POST /api/v1/backup/create
Manually trigger a database backup:
```bash
curl -X POST http://localhost:5051/api/v1/backup/create
```

Response:
```json
{
  "status": "success",
  "backup_name": "sdr_backup_20251122_063600",
  "backup_path": "D:\\...\\backups\\sdr_backup_20251122_063600",
  "files_count": 3,
  "database_size_mb": 0.0,
  "timestamp": "20251122_063600"
}
```

**Backup contents:**
- `database.sql.gz` - Compressed SQL dump of database
- `app-registry.json` - App configuration
- `backup_metadata.json` - Backup info and timestamp

### GET /api/v1/backup/list
List all available backups:
```bash
curl http://localhost:5051/api/v1/backup/list
```

Response:
```json
{
  "status": "ok",
  "backups": [
    {
      "name": "sdr_backup_20251122_063600",
      "path": "D:\\...\\backups\\sdr_backup_20251122_063600",
      "timestamp": "20251122_063600",
      "datetime": "2025-11-22T06:36:00.123456",
      "size_bytes": 2048,
      "size_mb": 0.0,
      "files_count": 3
    }
  ],
  "count": 1
}
```

### POST /api/v1/backup/restore
Restore database and configuration from a backup:

**⚠️ WARNING:** This will overwrite the current database!

```bash
curl -X POST http://localhost:5051/api/v1/backup/restore \
  -H "Content-Type: application/json" \
  -d '{"backup_name": "sdr_backup_20251122_063600"}'
```

Response:
```json
{
  "status": "success",
  "backup_name": "sdr_backup_20251122_063600",
  "restored_files": ["database.sql.gz", "app-registry.json"],
  "message": "Database and configuration restored successfully"
}
```

---

## Dependencies

```bash
pip install fastapi uvicorn websockets pyserial
```

## Integration with Claude Terminal

The SDR dashboard is designed to work alongside the Claude Code web terminal:

- **Port 5050** - Claude Code terminal (interactive AI)
- **Port 5051** - SDR Dashboard (live data)

Both can be embedded in the AR view for simultaneous display.

## Development

Built in continuation of the ADS-B breakthrough session (2025-11-21 22:46 → 2025-11-22 02:25).

**Phase progression (COMPLETED):**
1. ✅ Phase 1 - Serial control + file reading (2025-11-21)
2. ✅ Phase 2 - Web dashboard with live map (2025-11-22 00:15)
3. ✅ Phase 2.5 - Replay mode with caching (2025-11-22 01:20)
4. ✅ Phase 2.6 - VSCode theme + UI controls (2025-11-22 01:35)
5. ✅ **Phase 2.7 - Flight track replay with animation (2025-11-22 02:25)** ⭐

**Future phases:**
6. ⏳ Phase 3 - Multi-app support (AIS, APRS, POCSAG)
7. ⏳ Phase 4 - Advanced features (database lookup, voice control, auto-zoom, timeline scrubber)

## Notes

- **PortaPack connection** - Auto-connects on startup, auto-starts ADS-B app
- **Update frequency** - 2 seconds (configurable in `aircraft_update_loop()`)
- **Map center** - Default Belgium (50.8503, 4.3517)
- **Aircraft icons** - Rotate based on heading
- **Marker cleanup** - Auto-removes aircraft that disappear

## Robin's Vision

> "een beetje zoals claude code extension voor vs-code!! snap je? die web server draait op port 5050 sdr webserver moet op port 5051 gaan draaien en dan inscreen rechts claud-code draaien :)"

**Translation:** Split-screen web interface with SDR data on left and Claude AI control on right, accessible from AR glasses via Tailscale.

**Goal:** Remote SDR control + AI interaction from anywhere, optimized for wearable AR display.

---

**28-year dream:** From Robin's first SDR to AI-controlled SDR with AR visualization! 🚀

---

## 🆕 Unified Dashboard (Evening Session 2025-11-22)

### Phase 3 Infrastructure: Multi-App Support Framework

**New Files Created:**
- `static/unified-dashboard.html` - Main dashboard entry point with navbar and app container
- `static/unified-dashboard.js` - App loading, routing, settings, activity feed (v3.0)
- `static/unified-styles.css` - VSCode dark/light theme styling with modal support
- `static/app-registry.json` - Configuration for 12 PortaPack apps
- `static/adsb-dashboard.html` - Refactored ADS-B dashboard (embedded mode, no navbar)

### Features Implemented

**1. Unified Layout:**
- Navigation bar with logo, app tabs, theme toggle, settings icon, PortaPack status
- App container with lazy loading (iframe approach)
- Footer with version info and current app display
- Responsive design

**2. App Switcher:**
- Horizontal tabs for all 12 PortaPack apps
- Visual indicators: Active (blue highlight), Production (green "LIVE" badge), Planning (dimmed)
- Currently 1 production app (ADS-B), 11 in planning
- Keyboard shortcuts: Ctrl+1-9 for apps, Ctrl+H for home

**3. Home Page:**
- App status cards grid showing all 12 apps
- Live aircraft count on ADS-B card
- Recent activity feed with icons and timestamps
- System initialization status

**4. Settings Panel (⚙️ Modal):**
- Theme selection: Dark (VSCode) / Light / High Contrast (Black & Yellow)
- Default app: Which app loads on startup (Home or specific app)
- Update interval: WebSocket broadcast frequency (1s / 2s / 5s / 10s) - **Live update, no refresh needed**
- Keyboard shortcuts: Enable/disable Ctrl shortcuts
- Font size: 4 accessibility sizes (Small 11px / Medium 13px / Large 15px / X-Large 17px)
- Sidebar position: Hidden (no sidebar - default) / Left Sidebar / Right Sidebar
- Map provider: OpenStreetMap / Mapbox / Google Maps
- Custom theme colors: 3 customizable colors (Accent / Keyword / Values) with color pickers and reset buttons
- All settings persist in localStorage
- Update interval changes apply immediately to server broadcast loop

**5. Theme System:**
- Dark theme: VSCode colors (#1e1e1e background) - default
- Light theme: Clean white background
- High Contrast theme: Black & Yellow for accessibility
- Smooth transitions between themes
- Theme toggle button (🌓) in navbar cycles through all 3 themes
- Synced with settings panel
- Custom color palette editor:
  - 3 customizable colors: Accent (#007acc), Keyword (#569cd6), Values (#4ec9b0)
  - HTML5 color pickers for each color
  - Individual reset buttons (↻) per color with 360° rotation animation
  - "Reset All Colors" button to restore all defaults
  - Dynamic CSS variable updates (no page reload needed)
  - Color brightness adjustment for hover states
- Font size control:
  - 4 accessibility sizes: Small (11px), Medium (13px - default), Large (15px), X-Large (17px)
  - All 29 UI elements scale proportionally using calc() expressions
  - Real-time switching without page reload
- Layout preferences:
  - 3 sidebar positions: Hidden (default), Left, Right
  - Sidebar width: 280px fixed
  - Sidebar features:
    - Quick Access section with vertical app list (production apps only)
    - Stats section (active apps, uptime)
    - Recent activity feed (last 5 items)
    - Close button (×) to hide sidebar
    - Auto-updates when switching apps
    - Active app highlighting
  - CSS flexbox order for positioning
  - Real-time switching without page reload

**6. Activity Feed:**
- Real-time activity log (max 10 recent items)
- Icons per activity type (⚙️ system, 📱 app, ⚠️ error, ℹ️ info)
- Timestamps and color coding
- Fade-in animation for new items

**7. Deep Linking & Routing:**
- URL routing: `/dashboard`, `/dashboard/adsb`, `/dashboard/aprs-rx`, etc.
- Browser back/forward support
- Share links to specific apps

**8. WebSocket & API:**
- Multi-app WebSocket routing: `/ws/{app_id}`
- App registry endpoint: `/api/v1/apps/registry`
- Backward compatible: `/ws` still works (maps to `/ws/adsb`)
- UTF-8 encoding for emoji support

### App Registry (12 PortaPack Apps)

**Production:**
1. ✅ **ADS-B** - Aircraft tracking (fully functional)

**Planning:**
2. 📋 APRS-RX - Amateur radio position reports (receive)
3. 📋 APRS-TX - Amateur radio position reports (transmit)
4. 📋 BTLE-RX - Bluetooth Low Energy receiver
5. 📋 POCSAG-TX - Pager transmitter
6. 📋 RDS - FM radio data decoder
7. 📋 Sonde - Weather balloon decoder
8. 📋 WeatherStation - Weather station receiver
9. 📋 SigGen - Signal generator
10. 📋 Looking Glass - Spectrum analyzer
11. 📋 Recon - Frequency scanner
12. 📋 SubGHz - Sub-GHz decoder

### Usage

**Access Unified Dashboard:**
```
http://localhost:5051                     - Home page (default)
http://localhost:5051/dashboard           - Home page (explicit)
http://localhost:5051/dashboard/adsb      - ADS-B app
http://localhost:5051/dashboard/aprs-rx   - APRS-RX app (when implemented)
```

**Settings:**
1. Click ⚙️ icon in navbar
2. Adjust preferences
3. Click "Save Settings"
4. Refresh page to see default app setting take effect

**Architecture:**
```
Unified Dashboard (navbar + app container)
    ├─ Home Page - App status cards + activity feed
    ├─ ADS-B App - Aircraft tracking (iframe)
    ├─ APRS-RX App - (future)
    ├─ RDS App - (future)
    └─ Settings Modal - User preferences
```

### Technical Notes

- **Lazy loading:** Apps only load when clicked (iframe with `loading="lazy"`)
- **Isolation:** Each app runs in separate iframe (no conflicts)
- **Persistence:** Settings, theme in localStorage
- **Performance:** Smooth theme transitions, 60fps animations
- **Scalability:** Easy to add new apps via app-registry.json

---

## App Data API (v1.0) - NEW!

**Purpose:** Query and manage app-generated data (aircraft, tracks, captures, logs)

### Get App Records

```bash
# Get all records for an app
curl http://localhost:5051/api/v1/app/adsb/records

# Filter by record type
curl http://localhost:5051/api/v1/app/adsb/records?record_type=aircraft
curl http://localhost:5051/api/v1/app/adsb/records?record_type=track
```

**Response:**
```json
{
  "status": "ok",
  "app_id": "adsb",
  "record_type": "aircraft",
  "count": 8,
  "records": [
    {
      "id": 1,
      "record_type": "aircraft",
      "record_id": "76CEF3",
      "data": {
        "icao": "76CEF3",
        "callsign": null,
        "altitude": 31000,
        "latitude": 50.9544982,
        "longitude": 4.3914794,
        "speed": 450,
        "heading": 180,
        "frames_received": 42,
        "last_seen": "2025-11-22T01:25:00"
      },
      "is_favorite": false,
      "created_at": "2025-11-22T06:08:29",
      "updated_at": "2025-11-22T06:08:29"
    }
  ]
}
```

### Get App Files

```bash
# Get all files for an app
curl http://localhost:5051/api/v1/app/adsb/files
```

**Response:**
```json
{
  "status": "ok",
  "app_id": "adsb",
  "count": 1,
  "files": [
    {
      "id": 1,
      "file_type": "raw_log",
      "filename": "ADSB.TXT",
      "file_size_bytes": 155623,
      "mime_type": "text/plain",
      "description": "Imported from logs/ADSB.TXT",
      "has_content": true,
      "file_path": null,
      "created_at": "2025-11-22T06:08:29"
    }
  ]
}
```

### Get Specific Record

```bash
# Get aircraft by ICAO
curl http://localhost:5051/api/v1/app/adsb/record/76CEF3
```

### Get Aircraft History (ADS-B Specific)

```bash
# Get complete history for an aircraft
curl http://localhost:5051/api/v1/adsb/aircraft/76CEF3/history
```

**Response:**
```json
{
  "status": "ok",
  "icao": "76CEF3",
  "aircraft": {
    "icao": "76CEF3",
    "callsign": null,
    "altitude": 31000,
    "latitude": 50.9544982,
    "longitude": 4.3914794
  },
  "tracks": [
    {
      "track_id": "76CEF3_20251122_012500",
      "data": {
        "icao": "76CEF3",
        "waypoint_count": 15,
        "waypoints": [
          {"timestamp": "2025-11-22T01:25:00", "lat": 50.95, "lon": 4.39, "alt": 31000}
        ]
      },
      "created_at": "2025-11-22T06:08:29"
    }
  ],
  "notes": [],
  "track_count": 1,
  "note_count": 0
}
```

### Create User Note

```bash
# Add note to aircraft
curl -X POST http://localhost:5051/api/v1/app/adsb/note \
  -H "Content-Type: application/json" \
  -d '{
    "record_type": "aircraft",
    "record_id": "76CEF3",
    "note_text": "This is a regular Brussels-London flight"
  }'
```

**Response:**
```json
{
  "status": "ok",
  "note_id": 1,
  "app_id": "adsb",
  "record_type": "aircraft",
  "record_id": "76CEF3",
  "created_at": "2025-11-22T06:10:00"
}
```

### Migrate App Data

```bash
# Import existing ADSB.TXT to database
curl -X POST http://localhost:5051/api/v1/app/adsb/migrate \
  -H "Content-Type: application/json" \
  -d '{"log_file_path": "logs/ADSB.TXT"}'
```

**Response:**
```json
{
  "status": "success",
  "log_file": "ADSB.TXT",
  "file_size_bytes": 155623,
  "aircraft_total": 8,
  "aircraft_imported": 8,
  "tracks_imported": 3,
  "timestamp": "2025-11-22T06:08:29"
}
```

### Get Migration Status

```bash
# Check migration status
curl http://localhost:5051/api/v1/app/adsb/migrate/status
```

**Response:**
```json
{
  "status": "ok",
  "app_id": "adsb",
  "record_count": 11,
  "file_count": 1,
  "last_migration": {
    "timestamp": "2025-11-22T06:08:29",
    "details": {
      "status": "success",
      "aircraft_total": 8,
      "tracks_imported": 3
    }
  }
}
```

---

## 🔌 Gateway Control API (v1.0 - NEW!)

**Added:** 2025-11-23 (Phase 5 - Production Deployment)

**Purpose:** Control and monitor the SDR Gateway service (multi-client HackRF sharing).

The Gateway Control API provides 8 REST endpoints for starting/stopping the gateway, monitoring status, managing clients, viewing routing information, and configuring settings.

**Complete Documentation**: See [sdr-gateway/PHASE5-DESIGN.md](sdr-gateway/PHASE5-DESIGN.md) for full architecture (1,106 lines).

### Gateway Dashboard Access

```
http://localhost:5051  → Click 🔌 Gateway tab in unified dashboard
```

**Settings**: Click ⚙️ icon → Gateway Configuration section (HackRF Sample Rate, Time Slice, Enabled Apps)

---

### API Endpoints

All endpoints prefixed with `/api/v1/gateway/`

**1. GET /status** - Get complete gateway status (running, uptime, HackRF connection, client count, config)

```bash
curl http://localhost:5051/api/v1/gateway/status
```

Response: `{"status": "ok", "gateway": {"running": true, "uptime_seconds": 3600.5, "hackrf_connected": true, ...}}`

**2. POST /start** - Start gateway service (Windows 11 subprocess with CREATE_NEW_CONSOLE)

```bash
curl -X POST http://localhost:5051/api/v1/gateway/start
```

Response: `{"status": "ok", "message": "Gateway started", "pid": 12345}`

**3. POST /stop** - Stop gateway gracefully (SIGTERM → 5s timeout → force kill)

```bash
curl -X POST http://localhost:5051/api/v1/gateway/stop
```

Response: `{"status": "ok", "message": "Gateway stopped"}`

**4. GET /clients** - List active clients (connected in last 5 minutes)

```bash
curl http://localhost:5051/api/v1/gateway/clients
```

Response: `{"status": "ok", "client_count": 2, "clients": [{"client_id": "a96eb7cc", "app_id": "adsb", "frequency": 1090000000, ...}]}`

**5. GET /routing** - Frequency history + wideband groups (Phase 4 smart scheduling)

```bash
curl http://localhost:5051/api/v1/gateway/routing
```

Response: `{"status": "ok", "routing": {"frequency_history": [...], "wideband_groups": [...], "time_slice_seconds": 1.0}}`

**6. GET /apps** - Get enabled apps list

```bash
curl http://localhost:5051/api/v1/gateway/apps
```

Response: `{"status": "ok", "enabled_apps": ["adsb", "aprs-rx"]}`

**7. POST /apps** - Update enabled apps (hot-reload, no restart)

```bash
curl -X POST http://localhost:5051/api/v1/gateway/apps \
  -H "Content-Type: application/json" \
  -d '{"enabled_apps": ["adsb", "aprs-rx", "rds"]}'
```

Response: `{"status": "ok", "enabled_apps": ["adsb", "aprs-rx", "rds"]}`

**8. GET /config** - Get gateway configuration

```bash
curl http://localhost:5051/api/v1/gateway/config
```

Response: `{"status": "ok", "config": {"port": 5053, "hackrf_sample_rate": 20000000, "time_slice_seconds": 1.0, ...}}`

**9. POST /config** - Update configuration (sample_rate change requires restart)

```bash
curl -X POST http://localhost:5051/api/v1/gateway/config \
  -H "Content-Type: application/json" \
  -d '{"hackrf_sample_rate": 20000000, "time_slice_seconds": 2.0}'
```

Response: `{"status": "ok", "config": {...}, "restart_required": true}` (if sample rate changed)

---

### Gateway Dashboard Features

**Real-time Updates** (REST API polling):
- Status: every 2 seconds
- Clients: every 3 seconds
- Routing: every 5 seconds

**Dashboard Cards**:
1. **Header Stats**: Status, Uptime, Clients, HackRF, Port, Sample Rate
2. **Active Clients Table**: Client ID, App, Frequency, Sample Rate, Connected Time
3. **Routing Information Tabs**: Frequency History (last 10 events), Wideband Groups (last 5 groups)
4. **Live Logs**: Color-coded log viewer with pause/clear controls

**Settings Integration** (⚙️ Gateway Configuration):
- HackRF Sample Rate slider (2-20 MSPS)
- Time Slice input (0.5-10.0 seconds)
- Enabled Apps checkboxes (6 apps: adsb, aprs-rx, rds, pocsag, ert, tpms)

---

### Database Events

All gateway events logged to `activity_logs` table with `user_id = 'sdr-gateway'`.

**Event Types**:
- `sdr_gateway_started` / `sdr_gateway_stopped` - Lifecycle events
- `sdr_gateway_started_by_user` / `sdr_gateway_stopped_by_user` - User actions
- `sdr_gateway_client_connected` / `sdr_gateway_client_disconnected` - Client events
- `sdr_gateway_frequency_tuned` - Frequency changes
- `sdr_gateway_wideband_grouped` - Wideband capture grouping (Phase 4)
- `sdr_gateway_apps_updated` / `sdr_gateway_config_updated` - Configuration changes
- `sdr_gateway_error` - Errors

**Query Example** (get last 10 gateway events):
```bash
curl "http://localhost:5051/api/v1/activity-logs?action=sdr_gateway_started&limit=10"
```

---

### Architecture

```
Web Browser (http://localhost:5051)
  ↓ REST API (JSON/HTTP, polling 2s/3s/5s)
sdr_web_server.py (port 5051)
  - Gateway Control API (8 endpoints)
  - Process Manager (subprocess.Popen)
  - Database Logger (activity_logs)
  ↓ subprocess (CREATE_NEW_CONSOLE on Windows 11)
sdr-gateway/src/gateway_service.py (port 5053)
  - WebSocket Server
  - HackRF Backend (pyhackrf2)
  - Multi-Client Support (Phase 2)
  - Smart Scheduling (Phase 4)
  ↓ USB (libusb via radioconda)
HackRF One (SDR Hardware)
```

---

### Technical Notes

**Platform**: Windows 11 only (uses `subprocess.CREATE_NEW_CONSOLE` flag)

**HackRF Detection**:
```python
# Try radioconda path first, fallback to PATH
hackrf_path = r"C:\Users\stati\radioconda\Library\bin\hackrf_info.exe"
if not Path(hackrf_path).exists():
    hackrf_path = 'hackrf_info'
result = subprocess.run([hackrf_path], timeout=2)
hackrf_connected = (result.returncode == 0)
```

**Client Detection Algorithm**:
1. Query `sdr_gateway_client_connected` events (last 5 min)
2. Query `sdr_gateway_client_disconnected` events (last 5 min)
3. Filter active clients (connected but not disconnected)

**Performance**:
- Status check: <100ms
- HackRF detection: <2s
- Database queries: <10ms
- UI polling overhead: ~5KB/second

---

### Security Warning

⚠️ **LOCALHOST ONLY**: The Gateway Control API has NO authentication and should ONLY be used on localhost. Do NOT expose port 5051 to the internet!

---

### Documentation References

**Design & Implementation** (Phase 5 - 90% complete):
- [sdr-gateway/PHASE5-DESIGN.md](sdr-gateway/PHASE5-DESIGN.md) - Complete architecture (1,106 lines)
- [sdr-gateway/PHASE5A-COMPLETION.md](sdr-gateway/PHASE5A-COMPLETION.md) - Database integration (295 lines)
- [sdr-gateway/PHASE5B-COMPLETION.md](sdr-gateway/PHASE5B-COMPLETION.md) - Control API (433 lines)
- [sdr-gateway/PHASE5C-COMPLETION.md](sdr-gateway/PHASE5C-COMPLETION.md) - Side Panel (351 lines)
- [sdr-gateway/PHASE5D-COMPLETION.md](sdr-gateway/PHASE5D-COMPLETION.md) - Dedicated Tab (411 lines)
- [sdr-gateway/SESSION-STATUS-2025-11-23-UI-FIXES.md](sdr-gateway/SESSION-STATUS-2025-11-23-UI-FIXES.md) - UI integration (305 lines)

**Project Status**:
- [sdr-gateway/TODO.md](sdr-gateway/TODO.md) - Phase 5 at 90% (core production ready, advanced features → Phase 5.1)
- [sdr-gateway/README.md](sdr-gateway/README.md) - Gateway project overview

---

### Next Steps

**Infrastructure (Phase 3 continuation):**
- [x] Database layer (SQLite + SQLAlchemy) - COMPLETE!
- [x] App data support (settings, records, files, notes) - COMPLETE!
- [x] Backup system (automated backups + retention) - COMPLETE!
- [ ] Service worker for offline support
- [ ] Performance optimizations (code splitting, CDN)
- [ ] User management (multi-user support)

**Apps (implement registered apps):**
- [ ] APRS-RX dashboard and parser
- [ ] RDS dashboard and parser
- [ ] POCSAG-TX dashboard and parser
- [ ] Other 8 apps from registry

See [infrastructure/TODO.md](infrastructure/TODO.md) and [infrastructure/ROADMAP.md](infrastructure/ROADMAP.md) for complete infrastructure development plan.
