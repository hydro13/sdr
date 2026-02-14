# POCSAG-TX App - TODO List

**App**: POCSAG (Post Office Code Standardisation Advisory Group) - Transmit Only
**Status**: 🔴 Not Started (Planning Phase)
**Last Updated**: 2025-11-22

---

## 📡 What is POCSAG?

POCSAG is a pager protocol used to send messages to pagers (beepers). Still used today for:
- Hospital/medical staff paging
- Emergency services (fire, ambulance)
- Industrial/commercial paging systems
- Amateur radio experimentation

**Frequency**: Varies (typically 137-470 MHz range)
**Baud rates**: 512, 1200, 2400 baud

---

## ✅ COMPLETED

**None yet** - This app is in planning phase.

---

## 🔥 HIGH PRIORITY (Phase 1: Basic POCSAG Transmission)

### Core Functionality
- [ ] **Serial Console integration** - Control PortaPack POCSAG-TX app
- [ ] **Message composition** - Create POCSAG messages
- [ ] **Address configuration** - Set pager RIC (Receiver Identity Code)
- [ ] **Transmission control** - Send messages via PortaPack
- [ ] **Message queue** - Queue multiple messages
- [ ] **Transmission log** - Track sent messages

### Web Interface
- [ ] **Message composer** - Text input for messages
- [ ] **Address book** - Store frequently used RIC codes
- [ ] **Frequency selector** - Choose transmission frequency
- [ ] **Baud rate selector** - 512/1200/2400 baud
- [ ] **Transmission history** - Show sent messages

---

## 🎨 MEDIUM PRIORITY (Phase 2: Advanced Features)

### Message Features
- [ ] **Function codes** - Numeric (0), Tone (1), Alpha (3)
- [ ] **Batch messages** - Send to multiple RICs
- [ ] **Scheduled transmission** - Send at specific time
- [ ] **Message templates** - Pre-defined messages

### Integration
- [ ] **CSV import** - Import address book
- [ ] **API integration** - Send messages via REST API
- [ ] **Webhook support** - Trigger from external systems

---

## 🔧 LOW PRIORITY (Phase 3: Professional Features)

### Testing & Validation
- [ ] **Message preview** - Show encoded message
- [ ] **Checksum validation** - Verify message integrity
- [ ] **Transmission simulation** - Test without transmitting

### Monitoring
- [ ] **Transmission confirmation** - Verify message sent
- [ ] **Error tracking** - Log transmission failures
- [ ] **Statistics** - Message count, success rate

---

## 💡 FUTURE IDEAS

- [ ] **POCSAG-RX integration** - Receive and decode pager messages
- [ ] **Emergency alerts** - Quick-send emergency messages
- [ ] **Voice announcements** - TTS for message composition
- [ ] **Multi-language support** - Send messages in different languages

---

## 🐛 Known Issues

**None yet** - App not started.

---

## 🔗 Related Files

**Documentation**:
- [ROADMAP.md](ROADMAP.md) - POCSAG-TX app mini-roadmap
- [SESSION-PROMPT.md](SESSION-PROMPT.md) - Claude Code start prompt
- [../../TODO.md](../../TODO.md) - Global TODO list

**External References**:
- [POCSAG Wikipedia](https://en.wikipedia.org/wiki/POCSAG)
- [PortaPack POCSAG-TX Wiki](https://github.com/portapack-mayhem/mayhem-firmware/wiki/POCSAG)

---

**Maintained by**: Robin (RetryR)
**Last Review**: 2025-11-22
**Next Review**: After Phase 1 implementation starts
