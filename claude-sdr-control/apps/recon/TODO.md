# Recon App - TODO List

**App**: Recon (Frequency Scanner)
**Status**: PRODUCTION (REPLAY + LIVE mode)
**Last Updated**: 2026-02-16

---

## What is Recon?

Recon (Reconnaissance) is an automated frequency scanner that searches for active signals across frequency ranges:

- Auto-scan frequency ranges
- Detect active transmissions
- Lock onto signals of interest
- Save found frequencies
- Sequential or random scanning

**Use Cases**:
- Find active frequencies in a band
- Hunt for specific signal types
- Monitor band activity automatically
- Build frequency database of local activity

---

## COMPLETED

- [x] **Recon Parser** - `src/claude_sdr/parsers/recon.py`
  - ReconSignal and ScanProgress dataclasses
  - Frequency, RSSI, modulation, bandwidth tracking
  - Band classification (VHF, FM, Airband, 2m Ham, Marine, ISM, PMR446, etc.)
  - Signal history with per-frequency tracking
  - Scan progress tracking (current freq, range, step)
- [x] **Dashboard** - `static/recon-dashboard.html`
  - Band sidebar with 13 frequency bands
  - Signal table with frequency, RSSI, modulation, bandwidth
  - Sparkline signal history charts
  - Modulation badges (WFM, NFM, AM, OOK, FSK, GMSK, PPM)
  - Scan progress bar with current frequency display
  - Band filtering and signal count per band
- [x] **Server Integration** - `sdr_web_server.py`
  - WebSocket endpoint `/ws/recon`
  - REST API `/api/v1/recon/signals`, `/api/v1/recon/bands`
  - Background update loop (REPLAY + LIVE mode)
- [x] **Sample Data** - `logs/RECON/RECON.TXT`
  - 105 signal detections across 21 frequencies
  - 9 frequency bands represented
  - Scan progress entries with frequency ranges
- [x] **LIVE Mode** - `portapack.py:read_recon_log()`
  - Serial reading from PortaPack `LOGS/RECON/RECON.TXT`

---

## TODO (Phase 2: Enhancements)

- [ ] **Scan control** - Start/stop/pause scanning from dashboard
- [ ] **Custom ranges** - User-defined frequency scan ranges
- [ ] **Signal classification** - Auto-identify signal types (FM, AM, digital)
- [ ] **Frequency database** - Persistent storage of discovered signals
- [ ] **Activity heatmap** - Frequency activity over time visualization
- [ ] **Auto-record** - Record audio when signal detected
- [ ] **Export data** - Download as CSV/JSON

---

## Related Files

- Parser: `src/claude_sdr/parsers/recon.py`
- Dashboard: `static/recon-dashboard.html`
- Sample data: `logs/RECON/RECON.TXT`
- PortaPack app: `recon`

---

**Maintained by**: Robin (RetryR)
**Last Review**: 2026-02-16
