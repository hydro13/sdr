# Windows SDR Software APIs

**Last Updated**: 2025-11-21
**Purpose**: Research Windows SDR software for automation/remote control capabilities

## Overview

Windows heeft diverse populaire SDR software packages. Deze research documenteert welke API's beschikbaar zijn voor **programmatic control** door Claude Code.

---

## 1. SDR# (SDR Sharp) ✅ EXCELLENT

**Website**: https://airspy.com/download/
**License**: Freeware
**Platform**: Windows only

### Remote Control Plugins

#### A. **SDRSharp Net Remote** (RECOMMENDED)

**GitHub**: https://github.com/EarToEarOak/SDRSharp-Net-Remote
**Author**: Al Brown (EarToEarOak)

**Features**:
- ✅ **Network control** - TCP/IP remote control
- ✅ **Serial control** - USB serial connection
- ✅ **JSON API** - Structured command format
- ✅ **Bidirectional** - Get + Set commands

**Command Format**:
```json
{
  "Command": "Set",
  "Method": "AudioGain",
  "Value": 30
}
```

**Available Methods**:
- `Frequency` - Center frequency
- `AudioGain` - Volume level
- `Mode` - Modulation (AM, FM, USB, LSB, etc.)
- `FilterBandwidth` - Filter width
- `SquelchEnabled` - Squelch on/off
- `SquelchThreshold` - Squelch level
- `FMStereo` - FM stereo mode
- `Recording` - Start/stop recording
- `Playing` - Start/stop playback

**Example Python Integration**:
```python
import socket
import json

class SDRSharpController:
    def __init__(self, host='localhost', port=3382):
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.sock.connect((host, port))

    def send_command(self, command, method, value=None):
        cmd = {
            "Command": command,
            "Method": method
        }
        if value is not None:
            cmd["Value"] = value

        self.sock.send(json.dumps(cmd).encode() + b'\n')

    def set_frequency(self, freq_hz):
        self.send_command("Set", "Frequency", freq_hz)

    def set_mode(self, mode):
        # mode: AM, FM, USB, LSB, WFM, etc.
        self.send_command("Set", "Mode", mode)

    def get_frequency(self):
        self.send_command("Get", "Frequency")
        response = self.sock.recv(1024).decode()
        return json.loads(response)

# Usage
sdr = SDRSharpController()
sdr.set_frequency(433920000)  # 433.92 MHz
sdr.set_mode("NFM")
```

#### B. **SDRSharp Controller**

**GitHub**: https://github.com/alan-de-windt/SDRSharpController
**Author**: Alan De Windt

**Features**:
- ✅ **Simple text commands** - No JSON required
- ✅ **Increment/decrement** - Relative adjustments
- ✅ **USB serial only** - Hardware controller focus

**Command Format**:
```
frequency:433920000
mode:NFM
adjust_audio_gain:+5
adjust_audio_gain:-3
```

**Use case**: Hardware controllers (knobs, buttons), simpler than JSON

---

### Installation
1. Download SDR# from https://airspy.com/download/
2. Download plugin ZIP from GitHub
3. Extract to SDR# folder
4. Add to `Plugins.xml`:
```xml
<Plugin>
  <Path>SDRSharp.NetRemote.dll</Path>
</Plugin>
```

### Advantages
✅ **Well-documented** - Clear API specification
✅ **Actively maintained** - Recent updates
✅ **Popular software** - Large user base
✅ **Plugin architecture** - Extensible

### Verdict: **BEST CHOICE for Windows SDR automation**

---

## 2. SDR Console ✅ GOOD

**Website**: https://www.sdr-radio.com/console
**License**: Freeware (registration required)
**Platform**: Windows only

### Control Interfaces

#### A. **CAT Control (Serial Port)**

**Protocol**: Kenwood TS-2000 subset
**Connection**: Virtual serial port (COM port pair)

**Supported Commands**:
- `FA` - Set frequency receiver 1
- `FB` - Set frequency receiver 2
- `FC` - Set frequency receiver 3
- `FD` - Set frequency receiver 4
- `FE` - Set frequency receiver 5
- `FF` - Set frequency receiver 6
- `MD` - Set mode
- `SM` - Read signal meter

**Example Python Integration**:
```python
import serial

class SDRConsoleCAT:
    def __init__(self, port='COM10'):
        self.ser = serial.Serial(port, 57600, timeout=1)

    def set_frequency(self, freq_hz, receiver=1):
        # Format: FA00433920000; (11 digits + semicolon)
        cmd_letter = chr(ord('A') + receiver - 1)
        cmd = f"F{cmd_letter}{freq_hz:011d};\n"
        self.ser.write(cmd.encode())

    def set_mode(self, mode):
        # mode: 1=LSB, 2=USB, 3=CW, 4=FM, 5=AM, 6=FSK, 7=CW-R, 8=FSK-R
        self.ser.write(f"MD{mode};\n".encode())

    def get_signal_strength(self):
        self.ser.write(b"SM0;\n")
        response = self.ser.readline().decode()
        # Parse: SM0xxxx; where xxxx is S-meter value
        return int(response[3:7])

# Usage
sdr = SDRConsoleCAT('COM10')
sdr.set_frequency(433920000)
sdr.set_mode(4)  # FM
signal = sdr.get_signal_strength()
```

#### B. **MIDI Controller Support**

**Interface**: MIDI (Musical Instrument Digital Interface)
**Use case**: Physical controllers (Behringer CMD PL-1, etc.)

**Not suitable for Claude Code** - Designed for hardware, not software control

#### C. **SRCP (Simple Radio Control Protocol)**

**Status**: New in September 2025 beta
**Documentation**: Limited

**Potential future option** - Monitor for updates

---

### Advantages
✅ **CAT protocol** - Industry standard (Kenwood compatible)
✅ **Multi-receiver** - Control up to 6 receivers
✅ **Signal meter** - Read signal strength
✅ **Professional features** - Recording, satellite tracking, etc.

### Disadvantages
⚠️ **Serial port only** - No network API
⚠️ **Limited commands** - Subset of TS-2000 protocol
⚠️ **Virtual COM ports** - Requires port pair setup

### Verdict: **GOOD for CAT-compatible applications**

---

## 3. HDSDR ⚠️ LIMITED

**Website**: https://www.hdsdr.de/
**License**: Freeware
**Platform**: Windows only

### Control Interfaces

#### A. **Command Line Options**

**Available options**:
- `-as` - Auto start
- `-fs` - Full screen
- `-swapsw` - Swap spectrum/waterfall
- `-p profilename` - Load profile

**Usage**:
```bash
HDSDR.exe -as -p "433MHz_NFM"
```

**Limitations**: Only startup configuration, no runtime control

#### B. **ExtIO API**

**Purpose**: Hardware interface
**Relevance**: Not for software control

#### C. **Scheduled Recording**

**Features**: Timer-based recording
**Relevance**: Not interactive

---

### Advantages
✅ **Command-line startup** - Profile automation
✅ **Scheduled recording** - Unattended operation

### Disadvantages
⚠️ **No runtime control** - Can't change frequency while running
⚠️ **No API** - No programmatic interface
⚠️ **Limited automation** - Startup options only

### Verdict: **NOT SUITABLE for Claude Code control**

---

## 4. CubicSDR ❌ NOT SUITABLE

**Website**: https://cubicsdr.com/
**License**: Open source (GPL)
**Platform**: Windows, Linux, MacOS

### Control Interfaces

#### A. **Hamlib Integration**

**Direction**: CubicSDR → Radio (not Radio → CubicSDR)
**Purpose**: Panadapter mode (CubicSDR controls external radio)

**Limitation**: Backwards for our use case

#### B. **rigctld Workaround**

**Method**: Use Hamlib's TCP daemon as intermediary
**Complexity**: High
**Reliability**: Questionable

**Not recommended** - Too convoluted

---

### Advantages
✅ **Cross-platform** - Windows/Linux/Mac
✅ **Open source** - Could be modified

### Disadvantages
❌ **No control API** - Can't control CubicSDR from external program
❌ **Hamlib backwards** - Wrong direction for our needs
❌ **No official support** - Feature requests exist but unimplemented

### Verdict: **NOT SUITABLE - No viable control method**

---

## Comparison Matrix

| Software | Control Method | Ease of Use | Features | Claude Code Ready |
|----------|---------------|-------------|----------|-------------------|
| **SDR#** | JSON/Serial API | ⭐⭐⭐⭐⭐ | ⭐⭐⭐⭐ | ✅ YES (Best) |
| **SDR Console** | CAT Serial | ⭐⭐⭐ | ⭐⭐⭐⭐⭐ | ✅ YES (Good) |
| **HDSDR** | CLI options | ⭐⭐ | ⭐⭐ | ⚠️ Limited |
| **CubicSDR** | None | ⭐ | ⭐⭐⭐ | ❌ NO |

---

## Recommendations

### Primary Choice: **SDR# + Net Remote Plugin**

**Reasons**:
1. JSON API is clean and well-documented
2. Network OR serial connection
3. Bidirectional (get + set)
4. All major parameters controllable
5. Active development

**Implementation Priority**: HIGH

### Secondary Choice: **SDR Console + CAT**

**Reasons**:
1. Industry-standard protocol
2. Professional features
3. Multi-receiver support

**Use when**: CAT compatibility needed, or SDR Console already in use

**Implementation Priority**: MEDIUM

### Not Recommended
- **HDSDR** - Too limited for interactive control
- **CubicSDR** - No control API

---

## Integration Architecture

### Proposed Claude Code Integration

```
User Request (Natural Language)
        ↓
Claude Code (Parse intent)
        ↓
SDR Controller Class
        ├─→ SDR# Controller (JSON API)
        ├─→ SDR Console Controller (CAT)
        └─→ PortaPack Controller (Serial)
        ↓
Hardware (HackRF/PortaPack)
```

### Example Unified Interface

```python
class UnifiedSDRController:
    def __init__(self, backend='sdrsharp'):
        if backend == 'sdrsharp':
            self.controller = SDRSharpController()
        elif backend == 'sdrconsole':
            self.controller = SDRConsoleCAT()
        elif backend == 'portapack':
            self.controller = PortaPackSerial()

    def set_frequency(self, freq_mhz):
        freq_hz = int(freq_mhz * 1e6)
        self.controller.set_frequency(freq_hz)

    def set_mode(self, mode):
        # Normalize mode names across backends
        self.controller.set_mode(mode)

# Usage by Claude Code
sdr = UnifiedSDRController(backend='sdrsharp')

# User: "Tune to 433.92 MHz FM"
sdr.set_frequency(433.92)
sdr.set_mode('NFM')
```

---

**Status**: ✅ READY TO IMPLEMENT
**Best Choice**: SDR# + Net Remote Plugin
**Priority**: HIGH - Windows users will benefit most
