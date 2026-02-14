# POCSAG-TX App - Mini Roadmap

**App**: POCSAG (Pager Protocol) - Transmit Only
**Current Version**: 0.0.0 (Not Started)
**Last Updated**: 2025-11-22

---

## 🎯 Vision

Build a **POCSAG pager transmission system** for sending messages to pagers via PortaPack H2. Useful for amateur radio experimentation, emergency communication systems, and testing legacy paging infrastructure.

---

## 📡 What is POCSAG?

**POCSAG** (Post Office Code Standardisation Advisory Group) is a pager protocol developed in the 1980s, still in use today for:
- **Medical paging** - Hospitals, emergency medical services
- **Fire/rescue** - Emergency services coordination
- **Industrial** - Factory, warehouse notifications
- **Amateur radio** - Experimentation and EmComm (emergency communication)

**Key Technical Details**:
- **Frequencies**: Varies by region (137-470 MHz)
- **Baud rates**: 512, 1200, 2400 baud
- **Addressing**: RIC (Receiver Identity Code) - 21-bit address
- **Function codes**: 0 (Numeric), 1 (Tone), 3 (Alphanumeric)
- **Message types**: Numeric, alpha, tone-only

---

## 🚀 Phase 1: Basic Transmission (NOT STARTED)

**Goal**: Send simple POCSAG messages via PortaPack

**Timeline**: 1-2 sessions (estimate: 3-5 hours)

### Features
1. **PortaPack integration**
   - Start POCSAG-TX app via Serial Console
   - Configure frequency, baud rate, RIC
   - Trigger transmission

2. **Web interface**
   - Message composition form
   - RIC address input
   - Frequency/baud rate selectors
   - Send button

3. **Message encoding**
   - Alphanumeric messages
   - Numeric messages
   - Function code selection

### Success Criteria
- ✅ Messages sent successfully
- ✅ RIC address configurable
- ✅ Frequency/baud rate selectable
- ✅ Transmission confirmed

---

## 🎨 Phase 2: Address Book & Templates (FUTURE)

**Goal**: Store frequently used addresses and messages

**Timeline**: 1-2 sessions (estimate: 2-4 hours)

### Features
- Address book (name → RIC mapping)
- Message templates
- Batch sending to multiple RICs
- CSV import/export

---

## ⏰ Phase 3: Scheduling & Automation (FUTURE)

**Goal**: Schedule messages and automate sending

**Timeline**: 1-2 sessions (estimate: 3-5 hours)

### Features
- Scheduled transmission
- Recurring messages
- API endpoint for external triggering
- Webhook support

---

## 🔗 Related Documents

- [TODO.md](TODO.md) - Detailed task list
- [SESSION-PROMPT.md](SESSION-PROMPT.md) - Claude Code start prompt

---

**Maintained by**: Robin (RetryR)
**Last Review**: 2025-11-22
