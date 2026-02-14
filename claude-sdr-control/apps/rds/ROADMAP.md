# RDS App - Mini Roadmap

**App**: RDS (Radio Data System)
**Current Version**: 0.0.0 (Not Started)
**Last Updated**: 2025-11-22

---

## 🎯 Vision

Build an **RDS decoder and FM radio station analyzer** for decoding digital information transmitted alongside FM radio broadcasts.

---

## 📡 What is RDS?

**RDS** (Radio Data System) is a digital communication protocol used by FM radio stations to transmit metadata:

**Data Types**:
- **PS** (Program Service) - Station name (8 characters, e.g., "BBC R 1")
- **RT** (Radio Text) - Scrolling text (64 characters max, song/artist info)
- **PTY** (Program Type) - Genre code (News, Rock, Classical, etc.)
- **AF** (Alternative Frequencies) - Other frequencies for same station
- **TA/TP** (Traffic Announcement/Program) - Traffic info flags
- **CT** (Clock Time) - Current time
- **PI** (Program Identification) - Unique station identifier

**Technical Details**:
- **Frequency**: FM band (87.5-108 MHz) + 57 kHz subcarrier
- **Data rate**: 1187.5 baud
- **Encoding**: Differential BPSK (Binary Phase-Shift Keying)
- **Error correction**: Modified Hamming code

---

## 🚀 Phase 1: Basic RDS Decoding (NOT STARTED)

**Goal**: Decode RDS data from FM stations

**Timeline**: 2-3 sessions (estimate: 6-10 hours)

### Features
1. **PortaPack integration**
   - Start RDS app via Serial Console
   - Read RDS data stream
   - Tune to FM frequencies

2. **RDS decoder**
   - Decode PS (station name)
   - Decode RT (radio text)
   - Decode PTY (program type)
   - Decode AF (alternative frequencies)
   - Extract PI (program ID)

3. **Web dashboard**
   - Station list with RDS info
   - Live RDS data display
   - Frequency scanner
   - Signal strength meter

4. **Data display**
   - Station name prominently displayed
   - Scrolling radio text
   - Program type/genre
   - Alternative frequency list
   - Last update timestamp

### Technical Approach
- Create `src/claude_sdr/parsers/rds.py`
- RDS data comes in groups (A, B, C, D types)
- Group 0A/0B: PS (program service name)
- Group 2A/2B: RT (radio text)
- Group 0A: AF (alternative frequencies)
- Implement error correction (checkword validation)

### Success Criteria
- ✅ RDS data decoded correctly
- ✅ Station name (PS) displayed
- ✅ Radio text (RT) updated in real-time
- ✅ Program type (PTY) shown
- ✅ Alternative frequencies listed

---

## 🗺️ Phase 2: FM Station Scanning (FUTURE)

**Goal**: Automatically scan FM band for RDS stations

**Timeline**: 1-2 sessions (estimate: 3-5 hours)

### Features
1. **Frequency scanning**
   - Auto-scan FM band (87.5-108 MHz)
   - Detect RDS presence
   - Store station database

2. **Station database**
   - Save scanned stations
   - Track coverage areas
   - Update station info over time

3. **Coverage mapping**
   - Plot RDS station coverage on map
   - Show strongest signal locations
   - Alternative frequency verification

### Success Criteria
- ✅ Scanner finds all RDS stations in range
- ✅ Station database persists
- ✅ Coverage map accurate

---

## 📊 Phase 3: Advanced RDS Features (FUTURE)

**Goal**: Support all RDS features and extensions

**Timeline**: 2-3 sessions (estimate: 5-8 hours)

### Features
1. **Traffic announcements**
   - Monitor TA/TP flags
   - Alert on traffic updates
   - Auto-switch to traffic station

2. **RDS-TMC** (Traffic Message Channel)
   - Decode TMC messages (if supported)
   - Display traffic events
   - Show on map

3. **Enhanced Other Networks** (EON)
   - Track related stations
   - Cross-reference programming

4. **RadioDNS**
   - Hybrid radio (FM + IP)
   - Fetch additional content

### Success Criteria
- ✅ Traffic alerts working
- ✅ TMC messages decoded (if available)
- ✅ EON data displayed

---

## 🎯 Success Metrics

**Phase 1 Target**:
- 📍 RDS data decoded correctly
- 📍 PS, RT, PTY displayed
- 📍 Live updates working
- 📍 Station list populated

**Phase 2 Target**:
- 📍 FM scanner working
- 📍 Station database functional
- 📍 Coverage map displayed

**Phase 3 Target**:
- 📍 Traffic alerts functional
- 📍 TMC support (if available)
- 📍 Advanced features working

---

## 🔗 Related Documents

- [TODO.md](TODO.md) - Detailed task list
- [SESSION-PROMPT.md](SESSION-PROMPT.md) - Claude Code start prompt
- [../../TODO.md](../../TODO.md) - Global TODO
- [../../README.md](../../README.md) - Project overview

---

## 📚 External Resources

**RDS Specification**:
- [RDS Standard (IEC 62106)](https://tech.ebu.ch/docs/techreview/trev_305-radiodata.pdf)
- [RDS Wikipedia](https://en.wikipedia.org/wiki/Radio_Data_System)

**PortaPack RDS**:
- [PortaPack RDS Wiki](https://github.com/portapack-mayhem/mayhem-firmware/wiki/RDS)
- [PortaPack Serial Console API](../../research/portapack-serial-console.md)

**RDS Resources**:
- [PTY Codes List](http://www.pira.cz/rds/show.asp?art=rds_pty)
- [RDS Spy](http://rdsspy.com/) - RDS decoder software (for reference)

---

**Maintained by**: Robin (RetryR)
**Last Review**: 2025-11-22
**Next Review**: After Phase 1 starts
