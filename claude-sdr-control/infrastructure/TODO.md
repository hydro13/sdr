# Infrastructure - TODO List

**Component**: Cross-App Infrastructure (Web Server, Unified Dashboard, API)
**Status**: ✅ Phase 1 Complete, ✅ Phase 2 Complete, ✅ Phase 3 HIGH Complete (6/6), ✅ Phase 3 MEDIUM Complete (4/4), ✅ Database Layer + Backup System + App Data Support COMPLETE (18/18)!
**Last Updated**: 2025-11-22 (Evening - App Data Support COMPLETE!)
**Next Focus**: Performance optimizations (deferred) OR Phase 4 features (monitoring, DevOps)

---

## 📡 What is Infrastructure?

Infrastructure consists of **cross-app components** that ALL PortaPack apps use:
- **Web server** (FastAPI) - `sdr_web_server.py`
- **Unified dashboard** - Multi-app layout with app switcher
- **WebSocket broadcasting** - Real-time updates for all apps
- **Database layer** - Shared database for settings, logs
- **Shared UI components** - Theme, navbar, layout
- **API architecture** - REST endpoints, versioning, error handling

**Current State**: Single-app (ADS-B only) → **Target**: Multi-app unified dashboard

---

## ✅ COMPLETED (Phase 1 - ADS-B Single App)

**Web Server**:
- ✅ FastAPI server on port 5051
- ✅ WebSocket support (real-time updates every 2 seconds)
- ✅ REST API endpoints (/api/aircraft/*)
- ✅ Static file serving
- ✅ CORS configuration

**Dashboard**:
- ✅ ADS-B dashboard (static/dashboard.html - 673 lines)
- ✅ AR-ready 3-screen view (static/ar-view.html)
- ✅ VSCode dark theme styling
- ✅ Leaflet.js map integration
- ✅ Chart.js (if used)

**Architecture**:
- ✅ Modular controller design (src/claude_sdr/controllers/)
- ✅ Parser abstraction (src/claude_sdr/parsers/)
- ✅ PortaPack Serial Console API integration

---

## ✅ COMPLETED (Phase 2 - Unified Multi-App Dashboard) - 2025-11-22

### Unified Dashboard Layout
- ✅ **App switcher tabs** - Horizontal tabs for all apps (12 apps registered)
- ✅ **Unified navigation bar** - Logo, app name, theme toggle, settings
- ✅ **Shared layout template** - Common header/footer/sidebar
- ✅ **App iframe architecture** - iframe approach implemented
- ✅ **Active app highlighting** - Visual indicator of current app (blue highlight)
- ✅ **Deep linking** - URL routing (/dashboard/adsb, /dashboard/aprs-rx, etc.)

### Multi-App Status Overview
- ✅ **App registry** - JSON-based app configuration (static/app-registry.json)
- ✅ **PortaPack status** - Connected/Disconnected indicator with live monitoring
- ✅ **Dashboard home page** - COMPLETE (status cards + activity feed + real-time stats)
- ✅ **App status indicators** - COMPLETE (per-app status badges: production/planning)
- ✅ **Quick stats** - COMPLETE (live aircraft count, system status)
- ✅ **Recent activity** - COMPLETE (activity feed with icons, timestamps, fade-in animation)

### API Architecture
- ✅ **Versioned endpoints** - /api/v1/ prefix implemented
- ✅ **App registry endpoint** - /api/v1/apps/registry
- ✅ **CORS configuration** - Already configured
- ✅ **Health check endpoint** - /health for monitoring (Docker, Kubernetes compatible)
- ✅ **Error handling middleware** - Comprehensive error handlers (500, 422, 404)
- ✅ **Update interval API** - GET/POST /api/settings/update-interval for dynamic broadcast frequency
- ⏸️ **OpenAPI/Swagger docs** - DEFERRED (Phase 4)
- ⏸️ **Rate limiting** - DEFERRED (Phase 4)
- ⏸️ **Authentication** - DEFERRED (Phase 4)

### WebSocket Broadcasting
- ✅ **Multi-app WebSocket routing** - /ws/{app_id} implemented (backwards compatible with /ws)
- ✅ **Connection management** - Reconnect logic, cleanup on disconnect
- ✅ **Heartbeat/ping** - 30-second keepalive implemented
- ✅ **Dynamic update interval** - Configurable via API (1s/2s/5s/10s)
- ⏸️ **Broadcast to specific apps** - DEFERRED (Phase 3)
- ⏸️ **Message queuing** - DEFERRED (Phase 3)

### Files Created
- ✅ `static/unified-dashboard.html` - Main dashboard HTML
- ✅ `static/unified-styles.css` - VSCode dark theme styling
- ✅ `static/unified-dashboard.js` - App loading, routing, status monitoring
- ✅ `static/app-registry.json` - 12 apps registered
- ✅ `static/adsb-dashboard.html` - Refactored ADS-B app (no navbar)

### Server Updates
- ✅ Root endpoint serves unified dashboard (/)
- ✅ Deep linking routes (/dashboard, /dashboard/{app_id})
- ✅ WebSocket routing (/ws/{app_id})
- ✅ App registry endpoint (/api/v1/apps/registry)
- ✅ UTF-8 encoding fixes for emoji support

---

## 🔥 HIGH PRIORITY (Phase 3 - Advanced Features)

### Operational Improvements ✅ **COMPLETE (6/6)**
- ✅ **Request logging middleware** - Track all HTTP requests with timing
- ✅ **Statistics endpoint** - `/api/stats` for request analytics (uptime, req/min, error rates, top paths)
- ✅ **Documentation** - `/api/stats` documented in WEB-SERVER-README.md
- ✅ **CORS middleware** - Configure cross-origin requests (allow all origins, methods, headers)
- ✅ **Request rate limiting** - Prevent abuse (100 req/min per IP, X-RateLimit-* headers, 429 response)
- ✅ **API response caching** - In-memory cache with TTL (2s for /api/stats, 60s cleanup, "cached" flag)

---

## 🎨 MEDIUM PRIORITY (Phase 3 - Advanced Features)

### Theme & Customization ✅ **COMPLETE (4/4 TESTED)**
- ✅ **Theme selector** - Dark/Light/High Contrast (3 themes working!)
- ✅ **Custom color palettes** - User-defined colors (3 customizable: accent, keyword, values) **[Implemented: color pickers + reset buttons]**
- ✅ **Layout preferences** - Sidebar left/right/hidden **[TESTED: 10/10 checks passed]**
- ✅ **Font size control** - Accessibility (4 sizes: 11px/13px/15px/17px) **[TESTED: 29/29 elements scale correctly]**

### User Management (Future)
- [ ] **User accounts** - Login/logout
- [ ] **User preferences** - Save per-user settings
- [ ] **Multi-user support** - Multiple users simultaneously
- [ ] **Role-based access** - Admin/User/Guest roles
- [ ] **Activity logging** - User action audit trail

### Database Layer ✅ **COMPLETE (7/7)** - 2025-11-22
- ✅ **Database setup** - SQLite with SQLAlchemy ORM (data/sdr.db)
- ✅ **Settings table** - Migrate localStorage → Database (8 settings: theme, fontSize, layout, colors, etc.)
- ✅ **Activity logs table** - Track user actions (who did what, when?)
- ✅ **Shared data tables** - Frequency lists, locations, cross-app data (schema ready)
- ✅ **Database connection pooling** - StaticPool for SQLite, optimized for FastAPI async
- ✅ **Database migrations** - Alembic installed and configured
- ✅ **API endpoints** - Complete REST API for settings CRUD operations (/api/v1/settings/*)

### Backup System ✅ **COMPLETE (4/4)** - 2025-11-22
- ✅ **Automated backup** - Database dump (SQL + gzip) + config files (app-registry.json)
- ✅ **Configurable location** - User chooses backup directory via API (/api/v1/backup/config)
- ✅ **Backup scheduling** - Configuration for daily automated backups (schedule_time, retention_days)
- ✅ **Restore procedure** - One-command restore from backup (/api/v1/backup/restore)

### App Data Support ✅ **COMPLETE (7/7)** - 2025-11-22
- ✅ **App-specific database tables** - AppDataRecord, AppFile, UserNote (generic JSON-based schema)
- ✅ **Optional dedicated tables** - ADSBAircraft, ADSBTrack (performance optimization for hot data)
- ✅ **ADS-B data migration** - migrate_adsb.py script imports ADSB.TXT → database (TESTED: 8 aircraft, 3 tracks)
- ✅ **App Data API** - 7 new endpoints (/api/v1/app/{app_id}/records, /files, /note, /migrate, etc.)
- ✅ **Historical data queries** - GET /api/v1/adsb/aircraft/{icao}/history (aircraft + tracks + user notes)
- ✅ **User notes** - POST /api/v1/app/{app_id}/note (per-app, per-record user annotations)
- ✅ **Migration status** - GET /api/v1/app/{app_id}/migrate/status (track import progress)

### Performance & Scalability ✅ **VERIFIED (1/4)** - 2025-11-22
- ✅ **Lazy loading** - Load apps on-demand (VERIFIED: iframe with loading='lazy' + on-click creation!)
- [ ] **Redis caching** - Cache frequently accessed data (when needed)
- [ ] **Code splitting** - Separate JS bundles per app
- [ ] **CDN for static assets** - Faster asset delivery

---

## 🔧 LOW PRIORITY (Phase 4 - Professional Features)

### Dashboard Widgets (DEFERRED from Phase 3)
- [ ] **Dashboard widgets** - Draggable/resizable overlay widgets

**Widget System Design (Future Implementation)**:
- Overlay widgets positioned above app iframes
- Widget types:
  - PortaPack status widget (connection, battery, temp)
  - System stats widget (uptime, requests/min, active apps)
  - Mini activity feed widget (last 3 items, collapsible)
  - Quick app switcher widget (vertical icon list)
- Features required:
  - HTML5 drag and drop (moveable)
  - Custom resize handles (resizable)
  - Show/hide toggle per widget
  - Position/size/visibility persistence (localStorage)
  - Z-index management (bring to front on click)
  - Collision detection (prevent overlap)
  - Mobile responsive (auto-hide on small screens)
- Estimated complexity: 3-4 hours of careful implementation + testing

### Monitoring & Logging
- [ ] **Health check endpoint** - /health for monitoring
- [ ] **Metrics collection** - Prometheus/Grafana integration
- [ ] **Centralized logging** - Structured logging (JSON)
- [ ] **Error tracking** - Sentry integration
- [ ] **Performance monitoring** - Request timing, slow queries

### DevOps
- [ ] **Docker container** - Containerize web server
- [ ] **Docker Compose** - Multi-container setup
- [ ] **CI/CD pipeline** - Automated testing and deployment
- [ ] **Automated backups** - Database backups
- [ ] **Update mechanism** - Auto-update from Git

### Documentation
- [ ] **API documentation** - Complete API reference
- [ ] **User guide** - End-user documentation
- [ ] **Developer guide** - Contribution guide
- [ ] **Architecture diagrams** - System architecture
- [ ] **Video tutorials** - Setup and usage videos

---

## 💡 FUTURE IDEAS (Parking Lot)

### Advanced Integration
- [ ] **Mobile app** - React Native or Flutter app
- [ ] **Desktop app** - Electron wrapper
- [ ] **Plugin system** - Third-party app plugins
- [ ] **Webhook support** - Trigger external systems
- [ ] **MQTT integration** - Publish to MQTT broker
- [ ] **Home Assistant** - HA integration

### AI Features
- [ ] **Natural language interface** - Voice/text commands
- [ ] **Intelligent alerts** - AI-powered anomaly detection
- [ ] **Predictive analytics** - Forecast activity patterns
- [ ] **Auto-configuration** - AI suggests optimal settings

### Collaboration
- [ ] **Shared dashboards** - Multiple users viewing same data
- [ ] **Real-time collaboration** - Multiple users controlling same SDR
- [ ] **Chat/comments** - In-dashboard communication
- [ ] **Screen sharing** - Share dashboard view

---

## 🐛 Known Issues

**Current Architecture**:
- ⚠️ **Single-app only** - Only ADS-B dashboard exists
- ⚠️ **No app switcher** - Can't switch between apps
- ⚠️ **Hardcoded paths** - Static file paths not dynamic
- ⚠️ **No error handling** - Limited error handling in web server
- ⚠️ **No authentication** - Open access (OK for local use, issue for remote)

---

## 📊 Success Metrics

**Phase 2 Target** (Unified Dashboard):
- [ ] App switcher with 12 app tabs working
- [ ] All apps load in unified layout
- [ ] WebSocket routing per app functional
- [ ] Deep linking working (/dashboard/adsb, etc.)
- [ ] Dashboard home page with status overview

**Phase 3 Target** (Advanced Features):
- [ ] Theme selector working (dark/light)
- [ ] User preferences saved
- [ ] Database layer operational
- [ ] API documentation complete

**Phase 4 Target** (Professional):
- [ ] Docker deployment
- [ ] Monitoring/logging operational
- [ ] Health checks working
- [ ] Auto-update mechanism

---

## 🔗 Related Files

**Code** (root level):
- [sdr_web_server.py](../sdr_web_server.py) - Main web server
- [static/](../static/) - Static files (HTML, CSS, JS)
- [src/claude_sdr/](../src/claude_sdr/) - Backend modules

**Documentation**:
- [ROADMAP.md](ROADMAP.md) - Infrastructure roadmap
- [SESSION-PROMPT.md](SESSION-PROMPT.md) - Claude Code start prompt
- [../README.md](../README.md) - Project README
- [../TODO.md](../TODO.md) - Global TODO list

**Apps** (integrate with infrastructure):
- [../apps/adsb/](../apps/adsb/) - ADS-B app
- [../apps/aprs-rx/](../apps/aprs-rx/) - APRS-RX app
- [../apps/*/](../apps/) - All other apps

---

## 🎯 How Apps Integrate with Infrastructure

**Each app provides**:
1. **Dashboard HTML** - `static/[app-name]-dashboard.html`
2. **REST API endpoints** - `/api/[app-name]/*`
3. **WebSocket endpoint** - `/ws/[app-name]`
4. **Parser module** - `src/claude_sdr/parsers/[app-name].py`

**Infrastructure provides**:
1. **Unified layout** - Header, navbar, app container
2. **App switcher** - Tabs to switch between apps
3. **Theme** - Shared VSCode dark theme
4. **WebSocket management** - Connection handling
5. **Error handling** - Consistent error display

**Integration workflow**:
1. App registers with infrastructure (name, icon, route)
2. Infrastructure adds tab to app switcher
3. User clicks tab → Infrastructure loads app HTML
4. App communicates via infrastructure's WebSocket/API

---

**Maintained by**: Robin (RetryR)
**Last Review**: 2025-11-22
**Next Review**: After implementing unified dashboard (Phase 2)
