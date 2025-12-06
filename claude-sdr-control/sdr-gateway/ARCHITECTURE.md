# SDR Gateway - Architecture

**Technical design document for SDR Gateway Service**

**Last Updated**: 2025-11-22 22:51 (Windows 11 platform added)
**Status**: Design Phase
**Platform**: Windows 11
**Audience**: Developers, AI assistants (Claude Code)

---

## 🎯 Architecture Goals

1. **Hardware Agnostic** - Apps don't know about HackRF specifics
2. **Scalable** - Support 1 to 10+ concurrent clients
3. **Multi-Device** - Manage multiple HackRF devices efficiently
4. **Low Latency** - <100ms from request to samples
5. **Robust** - Handle errors gracefully, auto-recovery
6. **Learnable** - Code structure aids understanding

---

## 🏗️ System Architecture

### Layer Diagram

```
┌─────────────────────────────────────────────────────────────┐
│                    APPLICATION LAYER                        │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐   │
│  │  ADS-B   │  │   AIS    │  │  APRS    │  │  Custom  │   │
│  │  Client  │  │  Client  │  │  Client  │  │  Clients │   │
│  └────┬─────┘  └────┬─────┘  └────┬─────┘  └────┬─────┘   │
└───────┼─────────────┼─────────────┼─────────────┼──────────┘
        │             │             │             │
        └─────────────┴─────────────┴─────────────┘
                            │
                   WebSocket Protocol
                  (JSON commands + Binary data)
                            │
┌────────────────────────────▼──────────────────────────────┐
│                   GATEWAY SERVICE                         │
│ ┌───────────────────────────────────────────────────────┐ │
│ │              WebSocket Server Layer                   │ │
│ │  - Accept connections (asyncio)                       │ │
│ │  - Parse JSON commands                                │ │
│ │  - Send binary IQ samples                             │ │
│ │  - Handle client lifecycle                            │ │
│ └───────────────────────────────────────────────────────┘ │
│                            │                              │
│ ┌───────────────────────────────────────────────────────┐ │
│ │              Client Manager                           │ │
│ │  - Registry: {client_id: ClientState}                │ │
│ │  - Request queue per client                           │ │
│ │  - Sample buffers per client                          │ │
│ │  - Backpressure handling                              │ │
│ └───────────────────────────────────────────────────────┘ │
│                            │                              │
│ ┌───────────────────────────────────────────────────────┐ │
│ │              Frequency Scheduler                      │ │
│ │  - Phase 1: Direct passthrough                        │ │
│ │  - Phase 2: Round-robin time-slicing                  │ │
│ │  - Phase 3: Load balancing across SDRs                │ │
│ │  - Phase 4: Wideband + software filtering            │ │
│ └───────────────────────────────────────────────────────┘ │
│                            │                              │
│ ┌───────────────────────────────────────────────────────┐ │
│ │              SDR Resource Pool                        │ │
│ │  - Phase 1: Single HackRF                            │ │
│ │  - Phase 3: Auto-discovery                           │ │
│ │  - Phase 3: Device assignment                        │ │
│ │  - Phase 3: Health monitoring                        │ │
│ └───────────────────────────────────────────────────────┘ │
│                            │                              │
│ ┌───────────────────────────────────────────────────────┐ │
│ │              Backend Abstraction                      │ │
│ │  ├─ HackRF Direct (pyhackrf2)      [Phase 1]         │ │
│ │  ├─ dump1090 Proxy (TCP)           [Phase 5]         │ │
│ │  └─ GNU Radio (ZeroMQ)             [Phase 5]         │ │
│ └───────────────────────────────────────────────────────┘ │
└────────────────────────────────────────────────────────────┘
                            │
                    Hardware Interface
                            │
        ┌───────────────────┴───────────────────┐
        │                   │                   │
   ┌────▼────┐         ┌────▼────┐         ┌────▼────┐
   │ HackRF  │         │ HackRF  │         │ HackRF  │
   │   #1    │         │   #2    │         │   #3    │
   └─────────┘         └─────────┘         └─────────┘
```

---

## 📦 Component Design

### 1. WebSocket Server Layer

**File**: `src/gateway_service.py`

**Responsibilities**:
- Accept WebSocket connections on port 5053
- Parse incoming JSON messages
- Route commands to appropriate handlers
- Send responses (JSON + binary)
- Handle connection lifecycle (connect, disconnect, errors)

**Technology**:
- `websockets` library (asyncio-based)
- JSON for commands, binary frames for IQ samples

**Key Methods**:
```python
class SDRGateway:
    async def start(self):
        """Start WebSocket server"""

    async def handler(self, websocket):
        """Handle individual client connection"""

    async def process_command(self, client_id, command):
        """Route command to appropriate component"""

    async def send_samples(self, client_id, samples):
        """Send binary IQ samples to client"""
```

### 2. Client Manager

**File**: `src/client_manager.py`

**Responsibilities**:
- Track connected clients
- Manage per-client state
- Queue client requests
- Buffer samples for each client
- Handle slow consumers (backpressure)

**Data Structures**:
```python
@dataclass
class ClientState:
    websocket: WebSocket
    client_id: str
    requested_frequency: float
    sample_rate: int
    lna_gain: int
    vga_gain: int
    sample_buffer: deque
    connected_at: datetime
    last_request_at: datetime
    samples_sent: int
    errors: int

class ClientManager:
    clients: Dict[str, ClientState]

    def register_client(self, websocket) -> str:
        """Register new client, return client_id"""

    def unregister_client(self, client_id):
        """Remove client from registry"""

    def get_client(self, client_id) -> ClientState:
        """Get client state"""

    def queue_samples(self, client_id, samples):
        """Add samples to client's buffer"""

    async def send_buffered_samples(self, client_id):
        """Send queued samples to client"""
```

### 3. Frequency Scheduler

**File**: `src/scheduler.py`

**Purpose**: Decide which frequency to tune to and when

**Phase 1 (Simple - Single Client)**:
```python
class DirectScheduler:
    async def schedule(self):
        # Just tune to whatever single client wants
        freq = self.client_manager.get_client_frequency()
        await self.backend.set_frequency(freq)
```

**Phase 2 (Time-Slicing - Multiple Clients)**:
```python
class TimeSlicingScheduler:
    async def schedule(self):
        # Round-robin through client frequencies
        for client_id, freq in self.frequency_map.items():
            await self.backend.set_frequency(freq)
            samples = await self.backend.read_samples()
            await self.client_manager.queue_samples(client_id, samples)
            await asyncio.sleep(0.1)  # 100ms per client
```

**Phase 3 (Multi-SDR - Load Balancing)**:
```python
class LoadBalancingScheduler:
    async def schedule(self):
        # Assign each client to dedicated SDR (if available)
        for client_id, freq in self.frequency_map.items():
            sdr = self.sdr_pool.assign_sdr(client_id, freq)
            # Each SDR runs independently
```

**Phase 4 (Wideband - Software Filtering)**:
```python
class WidebandScheduler:
    async def schedule(self):
        # Group nearby frequencies
        # Capture wide bandwidth
        # Filter in software for each client
```

### 4. SDR Resource Pool

**File**: `src/sdr_pool.py`

**Purpose**: Manage multiple HackRF devices

**Phase 1**: Hardcoded single device
**Phase 3**: Auto-discovery and assignment

```python
@dataclass
class SDRDevice:
    device_index: int
    serial_number: str
    handle: HackRF
    current_frequency: float
    assigned_client: Optional[str]
    status: str  # 'available', 'busy', 'error'
    last_error: Optional[str]

class SDRPool:
    devices: List[SDRDevice]

    async def discover(self) -> List[SDRDevice]:
        """Find all connected HackRF devices"""

    def assign_sdr(self, client_id, frequency) -> SDRDevice:
        """Assign best SDR for client request"""

    def release_sdr(self, device_index):
        """Mark SDR as available"""

    def get_available_count(self) -> int:
        """Count available SDRs"""
```

### 5. Backend Abstraction

**File**: `src/backends/`

**Purpose**: Abstract hardware-specific code

**Interface** (all backends implement):
```python
class SDRBackend(ABC):
    @abstractmethod
    async def connect(self):
        """Connect to SDR hardware"""

    @abstractmethod
    async def disconnect(self):
        """Disconnect from hardware"""

    @abstractmethod
    async def set_frequency(self, freq: float):
        """Tune to frequency"""

    @abstractmethod
    async def set_sample_rate(self, rate: int):
        """Set sample rate"""

    @abstractmethod
    async def set_gains(self, lna: int, vga: int):
        """Set LNA and VGA gains"""

    @abstractmethod
    async def read_samples(self, count: int) -> bytes:
        """Read IQ samples"""

    @abstractmethod
    async def get_status(self) -> Dict:
        """Get device status"""
```

**Implementations**:

**Phase 1: HackRF Direct**
```python
# src/backends/hackrf_backend.py
class HackRFBackend(SDRBackend):
    def __init__(self, device_index=0):
        self.hackrf = None
        self.device_index = device_index

    async def connect(self):
        self.hackrf = HackRF(device_index=self.device_index)

    async def read_samples(self, count):
        # Wrap pyhackrf2 blocking call
        loop = asyncio.get_event_loop()
        samples = await loop.run_in_executor(
            None, self.hackrf.read_samples, count
        )
        return samples.tobytes()
```

**Phase 5: dump1090 Proxy**
```python
# src/backends/dump1090_backend.py
class Dump1090Backend(SDRBackend):
    async def connect(self):
        # Connect to TCP port 30003
        self.reader, self.writer = await asyncio.open_connection(
            'localhost', 30003
        )

    async def read_samples(self, count):
        # Read decoded ADS-B messages (not raw samples!)
        data = await self.reader.read(4096)
        return data  # SBS-1 format text
```

---

## 📡 Protocol Design

### WebSocket Message Format

**Client → Gateway (Request)**:

```json
{
  "action": "request_frequency",
  "frequency": 1090000000,
  "sample_rate": 2000000,
  "lna_gain": 32,
  "vga_gain": 40
}
```

**Gateway → Client (Status)**:
```json
{
  "type": "status",
  "status": "ok",
  "frequency": 1090000000,
  "sample_rate": 2000000,
  "message": "Tuned to 1090 MHz",
  "timestamp": "2025-11-22T10:30:00Z"
}
```

**Gateway → Client (Error)**:
```json
{
  "type": "error",
  "error_code": "TUNE_FAILED",
  "message": "Failed to tune to 1090 MHz",
  "details": "Frequency out of range (1-6000 MHz)"
}
```

**Gateway → Client (Samples - Binary Frame)**:
```
Binary WebSocket frame (opcode 2)
Format: Raw bytes (int8 IQ samples)
Length: sample_rate * duration
Example: 2,000,000 bytes/sec * 0.5 sec = 1,000,000 bytes
```

### Command Types (Extensible)

**Phase 1**:
- `request_frequency` - Tune and start receiving
- `stop` - Stop receiving
- `get_status` - Get gateway/SDR status

**Phase 2**:
- `set_priority` - Set client priority (for scheduling)

**Phase 3**:
- `list_sdrs` - Get available SDR devices
- `assign_sdr` - Request specific SDR

**Phase 5**:
- `get_spectrum` - Request power spectrum
- `set_backend` - Switch backend (hackrf/dump1090/gnuradio)

---

## 🔀 Data Flow

### Phase 1: Single Client, Single HackRF

```
Client                Gateway              HackRF
  │                      │                   │
  ├─ request_frequency ─>│                   │
  │                      ├─ set_freq(1090) ─>│
  │                      ├─ set_gains(...) ──>│
  │                      │<─ ACK ─────────────┤
  │<─ status: ok ────────┤                   │
  │                      │                   │
  │                      ├─ read_samples() ──>│
  │                      │<─ IQ data ─────────┤
  │<─ binary samples ────┤                   │
  │                      │                   │
  │<─ binary samples ────┤<─ IQ data ─────────┤
  │                      │                   │
  ├─ stop ──────────────>│                   │
  │<─ status: stopped ───┤                   │
```

### Phase 2: Multi-Client, Time-Slicing

```
Client A (1090 MHz)    Gateway               HackRF
  │                       │                     │
  ├─ request ───────────>│                     │
  │                      ┌┴┐                    │
  │                      │ Scheduler            │
Client B (162 MHz)       │ Time-slicing        │
  │                      └┬┘                    │
  ├─ request ───────────>│                     │
  │                      │                     │
  │                    ┌─┴─┐                   │
  │                    │0-100ms: 1090 MHz      │
  │<─ samples ─────────┤───> set_freq(1090) ─>│
  │                    │<─── IQ data ──────────┤
  │                    │                       │
  │                    │100-200ms: 162 MHz     │
  │                    ├───> set_freq(162) ───>│
  │<─ samples ─────────┤<─── IQ data ──────────┤
  │                    └─┬─┘                   │
  │                      │                     │
  │                    (Repeat)                │
```

### Phase 3: Multi-Client, Multi-SDR

```
Client A (1090)   Gateway      HackRF #1
  │                 │              │
  ├─ request ──────>├─ assign ────>│
  │<─ samples ──────┤<─ IQ data ───┤
  │                 │              │
Client B (162)      │           HackRF #2
  │                 │              │
  ├─ request ──────>├─ assign ────>│
  │<─ samples ──────┤<─ IQ data ───┤
  │                 │              │
                (Parallel!)
```

---

## 🧵 Threading Model

**Choice**: asyncio (single-threaded event loop)

**Why not multi-threading?**
- pyhackrf2 has GIL issues
- asyncio easier to reason about
- WebSocket library is asyncio-native

**Concurrency Strategy**:
```python
# Main event loop
async def main():
    gateway = SDRGateway()

    # All run concurrently in event loop
    await asyncio.gather(
        gateway.start_websocket_server(),  # Handle clients
        gateway.run_scheduler(),           # Frequency scheduling
        gateway.monitor_sdrs(),            # Health checks
    )
```

**Blocking Operations** (run in executor):
```python
# pyhackrf2.read_samples() blocks - wrap it
loop = asyncio.get_event_loop()
samples = await loop.run_in_executor(
    None,  # Default executor (ThreadPoolExecutor)
    hackrf.read_samples,
    1024*1024
)
```

---

## 💾 State Management

### Gateway State

```python
@dataclass
class GatewayState:
    started_at: datetime
    clients_connected: int
    total_clients_served: int
    total_samples_sent: int
    errors: int
    sdrs_available: int
```

### Client State (per connection)

```python
@dataclass
class ClientState:
    client_id: str
    websocket: WebSocket
    connected_at: datetime
    requested_frequency: Optional[float]
    sample_rate: int
    lna_gain: int
    vga_gain: int
    samples_sent: int
    errors: int
    status: str  # 'connected', 'active', 'error'
```

### SDR State (per device)

```python
@dataclass
class SDRState:
    device_index: int
    serial_number: str
    current_frequency: Optional[float]
    sample_rate: int
    lna_gain: int
    vga_gain: int
    assigned_client: Optional[str]
    status: str  # 'available', 'busy', 'error'
    uptime: timedelta
```

---

## 🛡️ Error Handling

### Error Categories

1. **Hardware Errors**
   - USB disconnect
   - Device timeout
   - Invalid frequency/gain

2. **Client Errors**
   - Invalid JSON
   - Invalid parameters
   - Connection dropped

3. **System Errors**
   - Out of memory
   - File descriptor limit
   - Process crash

### Error Handling Strategy

```python
class SDRGateway:
    async def handler(self, websocket):
        try:
            async for message in websocket:
                try:
                    await self.process_command(message)
                except ValueError as e:
                    # Client error - send error message
                    await websocket.send(json.dumps({
                        'type': 'error',
                        'error_code': 'INVALID_PARAMS',
                        'message': str(e)
                    }))
                except HackRFError as e:
                    # Hardware error - try recovery
                    await self.recover_hackrf()
        except websockets.ConnectionClosed:
            # Client disconnected - cleanup
            self.client_manager.unregister_client(client_id)
        except Exception as e:
            # Unknown error - log and continue
            logger.error(f"Unexpected error: {e}")
```

---

## 📊 Performance Considerations

### Bottlenecks

1. **USB Bandwidth** (HackRF limit)
   - Max: 20 MSPS = 20 MB/sec
   - Typical: 2-8 MSPS = 2-8 MB/sec
   - Multiple devices scale linearly

2. **Python GIL** (CPU bottleneck)
   - pyhackrf2 blocks on read
   - Use `run_in_executor` for blocking calls
   - asyncio event loop stays responsive

3. **WebSocket Backpressure**
   - Client can't keep up with sample rate
   - Solution: Buffer + drop old samples

### Optimizations

**Phase 1**: None needed (single client)

**Phase 2**: Sample buffering
```python
class ClientManager:
    MAX_BUFFER_SIZE = 10 * 1024 * 1024  # 10 MB

    def queue_samples(self, client_id, samples):
        buffer = self.clients[client_id].sample_buffer
        buffer.append(samples)

        # Drop old if too large
        while len(buffer) > self.MAX_BUFFER_SIZE:
            buffer.popleft()
```

**Phase 4**: Wideband capture + filtering
```python
# Capture once, filter multiple times
wideband_samples = hackrf.read_samples()  # 20 MHz wide

for client in clients:
    # Software filter to client's frequency
    filtered = filter_to_frequency(wideband_samples, client.freq)
    await send_to_client(client, filtered)
```

---

## 🔍 Monitoring & Debugging

### Logging Strategy

```python
import logging

# Structured logging
logger = logging.getLogger('sdr_gateway')

# Log levels:
# DEBUG: Detailed flow (every sample read)
# INFO: State changes (client connect/disconnect)
# WARNING: Recoverable errors (USB timeout, retry)
# ERROR: Non-recoverable errors (invalid config)
# CRITICAL: Gateway crash

# Example:
logger.info(
    "Client connected",
    extra={
        'client_id': client_id,
        'frequency': freq,
        'sample_rate': rate
    }
)
```

### Metrics (Phase 5)

```python
@dataclass
class Metrics:
    # Throughput
    samples_per_second: float
    bytes_per_second: float

    # Latency
    avg_latency_ms: float
    p95_latency_ms: float
    p99_latency_ms: float

    # Clients
    active_clients: int
    total_clients_served: int

    # Errors
    error_rate: float  # errors per minute
    usb_errors: int
    client_errors: int
```

---

## 🚀 Deployment Architecture

### Development

```
Windows 11 Development Machine
├─ HackRF One (USB)
├─ Python virtual environment
└─ Gateway runs in terminal (manual start/stop)
```

### Production (Phase 5) - Windows 11 ONLY

**IMPORTANT**: This is NOT a cross-platform deployment!

```
Windows 11 Production Machine
├─ HackRF One device(s) (USB hub for multiple)
├─ Existing web-server infrastructure
│  ├─ Start/stop buttons for gateway control
│  ├─ Dashboard integration (NOT standalone)
│  └─ Database logging (NOT file logging)
├─ Python service (native Windows 11)
│  └─ NO Docker containerization
│  └─ NO systemd (Linux-only)
│  └─ NO Windows Service (for now)
└─ Configuration
   └─ config.yaml or database-based config
```

**Phase 5 Key Differences**:
- **Start/Stop**: Via existing website buttons (not systemd/service)
- **Dashboard**: Integrated into existing web-server (not standalone Flask/Streamlit)
- **Logging**: Database storage (not log files)
- **Deployment**: Native Windows 11 Python process (not containerized)

---

## 📚 Reference

### Key Files

- `src/gateway_service.py` - Main entry point
- `src/client_manager.py` - Client tracking
- `src/scheduler.py` - Frequency scheduling
- `src/sdr_pool.py` - Device management
- `src/backends/hackrf_backend.py` - HackRF wrapper
- `examples/simple_client.py` - Test client

### External Dependencies

- `pyhackrf2` - HackRF control
- `websockets` - WebSocket server
- `numpy` - IQ sample processing
- `asyncio` - Async event loop (stdlib)

---

**Last Updated**: 2025-11-22
**Version**: 0.1.0 (design)
**Next**: Phase 1 implementation

---

> "Good architecture enables learning - you should understand each layer!" 🏗️
