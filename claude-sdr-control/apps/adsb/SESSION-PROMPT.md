# ADS-B App - Claude Code Session Prompt

**Purpose**: This document provides complete context for starting a new Claude Code session to work on the ADS-B aircraft tracking app.

**Last Updated**: 2025-11-22

---

## 🎯 Quick Context

You're working on the **ADS-B aircraft tracking app** for the Claude SDR Control project. This app tracks live aircraft via a PortaPack H2 SDR device and displays them on a web dashboard with flight replay capabilities.

**Current Status**: ✅ Phase 2.7 Complete (Production Ready)
**Your Mission**: Implement improvements from [TODO.md](TODO.md) and [ROADMAP.md](ROADMAP.md)

---

## 📂 Critical File Locations

```
dev/SDR/claude-sdr-control/
├── sdr_web_server.py              (FastAPI server, port 5051, 323 lines)
├── static/
│   ├── dashboard.html             (Main dashboard, 673 lines)
│   └── ar-view.html               (3-screen AR container)
├── src/claude_sdr/
│   ├── controllers/
│   │   └── portapack.py           (Serial control, 417 lines)
│   └── parsers/
│       └── adsb.py                (ADS-B parser, 289 lines)
├── logs/
│   └── ADSB.TXT                   (Cached log, 413KB)
└── apps/adsb/
    ├── TODO.md                    (This app's tasks)
    ├── ROADMAP.md                 (This app's mini-roadmap)
    └── SESSION-PROMPT.md          (This file)
```

---

## ✅ What's Working (DON'T BREAK THIS!)

**Core Features**:
- ✅ Live aircraft tracking via PortaPack H2 Serial Console API
- ✅ ADS-B log parsing (adsb.py)
- ✅ Web dashboard with live map (Leaflet.js)
- ✅ Flight track replay with smooth animation (60fps)
- ✅ Speed control (1x/5x/10x cycling)
- ✅ Turquoise trails showing flight paths
- ✅ REPLAY mode (instant playback from local cache)
- ✅ LIVE mode (real-time serial monitoring)
- ✅ WebSocket broadcasts every 2 seconds
- ✅ REST API endpoints
- ✅ AR-ready 3-screen interface
- ✅ Remote access via Tailscale

**6 Major Bugs Fixed** (DO NOT reintroduce!):
1. ✅ Empty aircraft list after CLEAR
2. ✅ All aircraft plotted in REPLAY mode
3. ✅ Checkbox unchecking immediately
4. ✅ Frame count inflating every 2 seconds
5. ✅ Updates counter incrementing every 2 seconds
6. ✅ **Aircraft not moving during replay** (elapsed time vs delta time fix!)

---

## ⚠️ CRITICAL WARNINGS

### 1. fopen Mode Parameter
**NEVER** add mode parameter to fopen command!
```python
# ✅ CORRECT:
self.send_command(f"fopen {file_path}")

# ❌ WRONG (creates "ADSB.TXT r" file!):
self.send_command(f"fopen {file_path} r")
```

### 2. Parser Clear in REPLAY Mode
Must clear parser before re-parsing to prevent frame count inflation:
```python
if replay_mode:
    parser.clear()  # CRITICAL!
    log_data = local_log.read_text(...)
```

### 3. Animation Loop Timing
Use elapsed time, NOT delta time:
```javascript
// ✅ CORRECT:
const elapsedSeconds = (now - replay.startTime) / 1000;
const targetIndex = Math.floor(elapsedSeconds * playbackSpeed);

// ❌ WRONG (doesn't advance at 60fps!):
const stepsToAdvance = Math.floor(stepsPerSecond * deltaTime);
```

### 4. Position History Recording
Only records when lat/lon CHANGES (line 85 in adsb.py):
```python
if position_changed and self.latitude is not None and self.longitude is not None:
    self.position_history.append(...)
```

### 5. Checkbox State Preservation
Create placeholder IMMEDIATELY before async fetch:
```javascript
activeReplays[icao] = { loading: true };  // BEFORE fetch!
```

---

## 🔥 Current Priorities

See [TODO.md](TODO.md) for complete list. **Top 3**:

1. **Timeline scrubber** - Seek to any point in flight track
2. **Auto-zoom to aircraft** - Zoom map to fit track when replay starts
3. **Pause/play button** - Not just speed cycling

---

## 🏗️ Architecture Overview

**Data Flow**:
```
PortaPack H2 (Serial)
    ↓ (fopen/fread via COM3)
portapack.py (Serial Console API)
    ↓ (read ADSB.TXT)
adsb.py (Parser)
    ↓ (Aircraft dataclass with position_history)
sdr_web_server.py (FastAPI)
    ↓ (WebSocket broadcast every 2s)
dashboard.html (Leaflet.js)
    ↓ (User clicks checkbox)
Flight Replay Animation (60fps)
```

**Key Components**:
- **Aircraft dataclass** (adsb.py): ICAO, callsign, position, altitude, speed, heading, position_history
- **Position history**: List of (timestamp, lat, lon, alt, speed, heading) tuples
- **WebSocket**: Broadcasts all aircraft data every 2 seconds
- **REST API**: `/api/aircraft/{icao}/track` returns position_history for replay
- **Animation loop**: `requestAnimationFrame` at 60fps, uses elapsed time

---

## 🎨 UI Theme & Colors

**VSCode Dark Theme**:
- Background: `#1e1e1e`
- Headers: `#569cd6` (keyword blue)
- Values: `#4ec9b0` (turquoise)
- Borders: `#007acc` (accent blue)
- Aircraft markers: `#ff6600` (bright orange - VISIBLE!)
- Trails: `#4ec9b0` (turquoise, opacity 0.7)

**Buttons**:
- LIVE MODE / REPLAY MODE (toggle active state)
- DOWNLOAD LOG (1m25s download via serial)
- CLEAR DATA (danger red styling)
- SPEED: 1x (cycles to 5x → 10x → 1x)

---

## 🚀 How to Start the System

**Terminal 1: SDR Web Server**
```bash
cd dev/SDR/claude-sdr-control
python sdr_web_server.py
# Server starts on http://localhost:5051
```

**Terminal 2: Claude Terminal (Optional)**
```bash
cd dev/claude-web-interface
python web-terminal-server.py
# Terminal on http://localhost:5050
```

**Browser**:
```
http://localhost:5051                      # Main dashboard
http://localhost:5051/static/ar-view.html  # 3-screen AR view
```

---

## 📖 Documentation Links

**This App**:
- [TODO.md](TODO.md) - Task list for this app
- [ROADMAP.md](ROADMAP.md) - Mini-roadmap for this app

**Project-Wide**:
- [../../README.md](../../README.md) - Project overview
- [../../TODO.md](../../TODO.md) - Global TODO list
- [../../overdracht02.md](../../overdracht02.md) - Complete system handoff (Gen 9→10)
- [../../WEB-SERVER-README.md](../../WEB-SERVER-README.md) - Web server docs
- [../../planning/roadmap.md](../../planning/roadmap.md) - Original 12-week plan

**Research**:
- [../../research/portapack-serial-console.md](../../research/portapack-serial-console.md) - Serial Console API

---

## 🛠️ Development Guidelines

### When Adding Features

1. **Read existing code first** - Understand what's there before changing
2. **Don't break working features** - Test thoroughly
3. **Maintain theme consistency** - Use VSCode dark colors
4. **Update docs** - Update TODO.md when completing tasks
5. **Test with real hardware** - PortaPack H2 if available

### Code Style

**Python** (sdr_web_server.py, adsb.py):
- Use type hints
- Docstrings for all functions
- Follow PEP 8

**JavaScript** (dashboard.html):
- Use `const`/`let` (not `var`)
- Comment complex logic
- Keep functions small

**Performance**:
- 60fps animation (no drops!)
- <2s WebSocket updates
- Instant REPLAY mode reads

---

## 🎯 Success Criteria

After your session, these should be true:

- ✅ All existing features still work
- ✅ New feature(s) implemented from TODO.md
- ✅ No new bugs introduced
- ✅ Code is documented
- ✅ TODO.md updated (mark completed tasks)
- ✅ Performance maintained (60fps)

---

## 💡 Quick Tips

**Adding Timeline Scrubber**:
- Add HTML slider element below map
- Update `currentIndex` when slider dragged
- Show current time / total duration
- Pause animation when scrubbing

**Adding Auto-Zoom**:
- Use Leaflet `fitBounds()` method
- Calculate bounds from position_history
- Add padding for margins
- Smooth zoom transition

**Adding Pause/Play**:
- Add `paused` flag to replay object
- Check flag in animation loop
- Add button to toggle flag
- Keyboard shortcut (spacebar)

---

## 🤖 Your First Steps

1. **Read this entire document** - Get full context
2. **Read [TODO.md](TODO.md)** - See what needs doing
3. **Read [ROADMAP.md](ROADMAP.md)** - Understand the plan
4. **Pick a task** - Start with HIGH PRIORITY items
5. **Read relevant code** - Understand before changing
6. **Implement feature** - Test thoroughly
7. **Update docs** - Mark TODO items complete
8. **Test with dashboard** - Verify it works

---

## 🎉 Good Luck!

You have a **production-ready system** to work with. All core features work. Robin's 28-year dream is realized! Now make it even better. 🚀

**Remember**: Read code first, test thoroughly, don't break what works!

---

**Created**: 2025-11-22
**For**: Claude Code sessions working on ADS-B app
**Context**: Phase 2.7 complete, working on Phase 2.8+
