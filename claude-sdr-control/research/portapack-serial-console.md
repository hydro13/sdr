# PortaPack Serial Console API

**Source**: PortaPack Mayhem Firmware
**Documentation**: https://github.com/portapack-mayhem/mayhem-firmware/wiki/USB-Serial-Console
**Last Updated**: 2025-11-21

## Overview

De PortaPack H2 (met Mayhem firmware) heeft een **USB Serial Console** die volledige remote control mogelijk maakt via serial commands. Dit is DE primaire methode voor Claude Code om de PortaPack te besturen.

## Connection

### Requirements
- PortaPack moet in **normal mode** zijn (NIET HackRF mode / blue screen)
- USB verbinding naar PC
- Serial terminal client

### Serial Clients
- **Windows**: PuTTY, HTerm
- **Linux**: minicom, screen
- **Web-based**: https://www.serialterminal.com/ of https://hackrf.app/
- **Python**: pyserial library

## Available Commands

### System Control

#### `help`
Lijst alle beschikbare commands.

#### `reboot`
Reboot de PortaPack. Werkt ook als de reset knop defect is.

#### `dfu`
Reboot naar DFU firmware upgrade mode.

---

### App Management

#### `applist`
Toont lijst van alle apps die gestart kunnen worden met `appstart`.

**Output format**: 3 parameters per regel:
- App short name
- App full name
- App category

**Example output**:
```
rx_freq,Frequency Receiver,Radio
tx_freq,Frequency Transmitter,Radio
scanner,Scanner,Radio
spectrum,Spectrum Analyzer,Tools
```

#### `appstart <app_short_name>`
Start een app uit de `applist`.

**Usage**: `appstart rx_freq`
**Note**: Stopt automatisch alle draaiende apps.

---

### Input Control

#### `keyboard <hex_string>`
Simuleert toetsdrukken voor ondersteunde widgets.

**Format**: HEX waarde (2 chars per karakter)
**Backspace**: `08`
**Example**: "Hello world" = `keyboard 48656C6C6F20776F726C64`

**Use case**: Frequentie invoeren, tekst typen in apps

---

### GPS Integration

#### `gotgps <lat> <lon> [alt] [speed] [satinuse]`
Stuurt GPS positie naar apps.

**Required**: lat, lon (met `.` als decimaal separator)
**Optional**: altitude, speed, satellites in use

**Example**: `gotgps 52.3676 4.9041 10 0 12` (Amsterdam)

---

### Screen Access

#### `screenframe`
Leest het VOLLEDIGE scherm uit.

**Format**:
- 1 regel per scherm regel
- Per pixel: HEX waarde (2 chars) in R,G,B volgorde

**Use case**: Visuele feedback - zie wat er op het scherm staat

#### `accessibility_readall`
Geeft tekstuele lijst van ALLE widgets op scherm.

**Output**: Widget type + content
**Focus indicator**: Gefocuste widget eindigt met `*`

**Example output**:
```
Button: Start
Label: Frequency
TextField: 433.920*
Slider: Volume
```

#### `accessibility_readcurr`
Geeft tekstuele beschrijving van alleen de **gefocuste widget**.

**Use case**: Snelle check - waar is de focus?

---

### Time Configuration

#### `rtcset <year> <month> <day> <hour> <minute> <second>`
Stel datum en tijd in.

**All fields required**
**Example**: `rtcset 2025 11 21 14 30 00`

---

## Python Integration Example

```python
import serial
import time

# Connect to PortaPack
ser = serial.Serial('COM3', 9600, timeout=1)  # Windows
# ser = serial.Serial('/dev/ttyUSB0', 9600, timeout=1)  # Linux

def send_command(cmd):
    ser.write(f"{cmd}\n".encode())
    time.sleep(0.1)
    return ser.read_all().decode()

# List all apps
apps = send_command("applist")
print(apps)

# Start frequency receiver
send_command("appstart rx_freq")

# Set frequency to 433.92 MHz (hex input)
freq_hex = "343333393230303030"  # "433920000"
send_command(f"keyboard {freq_hex}")

# Read screen
screen = send_command("screenframe")

# Read accessible widgets
widgets = send_command("accessibility_readall")
print(widgets)

ser.close()
```

## Use Cases for Claude Code

### Scenario 1: Tune to Frequency
```
User: "Stel SDR in op 433.92 MHz"

Claude Code:
1. send_command("appstart rx_freq")
2. send_command("keyboard 343333393230303030")
3. widgets = send_command("accessibility_readall")
4. Verify frequency is set correctly
5. Response: "SDR ingesteld op 433.92 MHz"
```

### Scenario 2: Read Signal Strength
```
User: "Wat is de signaalsterkte?"

Claude Code:
1. screen = send_command("screenframe")
2. Parse screen data for signal meter
3. OR: widgets = send_command("accessibility_readall")
4. Find signal strength widget
5. Response: "Signaalsterkte: -45 dBm"
```

### Scenario 3: Scan Range
```
User: "Scan 430-440 MHz voor activiteit"

Claude Code:
1. send_command("appstart scanner")
2. Configure scan range via keyboard commands
3. Periodically read accessibility_readall
4. Parse for detected signals
5. Report findings
```

## Advantages

✅ **Full app access** - Alle PortaPack apps beschikbaar
✅ **Visual feedback** - Screen reading via screenframe
✅ **Accessibility** - Widget reading via accessibility commands
✅ **GPS injection** - Fake GPS voor apps die location nodig hebben
✅ **No HackRF mode needed** - Apps blijven draaien op PortaPack
✅ **Python-friendly** - Makkelijk te wrappen in Python

## Limitations

⚠️ **Text-based screen reading** - Geen native API voor specifieke waarden
⚠️ **Parsing required** - Screen/widget output moet geparsed worden
⚠️ **Timing sensitive** - Serial communication delays
⚠️ **App-specific** - Commands verschillen per app

## Next Steps

1. **Test setup** - Verbind PortaPack en test commands
2. **Python wrapper** - Maak OOP wrapper voor serial commands
3. **Screen parser** - Implement accessibility widget parser
4. **Claude Code tool** - Integreer als tool in Claude Code
5. **Use case library** - Verzamel common operations

---

**Status**: ✅ READY TO IMPLEMENT
**Priority**: HIGH - Dit is de beste methode voor PortaPack control
**Dependencies**: pyserial, PortaPack met Mayhem firmware
