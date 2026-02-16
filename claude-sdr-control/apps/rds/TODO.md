# RDS App - TODO List

**App**: RDS (Radio Data System)
**Status**: PRODUCTION (REPLAY + LIVE mode)
**Last Updated**: 2026-02-16

---

## What is RDS?

RDS (Radio Data System) provides digital information alongside FM radio broadcasts:

- Station name (PS - Program Service)
- Program type (PTY)
- Radio text (RT - scrolling text)
- Alternative frequencies
- Traffic announcements

**Frequency**: 87.5-108 MHz FM band + 57 kHz subcarrier

---

## COMPLETED

- [x] **RDS Parser** - `src/claude_sdr/parsers/rds.py`
  - PS (Program Service name) decoding
  - RT (Radio Text) with history tracking
  - PTY codes (32 European program types)
  - PI code, AF list, TP/TA/Stereo flags
  - Signal strength tracking
- [x] **Dashboard** - `static/rds-dashboard.html`
  - FM stations table (freq, name, genre, signal, stereo, TP)
  - "Now Playing" panel with large frequency display
  - Scrolling Radio Text (CSS animation)
  - RDS flags display (STEREO, TP, TA, MUSIC)
  - Alternative Frequencies clickable list
  - Radio Text history panel
- [x] **Server Integration** - `sdr_web_server.py`
  - WebSocket endpoint `/ws/rds`
  - REST API `/api/v1/rds/stations`, `/api/v1/rds/station/{freq}`
  - Background update loop (REPLAY + LIVE mode)
- [x] **Sample Data** - `logs/RDS/RDS.TXT`
  - 8000 entries: 16 Belgian/Dutch/German FM stations
  - Realistic Radio Text messages (news, music, traffic)
- [x] **LIVE Mode** - `portapack.py:read_rds_log()`
  - Serial reading from PortaPack `LOGS/RDS/RDS.TXT`

---

## TODO (Phase 2: Enhancements)

- [ ] **Traffic announcements** - Alert on TA/TP flags
- [ ] **Station database** - Persistent storage of discovered stations
- [ ] **Coverage mapping** - Map RDS station coverage
- [ ] **Audio streaming** - Play demodulated FM audio in browser
- [ ] **Station presets** - Quick-tune to favorite stations

---

## Related Files

- Parser: `src/claude_sdr/parsers/rds.py`
- Dashboard: `static/rds-dashboard.html`
- Sample data: `logs/RDS/RDS.TXT`
- PortaPack app: `rds`

---

**Maintained by**: Robin (RetryR)
**Last Review**: 2026-02-16
