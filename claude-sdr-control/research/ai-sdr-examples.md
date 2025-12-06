# AI + SDR Integration Examples

**Last Updated**: 2025-11-21
**Purpose**: Research existing AI-controlled SDR projects and applications

## Overview

Dit document verzamelt bestaande projecten die **AI** (LLMs, Machine Learning) combineren met **Software Defined Radio**. Deze voorbeelden tonen wat al mogelijk is en inspireren ons eigen project.

---

## 1. AIR-T (Artificial Intelligence Radio - Transceiver) 🏆

**Company**: Deepwave Digital
**Website**: https://www.crowdsupply.com/deepwave-digital/air-t
**Status**: Commercial product

### Key Features

✅ **Embedded GPU** - NVIDIA Jetson TX2 for real-time ML
✅ **Full SDR** - 300 MHz to 6 GHz continuous coverage
✅ **200+ MHz bandwidth** - Real-time processing
✅ **Autonomous control** - AI engine has complete hardware control
✅ **TensorFlow/PyTorch** - Standard ML frameworks

### Architecture

```
┌──────────────────────────────────────┐
│         AI Engine (GPU)              │  ← Deep learning inference
│    (TensorFlow, PyTorch, etc.)       │
├──────────────────────────────────────┤
│      Radio Control API               │  ← Python bindings
├──────────────────────────────────────┤
│    SDR Hardware (300 MHz - 6 GHz)    │
└──────────────────────────────────────┘
```

### Use Cases
- **Signal classification** - Automatic modulation recognition
- **Spectrum sensing** - Cognitive radio applications
- **Adaptive waveforms** - AI adjusts transmission parameters
- **Signal intelligence** - Automated reconnaissance

### Relevance to Our Project
⭐ **Inspiration** - Shows AI can fully control SDR autonomously
⭐ **Architecture** - Clean API layer between AI and hardware
⭐ **Performance** - GPU enables real-time ML on SDR data

**Difference**: AIR-T is hardware product, we're building software integration

---

## 2. DeepSig OmniSIG 🎯

**Company**: DeepSig (partnered with Epiq Solutions)
**Focus**: AI/ML signal detection and classification

### Key Features

✅ **Deep learning** - Automated feature learning (no hand-crafted features)
✅ **Few-shot learning** - Learns new signals from seconds of data
✅ **Real-time classification** - Deployed directly on SDR
✅ **Adaptive** - Continuously improves with new data

### Technology

**Method**: Convolutional Neural Networks (CNN) on IQ data
**Training**: Supervised learning on labeled signal database
**Deployment**: Edge inference on SDR hardware

### Architecture

```
IQ Samples → Preprocessing → CNN → Signal Classification
     ↓                                    ↓
Raw SDR data                    "This is WiFi 802.11n"
                                "This is Bluetooth LE"
                                "Unknown signal type"
```

### Use Cases
- **Spectrum monitoring** - Identify all active signals
- **Interference detection** - Classify unwanted emissions
- **Security** - Detect unauthorized transmissions
- **Regulatory compliance** - Automated spectrum enforcement

### Relevance to Our Project
⭐ **Signal understanding** - AI doesn't just control, but **understands** signals
⭐ **Classification layer** - Could add to our project (identify what we're receiving)
⭐ **Real-time** - Shows ML inference can run fast enough for SDR

---

## 3. Remote SDR v5 (F1ATB) 📡

**Author**: F1ATB (French ham radio operator)
**GitHub**: https://github.com/F1ATB/Remote-SDR
**Platform**: Raspberry Pi + GNU Radio

### Key Features

✅ **Web GUI** - Browser-based control interface
✅ **GNU Radio backend** - Signal processing via flowgraphs
✅ **Remote operation** - Control SDR over network
✅ **Receive + Transmit** - Full duplex capability

### Supported Hardware
- Adalm-Pluto SDR
- RTL-SDR
- HackRF
- SDRplay

### Architecture

```
┌─────────────────────────────────────────┐
│      Web Browser (GUI)                  │  ← User interface
├─────────────────────────────────────────┤
│      Web Server (Python Flask)          │
├─────────────────────────────────────────┤
│      GNU Radio (Signal Processing)      │
├─────────────────────────────────────────┤
│      SDR Hardware (Pluto/HackRF/etc)    │
└─────────────────────────────────────────┘
```

### Relevance to Our Project
⭐ **Remote control** - Network-based SDR operation
⭐ **Web API** - Could add REST API for Claude Code integration
⭐ **Raspberry Pi** - Low-cost SDR server platform
⭐ **Open source** - Code available for reference

**Potential integration**: Deploy Remote SDR, add Claude Code as web API client

---

## 4. RTL-SDR + Whisper AI Transcription 🎤

**Project**: Voice channel transcription
**Demo**: Aaron's DragonOS demonstration
**Tools**: RTL-SDR, SDR4Space, WhisperCPP, Mosquitto

### Workflow

```
Radio Voice → RTL-SDR → SDR4Space → Audio Stream
                                         ↓
                            WhisperCPP (AI Transcription)
                                         ↓
                               Text Transcription
                                         ↓
                            Mosquitto (MQTT Publish)
```

### Key Features

✅ **Automatic transcription** - Voice to text from radio
✅ **Real-time** - Low latency AI inference
✅ **MQTT integration** - Published for other systems to consume
✅ **DragonOS** - Pre-configured SDR Linux distribution

### Use Cases
- **Monitoring** - Transcribe aviation, marine, emergency services
- **Logging** - Automatic logs of radio communications
- **Analysis** - Search transcriptions for keywords
- **Accessibility** - Text output for hearing impaired

### Relevance to Our Project
⭐ **AI pipeline** - Shows SDR → AI → Output workflow
⭐ **Real-time processing** - Whisper can run fast enough
⭐ **Integration pattern** - MQTT for loose coupling

**Potential enhancement**: Claude Code could read transcriptions and take actions
- "AI detected emergency keyword → notify user"
- "AI transcribed frequency in voice → auto-tune"

---

## 5. Cognitive Radio & Spectrum Sensing 🧠

**Research Area**: Academic and military research
**Focus**: AI-driven autonomous spectrum management

### Concept

Cognitive radios use AI to:
1. **Sense spectrum** - Detect available frequencies
2. **Make decisions** - Choose optimal channel/power/modulation
3. **Adapt policies** - Follow regulatory rules
4. **Evolve behavior** - Learn from experience

### AI Techniques Used

- **Reinforcement Learning** - Learn optimal spectrum access strategies
- **Neural Networks** - Classify signals and predict interference
- **Bayesian Networks** - Model spectrum occupancy
- **Game Theory** - Multi-agent spectrum sharing

### Example Workflow

```
1. AI scans 2.4 GHz band
2. Detects WiFi on channels 1, 6, 11
3. Identifies channel 3 as free
4. Decides to use channel 3 with low power
5. Monitors for interference
6. If interference detected → repeat process
```

### Relevance to Our Project
⭐ **Autonomous operation** - AI makes decisions without human input
⭐ **Spectrum awareness** - Smart frequency selection
⭐ **Adaptive behavior** - Learns what works

**Our version**: Claude Code as cognitive controller
- User: "Find a free channel near 433 MHz"
- Claude: Scans, detects occupancy, selects best option

---

## 6. SIGINT with AI (NI/Epiq Solutions) 🛡️

**Companies**: National Instruments, Epiq Solutions
**Application**: Signals Intelligence (SIGINT)

### Features

✅ **Automated detection** - AI finds signals of interest
✅ **Classification** - Identifies signal type/protocol
✅ **Geolocation** - Triangulates transmitter location
✅ **Real-time analysis** - Edge AI on SDR platforms

### AI Capabilities

- **Signal of Interest (SOI) detection**
- **Emitter identification**
- **Protocol analysis**
- **Anomaly detection**

### Relevance to Our Project
⭐ **Professional-grade AI** - Shows what's possible at scale
⭐ **Real-world deployment** - AI + SDR is production-ready
⭐ **Pattern recognition** - AI excels at finding patterns in RF

---

## 7. AI Spectrum Management (Research) 📊

**Focus**: 5G/6G research
**Approach**: AI/ML for dynamic spectrum allocation

### Technologies

- **Multi-channel SDR** - Simultaneous frequency monitoring
- **Centralized AI** - Cloud-based spectrum coordination
- **Distributed learning** - Edge devices share knowledge
- **Software-defined RAN** - Radio Access Network automation

### AI Methods

- **Deep Reinforcement Learning** - Optimize resource allocation
- **Federated Learning** - Privacy-preserving distributed training
- **Transfer Learning** - Apply knowledge across spectrum bands

### Relevance to Our Project
⭐ **Distributed architecture** - Multiple SDRs coordinated by AI
⭐ **Cloud/edge split** - Heavy AI in cloud, light inference on edge
⭐ **Future-proof** - Aligned with telecom industry direction

---

## Lessons for Our Project

### What We Can Learn

1. **AI as Controller** - AIR-T shows AI can autonomously control SDR
2. **Real-time is Possible** - DeepSig + Whisper prove ML inference is fast enough
3. **Layered Architecture** - API layer between AI and hardware (all successful projects have this)
4. **Domain-Specific AI** - Signal classification works better than general AI
5. **Hybrid Approach** - Combine rule-based + ML (cognitive radio pattern)

### Architecture Patterns

```
┌────────────────────────────────────────────┐
│   Natural Language Interface (User)        │
├────────────────────────────────────────────┤
│   LLM Layer (Claude Code)                  │  ← Intent understanding
├────────────────────────────────────────────┤
│   SDR Control API (Our Python Wrapper)     │  ← Translation layer
├────────────────────────────────────────────┤
│   SDR Software/Hardware                    │
│   (SDR#, PortaPack, HackRF, etc.)         │
└────────────────────────────────────────────┘

Optional ML Enhancement:
├────────────────────────────────────────────┤
│   Signal Classification (CNN/DeepSig)      │  ← Identify what we see
└────────────────────────────────────────────┘
```

### What Makes Our Project Unique

| Existing Projects | Our Project (Claude + SDR) |
|-------------------|---------------------------|
| ML for signal classification | **LLM for natural language control** |
| Programmatic API control | **Conversational interface** |
| Domain-specific AI | **General-purpose AI (Claude)** |
| Fixed workflows | **Flexible, user-guided operation** |
| Expert users | **Accessible to non-experts** |

**Our innovation**: Using **Large Language Model** (Claude) as the control interface, not just ML for signal processing.

---

## Potential Future Enhancements

### Phase 1: Basic Control (Our Current Goal)
- Claude Code → SDR commands
- Natural language → Frequency/mode/gain
- Read status/signal strength

### Phase 2: Signal Understanding
- Integrate DeepSig-like classifier
- Claude Code: "What signals do you see?"
- AI: "I detect WiFi, Bluetooth, and an unknown signal at 434 MHz"

### Phase 3: Autonomous Operation
- Claude Code makes decisions
- "Find the strongest FM station"
- "Scan for emergency broadcasts"
- "Identify interference source"

### Phase 4: Conversational Analysis
- "What changed in the spectrum since last hour?"
- "Is this signal normal for this location?"
- "Recommend best frequency for this application"

---

## Conclusion

**AI + SDR is proven technology** - Multiple commercial and research projects exist.

**Our approach is novel** - Using LLM (Claude Code) for natural language SDR control is largely unexplored.

**We're standing on shoulders of giants** - Can leverage existing APIs, libraries, and patterns.

**The timing is perfect** - LLMs (Claude) + mature SDR ecosystem + affordable hardware = opportunity!

---

**Status**: ✅ RESEARCH COMPLETE
**Key Takeaway**: AI-controlled SDR exists and works, but LLM-based natural language control is our unique contribution
**Next Step**: Design our architecture based on these proven patterns
