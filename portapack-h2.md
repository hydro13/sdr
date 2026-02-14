# PortaPack H2

## Overview

PortaPack H2 - Software Defined Radio (SDR) device documentation.

## Specifications

- **Device**: PortaPack H2
- **Type**: Handheld SDR transceiver
- **Base**: HackRF One compatible

## Features

- Frequency range: 1 MHz to 6 GHz
- Touchscreen interface
- Portable operation
- Multiple applications (spectrum analyzer, signal generator, etc.)
- **Triple mode**: Standalone, HackRF Mode, OR Serial Console API

---

## 🔌 CRITICAL: Serial Gateway Requirement

**🚨 ALL COM3 COMMUNICATION MUST GO THROUGH THE SERIAL GATEWAY!**

### Why Gateway Is Required

The PortaPack H2 serial port (COM3) can **ONLY** be accessed by **ONE** process at a time:

```
❌ WRONG - Multiple apps accessing COM3 directly:
   App 1 → COM3 (PermissionError: Access Denied)
   App 2 → COM3 (Already open by App 1!)
   App 3 → COM3 (Cannot open port!)

✅ CORRECT - Gateway pattern:
   App 1 ─┐
   App 2 ─┼→ WebSocket (ws://localhost:5052) → Gateway Service → COM3
   App 3 ─┘                                     (ONLY process)
```

### The Gateway Service

**Location**: [`dev/SDR/serial-gateway/`](serial-gateway/)

**What it does**:
- ✅ **Exclusive COM3 access** - Gateway is the ONLY process connected to serial port
- ✅ **WebSocket API** - Apps connect via `ws://localhost:5052/portapack`
- ✅ **Concurrent access** - Multiple apps can send commands simultaneously
- ✅ **Thread-safe** - asyncio.Lock protects serial communication
- ✅ **Fast commands** - 0.1s timeout for button/keyboard (18× faster)
- ✅ **Auto-reconnect** - Handles serial errors gracefully

### How To Use

**1. Start the gateway (REQUIRED FIRST STEP)**:
```bash
cd dev/SDR/serial-gateway
python gateway_service.py
```

**2. Connect your app via WebSocket**:
```python
import asyncio, websockets, json

async def main():
    uri = "ws://localhost:5052/portapack"
    async with websockets.connect(uri) as ws:
        # Send command
        await ws.send(json.dumps({
            "action": "start_app",
            "app_name": "adsbrx"
        }))

        # Receive response
        response = json.loads(await ws.recv())
        print(response)

asyncio.run(main())
```

**3. NEVER connect directly to COM3** - Always use the gateway!

### Documentation

- [Gateway README](serial-gateway/README.md) - Overview and quick start
- [API Reference](serial-gateway/docs/API_REFERENCE.md) - Complete API documentation
- [Examples](serial-gateway/examples/) - Python code examples

**This gateway pattern is REQUIRED for all PortaPack H2 serial communication in this project.**

---

## 🚨 CRITICAL: Serial Console API - NO HackRF Mode Needed!

**THE KEY DISCOVERY (2025-11-22):**

De PortaPack H2 hoeft **NIET** in HackRF Mode te staan voor AI control!

### Hoe Het Werkt (Serial Console API):

1. **PortaPack blijft in NORMAL mode** - Apps draaien gewoon op het device
2. **Start een app** (ADS-B RX, APRS RX, POCSAG RX, etc.) - Werkt zoals altijd
3. **Serial Console API** leest log files **TERWIJL** de app draait - Via USB serial
4. **Python/AI kan data uitlezen** - Geen HackRF mode switch nodig!

### Het Verschil:

```
❌ HackRF Mode (OUD):
   PortaPack firmware OFF → HackRF hardware direct control → PC SDR software

✅ Serial Console API (NIEUW - WAT WE GEBRUIKEN!):
   PortaPack firmware ON → Apps draaien normaal → Serial Console leest logs

   PortaPack H2 scherm:          Python script:
   ┌─────────────────┐          ┌─────────────────┐
   │  ADS-B RX       │          │ Read ADSB.TXT   │
   │                 │   USB    │ via serial      │
   │ [Live aircraft] │ ◄──────► │ commands        │
   │  76CEF3         │          │                 │
   │  31,000 ft      │          │ Parse & display │
   │  477 kt         │          │ on web dashboard│
   └─────────────────┘          └─────────────────┘
        BLIJFT            Serial Console API    Web browser
       GEWOON                commands:           localhost:5051
       DRAAIEN!           fread LOGS/ADSB.TXT
```

### Waarom Dit Zo Bijzonder Is:

- ✅ **Geen mode switch nodig** - PortaPack blijft standalone werken
- ✅ **Alle apps beschikbaar** - ADS-B, APRS, POCSAG, alles via Serial Console
- ✅ **Real-time data** - Lees logs terwijl app draait
- ✅ **Screen blijft zichtbaar** - Zie data op PortaPack + PC tegelijk
- ✅ **AI automation** - Python kan apps starten/stoppen, data lezen, scherm uitlezen

### Serial Console API Commands (Gebruikt in Ons Project):

```python
# Read log files (TERWIJL app draait!)
fread LOGS/ADSB.TXT 0 10000        # Lees eerste 10KB van ADSB log
fread LOGS/APRS/APRS.TXT 0 5000    # Lees eerste 5KB van APRS log

# App management (geen touch nodig!)
applist                             # Lijst alle apps
appstart adsbrx                    # Start ADS-B RX app
appstart aprsrx                    # Start APRS RX app

# Screen reading (accessibility!)
screenframe                        # Lees scherm als text
accessibility_readall              # Lees UI elements

# Input control
keyboard TAB                       # Simuleer TAB toets
keyboard ENTER                     # Simuleer ENTER toets
```

### Getest & Werkend (2025-11-22):

- ✅ **ADS-B RX app**: Draait op PortaPack, Python leest ADSB.TXT via serial
- ✅ **APRS RX app**: Draait op PortaPack, Python leest APRS.TXT via serial
- ✅ **Live data**: Updates every 2 seconds via WebSocket to web dashboard
- ✅ **No mode switch**: PortaPack blijft in normale standalone mode!

**Dit is PRECIES wat zo mooi was bij de eerste ADS-B test - alle apps zichtbaar, geen HackRF mode, gewoon Serial Console API!**

---

## PC Control (HackRF Mode) - Oude Methode

**✅ JA - De PortaPack H2 is via de PC te bedienen!**

### Hoe PC Control Activeren:

1. **Plug de PortaPack in via USB** (Micro-B connector op HackRF One)
2. **Activeer HackRF Mode** op het PortaPack touchscreen:
   - Ga naar het hoofdmenu
   - Selecteer "HackRF Mode" optie
3. **Start je SDR software** op de PC
4. **Configureer de software** om HackRF als input device te gebruiken

### Compatible PC Software:

Wanneer in HackRF Mode, kun je alle standaard HackRF-compatible software gebruiken:

- **GNU Radio** - Open-source SDR framework
- **GQRX** - Software Defined Radio receiver (Linux/Mac)
- **SDR#** (SDR Sharp) - Popular Windows SDR software
- **SDR Console** - Advanced Windows SDR application
- **CubicSDR** - Cross-platform SDR software

### Hoe Het Werkt:

- **Standalone Mode**: PortaPack firmware heeft volledige controle (geen PC nodig)
- **HackRF Mode**: PortaPack firmware wordt gebypasst, PC controleert de HackRF hardware direct
- **Switchen**: Simpel via touchscreen menu - geen fysieke switches nodig

### Troubleshooting:

- Als software crasht: Druk op **reset button** op HackRF, herstart SDR software en druk op start

### Voordelen PC Control:

- Toegang tot krachtige PC-based SDR tools (GNU Radio, etc.)
- Grotere displays (laptop/desktop scherm)
- Meer processing power voor complexe signaalverwerking
- Opname naar grote bestanden
- Integratie met andere software tools

## Notes

De PortaPack H2 heeft nu **DRIE** operationele modes:
1. **Standalone Mode** (primair) - Portable field gebruik, apps draaien op device
2. **Serial Console API** (AANBEVOLEN voor AI control!) - Apps blijven draaien, AI leest data via USB serial
3. **HackRF Mode** (legacy) - PC SDR software, PortaPack firmware OFF

**De Serial Console API geeft je het beste van beide werelden**: PortaPack apps draaien normaal + AI automation via Python!

---

## 🤖 Related Project: Claude SDR Control

We've built an **AI-powered live aircraft tracking system** using the PortaPack H2!

**What it does now (2025-11-22)**:
```
✅ Live ADS-B aircraft tracking via PortaPack H2 Serial Console
✅ Web dashboard on port 5051 with live map (Leaflet.js)
✅ Flight track replay with smooth animation (1x/5x/10x speed)
✅ Turquoise trails showing flight paths
✅ AR-ready 3-screen interface for wearable displays
✅ Remote access via Tailscale (http://MAIN:5051)
✅ Serial file reading (413KB ADSB.TXT in 1m25s)
✅ WebSocket real-time updates every 2 seconds
```

**Status**: 🟢 **PRODUCTION READY - Phase 2.7 Complete**
**Documentation**:
- [Complete Overview](claude-sdr-control/README.md)
- [Web Dashboard](claude-sdr-control/WEB-SERVER-README.md)
- [Handoff Guide](claude-sdr-control/overdracht02.md) - Complete system status

**Achievement**: Robin's 28-year dream realized (1997 first SDR → 2025 AI-controlled SDR)!

---

## Resources

**Official Links**:
- [PortaPack Mayhem Firmware](https://github.com/portapack-mayhem/mayhem-firmware)
- [HackRF One Official Site](https://greatscottgadgets.com/hackrf/)
- [Serial Console Wiki](https://github.com/portapack-mayhem/mayhem-firmware/wiki/USB-Serial-Console)

**SDR Software**:
- [SDR# (SDR Sharp)](https://airspy.com/download/)
- [SDR Console](https://www.sdr-radio.com/console)
- [GNU Radio](https://www.gnuradio.org/)

**Python Libraries**:
- [pyhackrf2 (PyPI)](https://pypi.org/project/pyhackrf2/)
- [PySDR Guide](https://pysdr.org/)

---

**Created**: 2025-11-21
**Last Updated**: 2025-11-22
**Category**: SDR Equipment
