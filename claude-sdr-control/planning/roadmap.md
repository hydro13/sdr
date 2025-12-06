# Claude SDR Control - Implementation Roadmap

**Project**: AI-Controlled SDR via Claude Code
**Created**: 2025-11-21
**Updated**: 2025-11-22
**Status**: ⚠️ **ORIGINAL PLAN - SEE STATUS UPDATE BELOW**

---

## 🚨 STATUS UPDATE (2025-11-22)

**This roadmap is the ORIGINAL 12-week plan. It was NOT followed!**

**What Actually Happened:**
- ✅ **Phase 1 Complete** (2025-11-21) - Serial control + file reading
- ✅ **Web Dashboard Built** (2025-11-22) - Phases 2-2.7 completed in 7.5 hours!
  - Phase 2: Live map with WebSocket updates
  - Phase 2.5: Replay mode with smart caching
  - Phase 2.6: VSCode theme + UI controls
  - Phase 2.7: Flight track replay with smooth animation

**Key Deviation:**
- Original roadmap Phase 6 (Remote & Web) was implemented FIRST as Phases 2-2.7
- Original roadmap Phases 2-5 (Advanced PortaPack, Windows SDR, Intelligence, HackRF) are NOT implemented yet

**Current Status:**
- **PRODUCTION READY** - Live aircraft tracking system working
- Latest commit: `da2ebad` - "Track replay animation FIXED"
- See [overdracht02.md](../overdracht02.md) for complete system status

**This document below is the ORIGINAL PLAN for historical reference.**

---

## Vision

Enable **natural language control** of Software Defined Radio (SDR) equipment through Claude Code. Users can interact with their SDR using conversational commands instead of manual GUI operation or low-level programming.

**Example Interaction**:
```
User: "Tune to 433.92 MHz and listen for signals"
Claude Code: → Sets frequency to 433.92 MHz
             → Reads signal strength
             → "Tuned to 433.92 MHz, signal strength: -45 dBm"
```

---

## Implementation Phases

### 🎯 Phase 1: Foundation (Week 1-2)

**Goal**: Establish basic SDR control infrastructure

#### Deliverables

1. **Python SDR Controller Library**
   - Serial communication wrapper (pyserial)
   - PortaPack Serial Console commands
   - Basic error handling

2. **Initial Claude Code Tool**
   - Simple Bash tool wrapper
   - Commands: set_frequency, get_status
   - Response parsing

3. **Testing Infrastructure**
   - Hardware connection test
   - Command execution test
   - Response verification test

#### Success Criteria
✅ Claude Code can execute basic commands
✅ Frequency changes work reliably
✅ Status readback functions correctly

---

### 🚀 Phase 2: Core Features (Week 3-4)

**Goal**: Implement essential SDR operations

#### Deliverables

1. **App Management**
   - List available PortaPack apps
   - Start/stop apps
   - Monitor app status

2. **Input Control**
   - Keyboard input simulation (hex encoding)
   - Screen reading (accessibility_readall)
   - Widget parsing

3. **Extended Operations**
   - Set mode (FM, AM, NFM, WFM, etc.)
   - Adjust gain (LNA, VGA)
   - Configure filters

#### Success Criteria
✅ Claude Code can operate all major PortaPack apps
✅ Screen reading works reliably
✅ User can perform complex operations via natural language

---

### 🎨 Phase 3: Windows SDR Integration (Week 5-6)

**Goal**: Add support for Windows SDR software

#### Deliverables

1. **SDR# Net Remote Integration**
   - JSON API client
   - Network/Serial connection handling
   - All major parameters (freq, mode, gain, squelch, etc.)

2. **SDR Console CAT Support**
   - Kenwood TS-2000 protocol implementation
   - Serial port communication
   - Multi-receiver support

3. **Unified Interface**
   - Backend abstraction layer
   - Single API for multiple SDR platforms
   - Auto-detection where possible

#### Success Criteria
✅ Claude Code works with SDR# and SDR Console
✅ Users can choose backend via configuration
✅ Consistent experience across platforms

---

### 🧠 Phase 4: Intelligence Layer (Week 7-8)

**Goal**: Add AI-driven features beyond basic control

#### Deliverables

1. **Spectrum Scanning**
   - Auto-scan frequency ranges
   - Detect active signals
   - Report findings in natural language

2. **Smart Tuning**
   - "Find the strongest FM station"
   - "Look for activity near 433 MHz"
   - Context-aware frequency selection

3. **Historical Context**
   - Remember previous frequencies
   - "Go back to that station we listened to earlier"
   - Frequency bookmarks

#### Success Criteria
✅ Claude Code can autonomously scan spectrum
✅ Context awareness works across sessions
✅ Users can use high-level commands

---

### 🔬 Phase 5: Advanced Features (Week 9-10)

**Goal**: Implement power-user and advanced capabilities

#### Deliverables

1. **HackRF Python Library Integration**
   - Direct hardware control (pyhackrf2)
   - Raw IQ data access
   - Custom signal processing

2. **GNU Radio Integration** (Optional)
   - Flowgraph control
   - XMLRPC remote operation
   - Advanced demodulation

3. **Signal Analysis**
   - Power spectrum display
   - Signal strength monitoring
   - FFT analysis results

#### Success Criteria
✅ Power users can access low-level control
✅ Custom SDR processing possible
✅ Claude Code can present analyzed data

---

### 🌐 Phase 6: Remote & Web (Week 11-12)

**Goal**: Enable remote SDR operation

#### Deliverables

1. **REST API Server**
   - Flask/FastAPI web service
   - Expose SDR control via HTTP
   - Authentication & authorization

2. **WebSocket Support**
   - Real-time signal updates
   - Live spectrum data
   - Push notifications

3. **Multi-user Support**
   - Concurrent users (read-only observers)
   - Queue for exclusive operations
   - Usage logging

#### Success Criteria
✅ SDR accessible over network
✅ Multiple users can observe
✅ Claude Code can work remotely

---

## Technology Stack

### Core Components

| Component | Technology | Purpose |
|-----------|-----------|---------|
| **SDR Control** | Python + pyserial | Serial communication |
| **Windows SDR** | JSON/CAT protocols | SDR# / SDR Console |
| **Hardware Control** | pyhackrf2 | Direct HackRF access |
| **DSP (optional)** | GNU Radio | Advanced processing |
| **Web API (optional)** | FastAPI | Remote control |
| **Claude Code Tool** | Bash wrapper | Integration |

### Dependencies

```
pyserial        # Serial port communication
pyhackrf2       # HackRF Python bindings (optional)
gnuradio        # GNU Radio (optional, advanced)
fastapi         # Web API (optional, Phase 6)
uvicorn         # ASGI server (optional, Phase 6)
```

---

## Resource Requirements

### Hardware
- **PortaPack H2 + HackRF One** (primary test platform)
- **Windows PC** (for SDR# / SDR Console testing)
- **USB cables** (reliable connection)

### Software
- **Python 3.8+**
- **Claude Code** (latest version)
- **SDR software** (SDR#, SDR Console, etc.)
- **PortaPack Mayhem firmware** (latest)

### Knowledge
- **SDR basics** - Frequency, modulation, gain concepts
- **Serial protocols** - Understanding of serial communication
- **Python** - Intermediate level
- **Claude Code** - Tool development experience

---

## Risk Assessment

### High Risk ⚠️

1. **Hardware Reliability**
   - Risk: USB connection issues, serial port conflicts
   - Mitigation: Robust error handling, connection retry logic

2. **Command Parsing**
   - Risk: Screen/widget parsing may be fragile
   - Mitigation: Multiple parsing strategies, fallbacks

3. **Platform Differences**
   - Risk: Behavior varies across SDR software
   - Mitigation: Abstraction layer, per-backend adapters

### Medium Risk 🟡

1. **Performance**
   - Risk: Serial latency may cause delays
   - Mitigation: Async operations, timeouts

2. **User Expectations**
   - Risk: Users expect instant response
   - Mitigation: Clear feedback, status updates

### Low Risk ✅

1. **API Stability**
   - Risk: PortaPack firmware changes
   - Mitigation: Version detection, graceful degradation

---

## Success Metrics

### Phase 1 (Foundation)
- ✅ 95%+ command success rate
- ✅ <1 second response time
- ✅ Zero crashes in 100 command test

### Phase 2 (Core Features)
- ✅ All PortaPack apps accessible
- ✅ Screen reading 90%+ accurate
- ✅ Complex operations (5+ steps) work

### Phase 3 (Windows SDR)
- ✅ SDR# fully controllable
- ✅ SDR Console basic operations work
- ✅ Backend switching seamless

### Phase 4 (Intelligence)
- ✅ Autonomous scanning works
- ✅ Context memory reliable
- ✅ Natural language commands understood

### Phase 5 (Advanced)
- ✅ Raw IQ data accessible
- ✅ GNU Radio integration functional (if implemented)
- ✅ Analysis results accurate

### Phase 6 (Remote)
- ✅ REST API stable
- ✅ Multi-user works without conflicts
- ✅ Remote latency acceptable (<2 sec)

---

## Timeline Summary

```
Week 1-2:   Foundation ███████████░░░░░░░░░░░░░
Week 3-4:   Core Features       ███████████░░░░░░░░░░
Week 5-6:   Windows SDR                 ███████████░░░░
Week 7-8:   Intelligence                        ███████████
Week 9-10:  Advanced (Optional)                         ██████
Week 11-12: Remote (Optional)                                 ██
```

**MVP**: End of Week 4 (Foundation + Core Features)
**Full Feature**: End of Week 8 (+ Windows SDR + Intelligence)
**Complete**: End of Week 12 (all phases)

---

## Next Steps

### Immediate (This Week)
1. ✅ Complete research (DONE)
2. ⏳ Write technical specs
3. ⏳ Create project README
4. 🔜 Set up Python development environment
5. 🔜 Test PortaPack serial connection

### Short Term (Next Week)
1. Implement Python SDR controller library
2. Create basic Claude Code tool
3. Test with real hardware
4. Iterate based on findings

### Medium Term (Month 1)
1. Complete Phase 1 & 2
2. Begin Windows SDR integration
3. Document learnings
4. Gather user feedback

---

## Open Questions

1. **Should we support multiple simultaneous SDR backends?**
   - Potential use case: PortaPack for quick scans, GNU Radio for analysis
   - Complexity: High
   - Priority: Low (defer to Phase 5+)

2. **How to handle SDR state across Claude Code sessions?**
   - Option A: Save state to file
   - Option B: Query SDR for current state
   - Recommendation: Both (query + cache)

3. **Should Claude Code auto-detect SDR hardware/software?**
   - Pros: User-friendly
   - Cons: Complex, may fail
   - Recommendation: Manual configuration initially, auto-detect as enhancement

4. **What level of DSP should Claude Code expose?**
   - Basic: Frequency, mode, gain
   - Advanced: Filters, demodulation parameters
   - Expert: Raw IQ access, custom DSP
   - Recommendation: Start basic, add advanced gradually

---

**Document Status**: ✅ Complete
**Next Document**: [Technical Specifications](../specs/python-api-design.md)
**Review**: Needed before implementation begins
