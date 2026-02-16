# SubGHz App - TODO List

**App**: SubGHz (Sub-Gigahertz Communication)
**Status**: PRODUCTION (REPLAY + LIVE mode)
**Last Updated**: 2026-02-16

---

## What is SubGHz?

SubGHz refers to wireless communication below 1 GHz, commonly used for:

- Remote controls (garage doors, gates)
- Car key fobs (rolling code detection)
- Wireless doorbells
- Security sensors
- IoT/home automation devices

**Common Frequencies**: 315, 390, 418, 433.92, 868.35, 915 MHz

---

## COMPLETED

- [x] **SubGHz Parser** - `src/claude_sdr/parsers/subghz.py`
  - Protocol detection: Princeton, KeeLoq, Nice FLO, CAME, Honeywell, Oregon, X10
  - Rolling code detection flag
  - Device type classification (car_key, remote, doorbell, gate, sensor)
  - RSSI tracking, frequency counting, protocol statistics
- [x] **Dashboard** - `static/subghz-dashboard.html`
  - Captured signals table (ID, time, freq, protocol, device, RSSI)
  - Signal detail panel (protocol info, device type, raw hex data)
  - Color-coded device badges per type
  - Protocol statistics bar with counts
  - Rolling code indicator (RC badge)
- [x] **Server Integration** - `sdr_web_server.py`
  - WebSocket endpoint `/ws/subghz`
  - REST API `/api/v1/subghz/signals`, `/api/v1/subghz/stats`
  - Background update loop (REPLAY + LIVE mode)
- [x] **Sample Data** - `logs/SUBGHZ/SUBGHZ.TXT`
  - 200 signal captures across 8 protocols
  - Car keys (VW, Renault), gate openers, doorbells, sensors
- [x] **LIVE Mode** - `portapack.py:read_subghz_log()`
  - Serial reading from PortaPack `LOGS/SUBGHZ/SUBGHZ.TXT`

---

## TODO (Phase 2: Enhancements)

- [ ] **Signal library** - Save/name known signals
- [ ] **Bit pattern visualization** - Visual bit representation
- [ ] **Timing analysis** - Pulse width/gap analysis
- [ ] **Signal export** - Download captures for Flipper Zero format
- [ ] **Protocol auto-detect** - Improve unknown signal identification

---

## CRITICAL WARNINGS

- Replaying captured signals may be ILLEGAL
- Car keys/garage doors: Only test your own devices
- Check local frequency regulations before transmitting

---

## Related Files

- Parser: `src/claude_sdr/parsers/subghz.py`
- Dashboard: `static/subghz-dashboard.html`
- Sample data: `logs/SUBGHZ/SUBGHZ.TXT`
- PortaPack app: `subghz`

---

**Maintained by**: Robin (RetryR)
**Last Review**: 2026-02-16
