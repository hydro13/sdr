# GNU Radio Python API

**Last Updated**: 2025-11-21
**Official Documentation**: https://wiki.gnuradio.org/index.php/TutorialsWritePythonApplications

## Overview

GNU Radio is een **open-source SDR framework** dat Python API's biedt voor complete flowgraph control en automation. Dit is ideaal voor complexe SDR applicaties met signal processing.

## Architecture

```
┌─────────────────────────────────────┐
│      Python Application Layer       │  ← Claude Code controleert hier
│  (Flow Graph Control, Parameters)   │
├─────────────────────────────────────┤
│      GNU Radio Python Bindings      │
├─────────────────────────────────────┤
│   C++ Signal Processing Blocks      │  ← Performance-critical DSP
├─────────────────────────────────────┤
│         Hardware Interface          │
│  (HackRF, RTL-SDR, etc via Soapy)   │
└─────────────────────────────────────┘
```

**Design Philosophy**: Python voor control flow, C++ voor signal processing

---

## Key Concepts

### Flow Graph
Een **flow graph** is een netwerk van signal processing blocks verbonden via streams.

```python
from gnuradio import gr, blocks, analog

class MyFlowGraph(gr.top_block):
    def __init__(self):
        gr.top_block.__init__(self)

        # Source block
        self.source = analog.sig_source_c(
            samp_rate=32000,
            waveform=analog.GR_COS_WAVE,
            freq=1000
        )

        # Sink block
        self.sink = blocks.vector_sink_c()

        # Connect blocks
        self.connect(self.source, self.sink)
```

### Blocks
**Blocks** zijn de building blocks van signal processing:
- **Sources**: Data generators (file, SDR, signal generator)
- **Sinks**: Data consumers (file, audio, display)
- **Processing**: Filters, demodulators, etc.

---

## Flow Graph Control Methods

### 1. **start()** - Start Execution
```python
tb = MyFlowGraph()
tb.start()  # Flow graph runs in background thread
```

### 2. **stop()** - Stop Execution
```python
tb.stop()  # Signal flow graph to stop
```

### 3. **wait()** - Wait for Completion
```python
tb.wait()  # Block until flow graph completes
```

### 4. **run()** - Start and Wait
```python
tb.run()  # Equivalent to: start() + wait()
```

### 5. **lock() / unlock()** - Thread Safety
```python
tb.lock()    # Lock before modifying flow graph
# ... modify parameters ...
tb.unlock()  # Unlock when done
```

---

## Runtime Parameter Control

### Using Variables
```python
from gnuradio import gr, analog, blocks

class TunableReceiver(gr.top_block):
    def __init__(self):
        gr.top_block.__init__(self)

        # Variable parameters
        self.frequency = 433.92e6
        self.gain = 32

        # SDR Source (via SoapySDR)
        self.sdr = soapy.source(
            dev_args='driver=hackrf',
            samp_rate=2e6,
            center_freq=self.frequency,
            gain=self.gain
        )

        # ... rest of flow graph ...

    def set_frequency(self, freq):
        """Change frequency at runtime"""
        self.frequency = freq
        self.sdr.set_frequency(freq)

    def set_gain(self, gain):
        """Change gain at runtime"""
        self.gain = gain
        self.sdr.set_gain(gain)

# Usage with Claude Code:
receiver = TunableReceiver()
receiver.start()

# User: "Tune to 433.92 MHz"
receiver.set_frequency(433.92e6)

# User: "Increase gain to 40 dB"
receiver.set_gain(40)

receiver.stop()
receiver.wait()
```

---

## XMLRPC Remote Control

**XMLRPC** maakt het mogelijk om flowgraphs **remote** te controleren (bijv. op Raspberry Pi).

### Server (GNU Radio)
```python
from gnuradio import gr, zeromq
from gnuradio.ctrlport import monitor

class RemoteReceiver(gr.top_block):
    def __init__(self):
        gr.top_block.__init__(self)

        # Enable XMLRPC server
        self.xmlrpc_server = zeromq.rpc_manager()
        self.xmlrpc_server.set_reply_socket("tcp://*:6080")

        # Register controllable variables
        self.xmlrpc_server.add_interface(
            "set_freq",
            self.set_frequency
        )

# Run server
tb = RemoteReceiver()
tb.start()
tb.wait()  # Runs indefinitely, accepts XMLRPC commands
```

### Client (Python/Claude Code)
```python
import xmlrpc.client

# Connect to remote GNU Radio instance
server = xmlrpc.client.ServerProxy("http://192.168.1.100:6080")

# Control remotely
server.set_freq(433.92e6)
```

**Use case**: Headless SDR server, Claude Code controls via network

---

## SoapySDR Integration

**SoapySDR** is de universal SDR hardware interface voor GNU Radio.

### Supported Hardware
- HackRF One
- RTL-SDR
- BladeRF
- LimeSDR
- PlutoSDR
- Airspy
- ...en veel meer

### Usage Example
```python
from gnuradio import gr, soapy, blocks

class SDRReceiver(gr.top_block):
    def __init__(self, freq, gain):
        gr.top_block.__init__(self)

        # SoapySDR source (generic SDR interface)
        self.soapy_source = soapy.source(
            dev='driver=hackrf',      # Specify hardware
            type='fc32',              # Complex float32
            nchan=1,                  # 1 channel
            args=''
        )

        # Set parameters
        self.soapy_source.set_sample_rate(0, 2e6)
        self.soapy_source.set_frequency(0, freq)
        self.soapy_source.set_gain(0, 'LNA', gain)

        # File sink
        self.file_sink = blocks.file_sink(
            gr.sizeof_gr_complex,
            '/tmp/sdr_capture.iq'
        )

        # Connect
        self.connect(self.soapy_source, self.file_sink)

# Usage
receiver = SDRReceiver(freq=433.92e6, gain=32)
receiver.run()  # Capture until stopped
```

---

## Embedding GRC Generated Code

**GNU Radio Companion (GRC)** is de grafische editor. Het genereert Python code die je kunt embedden.

### Workflow
1. **Design in GRC** - Visueel flowgraph maken
2. **Generate Python** - GRC genereert `.py` file
3. **Import in application** - Gebruik als Python module
4. **Control from Claude Code** - Runtime parameters aanpassen

### Example GRC Generated Code
```python
# Generated by GNU Radio Companion
from gnuradio import gr, analog, blocks

class fm_receiver(gr.top_block):
    def __init__(self):
        gr.top_block.__init__(self, "FM Receiver")

        # Variables
        self.frequency = frequency = 100e6

        # Blocks
        self.rtlsdr_source_0 = osmosdr.source(args="numchan=1")
        self.rtlsdr_source_0.set_center_freq(frequency)
        # ... rest of generated code ...

    # Auto-generated setters
    def set_frequency(self, frequency):
        self.frequency = frequency
        self.rtlsdr_source_0.set_center_freq(self.frequency)
```

### Using from Claude Code
```python
# Import GRC generated module
from fm_receiver import fm_receiver

# Instantiate
rx = fm_receiver()
rx.start()

# Control at runtime
rx.set_frequency(100.5e6)  # User: "Tune to 100.5 FM"

# Stop when done
rx.stop()
rx.wait()
```

---

## Signal Processing Examples

### 1. Spectrum Analyzer
```python
from gnuradio import gr, blocks, fft
import numpy as np

class SpectrumAnalyzer(gr.top_block):
    def __init__(self, sdr_source):
        gr.top_block.__init__(self)

        # FFT block
        self.fft = fft.fft_vcc(
            fft_size=1024,
            forward=True,
            window=fft.window.blackmanharris(1024)
        )

        # Vector sink (capture FFT output)
        self.sink = blocks.vector_sink_c(1024)

        # Connect
        self.connect(sdr_source, self.fft, self.sink)

    def get_spectrum(self):
        """Return power spectrum in dB"""
        data = np.array(self.sink.data())
        power = np.abs(data)**2
        power_db = 10 * np.log10(power + 1e-10)
        return power_db

# Usage
analyzer = SpectrumAnalyzer(sdr_source)
analyzer.run()
spectrum = analyzer.get_spectrum()
print(f"Peak at bin: {np.argmax(spectrum)}")
```

### 2. FM Demodulator
```python
from gnuradio import gr, analog, blocks, filter

class FMReceiver(gr.top_block):
    def __init__(self, freq):
        gr.top_block.__init__(self)

        # SDR source
        self.source = soapy.source('driver=hackrf')
        self.source.set_frequency(0, freq)
        self.source.set_sample_rate(0, 2e6)

        # Low pass filter
        self.lpf = filter.fir_filter_ccf(
            decimation=10,
            taps=filter.firdes.low_pass(1, 2e6, 100e3, 10e3)
        )

        # FM demodulator
        self.fm_demod = analog.fm_demod_cf(
            channel_rate=200e3,
            audio_decim=4,
            deviation=75e3
        )

        # Audio sink
        self.audio = audio.sink(48000)

        # Connect
        self.connect(self.source, self.lpf, self.fm_demod, self.audio)

# Usage
fm_rx = FMReceiver(100.5e6)
fm_rx.run()  # Listen to FM radio
```

---

## Integration with Claude Code

### Scenario: Voice Command SDR Control

```python
class ClaudeSDRController:
    def __init__(self):
        self.flowgraph = None
        self.mode = None

    def tune_frequency(self, freq_mhz, mode='FM'):
        """
        User: "Tune to 100.5 FM"
        Claude parses: freq=100.5, mode=FM
        """
        freq_hz = freq_mhz * 1e6

        if self.flowgraph:
            self.flowgraph.stop()
            self.flowgraph.wait()

        if mode == 'FM':
            self.flowgraph = FMReceiver(freq_hz)
        elif mode == 'AM':
            self.flowgraph = AMReceiver(freq_hz)
        elif mode == 'SSB':
            self.flowgraph = SSBReceiver(freq_hz)

        self.flowgraph.start()
        self.mode = mode

        return f"Tuned to {freq_mhz} MHz in {mode} mode"

    def scan_range(self, start_mhz, stop_mhz, step_mhz=0.1):
        """
        User: "Scan 88-108 MHz for active stations"
        """
        active_frequencies = []

        for freq in np.arange(start_mhz, stop_mhz, step_mhz):
            # Create temporary spectrum analyzer
            analyzer = SpectrumAnalyzer(freq * 1e6)
            analyzer.run()
            spectrum = analyzer.get_spectrum()

            # Detect signal
            if np.max(spectrum) > threshold:
                active_frequencies.append(freq)

            analyzer.stop()

        return f"Found {len(active_frequencies)} active stations"

# Usage
controller = ClaudeSDRController()

# User: "Tune to 100.5 FM"
response = controller.tune_frequency(100.5, 'FM')

# User: "Scan FM band"
stations = controller.scan_range(88, 108)
```

---

## Advantages

✅ **Professional-grade** - Used in research, industry, military
✅ **Extensive library** - 100+ signal processing blocks
✅ **Hardware agnostic** - SoapySDR supports many SDRs
✅ **Python + C++ combo** - Easy control + fast processing
✅ **Remote control** - XMLRPC for networked setups
✅ **Visual design** - GRC for rapid prototyping

## Disadvantages

⚠️ **Steep learning curve** - DSP knowledge required
⚠️ **Complex setup** - Many dependencies
⚠️ **Heavyweight** - Not for simple tasks
⚠️ **Installation can be tricky** - Platform-specific issues

---

## When to Use

**Use GNU Radio API when:**
- Je complexe SDR applicaties bouwt
- Je custom demodulators/protocols implementeert
- Performance + flexibility beide belangrijk zijn
- Je remote SDR servers wilt maken
- Je visueel wilt designen (GRC) en dan automatiseren

**Use PortaPack Serial Console when:**
- Je snel iets wilt testen
- Je geen DSP expertise hebt
- Simple operations voldoende zijn

---

## Installation

### Linux (Ubuntu/Debian)
```bash
sudo apt-get install gnuradio python3-gnuradio
sudo apt-get install gr-soapysdr
```

### Windows
```bash
# Use Windows installer from:
# https://wiki.gnuradio.org/index.php/WindowsInstall
```

### MacOS
```bash
brew install gnuradio
```

### Verify Installation
```python
import gnuradio
print(gnuradio.version())
```

---

**Status**: ✅ READY TO IMPLEMENT
**Priority**: LOW-MEDIUM - Overkill voor basic tasks, excellent voor advanced
**Dependencies**: GNU Radio, gr-soapysdr
**Best For**: Complex SDR applications, custom protocols, research
