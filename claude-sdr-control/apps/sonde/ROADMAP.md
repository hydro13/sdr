# Sonde App - Mini Roadmap

**App**: Weather Balloon (Radiosonde) Tracking
**Current Version**: 0.0.0 (Not Started)
**Last Updated**: 2025-11-22

---

## 🎯 Vision

Build a **radiosonde tracking and recovery system** for tracking weather balloons in real-time, predicting landing zones, and assisting with recovery.

---

## 📡 What is Radiosonde Tracking?

**Radiosondes** are small weather instruments launched twice daily from weather stations worldwide. They transmit telemetry during ascent:
- **GPS position** - Latitude, longitude, altitude
- **Meteorological data** - Temperature, humidity, pressure
- **Flight duration** - 1-3 hours typical
- **Max altitude** - 20-35 km before burst
- **Recovery** - Sondes can be recovered and reused/collected

**Common Sonde Types**:
- **RS41** - Vaisala (most common)
- **RS92** - Vaisala (older generation)
- **DFM** - Graw
- **M10** - Meteo-Radiy
- **iMet** - InterMet Systems

---

## 🚀 Phase 1: Basic Radiosonde Tracking (NOT STARTED)

**Goal**: Track radiosondes in real-time on a map

**Timeline**: 2-3 sessions (estimate: 6-10 hours)

### Features
1. **PortaPack integration**
   - Start Sonde app via Serial Console
   - Read sonde telemetry
   - Support RS41, RS92, DFM, M10, iMet

2. **Sonde parser**
   - Decode GPS position
   - Extract temperature, humidity, pressure
   - Parse sonde ID and type

3. **Web dashboard**
   - Map with balloon marker
   - Altitude graph
   - Telemetry display
   - Flight path trail

### Success Criteria
- ✅ Sonde telemetry decoded correctly
- ✅ Balloon plotted on map
- ✅ Altitude graph shows ascent
- ✅ Live mode working

---

## 🎨 Phase 2: Landing Prediction (FUTURE)

**Goal**: Predict where the balloon will land

**Timeline**: 2-3 sessions (estimate: 5-8 hours)

### Features
- Burst detection (max altitude reached)
- Descent rate calculation
- Wind model integration
- Predicted landing zone marker
- Turn-by-turn navigation to landing site

---

## 🌐 Phase 3: SondeHub Integration (FUTURE)

**Goal**: Connect to global radiosonde network

**Timeline**: 1-2 sessions (estimate: 3-5 hours)

### Features
- Upload telemetry to SondeHub
- Download telemetry from SondeHub
- Compare local reception vs network
- Global sonde activity map

---

## 🔗 Related Documents

- [TODO.md](TODO.md) - Detailed task list
- [SESSION-PROMPT.md](SESSION-PROMPT.md) - Claude Code start prompt

---

**Maintained by**: Robin (RetryR)
**Last Review**: 2025-11-22
