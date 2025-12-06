# Claude SDR Control - Global TODO List

**Last Updated**: 2025-11-22
**Status**: Phase 2.7 Complete - Planning Next Steps

---

## 🎯 Current Status

**✅ COMPLETED (Phase 2.7)**:
- Live aircraft tracking via PortaPack H2
- Web dashboard with flight replay
- AR-ready 3-screen interface
- All 6 major bugs fixed

**📍 NOW**: Planning per-app development strategy

---

## 🔥 Immediate Priorities (ADS-B App)

See [apps/adsb/TODO.md](apps/adsb/TODO.md) for detailed ADS-B app tasks.

**Quick Summary**:
- [ ] Map auto-zoom to selected aircraft
- [ ] Playback controls (pause/play, not just speed)
- [ ] Timeline scrubber (jump to specific point)
- [ ] Multi-aircraft simultaneous replay improvements

---

## 🚀 Phase 3: Multi-App Support

### AIS RX App (Ships Tracking)
**Status**: Not Started
**Priority**: High (next after ADS-B improvements)
**Directory**: [apps/ais/](apps/ais/) (to be created)

**Tasks**:
- [ ] Research AIS message format (NMEA 0183)
- [ ] Create AIS parser (similar to adsb.py)
- [ ] Add ship markers to map
- [ ] Implement ship track replay
- [ ] Add MMSI database lookup

### APRS RX App (Ham Radio)
**Status**: Not Started
**Priority**: Medium
**Directory**: [apps/aprs/](apps/aprs/) (to be created)

**Tasks**:
- [ ] Research APRS packet format
- [ ] Create APRS parser
- [ ] Add station markers to map
- [ ] Implement weather station display
- [ ] Add callsign database lookup

### POCSAG RX App (Pagers)
**Status**: Not Started
**Priority**: Low
**Directory**: [apps/pocsag/](apps/pocsag/) (to be created)

**Tasks**:
- [ ] Research POCSAG message format
- [ ] Create POCSAG parser
- [ ] Add pager message display
- [ ] Implement message filtering
- [ ] Add address database

---

## 🛠️ Infrastructure Improvements

### Dashboard Enhancements
- [ ] Unified app switcher (ADS-B / AIS / APRS / POCSAG tabs)
- [ ] Per-app color schemes
- [ ] Multi-layer map support (aircraft + ships + stations simultaneously)
- [ ] Filter controls (show/hide by app type)

### Backend Improvements
- [ ] Multi-parser support (run multiple parsers simultaneously)
- [ ] Unified data model (aircraft, ships, stations all in one format)
- [ ] Per-app WebSocket channels
- [ ] Database integration (aircraft/ship/callsign lookups)

### Documentation
- [ ] Per-app development guide
- [ ] API documentation (OpenAPI/Swagger)
- [ ] Video tutorials for each app
- [ ] Deployment guide (Docker, systemd, etc.)

---

## 💡 Original Roadmap Items (Not Yet Implemented)

See [planning/roadmap.md](planning/roadmap.md) for original 12-week plan.

### Roadmap Phase 2: Advanced PortaPack Control
**Status**: Research complete, not implemented
**Priority**: Low (focus on apps first)

- [ ] Full PortaPack app management via serial
- [ ] Screen reading and widget parsing
- [ ] Keyboard input simulation
- [ ] Advanced parameter control

### Roadmap Phase 3: Windows SDR Integration
**Status**: Research complete, not implemented
**Priority**: Low (PortaPack working well)

- [ ] SDR# control (JSON API)
- [ ] SDR Console control (CAT protocol)
- [ ] Unified interface across platforms
- [ ] Auto-detection and backend switching

### Roadmap Phase 4: Intelligence Layer
**Status**: Not started
**Priority**: Medium (after multi-app support)

- [ ] Autonomous spectrum scanning
- [ ] Smart frequency selection
- [ ] Historical context and bookmarks
- [ ] Natural language command parsing

### Roadmap Phase 5: Advanced Features
**Status**: Research complete, not implemented
**Priority**: Low (nice to have)

- [ ] Direct HackRF hardware control (pyhackrf2)
- [ ] GNU Radio flowgraph integration
- [ ] Signal analysis and visualization
- [ ] Custom DSP pipelines

---

## 📊 Quality & Testing

### Testing
- [ ] Unit tests for parsers (adsb.py, ais.py, etc.)
- [ ] Integration tests for web server
- [ ] End-to-end tests for dashboard
- [ ] Performance tests (1000+ objects on map)

### Documentation
- [ ] Code documentation (docstrings)
- [ ] Architecture decision records (ADRs)
- [ ] Troubleshooting guide
- [ ] FAQ

### Deployment
- [ ] Docker container
- [ ] Docker Compose (web + terminal)
- [ ] Systemd service files
- [ ] Installation script

---

## 🔮 Future Ideas (Parking Lot)

**Advanced Features**:
- Voice control integration (Whisper AI)
- Satellite tracking (ISS, weather satellites)
- IoT device analysis (433 MHz, LoRa)
- Emergency services monitoring
- Database lookups (aircraft registration, ship info, callsigns)
- Export tracks to KML/GPX
- Altitude/speed graphs during replay
- Multi-user support (read-only observers)

**Integration**:
- Home Assistant integration
- Grafana dashboards
- MQTT publishing
- Slack/Discord notifications

---

## 📋 Per-App Development Workflow

**For each new app (AIS, APRS, POCSAG, etc.)**:

1. Create app directory: `apps/<app-name>/`
2. Create app files:
   - `TODO.md` - App-specific tasks
   - `ROADMAP.md` - App mini-roadmap
   - `SESSION-PROMPT.md` - Claude Code start prompt
3. Start Claude Code session with SESSION-PROMPT.md
4. Build parser (similar to adsb.py)
5. Add to web dashboard
6. Test and document
7. Mark complete in global TODO

**This approach enables**:
- Focused development per app
- Clear handoff between sessions
- Consistent structure across apps
- Easy onboarding for new contributors

---

## 🎯 Success Metrics

**Phase 2.7 (Current)**:
- ✅ Live aircraft tracking working
- ✅ 60fps smooth animation
- ✅ 6 bugs fixed and documented
- ✅ Robin's 28-year dream realized!

**Phase 3 Target** (Multi-App Support):
- [ ] 3+ apps working (ADS-B + AIS + APRS)
- [ ] Unified dashboard with app switcher
- [ ] All apps with replay capability
- [ ] Performance: 500+ objects on map without lag

**Phase 4 Target** (Intelligence):
- [ ] Natural language commands working
- [ ] Autonomous scanning functional
- [ ] Historical context preserved across sessions

---

**Maintained by**: Robin (RetryR)
**Last Review**: 2025-11-22
**Next Review**: After completing first Phase 3 app (AIS)
