# SDR Project Tree Structure
Generated: 2026-02-16

```
sdr/
├── CLAUDE.md                         - Project guide for Claude Code sessions
├── INDEX.md                          - Documentation index & navigation
├── README.md                         - Public project overview
├── LICENSE                           - MIT License
├── requirements.txt                  - Python dependencies
├── config.example.env                - Environment configuration template
├── portapack-h2.md                   - Hardware documentation
├── cloc.md                           - Lines of code report
├── tree.md                           - This file
│
├── serial-gateway/                   - WebSocket Gateway (port 5052)
│   ├── README.md                     - Gateway overview & quick start
│   ├── gateway_service.py            - WebSocket gateway service
│   ├── docs/
│   │   ├── API_REFERENCE.md          - Complete API documentation
│   │   └── GETTING_STARTED.md        - Setup tutorial
│   └── examples/
│       ├── complete_workflow.py       - ADS-B → APRS → ADS-B workflow
│       ├── rapid_app_switching.py     - Rapid app switching test
│       └── simple_connection.py       - Minimal connection example
│
├── claude-sdr-control/               - Main SDR control project
│   ├── DEVELOPMENT-PROTOCOLS.md      - Development guidelines
│   ├── live_aircraft_tracking.py     - Live ADS-B tracking script
│   ├── check_adsb_filesize.py        - ADS-B file size checker
│   ├── check_help.py                 - Help command checker
│   ├── debug_portapack.py            - PortaPack debug utility
│   ├── fix_font_sizes.py             - Font size fix utility
│   │
│   ├── examples/
│   │   └── basic_usage.py            - Basic usage example
│   │
│   ├── infrastructure/               - Cross-app infrastructure docs
│   │   ├── TODO.md                   - Infrastructure tasks
│   │   ├── ROADMAP.md                - Infrastructure roadmap
│   │   ├── APP-DATA-ANALYSIS.md      - App data analysis
│   │   └── APP-DATA-MIGRATION.md     - Data migration guide
│   │
│   └── apps/                         - Per-app development (12 apps)
│       ├── adsb/                     - Aircraft tracking (PRODUCTION)
│       │   ├── ROADMAP.md
│       │   └── TODO.md
│       ├── aprs-rx/                  - APRS receive (Planning)
│       │   ├── ROADMAP.md
│       │   └── TODO.md
│       ├── aprs-tx/                  - APRS transmit (Planning)
│       │   ├── ROADMAP.md
│       │   └── TODO.md
│       ├── btle-rx/                  - Bluetooth LE receive (Planning)
│       │   ├── ROADMAP.md
│       │   └── TODO.md
│       ├── looking-glass/            - Spectrum analyzer (Planning)
│       │   ├── ROADMAP.md
│       │   ├── TODO.md
│       │   └── GATEWAY-INTEGRATION.md
│       ├── pocsag-tx/                - Pager transmit (Planning)
│       │   ├── ROADMAP.md
│       │   └── TODO.md
│       ├── rds/                      - FM RDS decoder (Planning)
│       │   ├── ROADMAP.md
│       │   └── TODO.md
│       ├── recon/                    - Signal reconnaissance (Planning)
│       │   ├── ROADMAP.md
│       │   └── TODO.md
│       ├── siggen/                   - Signal generator (Planning)
│       │   ├── ROADMAP.md
│       │   └── TODO.md
│       ├── sonde/                    - Weather balloon tracking (Planning)
│       │   ├── ROADMAP.md
│       │   └── TODO.md
│       ├── subghz/                   - Sub-GHz transceiver (Planning)
│       │   ├── ROADMAP.md
│       │   └── TODO.md
│       └── weatherstation/           - Weather station receiver (Planning)
│           ├── ROADMAP.md
│           └── TODO.md
│
└── archive/                          - Archived files
    ├── old.md
    └── serial-gateway/               - Previous gateway version
        ├── README.md
        ├── gateway_service.py
        ├── docs/
        │   ├── API_REFERENCE.md
        │   └── GETTING_STARTED.md
        └── examples/
            ├── complete_workflow.py
            ├── rapid_app_switching.py
            └── simple_connection.py
```

## Not tracked in git (local only)

These files exist locally but are excluded via `.gitignore`:

- `claude-sdr-control/data/` - SQLite databases (`sdr.db`, `sdr_activity.db`)
- `claude-sdr-control/logs/` - ADS-B and APRS log data
- `claude-sdr-control/*.log` - Gateway log files
- `backups/` - Backup directories
- `claude-sdr-control/apps/*/SESSION-PROMPT.md` - Session prompts (internal use)
- `claude-sdr-control/infrastructure/SESSION-PROMPT.md` - Infrastructure session prompt
