# Antenna Advisor API - Streaming-v2 TANK Edition

**Purpose**: Intelligent antenna recommendation system for SDR Gateway
**Created**: 2025-11-23
**Status**: PRODUCTION (Tested and verified)

---

## Overview

The Antenna Advisor provides intelligent antenna recommendations based on:
- **Frequency range coverage** - Which antennas work for your frequency?
- **App requirements** - Omnidirectional vs directional, gain requirements
- **User inventory** - Prioritizes antennas you actually own (+20 bonus points)
- **Multi-app optimization** - Wideband vs specialized antenna strategy
- **User ratings** - Your 5-star ratings influence recommendations (+1-5 bonus points)

**Key Feature**: Gateway knows which antenna to recommend even though it CANNOT detect what's physically connected!

---

## Architecture

```
Website (port 5051) → WebSocket → Gateway (port 5053) → Antenna Advisor
                                         ↓
                                  Antenna Database (SharedData table)
                                         ↓
                                  Recommendations (scored 0-100)
```

**Components**:
1. **antenna_advisor.py** - Core recommendation logic
2. **gateway_service.py** - WebSocket API endpoints
3. **database/models.py** - SharedData table (antenna storage)
4. **test_antenna_advisor.py** - Integration tests

---

## Default Antenna Database

The system ships with 4 default antennas:

| Antenna | Freq Range | Gain | Type | User Owned |
|---------|-----------|------|------|-----------|
| HackRF ANT500 (Stock) | 75-1000 MHz | 0 dBi | Telescopic | ✅ True |
| Discone 25-1300 MHz | 25-1300 MHz | 2.0 dBi | Discone | ❌ False |
| ADS-B Collinear 1090 MHz | 1080-1100 MHz | 5.5 dBi | Omnidirectional | ❌ False |
| Diamond X50 VHF/UHF | 144-440 MHz | 6.0 dBi | Omnidirectional | ❌ False |

Users can:
- ✅ Mark antennas as owned/not owned
- ✅ Rate antennas (1-5 stars)
- ✅ Add personal notes
- 🔜 Add custom antennas (future feature)

---

## WebSocket API Commands

### 1. Get Antenna List

**Request**:
```json
{
  "action": "get_antenna_list"
}
```

**Response**:
```json
{
  "type": "antenna_list",
  "antennas": [
    {
      "antenna_id": "hackrf-ant500",
      "name": "HackRF ANT500 (Stock)",
      "manufacturer": "Great Scott Gadgets",
      "model": "ANT500",
      "freq_min": 75,
      "freq_max": 1000,
      "gain_dbi": 0,
      "antenna_type": "telescopic",
      "polarization": "vertical",
      "connector_type": "SMA",
      "user_owned": true,
      "user_rating": null,
      "user_notes": null
    },
    ...
  ],
  "count": 4,
  "client_id": "abc123"
}
```

---

### 2. Get Antenna Recommendation (Single Frequency)

**Request**:
```json
{
  "action": "get_antenna_recommendation",
  "frequency": 1090e6,  // Hz (1090 MHz for ADS-B)
  "app_id": "adsb",  // Which app is requesting
  "app_requirements": {  // Optional app-specific needs
    "antenna_type": "omnidirectional",  // or "directional"
    "gain_min": 3.0,  // Minimum gain in dBi
    "polarization": "vertical"  // or "horizontal", "circular"
  }
}
```

**Response**:
```json
{
  "type": "antenna_recommendation",
  "recommendations": [
    {
      "antenna_id": "adsb-1090",
      "name": "ADS-B Collinear 1090 MHz",
      "manufacturer": "FlightAware",
      "model": "ProStick Plus",
      "freq_min": 1080,
      "freq_max": 1100,
      "gain_dbi": 5.5,
      "antenna_type": "omnidirectional",
      "polarization": "vertical",
      "connector_type": "SMA",
      "user_owned": false,
      "user_rating": null,
      "score": 85.0,  // 0-100 (higher = better match)
      "reasons": [
        "Optimal frequency range (center: 1090 MHz)",
        "Perfect type match: omnidirectional",
        "Sufficient gain: 5.5 dBi"
      ],
      "warnings": []  // Potential issues (e.g., "Below optimal range by 50 MHz")
    },
    ...  // More recommendations sorted by score
  ],
  "count": 2,
  "query": {
    "frequency_mhz": 1090.0,
    "app_id": "adsb"
  },
  "client_id": "abc123"
}
```

**Scoring System** (max 100 points):
- **Frequency coverage**: 50-60 points (centered in range gets +10 bonus)
- **User ownership**: +20 points (you own this antenna)
- **Type matching**: +15 points (omnidirectional vs directional)
- **Gain requirement**: +10 points (meets minimum gain)
- **Multi-app bonus**: +5 points (can serve multiple active apps)
- **User rating**: +1-5 points (your 5-star rating)

---

### 3. Get Multi-App Recommendations

**Request**:
```json
{
  "action": "get_multi_app_recommendations",
  "frequency_requests": [
    {"app_id": "adsb", "frequency": 1090e6},
    {"app_id": "aprs-rx", "frequency": 144e6}
  ]
}
```

**Response**:
```json
{
  "type": "multi_app_antenna_recommendations",
  "strategy": "specialized",  // or "wideband"
  "reasoning": "Wide frequency span (946.0 MHz) requires multiple specialized antennas",
  "recommendations": [
    {
      "app_id": "adsb",
      "frequency_mhz": 1090.0,
      "antenna": "ADS-B Collinear 1090 MHz",
      "score": 85.0,
      "shared": false  // Not shared with other apps
    },
    {
      "app_id": "aprs-rx",
      "frequency_mhz": 144.0,
      "antenna": "HackRF ANT500 (Stock)",
      "score": 70.0,
      "shared": false
    }
  ],
  "client_id": "abc123"
}
```

**Strategy Decision**:
- **Wideband**: Frequency span < 100 MHz AND wideband antenna available → Single antenna for all apps
- **Specialized**: Wide span (>100 MHz) OR no wideband option → Dedicated antenna per app
- **Hybrid**: Future feature (some wideband, some specialized)

---

### 4. Update User Inventory

**Request**:
```json
{
  "action": "update_antenna_inventory",
  "antenna_id": "discone-25-1300",
  "owned": true,  // Mark as owned
  "rating": 5,  // 1-5 stars (optional)
  "notes": "Excellent wideband antenna, great for scanning"  // Optional
}
```

**Response**:
```json
{
  "type": "antenna_inventory_updated",
  "antenna_id": "discone-25-1300",
  "owned": true,
  "rating": 5,
  "notes": "Excellent wideband antenna, great for scanning",
  "message": "Antenna inventory updated: discone-25-1300",
  "client_id": "abc123"
}
```

---

## Recommendation Examples

### Example 1: ADS-B (1090 MHz)

**Query**: `frequency: 1090e6, app_id: 'adsb'`

**Top Recommendation**:
- **Antenna**: ADS-B Collinear 1090 MHz
- **Score**: 85/100
- **Reasons**:
  - Optimal frequency range (center: 1090 MHz) → +60 points
  - Perfect type match (omnidirectional) → +15 points
  - Sufficient gain (5.5 dBi) → +10 points

**Why not stock antenna?**
- **HackRF ANT500**: Score 60/100
- Covers 1090 MHz but not centered → Only +50 points
- User owns it → +20 points
- Total: 70/100 (still good option!)

---

### Example 2: APRS (144 MHz)

**Query**: `frequency: 144e6, app_id: 'aprs-rx'`

**Top Recommendation**:
- **Antenna**: HackRF ANT500 (Stock)
- **Score**: 70/100
- **Reasons**:
  - Within frequency range (75-1000 MHz) → +50 points
  - You own this antenna → +20 points

**Why not specialized VHF antenna?**
- **Diamond X50 VHF/UHF**: Score 65/100
- Better frequency match → +50 points
- Perfect type match → +15 points
- But user doesn't own it → +0 points
- Total: 65/100 (great if you buy it!)

---

### Example 3: Multi-App (ADS-B + APRS)

**Query**: `[(adsb, 1090e6), (aprs-rx, 144e6)]`

**Strategy**: Specialized (frequency span: 946 MHz)

**Recommendations**:
- **ADS-B**: ADS-B Collinear 1090 MHz (specialized)
- **APRS**: HackRF ANT500 Stock (covers range)

**Why specialized?**
- No single antenna covers both 144 MHz AND 1090 MHz optimally
- Discone covers both but with reduced performance at edges
- Specialized antennas provide better SNR and range

---

## User Interface Integration (Website)

### Dashboard Antenna Section

**Location**: Settings panel or new "Antenna" tab

**UI Components**:

```
┌─────────────────────────────────────────────────┐
│ Antenna Recommendations                         │
├─────────────────────────────────────────────────┤
│ Current App: ADS-B (1090 MHz)                   │
│                                                 │
│ Recommended Antennas:                           │
│ ┌───────────────────────────────────────────┐  │
│ │ #1: ADS-B Collinear 1090 MHz              │  │
│ │     Score: 85/100                         │  │
│ │     ✓ Optimal frequency                   │  │
│ │     ✓ Omnidirectional                     │  │
│ │     ⚠ You don't own this antenna          │  │
│ │     [Mark as Owned] [⭐⭐⭐⭐⭐]           │  │
│ └───────────────────────────────────────────┘  │
│ ┌───────────────────────────────────────────┐  │
│ │ #2: HackRF ANT500 (Stock)                 │  │
│ │     Score: 70/100                         │  │
│ │     ✓ You own this antenna (+20 pts)      │  │
│ │     ✓ Covers 1090 MHz                     │  │
│ │     [★★★☆☆] Rate it                       │  │
│ └───────────────────────────────────────────┘  │
│                                                 │
│ [View All Antennas] [Multi-App Optimizer]      │
└─────────────────────────────────────────────────┘
```

---

### Multi-App Optimizer

**Location**: New modal/panel

```
┌─────────────────────────────────────────────────┐
│ Multi-App Antenna Optimizer                     │
├─────────────────────────────────────────────────┤
│ Active Apps:                                    │
│   [✓] ADS-B (1090 MHz)                         │
│   [✓] APRS-RX (144 MHz)                        │
│   [ ] RDS (95.5 MHz)                           │
│                                                 │
│ Recommended Strategy: SPECIALIZED              │
│                                                 │
│ Reasoning: Wide frequency span (946 MHz)       │
│ requires multiple specialized antennas for     │
│ optimal performance.                           │
│                                                 │
│ Setup:                                         │
│   • ADS-B Collinear → Port 1 (1090 MHz)       │
│   • HackRF ANT500 → Port 2 (144 MHz)          │
│                                                 │
│ Alternative (Wideband):                        │
│   • Discone 25-1300 MHz → Single antenna      │
│     ⚠ Reduced performance at edges             │
│     ⚠ Requires antenna switch                  │
│                                                 │
│ [Apply Strategy] [Cancel]                      │
└─────────────────────────────────────────────────┘
```

---

## 6. Calculate Multi-App Telescopic Compromise

**Endpoint**: `calculate_multi_app_telescopic_compromise`

**Purpose**: Calculate optimal compromise antenna length when multiple apps need different frequencies simultaneously using a single telescopic antenna.

**Request Format**:
```json
{
  "action": "calculate_multi_app_telescopic_compromise",
  "frequency_requests": [
    {"app_id": "adsb", "frequency": 1090e6},
    {"app_id": "aprs-rx", "frequency": 144e6}
  ],
  "antenna_id": "hackrf-ant500"  // Optional, defaults to HackRF ANT500
}
```

**Response Format**:
```json
{
  "type": "multi_app_telescopic_compromise",
  "strategy": "compromise" | "compromise_with_warnings" | "separate_antennas",
  "apps": [
    {
      "app_id": "adsb",
      "frequency_mhz": 1090.0,
      "optimal_length_cm": 6.9,
      "wavelength_cm": 27.5,
      "quarter_wave_cm": 6.9
    },
    {
      "app_id": "aprs-rx",
      "frequency_mhz": 144.0,
      "optimal_length_cm": 13.0,
      "wavelength_cm": 208.2,
      "quarter_wave_cm": 52.0
    }
  ],
  "compromise_length_cm": 9.9,  // Only if strategy != 'separate_antennas'
  "instruction": "Compromis lengte: stel antenne in op 10 cm",
  "note": "Deze lengte werkt redelijk voor beide apps (spreiding: 6 cm)",
  "reasoning": "Frequenties dicht genoeg bij elkaar (6 cm spreiding) voor werkbaar compromis.",
  "trade_offs": [
    "adsb: 3 cm van optimaal (acceptabel)",
    "aprs-rx: 3 cm van optimaal (acceptabel)",
    "Beide apps werken goed genoeg voor normale ontvangst"
  ],
  "warnings": [],  // Optional, only if significant compromises
  "client_id": "8667b57a"
}
```

**Strategies**:
- **compromise**: Workable compromise with acceptable performance for all apps
- **compromise_with_warnings**: Compromise possible but with performance degradation
- **separate_antennas**: Frequencies too far apart, recommend multiple antennas

**Example Usage**: See [test_multi_app_compromise.py](../test_multi_app_compromise.py)

**Test Results** (2025-11-23):
- ✅ Close frequencies (ISM bands) → compromise strategy
- ✅ Moderate gap (ADS-B + APRS) → compromise strategy
- ✅ Far apart (ADS-B + HF) → compromise strategy (limited by antenna max length)

---

## Database Schema (SharedData)

**Table**: `shared_data`

**Antenna Records**:
```sql
-- Example antenna record
INSERT INTO shared_data (data_type, name, value, app_id) VALUES (
  'antenna',
  'HackRF ANT500 (Stock)',
  '{
    "antenna_id": "hackrf-ant500",
    "name": "HackRF ANT500 (Stock)",
    "manufacturer": "Great Scott Gadgets",
    "model": "ANT500",
    "freq_min": 75,
    "freq_max": 1000,
    "vswr_bandwidth": 925,
    "gain_dbi": 0,
    "antenna_type": "telescopic",
    "polarization": "vertical",
    "connector_type": "SMA",
    "length_cm": 13,
    "user_owned": true,
    "user_rating": null,
    "user_notes": null
  }',
  NULL  -- NULL = shared across all apps
);
```

---

## Testing

**Test Script**: `test_antenna_advisor.py`

**Tests**:
1. ✅ Get antenna list (4 antennas)
2. ✅ Single-frequency recommendation (ADS-B @ 1090 MHz)
3. ✅ Single-frequency recommendation (APRS @ 144 MHz)
4. ✅ Multi-app optimization (specialized strategy)
5. ✅ Update user inventory (mark as owned)
6. ✅ Verify ownership bonus (+20 points)

**Run Test**:
```bash
# Start gateway
python sdr-gateway/src/gateway_service.py

# Run test (in separate terminal)
python test_antenna_advisor.py
```

**Expected Output**:
```
[SUCCESS] ANTENNA ADVISOR TEST PASSED!

Key achievements:
  - Antenna database accessible (4 default antennas)
  - Single-frequency recommendations working
  - Multi-app optimization suggesting specialized strategy
  - User inventory tracking (+20 point bonus for owned antennas)
  - Antenna advisor is INTELLIGENT and USER-AWARE!
```

---

## Future Enhancements

### Phase 2: Database Persistence
- ✅ Use SharedData table for antenna storage
- ✅ User inventory persistence across sessions
- ✅ User ratings and notes storage

### Phase 3: Advanced Features
- 🔜 Add custom antenna (user-defined specs)
- 🔜 Antenna performance tracking (signal quality over time)
- 🔜 Antenna wear detection (recommend replacement after X hours)
- 🔜 Multi-device support (HackRF + RTL-SDR + LimeSDR)

### Phase 4: AI Integration
- 🔜 Learn from user preferences (machine learning)
- 🔜 Auto-detect antenna changes (signal quality analysis)
- 🔜 Predict optimal antenna per location (geographic data)

---

## Error Handling

**Common Errors**:

| Error Code | Message | Solution |
|-----------|---------|----------|
| MISSING_FREQUENCY | frequency parameter required | Provide `frequency` field |
| MISSING_ANTENNA_ID | antenna_id parameter required | Provide `antenna_id` for inventory update |
| MISSING_REQUESTS | frequency_requests parameter required | Provide list of (app_id, frequency) tuples |

**Example Error Response**:
```json
{
  "type": "error",
  "error_code": "MISSING_FREQUENCY",
  "message": "frequency parameter required",
  "timestamp": "2025-11-23T15:59:32.123Z"
}
```

---

## Credits

**Developed**: 2025-11-23 (Streaming-v2 TANK Edition)
**Author**: Claude Code (with Robin)
**Tested**: test_antenna_advisor.py (6/6 tests passed)
**Status**: PRODUCTION READY

**Related Features**:
- Conflict Detector (handles incompatible frequency requests)
- TX Safety Manager (triple-lock hardware protection)
- Wideband Capture (serves multiple apps from single capture)

---

**Questions?** See `antenna_advisor.py` source code or ask in session documentation.
