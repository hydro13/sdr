# Development Protocols - Claude SDR Control

**See:** [`../../../DEVELOPMENT-PROTOCOLS.md`](../../../DEVELOPMENT-PROTOCOLS.md) for general repository protocols.

This project follows the **general TotalRecall development protocols** with the following project-specific additions:

---

## Project-Specific Context

### What This Project Is

**AI-Driven SDR Platform**: Claude Code has full control over SDR hardware and applications.

**Components**:
- **Hardware**: HackRF One + PortaPack H2 (SDR platform)
- **Apps**: Web-based (Python backend + JavaScript frontend)
- **AI**: Claude Code with full control over development, configuration, and operation

### Zone Classification

This project (`dev/SDR/claude-sdr-control/`) is in the **SANDBOX ZONE** (🟢):
- READ: Vrij
- WRITE: Vrij
- CREATE: Vrij
- DELETE: Ask Robin first

### Key Files

- **README.md** - Project overview and usage
- **TODO.md** - Active tasks (if exists)
- **data/sdr.db** - SQLite database for SDR configuration

### Hardware Reference

- **Mayhem firmware**: `dev/SDR/mayhem-firmware/` (reference source code)
- **HackRF tools**: Requires `hackrf_info` in PATH

---

**Last Updated**: 2025-11-29 (Replaced with reference to general protocols)
