# ADS-B App - Mini Roadmap

**App**: ADS-B Aircraft Tracking
**Current Version**: 2.7.0 (Production Ready)
**Last Updated**: 2025-11-22

---

## 🎯 Vision

Transform the ADS-B app from a working aircraft tracker into a **professional-grade aircraft monitoring system** with advanced replay controls, data analysis, and AI-powered features.

---

## ✅ Phase 2.7: COMPLETE (2025-11-22)

**Achievements**:
- Live aircraft tracking working
- Flight track replay with smooth animation
- Web dashboard with VSCode dark theme
- AR-ready 3-screen interface
- All 6 major bugs fixed

**Time**: 7.5 hours across 2 sessions
**Result**: Production-ready system! ✅

---

## 🚀 Phase 2.8: Playback Controls (Next Priority)

**Goal**: Add professional playback controls to flight replay

**Timeline**: 1-2 sessions (estimate: 3-5 hours)

### Features
1. **Timeline scrubber** ⭐ HIGHEST PRIORITY
   - Draggable slider to seek to any point in track
   - Visual timeline with position markers
   - Current time / total duration display
   - Thumbnail preview on hover (optional)

2. **Pause/Play button**
   - Toggle playback on/off
   - Resume from exact position
   - Keyboard shortcut (spacebar)

3. **Restart button**
   - Jump back to beginning of track
   - Keep selected aircraft active

4. **Step controls**
   - Previous/Next waypoint buttons
   - Frame-by-frame control
   - Keyboard shortcuts (arrow keys)

### Technical Approach
- Add `playbackState` to replay object (playing/paused/stopped)
- Modify animation loop to respect paused state
- Add timeline UI element below map
- Calculate timestamp from currentIndex and waypoint timestamps

### Success Criteria
- ✅ Timeline scrubber works smoothly
- ✅ Pause/play preserves exact position
- ✅ Keyboard shortcuts functional
- ✅ No performance impact

---

## 🗺️ Phase 2.9: Map Enhancements

**Goal**: Improve map controls and aircraft following

**Timeline**: 1-2 sessions (estimate: 2-4 hours)

### Features
1. **Auto-zoom to aircraft**
   - Zoom map to fit entire flight track when replay starts
   - Option to auto-zoom or keep current view
   - Smooth zoom animation

2. **Follow mode**
   - Keep camera centered on moving aircraft
   - Pan map as aircraft moves
   - Option to enable/disable per aircraft

3. **Zoom controls**
   - +/- buttons for manual zoom
   - Zoom level indicator
   - Mouse wheel zoom (already works with Leaflet)

### Technical Approach
- Use Leaflet `fitBounds()` for auto-zoom
- Track marker position in animation loop
- Use `panTo()` for follow mode
- Add UI controls for zoom levels

### Success Criteria
- ✅ Auto-zoom works on replay start
- ✅ Follow mode keeps aircraft centered
- ✅ Smooth zoom transitions
- ✅ No flickering or jumpy movement

---

## 📊 Phase 2.10: Data Enhancements

**Goal**: Add aircraft information and historical data

**Timeline**: 2-3 sessions (estimate: 5-8 hours)

### Features
1. **Aircraft info panel**
   - Click marker to show detailed info
   - Registration, operator, aircraft type
   - Departure/arrival airports (if available)
   - Live photos from JetPhotos API (optional)

2. **Aircraft database integration**
   - Local SQLite database or API calls
   - ADS-B hex → registration lookup
   - Aircraft type → icon mapping
   - Operator → logo display

3. **Historical tracks**
   - Save tracks to database
   - Browse past flights
   - Compare tracks over time
   - Export as KML/GPX/JSON

### Technical Approach
- Add SQLite database for aircraft/tracks
- Create info panel component in dashboard
- Implement database lookup endpoints
- Add export functionality to server

### Success Criteria
- ✅ Info panel shows correct data
- ✅ Database lookups work offline
- ✅ Historical tracks browseable
- ✅ Export works for all formats

---

## 📈 Phase 2.11: Performance & Scale

**Goal**: Handle 100+ aircraft simultaneously

**Timeline**: 1-2 sessions (estimate: 3-5 hours)

### Features
1. **Lazy loading**
   - Don't load all aircraft at once
   - Load on-demand when checkbox clicked
   - Pagination in aircraft table

2. **Virtual scrolling**
   - Render only visible table rows
   - Support 1000+ aircraft in table
   - Smooth scrolling performance

3. **WebGL rendering** (optional)
   - Use Leaflet.Canvas for markers
   - GPU-accelerated rendering
   - Faster trail drawing

### Technical Approach
- Implement virtual scroll library
- Switch to Canvas renderer for markers
- Optimize trail polylines (reduce points)
- Add indexing to data structures

### Success Criteria
- ✅ 100+ aircraft trackable
- ✅ Table scrolls smoothly
- ✅ 60fps maintained
- ✅ <500MB memory usage

---

## 🎨 Phase 2.12: UI/UX Polish

**Goal**: Professional-looking interface

**Timeline**: 2-3 sessions (estimate: 4-6 hours)

### Features
1. **Responsive design**
   - Mobile-friendly layout
   - Touch controls for timeline
   - Adaptive table columns

2. **Theme support**
   - Light/dark theme toggle
   - User preference saved
   - Theme switcher button

3. **Graphs & visualization**
   - Altitude graph during replay
   - Speed graph
   - Heading changes
   - Interactive charts (Chart.js)

### Technical Approach
- Add CSS media queries
- Implement theme switcher
- Integrate Chart.js library
- Design mobile-first layout

### Success Criteria
- ✅ Works on mobile (phone/tablet)
- ✅ Both themes look good
- ✅ Graphs show correct data
- ✅ Touch controls responsive

---

## 🤖 Phase 2.13: AI Features (Future)

**Goal**: Natural language interface and intelligent analysis

**Timeline**: 3-4 sessions (estimate: 8-12 hours)

### Features
1. **Natural language search**
   - "Show me all Boeing 737s"
   - "Which aircraft is flying fastest?"
   - "Find aircraft near Brussels"

2. **Anomaly detection**
   - Unusual altitude changes
   - Erratic flight paths
   - Lost signal alerts

3. **Predictive tracking**
   - Predict aircraft path
   - Estimated arrival time
   - Collision warnings (close approaches)

### Technical Approach
- Integrate Claude API for NL parsing
- Implement pattern detection algorithms
- Add prediction model (simple linear)
- Create alert system

### Success Criteria
- ✅ NL queries work accurately
- ✅ Anomalies detected correctly
- ✅ Predictions within 5% error
- ✅ Alerts actionable

---

## 🎯 Success Metrics

**Phase 2.7 (Current)**:
- ✅ Working aircraft tracker
- ✅ 60fps animation
- ✅ Production ready

**Phase 2.10 Target**:
- 📍 Timeline scrubber working
- 📍 Auto-zoom implemented
- 📍 Aircraft info panel functional
- 📍 50+ aircraft trackable

**Phase 2.13 Target**:
- 📍 100+ aircraft trackable
- 📍 Mobile-responsive
- 📍 Database integration
- 📍 NL search working

---

## 🔗 Related Documents

- [TODO.md](TODO.md) - Detailed task list
- [SESSION-PROMPT.md](SESSION-PROMPT.md) - Claude Code start prompt
- [../../TODO.md](../../TODO.md) - Global TODO
- [../../planning/roadmap.md](../../planning/roadmap.md) - Original 12-week plan
- [../../overdracht02.md](../../overdracht02.md) - System handoff

---

**Maintained by**: Robin (RetryR)
**Last Review**: 2025-11-22
**Next Review**: After completing Phase 2.8
