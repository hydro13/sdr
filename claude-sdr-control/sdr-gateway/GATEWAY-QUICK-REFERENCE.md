# SDR Gateway - Quick Reference for Sessions

**Version**: v4.0.0 (Phase 4 Complete)
**Last Updated**: 2025-11-23
**For**: Claude Code sessions working with SDR Gateway

---

## 🚀 Gateway Basics

**WebSocket Connection:**
```python
ws://localhost:5053
```

**Connection Example:**
```python
import websockets
import json

async with websockets.connect("ws://localhost:5053", max_size=50*1024*1024) as ws:
    # Skip welcome message
    welcome = await ws.recv()

    # Send command
    command = {'action': 'some_action', 'param': 'value'}
    await ws.send(json.dumps(command))

    # Receive response
    response = await ws.recv()
    data = json.loads(response)
```

---

## 📡 Antenna Advisor API (NEW - 2025-11-23)

Gateway can now recommend and optimize antennas even though it can't see which antenna is connected!

### 1. Get Antenna List

**Get all available antennas in the database:**

```json
{
  "action": "get_antenna_list"
}
```

**Response:**
```json
{
  "type": "antenna_list",
  "antennas": [
    {
      "antenna_id": "hackrf-ant500",
      "name": "HackRF ANT500",
      "type": "telescopic",
      "frequency_range": [1e6, 6000e6],
      "owned": true,
      "user_rating": 4
    }
  ]
}
```

---

### 2. Get Antenna Recommendation (Single Frequency)

**Get best antenna for a specific frequency:**

```json
{
  "action": "get_antenna_recommendation",
  "frequency": 1090e6,
  "app_id": "adsb"
}
```

**Response:**
```json
{
  "type": "antenna_recommendation",
  "frequency": 1090000000,
  "recommendations": [
    {
      "antenna_id": "adsb-collinear",
      "name": "ADS-B Collinear",
      "score": 85,
      "reason": "Optimized for 1090 MHz",
      "owned": false
    },
    {
      "antenna_id": "hackrf-ant500",
      "name": "HackRF ANT500",
      "score": 70,
      "reason": "User owns this antenna (+20 bonus)",
      "owned": true
    }
  ]
}
```

---

### 3. Get Multi-App Recommendations

**Get antenna strategy for multiple apps running simultaneously:**

```json
{
  "action": "get_multi_app_recommendations",
  "frequency_requests": [
    {"app_id": "adsb", "frequency": 1090e6},
    {"app_id": "aprs-rx", "frequency": 144e6}
  ]
}
```

**Response:**
```json
{
  "type": "multi_app_recommendations",
  "strategy": "specialized",
  "reason": "Frequencies 946.0 MHz apart - wideband antenna would perform poorly",
  "recommendations": [
    {
      "app_id": "adsb",
      "frequency": 1090000000,
      "antenna": "adsb-collinear",
      "score": 85
    },
    {
      "app_id": "aprs-rx",
      "frequency": 144000000,
      "antenna": "diamond-x50",
      "score": 90
    }
  ]
}
```

---

### 4. Calculate Telescopic Antenna Length

**Get optimal telescopic antenna length for a frequency:**

```json
{
  "action": "calculate_telescopic_length",
  "frequency": 433e6
}
```

**Response:**
```json
{
  "type": "telescopic_length",
  "frequency": 433000000,
  "recommended_length_cm": 17.3,
  "wavelength_cm": 69.2,
  "calculation_type": "quarter_wave",
  "instruction": "Schuif de antenne uit tot ongeveer 17 cm lengte (middenlengte voor VHF)",
  "warning": "Antenna max length (13 cm) shorter than optimal (17 cm) - performance may be reduced"
}
```

---

### 5. Calculate Multi-App Telescopic Compromise (WITH CACHING!)

**Get compromise length for multiple apps on ONE telescopic antenna:**

```json
{
  "action": "calculate_multi_app_telescopic_compromise",
  "frequency_requests": [
    {"app_id": "adsb", "frequency": 1090e6},
    {"app_id": "aprs-rx", "frequency": 144e6}
  ],
  "hardware_serial": "hackrf-001",
  "location": "home",
  "use_cache": true
}
```

**Response (First Call - Cache MISS):**
```json
{
  "type": "multi_app_telescopic_compromise",
  "strategy": "compromise_with_warnings",
  "compromise_length_cm": 35.0,
  "instruction": "Schuif de antenne uit tot 35 cm (compromis voor beide apps)",
  "warnings": [
    "APRS RX (144 MHz): -32.7% performance (35 cm vs optimal 52 cm)",
    "ADS-B (1090 MHz): +407.2% too long (35 cm vs optimal 6.9 cm)"
  ],
  "cached": false,
  "cache_key": "hackrf-ant500|144000000,1090000000|hackrf-001|home"
}
```

**Response (Second Call - Cache HIT):**
```json
{
  "type": "multi_app_telescopic_compromise",
  "strategy": "compromise_with_warnings",
  "compromise_length_cm": 35.0,
  "instruction": "Schuif de antenne uit tot 35 cm (compromis voor beide apps)",
  "warnings": ["..."],
  "cached": true,
  "cache_key": "hackrf-ant500|144000000,1090000000|hackrf-001|home"
}
```

**Caching Features:**
- ✅ **Hardware-specific**: Different `hardware_serial` = different cache entry
- ✅ **Location-specific**: Different `location` = different cache entry (RF noise varies!)
- ✅ **Instant lookups**: < 1ms cached vs ~5ms calculated (5-10x speedup)
- ✅ **Cache bypass**: Set `use_cache: false` to force recalculation

**Cache Key Format:**
```
antenna_id|freq1,freq2,...|hardware_serial|location
```

**Example:**
```
hackrf-ant500|144000000,1090000000|hackrf-001|home
```

---

### 6. Update Antenna Inventory

**Update user's antenna ownership/rating/notes:**

```json
{
  "action": "update_antenna_inventory",
  "antenna_id": "hackrf-ant500",
  "updates": {
    "owned": true,
    "user_rating": 5,
    "notes": "Works great for ADS-B!"
  }
}
```

**Response:**
```json
{
  "type": "antenna_updated",
  "antenna_id": "hackrf-ant500",
  "success": true
}
```

---

## 🎯 Compromise Strategies Explained

When multiple apps need different antenna lengths, gateway calculates one of three strategies:

### Strategy 1: `compromise`
✅ **Good compromise** - Both apps work reasonably well

**Example:**
- App 1: 433 MHz (optimal 17 cm)
- App 2: 144 MHz (optimal 52 cm)
- **Compromise**: 35 cm (both apps work, slight degradation)

### Strategy 2: `compromise_with_warnings`
⚠️ **Works but degraded** - Significant performance loss for one or both apps

**Example:**
- App 1: 1090 MHz (optimal 6.9 cm)
- App 2: 144 MHz (optimal 52 cm)
- **Compromise**: 35 cm (APRS -33% performance, ADS-B +407% too long!)

### Strategy 3: `separate_antennas`
❌ **Not possible** - Use 2 separate antennas

**Example:**
- App 1: 1090 MHz (optimal 6.9 cm)
- App 2: 27 MHz (optimal 278 cm)
- **Recommendation**: Use specialized antenna for each (too far apart!)

---

## 📊 Scoring System

Antenna recommendations use a 0-100 point scoring system:

**Base Score (0-100):**
- ✅ Frequency coverage: How well antenna covers target frequency
- ✅ Antenna type match: +15 points if type matches app needs
- ✅ Gain: +10 points for high-gain antennas
- ✅ Ownership bonus: +20 points if user owns the antenna

**Example Scores:**
- 85-100: Excellent choice
- 70-84: Good choice
- 50-69: Acceptable
- Below 50: Not recommended

---

## 🧪 Testing Examples

### Test Antenna Recommendations
```bash
python test_antenna_advisor.py
```

### Test Telescopic Length Calculator
```bash
python test_telescopic_length.py
```

### Test Multi-App Compromise
```bash
python test_multi_app_compromise.py
```

### Test Configuration Caching
```bash
python test_antenna_caching.py
```

---

## 🔧 Physics Background

**Quarter-Wave Monopole (λ/4):**
```
λ = c / f
optimal_length = λ / 4

Where:
  c = 299,792,458 m/s (speed of light)
  f = frequency in Hz
  λ = wavelength in meters
```

**Example Calculations:**
- 1090 MHz (ADS-B): λ/4 = 6.9 cm ✅ Perfect resonance
- 433 MHz (ISM): λ/4 = 17.3 cm ✅ Mid-length VHF
- 144 MHz (APRS): λ/4 = 52.0 cm ✅ Full-length VHF

---

## 💡 Use Cases

### Use Case 1: Single App Antenna Recommendation
```python
# User wants to run ADS-B, what antenna should they use?
command = {
    'action': 'get_antenna_recommendation',
    'frequency': 1090e6,
    'app_id': 'adsb'
}
# → Gateway recommends ADS-B Collinear (85/100)
```

### Use Case 2: Telescopic Antenna Setup
```python
# User has telescopic antenna, what length for 433 MHz?
command = {
    'action': 'calculate_telescopic_length',
    'frequency': 433e6
}
# → Gateway: "Schuif de antenne uit tot ongeveer 17 cm"
```

### Use Case 3: Multi-App Compromise (WITH CACHING!)
```python
# User wants ADS-B + APRS on ONE antenna
command = {
    'action': 'calculate_multi_app_telescopic_compromise',
    'frequency_requests': [
        {'app_id': 'adsb', 'frequency': 1090e6},
        {'app_id': 'aprs-rx', 'frequency': 144e6}
    ],
    'hardware_serial': 'hackrf-001',  # Hardware-specific
    'location': 'home'  # Location-specific (RF noise varies!)
}
# First call: Calculates compromise (5ms)
# Second call: Cache HIT (< 1ms, instant!)
# → Gateway: "Schuif de antenne uit tot 35 cm (compromis)"
```

### Use Case 4: Different Hardware = Different Cache
```python
# Same apps, different HackRF device
command = {
    'action': 'calculate_multi_app_telescopic_compromise',
    'frequency_requests': [
        {'app_id': 'adsb', 'frequency': 1090e6},
        {'app_id': 'aprs-rx', 'frequency': 144e6}
    ],
    'hardware_serial': 'hackrf-002',  # DIFFERENT HARDWARE!
    'location': 'home'
}
# → Cache MISS (new hardware = new cache entry)
# → Calculates optimal length for THIS specific HackRF
```

### Use Case 5: Different Location = Different Cache
```python
# Same hardware, different RF environment
command = {
    'action': 'calculate_multi_app_telescopic_compromise',
    'frequency_requests': [
        {'app_id': 'adsb', 'frequency': 1090e6},
        {'app_id': 'aprs-rx', 'frequency': 144e6}
    ],
    'hardware_serial': 'hackrf-001',
    'location': 'office'  # DIFFERENT LOCATION!
}
# → Cache MISS (different RF noise/environment)
# → Calculates optimal length for THIS location
```

---

## 🗄️ Database Tables

**Antennas stored in:**
```
SharedData table (key: 'antennas')
```

**Future persistence:**
- Cached configurations (coming soon)
- Tuning session history (auto-tune wizard - experimental)

---

## 🎁 Benefits

1. **Gateway knows which antenna to use** - Even though it can't SEE the antenna!
2. **Physics-based calculations** - Quarter-wave monopole theory (accurate!)
3. **Dutch instructions** - "Schuif de antenne uit tot X cm"
4. **Multi-app intelligence** - Compromise calculator for one antenna, multiple apps
5. **Hardware-aware caching** - Each HackRF can have different optimal configs
6. **Location-aware caching** - Home vs office RF environments cached separately
7. **Instant lookups** - Static app combinations cached for 5-10x speedup

---

## 📝 Notes for Sessions

- **Antenna Advisor = PRODUCTION READY** (tested on Windows 11)
- **Configuration caching = OPERATIONAL** (in-memory, DB persistence coming soon)
- **Auto-Tune Wizard = EXPERIMENTAL** (core logic complete, API integration pending)
- **All tests passing** (6 test scripts, all green!)
- **Windows 11 compatible** (Unicode emoji support fixed)

---

## 🔗 Documentation References

- [ANTENNA-ADVISOR-API.md](ANTENNA-ADVISOR-API.md) - Complete API documentation with examples
- [ANTENNA-ADVISOR-COMPLETE-SUMMARY.md](ANTENNA-ADVISOR-COMPLETE-SUMMARY.md) - Full implementation details
- [SESSION-REPORT-ANTENNA-ADVISOR-2025-11-23.md](SESSION-REPORT-ANTENNA-ADVISOR-2025-11-23.md) - Session report

---

**Questions? Check the full API documentation or read the session report!**
