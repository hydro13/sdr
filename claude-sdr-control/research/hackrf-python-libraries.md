# HackRF Python Libraries

**Last Updated**: 2025-11-21
**Use Case**: Direct control van HackRF hardware (wanneer in HackRF Mode)

## Overview

Wanneer de PortaPack in **HackRF Mode** staat, kun je de HackRF hardware direct aansturen via Python libraries. Dit geeft low-level controle voor custom SDR processing.

## Available Libraries

### 1. **pyhackrf2** (RECOMMENDED)

**PyPI**: https://pypi.org/project/pyhackrf2/
**Description**: Python bindings voor native HackRF library libhackrf

#### Features
✅ **Receive** - IQ samples ontvangen
✅ **Transmit** - IQ samples verzenden
✅ **Sweep** - Frequency sweep (spectrum analyzer functie)
✅ **All gains** - LNA, VGA, TX gain control
✅ **Baseband filter** - Configureerbaar
✅ **Bias tee** - Enable/disable antenna bias power

#### Installation
```bash
pip install pyhackrf2
```

#### Example Usage
```python
from pyhackrf2 import HackRF
import numpy as np

# Open HackRF device
hackrf = HackRF()

# Set frequency to 433.92 MHz
hackrf.set_freq(433920000)

# Set sample rate to 20 MHz
hackrf.set_sample_rate(20000000)

# Set gains
hackrf.set_lna_gain(32)  # LNA gain (0-40 dB, 8 dB steps)
hackrf.set_vga_gain(40)  # VGA gain (0-62 dB, 2 dB steps)

# Receive samples
samples = hackrf.read_samples(num_samples=1024*1024)

# Convert to IQ
iq = samples.astype(np.float32)
iq = (iq - 127.5) / 127.5

# Process IQ data
# ... your signal processing here ...

hackrf.close()
```

---

### 2. **python-hackrf** (OFFICIAL)

**PyPI**: https://pypi.org/project/python-hackrf/
**Description**: Python wrapper voor libhackrf en hackrf-tools

#### Features
✅ **info** - Read device information
✅ **operacake** - Operacake control
✅ **sweep** - Command-line spectrum analyzer
✅ **transfer** - Raw data transfer
✅ **All libhackrf functions** - Complete API coverage

#### Installation
```bash
pip install python-hackrf
```

#### Example Usage
```python
from hackrf import HackRF

# Get device info
device = HackRF()
info = device.get_board_id()
print(f"Board ID: {info}")

# Sweep mode (spectrum analyzer)
device.start_sweep(
    freq_min=400e6,
    freq_max=500e6,
    bin_width=1e6,
    callback=sweep_callback
)
```

---

### 3. **pyhackrf** (by dressel)

**GitHub**: https://github.com/dressel/pyhackrf
**Description**: Convenient Python interface voor libhackrf calls

#### Features
✅ **read_samples()** - Compatible met pyrtlsdr API
✅ **Simple API** - Minder boilerplate code

#### Example Usage
```python
from pyhackrf import HackRF

rf = HackRF()
rf.center_freq = 433.92e6
rf.sample_rate = 20e6

# Read samples (pyrtlsdr compatible)
samples = rf.read_samples(num_samples=1024*1024)
```

---

### 4. **pylibhackrf** (HIGH PERFORMANCE)

**GitHub**: https://github.com/lujji/pylibhackrf
**Description**: C extension (NOT Python wrapper around USB callbacks)

#### Features
✅ **High performance** - Written in C
✅ **Higher sample rates** - Python wrappers worden unusable bij hoge sample rates
✅ **Direct USB access** - Geen Python callback overhead

**Use case**: Wanneer je >10 MHz sample rates nodig hebt

---

## Comparison Matrix

| Library | Performance | Ease of Use | Features | Best For |
|---------|------------|-------------|----------|----------|
| **pyhackrf2** | ⭐⭐⭐ | ⭐⭐⭐⭐ | ⭐⭐⭐⭐⭐ | General use, full feature access |
| **python-hackrf** | ⭐⭐⭐ | ⭐⭐⭐ | ⭐⭐⭐⭐⭐ | Official tools, command-line compatible |
| **pyhackrf** | ⭐⭐⭐ | ⭐⭐⭐⭐⭐ | ⭐⭐⭐ | Simple receive tasks, pyrtlsdr migration |
| **pylibhackrf** | ⭐⭐⭐⭐⭐ | ⭐⭐ | ⭐⭐⭐ | High sample rates, performance critical |

---

## Common Operations

### 1. Receive Spectrum Data
```python
from pyhackrf2 import HackRF
import numpy as np
from scipy.signal import welch

hackrf = HackRF()
hackrf.set_freq(433.92e6)
hackrf.set_sample_rate(20e6)
hackrf.set_lna_gain(32)
hackrf.set_vga_gain(40)

# Receive samples
samples = hackrf.read_samples(8192*100)
iq = (samples.astype(np.float32) - 127.5) / 127.5

# Compute power spectrum
f, psd = welch(iq, fs=20e6, nperseg=8192)
peak_freq = f[np.argmax(psd)]

print(f"Peak signal at: {peak_freq/1e6:.3f} MHz")
```

### 2. Frequency Sweep
```python
from pyhackrf2 import HackRF

def sweep_callback(freq_hz, power_db):
    if power_db > -50:  # Threshold
        print(f"Signal found: {freq_hz/1e6:.3f} MHz @ {power_db:.1f} dBm")

hackrf = HackRF()
hackrf.sweep(
    start_freq=400e6,
    stop_freq=500e6,
    bin_width=1e6,
    callback=sweep_callback
)
```

### 3. Transmit Signal
```python
from pyhackrf2 import HackRF
import numpy as np

# Generate simple tone
fs = 20e6
t = np.arange(0, 0.1, 1/fs)
tone_freq = 10e3
signal = np.exp(2j * np.pi * tone_freq * t)

# Convert to IQ bytes
iq_bytes = ((signal.real * 127.5 + 127.5).astype(np.uint8))

hackrf = HackRF()
hackrf.set_freq(433.92e6)
hackrf.set_sample_rate(20e6)
hackrf.set_tx_gain(0)  # Start low!

hackrf.write_samples(iq_bytes)
hackrf.close()
```

---

## Integration with Claude Code

### Scenario: "Scan for signals on 433 MHz"

```python
class HackRFController:
    def __init__(self):
        self.hackrf = HackRF()

    def scan_frequency(self, center_freq, bandwidth=20e6):
        """Scan a frequency range and return signal info"""
        self.hackrf.set_freq(center_freq)
        self.hackrf.set_sample_rate(bandwidth)
        self.hackrf.set_lna_gain(32)
        self.hackrf.set_vga_gain(40)

        # Receive data
        samples = self.hackrf.read_samples(1024*1024)
        iq = (samples.astype(np.float32) - 127.5) / 127.5

        # Analyze
        f, psd = welch(iq, fs=bandwidth, nperseg=8192)
        peak_idx = np.argmax(psd)
        peak_freq = center_freq + f[peak_idx]
        peak_power = 10 * np.log10(psd[peak_idx])

        return {
            'frequency': peak_freq,
            'power_dbm': peak_power,
            'bandwidth': bandwidth
        }

# Claude Code usage:
controller = HackRFController()
result = controller.scan_frequency(433.92e6)
print(f"Signal found at {result['frequency']/1e6:.3f} MHz, {result['power_dbm']:.1f} dBm")
```

---

## Advantages

✅ **Direct hardware control** - Geen tussenliggende software
✅ **High performance** - Native C libraries
✅ **Full SDR capabilities** - Receive, transmit, sweep
✅ **Custom processing** - Volledige controle over DSP
✅ **Python ecosystem** - Numpy, Scipy, Matplotlib, etc.

## Disadvantages

⚠️ **Requires HackRF mode** - PortaPack apps zijn niet beschikbaar
⚠️ **More complex** - DSP kennis vereist
⚠️ **Lower level** - Geen GUI, alles programmeren
⚠️ **libhackrf dependency** - System library moet geïnstalleerd zijn

---

## When to Use

**Use HackRF Python Libraries when:**
- Je custom SDR processing nodig hebt
- Performance kritisch is
- Je specifieke DSP algoritmes wilt implementeren
- PortaPack apps niet voldoende zijn

**Use PortaPack Serial Console when:**
- Je PortaPack apps wilt gebruiken
- Je geen DSP expertise hebt
- Je snel iets wilt testen
- GUI feedback belangrijk is

---

## Installation Notes

### Linux
```bash
# Install libhackrf
sudo apt-get install hackrf libhackrf-dev

# Install Python library
pip install pyhackrf2
```

### Windows
```bash
# Install libhackrf (via zadig for USB drivers)
# Download from: https://github.com/greatscottgadgets/hackrf/releases

# Install Python library
pip install pyhackrf2
```

### MacOS
```bash
# Install libhackrf
brew install hackrf

# Install Python library
pip install pyhackrf2
```

---

**Status**: ✅ READY TO IMPLEMENT
**Priority**: MEDIUM - Complementair aan Serial Console API
**Dependencies**: libhackrf, pyhackrf2
**Best For**: Custom SDR processing, advanced use cases
