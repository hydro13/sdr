# Gateway Config Inventory (Pre-Migration)

**Date**: 2025-11-24
**Purpose**: Pre-Flight Check (Protocol 9) - Document existing Gateway architecture before database migration
**Session**: Database Migration - Protocol 8 Compliance

---

## Executive Summary

**Gateway currently uses**: ❌ **In-memory config only** (NO database persistence)
**Migration needed**: ✅ **Complete migration** from in-memory → database-first
**Reference implementation**: ✅ **Looking Glass pattern exists** (app_id='looking-glass')
**Risk level**: 🔴 **HIGH** - Server restart = complete config loss

---

## 1. In-Memory Variables Found

### Location: `sdr_web_server.py` (lines 168-176)

```python
# SDR Gateway state (Phase 5B)
gateway_process: Optional[subprocess.Popen] = None  # Gateway service subprocess
gateway_started_at: Optional[datetime] = None  # Gateway start time
gateway_config: Dict = {  # Gateway configuration
    'port': 5053,
    'hackrf_sample_rate': 20000000,
    'time_slice_seconds': 1.0,
    'enabled_apps': ['adsb', 'aprs-rx']  # Apps allowed to use gateway
}
```

### Analysis

**Must migrate to database**:
- ✅ `gateway_config['port']` → AppSetting (key='port', value=5053)
- ✅ `gateway_config['hackrf_sample_rate']` → AppSetting (key='hackrf_sample_rate', value=20000000)
- ✅ `gateway_config['time_slice_seconds']` → AppSetting (key='time_slice_seconds', value=1.0)
- ✅ `gateway_config['enabled_apps']` → AppSetting (key='enabled_apps', value=["adsb", "aprs-rx"])

**Keep as in-memory (transient runtime state)**:
- ✅ `gateway_process` - Process handle (cannot be serialized)
- ✅ `gateway_started_at` - Runtime timestamp (reset on restart is OK)

---

## 2. File-Based Config Found

**Result**: ✅ **NONE** - No JSON/YAML config files found

```bash
$ find dev/SDR/claude-sdr-control -name "*gateway*.json"
# (no output - no JSON config files exist)
```

---

## 3. Existing Database Usage

### Database Tables Available

**Core Models** (`src/claude_sdr/database/models.py`):
- `Setting` - Global user preferences (theme, layout) - NOT app-specific
- `ActivityLog` - Activity tracking
- `BackupConfig` - Backup configuration
- `SharedData` - Cross-app shared data

**App Models** (`src/claude_sdr/database/app_models.py`):
- ✅ **`AppSetting`** - **THIS IS WHAT WE NEED!**
  - Structure: `app_id`, `user_id`, `key`, `value` (JSON-encoded), `updated_at`
  - Index: `idx_app_settings_lookup` on (app_id, user_id, key)
  - Example usage: Looking Glass uses this (app_id='looking-glass')

- `AppDataRecord` - Generic app data (JSON-based records)
- `AppFile` - Binary file storage
- `UserNote` - User notes
- `ADSBAircraft` - ADS-B specific (example dedicated table)
- `ADSBTrack` - ADS-B tracks

### Current Gateway Database Usage

**Result**: ❌ **Gateway does NOT use database for config**

**Evidence**:
1. No `AppSetting` queries with `app_id='gateway'` found in code
2. GET endpoint reads from `global gateway_config` dict (line 3146)
3. POST endpoint updates `global gateway_config` dict (lines 3176-3192)
4. No database persistence in either endpoint

**What Gateway DOES log to database**:
- ✅ Activity logging: `log_activity(action="sdr_gateway_started_by_user", ...)` (line 2803)
- ✅ Activity logging: `log_activity(action="sdr_gateway_config_updated", ...)` (line 3197)

**Conclusion**: Gateway logs EVENTS to database, but NOT config persistence!

---

## 4. Existing API Endpoints

### GET /api/v1/gateway/config (lines 3132-3151)

**Current implementation**:
```python
@app.get("/api/v1/gateway/config")
async def get_gateway_config():
    global gateway_config
    return {
        'status': 'ok',
        'config': gateway_config  # ❌ In-memory only!
    }
```

**Problem**: Returns hardcoded defaults on server restart

**After migration**: Load from database using AppSetting

---

### POST /api/v1/gateway/config (lines 3154-3218)

**Current implementation**:
```python
@app.post("/api/v1/gateway/config")
async def update_gateway_config(data: dict, db: Session = Depends(get_db)):
    global gateway_config

    if 'hackrf_sample_rate' in data:
        gateway_config['hackrf_sample_rate'] = data['hackrf_sample_rate']  # ❌ In-memory only!

    if 'time_slice_seconds' in data:
        gateway_config['time_slice_seconds'] = data['time_slice_seconds']  # ❌ In-memory only!

    if 'enabled_apps' in data:
        gateway_config['enabled_apps'] = data['enabled_apps']  # ❌ In-memory only!

    # Logs activity but NOT config!
    log_activity(action="sdr_gateway_config_updated", details=json.dumps({'changes': data}), db=db)

    return {'status': 'ok', 'config': gateway_config}
```

**Problem**: Changes lost on server restart

**After migration**: Save to database using AppSetting

---

### POST /api/v1/gateway/start (lines 2714-2813)

**Current implementation**:
```python
@app.post("/api/v1/gateway/start")
async def start_gateway(db: Session = Depends(get_db)):
    # Starts gateway_service.py subprocess
    # Uses gateway_config for logging:
    log_activity(
        action="sdr_gateway_started_by_user",
        details=json.dumps({'pid': gateway_process.pid, 'port': gateway_config['port']}),
        db=db
    )
```

**Problem**: Reads port from in-memory config

**After migration**: Load config from database before starting gateway

---

### MISSING ENDPOINT: /api/v1/app/gateway/settings/init

**Not found in code** - Must be created!

**Reference**: Looking Glass has `/api/v1/app/looking-glass/settings/init` (lines 2467-2503)

**Purpose**: Seed default Gateway settings to database on first run

---

## 5. Reference Implementation: Looking Glass

### Pattern Found (lines 2379-2503)

**1. GET /api/v1/app/looking-glass/settings**:
```python
settings = db.query(AppSetting).filter(
    AppSetting.app_id == 'looking-glass',
    AppSetting.user_id == 'default'
).all()

result = {}
for setting in settings:
    result[setting.key] = json.loads(setting.value)
return result
```

**2. POST /api/v1/app/looking-glass/settings**:
```python
for key, value in data.items():
    setting = db.query(AppSetting).filter(
        AppSetting.app_id == 'looking-glass',
        AppSetting.user_id == 'default',
        AppSetting.key == key
    ).first()

    if setting:
        setting.value = json.dumps(value)
        setting.updated_at = datetime.utcnow()
    else:
        setting = AppSetting(
            app_id='looking-glass',
            user_id='default',
            key=key,
            value=json.dumps(value)
        )
        db.add(setting)

db.commit()
```

**3. POST /api/v1/app/looking-glass/settings/init**:
```python
defaults = {
    "sample_rate": 20000000,
    "db_range_min": -120,
    "db_range_max": 0,
    "color_palette": "blue-red",
    "frequency": 100000000
}

for key, value in defaults.items():
    existing = db.query(AppSetting).filter(
        AppSetting.app_id == 'looking-glass',
        AppSetting.user_id == 'default',
        AppSetting.key == key
    ).first()

    if not existing:
        setting = AppSetting(
            app_id='looking-glass',
            user_id='default',
            key=key,
            value=json.dumps(value)
        )
        db.add(setting)

db.commit()
```

**✅ This pattern works! Copy for Gateway with `app_id='gateway'`**

---

## 6. Gateway Internal State (sdr-gateway/src/)

### Modules Analyzed

**10 modules** (5,547 lines total):
1. `antenna_advisor.py` (42,877 bytes) - Antenna recommendations with caching
2. `client_manager.py` (10,013 bytes) - Client session management
3. `conflict_detector.py` (8,869 bytes) - Frequency conflict detection
4. `database_logger.py` (12,986 bytes) - Database logging
5. `frequency_scheduler.py` (18,674 bytes) - Frequency scheduling/routing
6. `gateway_service.py` (48,468 bytes) - Main gateway service (WebSocket server)
7. `hackrf_backend.py` (13,763 bytes) - HackRF hardware control
8. `spectrum_analyzer.py` (15,129 bytes) - Spectrum analysis
9. `tx_safety_manager.py` (17,102 bytes) - TX safety (triple-lock)
10. `wideband_capture.py` (15,202 bytes) - Wideband capture

### Internal State Analysis

**Question from prompt**: Does internal state need persistence?

**Answer**: 🚨 **ASK ROBIN** - This is an architectural decision!

**Examples of internal state**:
- `client_manager.py`: Active client sessions
  - **Question**: Should active clients survive gateway restart?
  - **Likely**: NO (clients reconnect on restart)

- `frequency_scheduler.py`: Routing state
  - **Question**: Should routing history persist?
  - **Likely**: NO (routing is dynamic)

- `tx_safety_manager.py`: Triple-lock state
  - **Question**: Should triple-lock survive restart?
  - **Security vs Usability tradeoff**: STOP and ask Robin!

- `antenna_advisor.py`: Recommendation cache
  - **Question**: Should cache persist?
  - **Likely**: NO (cache rebuilds quickly)

**Recommendation**: Focus on CONFIG persistence first (port, sample_rate, time_slice, enabled_apps). Internal state can be Phase 2.

---

## 7. Settings UI (unified-dashboard.html)

### Gateway Configuration Section (lines 427-463)

**Elements found** (need verification of exact line numbers):
- Sample Rate selector (dropdown or input)
- Time Slice selector (dropdown or input)
- Enabled Apps checkboxes (multi-select)

**Current state**: 🚨 **UNKNOWN** - Need to check:
- [ ] Do inputs have `id` attributes?
- [ ] Are event handlers wired in `unified-dashboard.js`?
- [ ] Does Settings modal load current values on open?
- [ ] Do changes save to backend API?

**After migration**: Wire up to database endpoints (loadGatewaySettings, saveGatewaySetting)

---

## 8. Migration Scope Summary

### What Must Be Migrated

**Backend (sdr_web_server.py)**:
1. ✅ Create `/api/v1/app/gateway/settings/init` (seed defaults)
2. ✅ Create `/api/v1/app/gateway/settings` GET (load from AppSetting)
3. ✅ Create `/api/v1/app/gateway/settings` POST (save to AppSetting)
4. ✅ Update `start_gateway()` - Load config from DB before starting
5. ✅ Update `get_gateway_status()` - Read config from DB (if used)
6. ❌ Remove `gateway_config` global dict (AFTER testing!)
7. ❌ Deprecate old `/api/v1/gateway/config` endpoints (or redirect to new endpoints)

**Frontend (unified-dashboard.js)**:
1. ✅ Add `loadGatewaySettings()` function
2. ✅ Add `saveGatewaySetting(key, value)` function
3. ✅ Add event handlers for sample rate, time slice, enabled apps
4. ✅ Call `loadGatewaySettings()` on page load
5. ✅ Test Settings modal load/save workflow

**Database**:
1. ✅ Use existing `AppSetting` table (NO new tables needed)
2. ✅ Settings structure:
   - `app_id` = 'gateway'
   - `user_id` = 'default'
   - `key` = 'port' | 'hackrf_sample_rate' | 'time_slice_seconds' | 'enabled_apps'
   - `value` = JSON-encoded values

**Defaults to seed**:
```json
{
  "port": 5053,
  "hackrf_sample_rate": 20000000,
  "time_slice_seconds": 1.0,
  "enabled_apps": ["adsb", "aprs-rx"]
}
```

### What NOT to Migrate (Out of Scope)

- ❌ Gateway internal state (client_manager, frequency_scheduler) - Phase 2 decision
- ❌ TX safety triple-lock state - Ask Robin first
- ❌ Antenna advisor cache - Not critical (rebuilds quickly)
- ❌ Request statistics - Transient runtime data
- ❌ Rate limiting - In-memory is fine
- ❌ Response caching - In-memory is fine

---

## 9. Risk Assessment

### Current Reality (Before Migration)

```
User configures Gateway: Sample rate 10 MHz, time slice 0.5s, 5 apps
User spends 15 minutes testing configuration
Server crashes (power outage, Windows update, etc.)
Result: ALL CONFIG LOST → Hardcoded defaults restored
Impact: User frustration, config loss, unreliable system
```

### After Migration

```
User configures Gateway
Settings saved to AppSetting database
Server crashes
Server restarts → Config auto-loaded from database
Result: ZERO CONFIG LOSS → Everything works immediately
Impact: Reliable, production-ready system
```

### Migration Risks

**Risk 1**: Breaking existing Gateway functionality
- **Mitigation**: Test thoroughly BEFORE removing `gateway_config` global

**Risk 2**: Settings UI not wired correctly
- **Mitigation**: Test all 9 scenarios from prompt

**Risk 3**: Database connection failures
- **Mitigation**: Add error handling, fallback to defaults

**Risk 4**: Concurrent sessions modifying code
- **Mitigation**: Protocol 9 Pre-Flight Check prevents duplicate work

---

## 10. Next Steps (Recommended)

### Phase 1: Backend Endpoints (~60-90 min)
1. Create init endpoint (seed defaults)
2. Create GET endpoint (load from AppSetting)
3. Create POST endpoint (save to AppSetting)
4. Update `start_gateway()` to load config from DB
5. Test with curl/Postman

### Phase 2: Frontend Integration (~45-60 min)
1. Analyze Settings UI (what exists?)
2. Add `loadGatewaySettings()` function
3. Add `saveGatewaySetting()` function
4. Wire up event handlers
5. Test in browser

### Phase 3: Migration (~30 min)
1. Verify database integration works
2. Remove `gateway_config` global
3. Replace reads with DB queries
4. Test Gateway start/stop

### Phase 4: Testing (~45 min)
1. Run all 9 test scenarios from prompt
2. Fix any issues
3. Document results

### Phase 5: Commit (~10 min)
1. Summarize changes
2. Ask Robin for permission
3. Commit with detailed message
4. Update TODO.md

**Total estimated time**: 3-5 hours

---

## 11. Blockers / Questions for Robin

**None at this time** - Architecture is clear:

- ✅ Use AppSetting table (exists, proven pattern)
- ✅ Follow Looking Glass reference implementation
- ✅ No dedicated Gateway tables needed (config is simple key-value)
- ✅ Internal state persistence = Phase 2 (not blocking)

**Ready to proceed with implementation!**

---

## 12. Pre-Flight Check Conclusion

### Findings

1. ✅ Gateway uses **in-memory config only** (no database)
2. ✅ AppSetting table **exists and works** (Looking Glass uses it)
3. ✅ Reference implementation **available** (copy pattern)
4. ✅ No JSON config files (simpler migration)
5. ✅ No existing partial migration (clean slate)
6. ✅ Scope is clear (4 settings to migrate)

### Recommendations

1. ✅ Use AppSetting table (app_id='gateway')
2. ✅ Follow Looking Glass pattern exactly
3. ✅ Create 3 new endpoints (init, GET, POST)
4. ✅ Update existing endpoints (start_gateway)
5. ✅ Remove gateway_config global AFTER testing
6. ✅ Internal state = Phase 2 (ask Robin if needed)

### Go/No-Go Decision

**✅ GO FOR IMPLEMENTATION**

- Clear architecture
- Proven pattern exists
- No unexpected blockers
- Scope well-defined
- Risk manageable

**Protocol 9 Pre-Flight Check: COMPLETE** ✅

---

**Document created**: 2025-11-24
**Session**: Gateway Database Migration - Protocol 8 Compliance
**Next action**: Begin Phase 1 - Backend Implementation
