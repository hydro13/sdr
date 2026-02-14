# Infrastructure - Claude Code Session Prompt

**Purpose**: Complete context voor nieuwe Claude Code sessies aan SDR Control infrastructure (web server, unified dashboard, API).

**Last Updated**: 2025-11-22 (Evening - Phase 3 MEDIUM complete!)

---

## 🎯 Current Status - Phase 3 Advanced Features

**✅ COMPLEET**:
- ✅ **Phase 1** - Single-app ADS-B dashboard (production ready)
- ✅ **Phase 2** - Unified multi-app dashboard (12 apps, complete!)
- ✅ **Phase 3 HIGH PRIORITY** - Operational improvements (6/6 complete!)
- ✅ **Phase 3 MEDIUM PRIORITY** - Theme & Customization (4/4 complete!) ⭐ **NET KLAAR!**

**📋 NEXT**:
- **Phase 3 Performance Optimizations** (0/5 complete) - **JOU FOCUS!**
- Phase 4 LOW PRIORITY - Monitoring, DevOps, Professional features

**Je Missie**: Implementeer **Phase 3 Performance Optimizations** uit [TODO.md](TODO.md)

---

## ⚠️ CRITICAL: Work Philosophy

### 🎨 ZORGVULDIG EN PROFESSIONEEL WERKEN (Robin's Requirement)

**BELANGRIJK**: Robin legt de NADRUK op:
- ✅ **ZORGVULDIG** - Niet snel, maar goed!
- ✅ **PROFESSIONEEL** - Volg de stappen, houd documentatie bij
- ✅ **NIET SNEL** - Neem de tijd, doe het goed
- ✅ **DOCUMENTATIE VOLLEDIG UP TO DATE** - Elke wijziging documenteren!

### 📖 Lees Je COMPLEET In VOOR Je Begint!

**VERPLICHTE Leeslijst** (vóór ANY coding!):
1. ✅ **infrastructure/TODO.md** - Wat moet er gebeuren? (COMPLEET lezen!)
2. ✅ **infrastructure/ROADMAP.md** - Hoe past het in het plan? (COMPLEET lezen!)
3. ✅ **WEB-SERVER-README.md** - Hoe werkt de API? (Relevante secties)
4. ✅ **Bestaande code** - Hoe is het nu gebouwd? (Bestudeer voor je wijzigt!)

### 📝 Documentation Protocol (VERPLICHT!)

**Bij ELKE wijziging update je**:
1. ✅ **infrastructure/TODO.md** - Status updaten (in_progress → completed)
2. ✅ **infrastructure/ROADMAP.md** - Progress tracking updaten
3. ✅ **WEB-SERVER-README.md** - API/feature docs updaten (als relevant)
4. ✅ **Code comments** - Docstrings, inline comments toevoegen

**Als je dit NIET doet** → Je werk is NIET compleet!

### 🔄 Work Cycle

**Voor een taak**:
1. Lees TODO.md + ROADMAP.md + relevante docs (COMPLEET!)
2. Bestudeer bestaande code (begrijp VOOR je wijzigt!)
3. Plan je aanpak (denk eerst, code later!)

**Tijdens een taak**:
1. Update TODO.md (mark in_progress)
2. Implementeer zorgvuldig (test na elke wijziging!)
3. Documenteer inline (comments, docstrings)

**Na een taak**:
1. Test grondig (werkt alles nog?)
2. Update ALLE docs (TODO, ROADMAP, README)
3. Mark TODO als ✅ completed
4. Review je werk (klopt het?)

---

## 🏗️ Wat is Infrastructure?

**Infrastructure** = Cross-app componenten die ALLE PortaPack apps gebruiken

**Huidige Infrastructure** (WERKEND):
1. ✅ **Web Server** - FastAPI (`sdr_web_server.py`) - 479 lines
2. ✅ **Unified Dashboard** - Multi-app layout met 12 apps
3. ✅ **WebSocket Broadcasting** - Real-time updates, configureerbaar
4. ✅ **REST API** - Versioned endpoints (/api/v1/*)
5. ✅ **Theme System** - Dark/Light/High Contrast + custom colors!
6. ✅ **Settings Panel** - 8 user preferences (localStorage)
7. ✅ **Layout System** - Sidebar left/right/hidden
8. ✅ **Font Size Control** - 4 accessibility sizes
9. ✅ **Request Logging** - Timing, statistics, analytics
10. ✅ **Error Handling** - 500/422/404 middleware
11. ✅ **Rate Limiting** - 100 req/min per IP
12. ✅ **Response Caching** - In-memory TTL cache
13. ✅ **Health Check** - Docker/Kubernetes compatible

**NIET Infrastructure** (app-specific):
- ADS-B parser → `apps/adsb/`
- APRS decoder → `apps/aprs-rx/`
- RDS protocol → `apps/rds/`

**The Rule**: ONE app only → app directory. MULTIPLE apps → infrastructure.

---

## 📂 Critical File Locations

```
claude-sdr-control/
├── infrastructure/                # ⭐ Infrastructure docs (START HERE!)
│   ├── TODO.md                    # ⭐⭐ Wat moet gebeuren? (LEES DIT EERST!)
│   ├── ROADMAP.md                 # ⭐ Hoe past het in het plan?
│   └── SESSION-PROMPT.md          # Dit bestand
│
├── sdr_web_server.py              # ⭐ Main web server (FastAPI) - 479 lines
├── sdr_control.py                 # CLI interface
│
├── static/                        # ⭐ Static files (HTML, CSS, JS)
│   ├── unified-dashboard.html     # ✅ Main entry (navbar + container) - 219 lines
│   ├── unified-dashboard.js       # ✅ App logic (v3.0) - 700+ lines
│   ├── unified-styles.css         # ✅ VSCode themes + sidebar - 900+ lines
│   ├── app-registry.json          # ✅ 12 apps registered
│   ├── adsb-dashboard.html        # ✅ ADS-B app (refactored)
│   └── ar-view.html               # AR 3-screen view
│
├── src/claude_sdr/                # Backend modules
│   ├── controllers/
│   │   ├── portapack.py           # Serial Console API
│   │   └── unified.py             # Unified controller
│   └── parsers/
│       └── adsb.py                # ✅ ADS-B parser (289 lines)
│
├── apps/                          # Per-app directories
│   └── adsb/                      # ✅ ADS-B app (production)
│       ├── TODO.md
│       └── ROADMAP.md
│
├── README.md                      # Project README
├── TODO.md                        # Global TODO
└── WEB-SERVER-README.md           # ⭐ Complete API documentation
```

**Test Scripts** (voor je gebruik!):
- `test_layout_preferences.js` - Test layout features (10 checks)
- `test_custom_colors.js` - Test color customization (6 checks)
- `test_font_sizes.py` - Test font scaling (29 elements)

---

## ✅ What's Complete - Phase 3 MEDIUM (JUST FINISHED!)

### 1. Theme System ✅ (3 themes)

**Files**:
- `static/unified-styles.css` - Lines 1-83 (CSS variables + theme classes)
- `static/unified-dashboard.html` - Lines 79-86 (theme dropdown)
- `static/unified-dashboard.js` - Lines 400-427 (toggleTheme, applyTheme)

**Implemented**:
- ✅ **Dark theme** - VSCode dark (#1e1e1e background) - DEFAULT
- ✅ **Light theme** - Clean white background
- ✅ **High Contrast theme** - Black & Yellow (accessibility) ⭐ **NET TOEGEVOEGD!**
- ✅ Theme toggle button (🌓) - Cycles dark → light → high-contrast → dark
- ✅ Settings dropdown - Select theme explicitly
- ✅ localStorage persistence - Theme survives reload
- ✅ Real-time switching - No page reload needed!

**CSS Variables** (theming):
```css
:root {
  --bg-primary, --bg-secondary, --bg-tertiary, --bg-inactive
  --text-primary, --text-secondary, --text-active
  --accent-blue, --keyword-blue, --turquoise, --green, --red
  --border-color, --border-dim
  --navbar-height, --footer-height, --font-size-base
}
```

### 2. Font Size Control ✅ (4 sizes)

**Files**:
- `static/unified-styles.css` - Lines 78-82 (font-size classes), all calc() expressions
- `static/unified-dashboard.html` - Lines 119-129 (font size dropdown)
- `static/unified-dashboard.js` - Lines 432-440 (applyFontSize function)

**Implemented**:
- ✅ **Small** - 11px (body.font-small)
- ✅ **Medium** - 13px (DEFAULT, no class needed)
- ✅ **Large** - 15px (body.font-large)
- ✅ **X-Large** - 17px (body.font-xlarge)
- ✅ **ALL 29 UI elements scale proportionally** (verified by test_font_sizes.py)
- ✅ CSS calc() expressions - `font-size: calc(var(--font-size-base) * ratio)`
- ✅ localStorage persistence
- ✅ Real-time switching - No reload!

**Example**:
```css
.logo { font-size: calc(var(--font-size-base) * 1.38); /* 18px at default 13px */ }
```

### 3. Custom Color Palette ✅ (3 colors customizable)

**Files**:
- `static/unified-dashboard.html` - Lines 153-174 (color pickers + reset buttons)
- `static/unified-styles.css` - Lines 850-911 (color palette CSS)
- `static/unified-dashboard.js` - Lines 494-537 (applyCustomColors, resetCustomColors, adjustColorBrightness)

**Implemented**:
- ✅ **Accent color** - #007acc (default), affects borders, active tabs, buttons
- ✅ **Keyword color** - #569cd6 (default), affects headers, logo
- ✅ **Values color** - #4ec9b0 (default), affects stats, success states
- ✅ HTML5 color pickers - Native browser color picker per color
- ✅ Individual reset buttons (↻) - Per color with 360° rotation animation
- ✅ "Reset All Colors" button - Restores all defaults at once
- ✅ Dynamic CSS variables - Real-time updates via `document.documentElement.style.setProperty()`
- ✅ Color brightness adjustment - Hover states automatically adjusted
- ✅ localStorage persistence
- ✅ Real-time preview - See changes immediately!

**Functions**:
```javascript
function applyCustomColors(colors) { ... }  // Apply colors to CSS vars
function resetCustomColors() { ... }        // Reset to defaults
function adjustColorBrightness(color, percent) { ... } // Hex color manipulation
```

### 4. Layout Preferences ✅ (Sidebar positioning)

**Files**:
- `static/unified-dashboard.html` - Lines 36-109 (sidebar HTML structure), Lines 131-140 (layout dropdown)
- `static/unified-styles.css` - Lines 248-425 (main-content flex, sidebar CSS, layout classes)
- `static/unified-dashboard.js` - Lines 442-489 (applyLayout, populateSidebar)

**Implemented**:
- ✅ **Hidden** - No sidebar (DEFAULT)
- ✅ **Left Sidebar** - Sidebar on left, app on right
- ✅ **Right Sidebar** - Sidebar on right, app on left
- ✅ **Sidebar width** - 280px fixed
- ✅ **Sidebar sections**:
  - Quick Access - Vertical app list (production apps only)
  - Stats - Active apps, uptime
  - Recent Activity - Last 5 items from activity feed
- ✅ **Close button** (×) - Hide sidebar with one click
- ✅ **Auto-updates** - Refreshes when switching apps
- ✅ **Active app highlighting** - Current app shown in sidebar
- ✅ CSS flexbox order - `body.layout-sidebar-left` / `body.layout-sidebar-right`
- ✅ localStorage persistence
- ✅ Real-time switching - No reload!

**Sidebar Styling**:
```css
.sidebar { width: 280px; background: var(--bg-secondary); }
body.layout-sidebar-hidden .sidebar { display: none !important; }
body.layout-sidebar-left .sidebar { display: flex !important; order: 1; }
body.layout-sidebar-right .sidebar { display: flex !important; order: 2; }
```

### Testing Verification ✅

**All features tested**:
- ✅ `test_custom_colors.js` - 6/6 checks passed
- ✅ `test_layout_preferences.js` - 10/10 checks passed
- ✅ `test_font_sizes.py` - 29/29 elements scale correctly

---

## 🚀 What's Next - Phase 3 Performance (YOUR FOCUS!)

### Current Priority: infrastructure/TODO.md (lines 128-140)

**Phase 3 Performance & Scalability** (0/5 complete):
1. [ ] **Redis caching** - Replace in-memory cache with Redis
2. [ ] **Database connection pooling** - Efficient DB access (when DB added)
3. [ ] **Lazy loading** - Apps load on-demand (AL GEDAAN met iframe! Verify + document)
4. [ ] **Code splitting** - Separate JS bundles per app
5. [ ] **CDN for static assets** - Faster delivery (local CDN of cloud?)

**BELANGRIJK**: Lees TODO.md + ROADMAP.md COMPLEET voor je begint!

---

## 📊 Architecture Overview

```
┌─────────────────────────────────────────────────────────────────┐
│                   UNIFIED DASHBOARD (v3.0)                       │
│  http://localhost:5051                                           │
│                                                                  │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │ Navbar:                                                   │  │
│  │  [📡] [✈️ ADS-B][📡 APRS-RX]...[🌓 Theme][⚙️ Settings]  │  │
│  └──────────────────────────────────────────────────────────┘  │
│                                                                  │
│  ┌─────┬────────────────────────────────────────────────────┐  │
│  │Side │ App Container (iframe):                            │  │
│  │bar  │                                                     │  │
│  │(opt)│  ┌─────────────────────────────────────────────┐  │  │
│  │     │  │ ADS-B Dashboard (adsb-dashboard.html)      │  │  │
│  │Apps │  │  - Leaflet map with rotating aircraft     │  │  │
│  │Stats│  │  - Aircraft table (ICAO, alt, speed)      │  │  │
│  │Feed │  │  - Flight replay (1x/5x/10x speed)        │  │  │
│  │     │  │  - WebSocket /ws/adsb                     │  │  │
│  │×    │  └─────────────────────────────────────────────┘  │  │
│  └─────┴────────────────────────────────────────────────────┘  │
│                                                                  │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │ Footer: v2.0 | PortaPack H2 | Current: ADS-B            │  │
│  └──────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────┘
         │
         │ WebSocket /ws/{app_id}
         │ REST API /api/v1/{app_id}/*
         │ Settings API /api/settings/*
         │ Health /health, Stats /api/stats
         ↓
┌─────────────────────────────────────────────────────────────────┐
│              FASTAPI SERVER (sdr_web_server.py)                  │
│                                                                  │
│  Middleware:                                                     │
│   ✅ CORS (localhost, Tailscale, wildcard)                      │
│   ✅ Rate limiting (100 req/min per IP, token bucket)           │
│   ✅ Request logging (timing, stats tracking)                   │
│   ✅ Error handling (500/422/404 JSON responses)                │
│   ✅ Response caching (in-memory TTL: 2s for /api/stats)        │
│                                                                  │
│  Background Tasks:                                               │
│   ✅ aircraft_update_loop() → Broadcast every 2s (configurable) │
│   ✅ cache_cleanup_loop() → Clean expired entries every 60s     │
│                                                                  │
│  Endpoints:                                                      │
│   ✅ GET / → Unified dashboard                                  │
│   ✅ GET /dashboard/{app_id?} → Deep linking                    │
│   ✅ WebSocket /ws/{app_id} → Per-app WebSocket                 │
│   ✅ GET /api/v1/apps/registry → 12 apps                        │
│   ✅ GET /api/status → System status                            │
│   ✅ GET /api/stats → Server statistics (cached)                │
│   ✅ GET /health → Health check (Docker/K8s)                    │
│   ✅ POST /api/settings/update-interval → Change broadcast freq │
└─────────────────────────────────────────────────────────────────┘
         │
         │ Serial Console API (fopen, fread)
         ↓
┌─────────────────────────────────────────────────────────────────┐
│          PortaPack H2 Controller (portapack.py)                  │
│   - Serial: COM3, 115200 baud                                   │
│   - ADS-B app control                                            │
│   - File reading (ADSB.TXT)                                     │
└─────────────────────────────────────────────────────────────────┘
         ↓
┌─────────────────────────────────────────────────────────────────┐
│                    PortaPack H2 Hardware                         │
│   - HackRF One SDR (1 MHz - 6 GHz)                              │
│   - ADS-B RX (1090 MHz)                                         │
│   - Serial Console (USB)                                         │
└─────────────────────────────────────────────────────────────────┘
```

---

## 📖 Settings System (Complete Reference)

### localStorage Storage

**Key**: `sdr-dashboard-settings`

**Current Settings** (all implemented!):
```javascript
{
  theme: 'dark' | 'light' | 'high-contrast',         // ✅ 3 themes
  defaultApp: 'home' | 'adsb' | 'aprs-rx' | ...,     // ✅ Which app loads first
  updateInterval: 1000 | 2000 | 5000 | 10000,        // ✅ WebSocket frequency (ms)
  keyboardShortcuts: 'enabled' | 'disabled',         // ✅ Ctrl+1-9 shortcuts
  fontSize: 'small' | 'medium' | 'large' | 'xlarge', // ✅ Accessibility (4 sizes)
  layout: 'hidden' | 'left' | 'right',               // ✅ Sidebar position
  mapProvider: 'osm' | 'mapbox' | 'google',          // ✅ Map tiles
  customColors: {                                     // ✅ Custom theme colors
    accent: '#007acc',        // Active tabs, borders, buttons
    keyword: '#569cd6',       // Headers, logo
    turquoise: '#4ec9b0'      // Stats, values, success
  }
}
```

### Settings Panel (⚙️ Modal)

**Location**: `static/unified-dashboard.html` lines 111-182

**Sections**:
1. Theme (3 options: dark, light, high-contrast)
2. Default App (home or any production app)
3. Update Interval (1s, 2s, 5s, 10s)
4. Keyboard Shortcuts (enabled/disabled)
5. Font Size (4 sizes: 11px, 13px, 15px, 17px)
6. Sidebar Position (hidden, left, right)
7. Map Provider (OSM, Mapbox, Google Maps)
8. Custom Colors (3 color pickers + reset buttons)

**Buttons**:
- "Reset All Colors" - Restores default color palette
- "Cancel" - Closes modal without saving
- "Save Settings" - Applies + persists to localStorage

---

## 🛠️ API Documentation (Quick Reference)

**Complete docs**: [WEB-SERVER-README.md](../WEB-SERVER-README.md)

### Core Endpoints

```
GET  /                              → Unified dashboard (HTML)
GET  /dashboard                     → Home page
GET  /dashboard/{app_id}            → Deep link to app

GET  /api/v1/apps/registry          → App registry (12 apps)
GET  /api/status                    → System status (PortaPack, aircraft, clients)
GET  /api/stats                     → Server statistics (CACHED 2s)
GET  /health                        → Health check (Docker/K8s)

GET  /api/settings/update-interval  → Current interval (ms)
POST /api/settings/update-interval  → Set interval (1000-10000ms)

WS   /ws/{app_id}                   → Per-app WebSocket
WS   /ws                            → Legacy (maps to /ws/adsb)
```

### Response Caching

**Current** (Phase 3 HIGH):
- `/api/stats` cached 2 seconds (in-memory)
- `"cached": true/false` flag in response
- Cache cleanup every 60 seconds

**Future** (Phase 3 Performance - YOUR TASK!):
- Redis cache (persistent, shared across instances)
- Longer TTL for static data
- Cache invalidation on updates

### Rate Limiting

**Current**: 100 requests/minute per IP (token bucket)

**Headers**:
```
X-RateLimit-Limit: 100
X-RateLimit-Remaining: 95
X-RateLimit-Reset: 1700000000
```

**429 Response**:
```json
{
  "status": "error",
  "error": "Rate limit exceeded",
  "retry_after": 45
}
```

---

## 🎯 Your First Actions

### 1. Lees Documentatie COMPLEET ⚠️ VERPLICHT!

**Vóór ANY coding**:
1. ✅ Lees **infrastructure/TODO.md** COMPLEET
2. ✅ Lees **infrastructure/ROADMAP.md** COMPLEET
3. ✅ Lees **WEB-SERVER-README.md** (relevante secties)
4. ✅ Bestudeer bestaande code (begrijp VOOR je wijzigt!)

### 2. Pick Een Taak uit Phase 3 Performance

**From TODO.md lines 128-140**:
- Redis caching
- Database connection pooling
- Lazy loading (verify + document, already done!)
- Code splitting
- CDN for static assets

### 3. Plan Je Aanpak

**Denk eerst, code later**:
- Wat wijzig je precies?
- Welke files raak je aan?
- Welke documentatie moet worden updated?
- Hoe test je het?

### 4. Implement Zorgvuldig

**Tijdens implementatie**:
- Update TODO.md (mark in_progress)
- Test na elke wijziging (don't batch!)
- Documenteer inline (comments, docstrings)
- Werk zorgvuldig (niet snel!)

### 5. Document EVERYTHING

**Na implementatie**:
- Update TODO.md (mark ✅ completed)
- Update ROADMAP.md (progress tracking)
- Update WEB-SERVER-README.md (if API changes)
- Test grondig (does everything still work?)

---

## ⚠️ Common Pitfalls

### DON'T:
- ❌ Skip reading TODO.md + ROADMAP.md
- ❌ Code without understanding existing implementation
- ❌ Forget to update documentation
- ❌ Rush (speed is NOT important!)
- ❌ Break existing features
- ❌ Invent new priorities (follow TODO.md!)

### DO:
- ✅ Read EVERYTHING before starting
- ✅ Study existing code thoroughly
- ✅ Update ALL documentation
- ✅ Test after each change
- ✅ Work carefully and professionally
- ✅ Follow the roadmap

---

## 💡 Robin's Vision

> "een beetje zoals claude code extension voor vs-code!! snap je? die web server draait op port 5050 sdr webserver moet op port 5051 gaan draaien en dan inscreen rechts claud-code draaien :)"

**Translation**: Split-screen interface (SDR + Claude AI) accessible from AR glasses via Tailscale.

**28-year dream**: From Robin's first SDR to AI-controlled SDR with AR visualization! 🚀

**AR Setup** (3 screens):
- Screen 1: Aircraft table + stats
- Screen 2: Claude Code terminal
- Screen 3: Live map

---

## 🎉 You're Starting From a Solid Foundation!

**What's Complete**:
- ✅ Phase 1 - Single-app ADS-B (production!)
- ✅ Phase 2 - Unified dashboard (12 apps!)
- ✅ Phase 3 HIGH - Operations (6/6!)
- ✅ Phase 3 MEDIUM - Theme & Customization (4/4!) ⭐ **JUST FINISHED!**

**What's Next** (YOUR MISSION):
- ⏳ Phase 3 Performance - 5 tasks (0/5 complete)

**Remember**:
- 📖 **Lees je COMPLEET in** - Read TODO.md, ROADMAP.md, code
- 🎨 **Werk ZORGVULDIG** - Not fast, but CAREFULLY
- 📝 **Documenteer ALLES** - Update ALL docs as you work
- ✅ **Test GRONDIG** - Test after each change
- 🔄 **Volg de ROADMAP** - Follow the plan, don't invent priorities

---

**Created**: 2025-11-22
**Updated**: 2025-11-22 (Evening - Phase 3 MEDIUM complete!)
**For**: Claude Code sessions working on Infrastructure
**Context**: Phases 1+2+3 HIGH+MEDIUM complete, Phase 3 Performance next
**Status**: ✅ 10/16 Phase 3 complete, ⏳ 5 Performance tasks remaining

---

## 📋 Quick Reference - File Locations

**Documentation** (READ FIRST!):
- `infrastructure/TODO.md` - ⭐⭐ What needs doing? (READ THIS FIRST!)
- `infrastructure/ROADMAP.md` - ⭐ How does it fit the plan?
- `WEB-SERVER-README.md` - Complete API documentation

**Code** (Main Files):
- `sdr_web_server.py` - FastAPI server (479 lines)
- `static/unified-dashboard.html` - Main HTML (219 lines)
- `static/unified-dashboard.js` - Main JavaScript (700+ lines)
- `static/unified-styles.css` - All CSS themes (900+ lines)

**Tests** (Use These!):
- `test_layout_preferences.js` - Layout features (10 checks)
- `test_custom_colors.js` - Color customization (6 checks)
- `test_font_sizes.py` - Font scaling (29 elements)

**Good Luck!** 🚀
