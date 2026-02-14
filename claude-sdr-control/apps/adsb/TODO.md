# ADS-B App - TODO List

**App**: ADS-B Aircraft Tracking
**Status**: ✅ Phase 2.7 Complete (Production Ready)
**Last Updated**: 2025-11-22

---

## ✅ COMPLETED (Phase 2.7)

**Core Functionality**:
- ✅ Live aircraft tracking via PortaPack H2 Serial Console
- ✅ ADS-B log parsing (adsb.py - 289 lines)
- ✅ Aircraft dataclass with position history
- ✅ Web dashboard (dashboard.html - 673 lines)
- ✅ Live map with rotating aircraft markers
- ✅ Flight track replay with smooth animation
- ✅ Turquoise trails showing flight paths
- ✅ Speed control (1x/5x/10x cycling)
- ✅ Auto-loop when track completes
- ✅ REPLAY mode (instant playback from local cache)
- ✅ LIVE mode (real-time serial monitoring)
- ✅ WebSocket updates every 2 seconds
- ✅ REST API endpoints
- ✅ AR-ready 3-screen interface
- ✅ Remote access via Tailscale

**Bugs Fixed**:
- ✅ Empty aircraft list after CLEAR
- ✅ All aircraft plotted in REPLAY mode
- ✅ Checkbox unchecking immediately
- ✅ Frame count inflating every 2 seconds
- ✅ Updates counter incrementing every 2 seconds
- ✅ Aircraft not moving during replay (elapsed time fix!)

---

## 🔥 HIGH PRIORITY (Immediate Improvements)

### Map Controls
- [ ] **Auto-zoom to selected aircraft** - Zoom map to fit aircraft track when replay starts
- [ ] **Follow mode** - Keep camera centered on moving aircraft during replay
- [ ] **Zoom controls** - +/- buttons or mouse wheel zoom levels

### Playback Controls
- [ ] **Pause/Play button** - Not just speed cycling
- [ ] **Restart button** - Jump back to beginning of track
- [ ] **Step forward/backward** - Frame-by-frame control
- [ ] **Timeline scrubber** - Seek to specific point in track (drag slider)
- [ ] **Current time display** - Show timestamp of current replay position
- [ ] **Track duration display** - Show total track length

### Multi-Aircraft Improvements
- [ ] **Select all/none buttons** - Quickly enable/disable all aircraft
- [ ] **Filter by altitude range** - Only show aircraft above/below certain altitude
- [ ] **Filter by ICAO** - Search/filter by ICAO hex code
- [ ] **Synchronized replay** - Option to sync multiple aircraft to same timeline
- [ ] **Color-coded trails** - Different color per aircraft for clarity

---

## 🎨 MEDIUM PRIORITY (UI/UX Enhancements)

### Dashboard Improvements
- [ ] **Aircraft info panel** - Show detailed info when clicking aircraft marker
- [ ] **Callsign display** - Show callsign on marker labels
- [ ] **Aircraft type icons** - Different icons for commercial/private/helicopter
- [ ] **Altitude graph** - Show altitude profile during replay
- [ ] **Speed graph** - Show speed changes during replay
- [ ] **Dark/Light theme toggle** - User preference
- [ ] **Responsive design** - Mobile-friendly layout

### Data Enhancements
- [ ] **Aircraft database lookup** - Registration, operator, aircraft type
- [ ] **Airport database** - Departure/arrival airports
- [ ] **Flight route display** - Show planned route on map
- [ ] **Historical data** - Save and browse past tracks
- [ ] **Export tracks** - Download as KML/GPX/JSON

---

## 🔧 LOW PRIORITY (Technical Improvements)

### Performance
- [ ] **Lazy loading** - Don't load all aircraft at once in REPLAY mode
- [ ] **Virtual scrolling** - Aircraft table with 1000+ entries
- [ ] **WebGL rendering** - Use WebGL for smoother marker rendering
- [ ] **Trail optimization** - Simplify trail polylines for better performance
- [ ] **Data compression** - Compress WebSocket messages

### Code Quality
- [ ] **Unit tests** - Test adsb.py parser functions
- [ ] **Integration tests** - Test REST API endpoints
- [ ] **E2E tests** - Test dashboard interactions
- [ ] **Type hints** - Add Python type hints throughout
- [ ] **Docstrings** - Document all functions
- [ ] **Linting** - Run pylint/flake8
- [ ] **Code coverage** - Aim for 80%+ coverage

### Deployment
- [ ] **Docker container** - Containerize sdr_web_server.py
- [ ] **Docker Compose** - Web server + Claude terminal
- [ ] **Systemd service** - Auto-start on boot
- [ ] **Installation script** - One-command install
- [ ] **Update script** - Easy updates from Git

---

## 💡 FUTURE IDEAS (Parking Lot)

### Advanced Features
- [ ] **3D view** - Show aircraft altitude in 3D perspective
- [ ] **Heatmap** - Show traffic density over time
- [ ] **Notifications** - Alert when specific aircraft detected
- [ ] **Voice announcements** - TTS for aircraft events
- [ ] **Audio recording** - Record ADS-B audio (if PortaPack supports)
- [ ] **Photo integration** - Link to aircraft photos (JetPhotos API)
- [ ] **Weather overlay** - Show METAR/TAF on map
- [ ] **NOTAM overlay** - Show airspace restrictions

### Integration
- [ ] **FlightAware integration** - Pull flight details
- [ ] **ADS-B Exchange** - Compare with global coverage
- [ ] **Home Assistant** - Publish aircraft count to HA
- [ ] **Grafana dashboard** - Aircraft count over time
- [ ] **MQTT publishing** - Publish aircraft data to MQTT broker
- [ ] **Slack/Discord bot** - Aircraft notifications

### AI Features
- [ ] **Natural language search** - "Show me all Boeing 737s"
- [ ] **Anomaly detection** - Alert on unusual patterns
- [ ] **Predictive tracking** - Predict aircraft path
- [ ] **Voice control** - "Follow aircraft ABC123"

---

## 🐛 Known Issues

**None currently!** All 6 major bugs from Phase 2.7 are fixed. ✅

---

## 📊 Success Metrics

**Current (Phase 2.7)**:
- ✅ 60fps smooth animation
- ✅ 2-second WebSocket updates
- ✅ Instant REPLAY mode reads (~400KB instant)
- ✅ Multi-aircraft replay without frame drops
- ✅ 413KB log download in 1m25s

**Target (Phase 3)**:
- [ ] Auto-zoom working
- [ ] Timeline scrubber functional
- [ ] 100+ aircraft tracked simultaneously
- [ ] <100ms latency on controls
- [ ] Mobile-responsive design

---

## 🔗 Related Files

**Code**:
- [src/claude_sdr/parsers/adsb.py](../../src/claude_sdr/parsers/adsb.py) - ADS-B parser
- [static/dashboard.html](../../static/dashboard.html) - Web dashboard
- [sdr_web_server.py](../../sdr_web_server.py) - FastAPI server

**Documentation**:
- [ROADMAP.md](ROADMAP.md) - ADS-B app mini-roadmap
- [SESSION-PROMPT.md](SESSION-PROMPT.md) - Claude Code start prompt
- [../../TODO.md](../../TODO.md) - Global TODO list
- [../../overdracht02.md](../../overdracht02.md) - Complete system handoff

---

**Maintained by**: Robin (RetryR)
**Last Review**: 2025-11-22
**Next Review**: After implementing auto-zoom
