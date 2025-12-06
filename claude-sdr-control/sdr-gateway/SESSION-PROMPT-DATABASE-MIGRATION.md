# Gateway Database Migration - Protocol 8 Compliance

**Session Type**: Major Architecture Migration (CRITICAL)
**Complexity**: 🔴 HIGH - Large codebase refactor, multiple components
**Duration Estimate**: 3-5 hours (systematic migration + testing)
**Risk Level**: HIGH - Config persistence, server restart survival
**Prerequisites**: Complete understanding of existing Gateway architecture

---

## 🚨 CRITICAL CONTEXT

### This is NOT a Simple Task

**What you're doing**: Migrating Gateway from **in-memory + file-based config** → **database-first architecture**

**Why this matters**:
- ⚠️ **Survival Critical** - Server crash = config LOST without database
- ⚠️ **Protocol 8 Compliance** - Gateway currently violates database-first rule
- ⚠️ **Complex Migration** - Gateway is MORE COMPLEX than Looking Glass (not a simple copy!)
- ⚠️ **Production System** - Gateway is actively used, can't break existing functionality

**Danger Scenarios (WHY this migration is urgent)**:
```
❌ Current Reality (in-memory):
Server crashes → gateway_config LOST → User must reconfigure EVERYTHING
Power outage → enabled_apps LOST → All apps disabled after restart
Windows update → time_slice LOST → Gateway uses wrong default

✅ After Migration (database):
Server crashes → Database intact → Config auto-restored on restart
Power outage → Settings survive → Everything works immediately
Windows update → Zero config loss → Seamless recovery
```

### Gateway Complexity vs Other Apps

**Looking Glass** (simple):
- 3 settings (sample_rate, color_palette, db_range)
- No internal state
- Single app scope

**Gateway** (complex):
- Multiple config files (gateway_config, app permissions, routing rules)
- Internal state (client_manager, frequency_scheduler, conflict_detector)
- Multi-app orchestration
- Hardware control (HackRF)
- TX safety (triple-lock state)
- Antenna advisor (caching, recommendations)
- 5,547 lines of code across 10 modules

**DO NOT treat this as "copy Looking Glass" - Gateway requires custom analysis!**

---

## 🎯 Mission Objectives

### Primary Goal
Migrate ALL Gateway configuration and relevant state from in-memory variables and file storage to persistent database (Protocol 8 compliance).

### Success Criteria
- ✅ Gateway config survives server restart (zero data loss)
- ✅ All JSON/file-based config moved to database
- ✅ Settings UI (unified-dashboard.html) loads from + saves to database
- ✅ No in-memory global variables for config (hard switch to database)
- ✅ Init endpoint seeds defaults on first run
- ✅ Full test coverage (restart server, verify persistence)
- ✅ Zero breaking changes (existing functionality preserved)

---

## 📋 PART 1: MANDATORY PRE-FLIGHT CHECK (Protocol 9)

### Before Writing ANY Code - INVESTIGATE EXISTING ARCHITECTURE

**🚨 CRITICAL**: Gateway may already have database tables! Check FIRST before building!

### Step 1: Check Existing Database Tables

**Search for Gateway-related tables**:
```bash
# Check database models
grep -r "gateway" src/claude_sdr/database/models.py
grep -r "gateway" src/claude_sdr/database/app_models.py

# Check for dedicated tables
grep -r "class.*Gateway.*Base" src/claude_sdr/database/

# Check for AppSetting usage
grep -r "app_id.*gateway" src/
```

**Questions to answer**:
- [ ] Does Gateway already use AppSetting table?
- [ ] Are there dedicated Gateway tables?
- [ ] Which config is already in database vs in-memory?
- [ ] Are there migration scripts from previous attempts?

### Step 2: Inventory ALL Config Sources

**Check in-memory variables** (sdr_web_server.py):
```bash
# Find global config variables
grep -r "gateway_config\s*=" src/
grep -r "^[A-Z_]*CONFIG" src/ | grep gateway

# Check for in-memory state
grep -r "gateway_.*=\s*{" src/
```

**Check JSON/file storage**:
```bash
# Find config files
find . -name "*gateway*.json"
find . -name "*config*.json" | grep -i gateway

# Check for file I/O
grep -r "json.load.*gateway" src/
grep -r "json.dump.*gateway" src/
```

**Check Gateway internal modules** (sdr-gateway/src/):
```bash
# Analyze all 10 source files
ls -la sdr-gateway/src/*.py

# Check for state persistence
grep -r "self\\..*=.*{" sdr-gateway/src/
grep -r "config\s*=" sdr-gateway/src/
```

### Step 3: Document Findings

**Create inventory document** (before any changes):
```markdown
## Gateway Config Inventory (Pre-Migration)

### In-Memory Variables Found:
- Location: sdr_web_server.py
- Variables: gateway_config, gateway_process, gateway_started_at
- Contents: [list all keys and current values]

### File-Based Config Found:
- Files: [list all JSON/config files]
- Contents: [describe what each file stores]

### Existing Database Usage:
- Tables: [list if any Gateway tables exist]
- AppSetting entries: [check if Gateway uses AppSetting already]

### Internal State (Gateway modules):
- client_manager.py: [state variables found]
- frequency_scheduler.py: [state variables found]
- conflict_detector.py: [state variables found]
- tx_safety_manager.py: [state variables found]
- antenna_advisor.py: [state variables found]
```

**🚨 If you find unexpected architecture**: STOP and ask Robin!

**Examples**:
- "Gateway already has dedicated database tables - should I extend or migrate?"
- "Found gateway_config.json file - was this from previous migration attempt?"
- "AppSetting table already has 'gateway' entries - are these current or outdated?"

---

## 📋 PART 2: MIGRATION STRATEGY

### Architecture Decision: Generic vs Dedicated Tables

**Use AppSetting (generic) for**:
- Simple key-value config (sample_rate, time_slice, enabled_apps)
- User preferences (theme-like settings)
- Low query frequency

**Use Dedicated Tables for**:
- Complex structured data (client sessions, routing history)
- High query frequency (active clients, real-time stats)
- Relational data (app permissions with metadata)

**Gateway Needs BOTH**:
- AppSetting: Sample rate, time slice, port, smart mode, etc.
- Dedicated: Possibly client_sessions, app_permissions, routing_cache

### Migration Phases (Do Sequentially!)

**Phase 1: Config Migration** (Core settings)
- gateway_config → AppSetting table
- JSON files → AppSetting table
- Defaults seeding (init endpoint)

**Phase 2: UI Integration** (Settings modal)
- Load settings from database on page load
- Save settings to database on change
- Event handlers for Gateway Configuration section

**Phase 3: Internal State** (If needed)
- Analyze: Does client_manager state need persistence?
- Analyze: Does frequency_scheduler state need persistence?
- Decision: What MUST survive restart vs what's transient?

**Phase 4: Testing** (Comprehensive)
- Server restart test (config survives?)
- Settings UI test (load/save works?)
- Gateway functionality test (start/stop works?)
- Browser test (Settings modal shows correct values?)

---

## 📋 PART 3: IMPLEMENTATION CHECKLIST

### Backend: Database Schema & API Endpoints

**Step 1: Define Schema**
- [ ] List ALL settings to migrate (exact keys + defaults)
- [ ] Decide: AppSetting only OR dedicated tables needed?
- [ ] Design schema (if dedicated tables needed)

**Step 2: Create Init Endpoint** (Seed defaults)
```python
# Pattern (adjust for Gateway complexity):
@app.post("/api/v1/app/gateway/settings/init")
async def init_gateway_settings(db: Session = Depends(get_db)):
    """Seed default Gateway settings on first run."""
    # Check if already initialized
    # If not: Create default AppSetting entries
    # Return: Success status + seeded keys
```

**Defaults to seed** (verify these are complete!):
- `hackrf_sample_rate`: 20_000_000 (20 MHz)
- `time_slice_seconds`: 1.0
- `port`: 5053
- `smart_mode`: true
- `enabled_apps`: ["adsb", "aprs-rx", "looking-glass"]
- [CHECK: Are there more? Audit gateway_config thoroughly!]

**Step 3: Create GET Endpoint** (Load settings)
```python
@app.get("/api/v1/app/gateway/settings")
async def get_gateway_settings(db: Session = Depends(get_db)):
    """Load all Gateway settings from database."""
    # Query AppSetting table (app_id='gateway', user_id='default')
    # Return: JSON with all settings
    # Handle: Missing settings (return defaults or init first?)
```

**Step 4: Create POST Endpoint** (Save settings)
```python
@app.post("/api/v1/app/gateway/settings")
async def save_gateway_settings(data: dict, db: Session = Depends(get_db)):
    """Save Gateway settings to database."""
    # For each key in data:
    #   - Find or create AppSetting entry
    #   - Update value + updated_at timestamp
    # db.commit()
    # Return: Success status + updated keys
```

**Step 5: Update Gateway Control Endpoints**

**CRITICAL**: `start_gateway()` and `get_gateway_status()` currently read from `gateway_config` global!

**Current** (in-memory):
```python
gateway_config = {
    'hackrf_sample_rate': 20_000_000,
    'time_slice_seconds': 1.0,
    'port': 5053
}

@app.post("/api/v1/gateway/start")
async def start_gateway():
    # Reads: gateway_config['port']
    # Problem: In-memory only!
```

**After Migration** (database):
```python
@app.post("/api/v1/gateway/start")
async def start_gateway(db: Session = Depends(get_db)):
    # Load config from database
    config = load_gateway_config_from_db(db)
    port = config.get('port', 5053)
    # Use database values!
```

**Endpoints to update**:
- [ ] `start_gateway()` - Load config from DB before starting
- [ ] `get_gateway_status()` - Read port/config from DB
- [ ] `get_gateway_config()` - Return DB values (already exists?)
- [ ] `update_gateway_config()` - Save to DB (already exists?)

### Frontend: Settings UI Integration

**Step 1: Locate Settings UI** (unified-dashboard.html)

**Gateway Configuration Section** (lines 427-463):
- Sample Rate selector
- Time Slice selector
- Enabled Apps checkboxes

**Current State**: Hardcoded values? Or already wired up?
- [ ] Check: Do inputs have `id` attributes?
- [ ] Check: Are event handlers already wired in unified-dashboard.js?
- [ ] Check: Does Settings modal load current values on open?

**Step 2: Add Load Function** (unified-dashboard.js)

**Pattern** (similar to Looking Glass, but Gateway-specific):
```javascript
// @anchor: gateway-load-settings
async function loadGatewaySettings() {
    try {
        const response = await fetch('/api/v1/app/gateway/settings');
        const settings = await response.json();

        // Update UI controls
        document.getElementById('setting-gateway-sample-rate').value = settings.hackrf_sample_rate || 20000000;
        document.getElementById('setting-gateway-time-slice').value = settings.time_slice_seconds || 1.0;

        // Update enabled apps checkboxes
        const enabledApps = settings.enabled_apps || [];
        document.querySelectorAll('.gateway-app-checkbox').forEach(checkbox => {
            checkbox.checked = enabledApps.includes(checkbox.value);
        });

        console.log('[Gateway] Settings loaded from database');
    } catch (error) {
        console.error('[Gateway] Failed to load settings:', error);
    }
}
```

**Step 3: Add Save Function** (unified-dashboard.js)

```javascript
// @anchor: gateway-save-setting
async function saveGatewaySetting(key, value) {
    try {
        const response = await fetch('/api/v1/app/gateway/settings', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ [key]: value })
        });

        if (response.ok) {
            console.log(`[Gateway] Setting saved: ${key} = ${value}`);
        }
    } catch (error) {
        console.error(`[Gateway] Failed to save setting ${key}:`, error);
    }
}
```

**Step 4: Wire Up Event Handlers** (unified-dashboard.js)

```javascript
// @anchor: gateway-event-handlers
function setupGatewayEventHandlers() {
    // Sample Rate change
    const sampleRateInput = document.getElementById('setting-gateway-sample-rate');
    if (sampleRateInput) {
        sampleRateInput.addEventListener('change', (e) => {
            saveGatewaySetting('hackrf_sample_rate', parseInt(e.target.value));
        });
    }

    // Time Slice change
    const timeSliceInput = document.getElementById('setting-gateway-time-slice');
    if (timeSliceInput) {
        timeSliceInput.addEventListener('change', (e) => {
            saveGatewaySetting('time_slice_seconds', parseFloat(e.target.value));
        });
    }

    // Enabled Apps checkboxes
    document.querySelectorAll('.gateway-app-checkbox').forEach(checkbox => {
        checkbox.addEventListener('change', updateEnabledApps);
    });
}

function updateEnabledApps() {
    const enabled = [];
    document.querySelectorAll('.gateway-app-checkbox:checked').forEach(checkbox => {
        enabled.push(checkbox.value);
    });
    saveGatewaySetting('enabled_apps', enabled);
}
```

**Step 5: Call on Page Load**

```javascript
// In DOMContentLoaded or app initialization
document.addEventListener('DOMContentLoaded', () => {
    // ... other init code ...

    loadGatewaySettings();  // Load from database
    setupGatewayEventHandlers();  // Wire up save triggers
});
```

### Migration: Remove In-Memory Variables

**🚨 ONLY AFTER database integration is working and tested!**

**Step 1: Identify all in-memory variables**
```python
# In sdr_web_server.py (example - verify actual locations):
gateway_config = { ... }  # ← REMOVE THIS
gateway_process = None    # ← Keep (process state is transient)
gateway_started_at = None # ← Keep (runtime state is transient)
```

**Step 2: Replace reads with database queries**
```python
# Before (in-memory):
port = gateway_config['port']

# After (database):
def get_gateway_config(db: Session):
    settings = {}
    for setting in db.query(AppSetting).filter(AppSetting.app_id == 'gateway').all():
        settings[setting.key] = json.loads(setting.value)
    return settings

port = get_gateway_config(db).get('port', 5053)
```

**Step 3: Remove global variable declaration**
```python
# DELETE this line (after migration complete):
# gateway_config = { ... }

# ADD this helper function:
def get_gateway_config(db: Session) -> dict:
    """Load Gateway config from database."""
    # Implementation from Step 2
```

---

## 📋 PART 4: TESTING PROTOCOL

### Test Checklist (ALL must pass before considering complete)

**Test 1: Init Endpoint**
- [ ] Call `/api/v1/app/gateway/settings/init`
- [ ] Verify: AppSetting table has Gateway entries
- [ ] Verify: All default values are correct

**Test 2: GET Endpoint**
- [ ] Call `/api/v1/app/gateway/settings`
- [ ] Verify: Returns all settings
- [ ] Verify: Values match database

**Test 3: POST Endpoint**
- [ ] Change sample_rate via API
- [ ] Check database: Value updated?
- [ ] Check `updated_at`: Timestamp changed?

**Test 4: Settings UI Load**
- [ ] Open Settings modal
- [ ] Verify: UI shows current database values
- [ ] Close and reopen: Values still correct?

**Test 5: Settings UI Save**
- [ ] Change sample rate in UI
- [ ] Check database: Value updated?
- [ ] Refresh browser: UI shows new value?

**Test 6: Gateway Start/Stop**
- [ ] Start Gateway via web UI
- [ ] Verify: Uses database config (check logs)
- [ ] Stop Gateway
- [ ] Verify: No errors

**Test 7: Server Restart (CRITICAL!)**
- [ ] Configure Gateway (change settings)
- [ ] Note current values
- [ ] Restart web server
- [ ] Check: Settings survived restart?
- [ ] Open Settings modal: Shows correct values?
- [ ] Start Gateway: Uses persisted config?

**Test 8: Browser Restart**
- [ ] Configure Gateway
- [ ] Close browser completely
- [ ] Reopen browser, navigate to dashboard
- [ ] Settings modal: Shows correct values?

**Test 9: Power Cycle Simulation**
- [ ] Configure Gateway
- [ ] Kill server process (simulate crash)
- [ ] Restart server
- [ ] Everything works? Config intact?

---

## 🚨 CRITICAL PROTOCOLS TO FOLLOW

### Protocol 9: Code Volatility (MANDATORY CHECK!)

**BEFORE starting migration**:
1. ✅ Check if Gateway already uses database (AppSetting or dedicated tables)
2. ✅ Check if migration was attempted before (look for partial implementation)
3. ✅ Verify current architecture (inventory ALL config sources)
4. ✅ Ask Robin if findings don't match expectations

**DO NOT assume Gateway has NO database integration!**
- Gateway is complex, may have partial database usage already
- Check FIRST, then plan migration accordingly

### Protocol 8: Database & Gateway Architecture

**Hard Requirements**:
- ✅ ALL config → Database (no in-memory fallback)
- ✅ Init endpoint seeds defaults (first run)
- ✅ Config survives server restart (verify with Test 7!)
- ✅ Settings UI loads from + saves to database

**Looking Glass is REFERENCE, not TEMPLATE**:
- Gateway is MORE complex than Looking Glass
- Gateway has internal state (clients, routing, TX locks)
- Gateway orchestrates hardware (HackRF control)
- Don't blindly copy - analyze Gateway's specific needs!

### Protocol 7: Technical Blockers

**STOP and ask Robin if**:
- Gateway architecture is different than expected (existing DB tables found)
- Internal state needs persistence (client_manager, frequency_scheduler)
- Dedicated tables needed (complex data structures found)
- Breaking changes required (can't preserve backward compatibility)
- TX safety state should persist (triple-lock across restarts?)

**Examples**:
- "Found gateway_sessions table in database - should I use it or migrate to AppSetting?"
- "TX safety triple-lock state - should this survive restart or reset on boot?"
- "Client_manager tracks active clients - persist to DB or keep in-memory?"

### Protocol 6: Feature Creep Prevention

**Stay focused**:
- ✅ Migrate config to database (primary goal)
- ✅ Wire up Settings UI (required)
- ✅ Test persistence (critical)
- ❌ Don't add new features (e.g., "config history", "backup/restore")
- ❌ Don't refactor unrelated code
- ❌ Don't optimize performance (unless blocking)

**If you get ideas during work**:
1. Write to TODO.md (under "FUTURE IDEAS" or "ENHANCEMENTS")
2. Return focus to migration
3. Finish migration FIRST
4. Discuss ideas with Robin AFTER

### Protocol 5: Git Commits

**NEVER commit autonomously!**

After completing migration:
1. ✅ Tell Robin what you changed (files modified, tests passed)
2. ✅ **ASK**: "Migration complete and tested. Should I commit?"
3. ✅ Wait for permission
4. ✅ Then commit with descriptive message

**Why**: Multiple sessions may be running. Robin controls git state.

### Protocol 1 & 2: Documentation

**When documenting**:
- ✅ Use function names (not line numbers)
- ✅ Add @anchor comments to new functions
- ✅ Reference by anchor in documentation

**Example**:
```javascript
// @anchor: gateway-config-loader
async function loadGatewaySettings() {
    // Load all Gateway settings from database
}
```

**In docs**: "See unified-dashboard.js @anchor: gateway-config-loader"

---

## 📚 Reference Documentation

**Protocol Reference**:
- `DEVELOPMENT-PROTOCOLS.md` - ALL protocols (read thoroughly!)
- Protocol 8: Database & Gateway Architecture (lines 354-679)
- Protocol 9: Code Volatility (lines 682-883)

**Code Examples**:
- Looking Glass: Reference implementation (sdr_web_server.py - search "looking-glass/settings")
  - Functions: get_looking_glass_settings, save_looking_glass_settings, init_looking_glass_settings
  - Pattern: 3 endpoints (GET, POST, init)
- Looking Glass Frontend: unified-dashboard.js (@anchor: looking-glass-load-settings, looking-glass-save-setting, looking-glass-event-handlers)

**Gateway Architecture**:
- sdr-gateway/docs/API_REFERENCE.md - WebSocket commands (16 total)
- sdr-gateway/TODO.md - Gateway development history
- sdr-gateway/src/ - 10 modules (5,547 lines total)

**Database**:
- src/claude_sdr/database/models.py - Core models (AppSetting, etc.)
- src/claude_sdr/database/app_models.py - App-specific models
- infrastructure/APP-DATA-MIGRATION.md - Migration patterns

---

## 🎯 Session Flow (Recommended)

### Phase 1: Investigation (~30 min)
1. Read DEVELOPMENT-PROTOCOLS.md thoroughly
2. Run Pre-Flight Check (Protocol 9)
3. Create config inventory document
4. Report findings to Robin (if unexpected)

### Phase 2: Backend (~60-90 min)
1. Define schema (AppSetting + dedicated tables if needed)
2. Create init endpoint (seed defaults)
3. Create GET endpoint (load settings)
4. Create POST endpoint (save settings)
5. Update gateway control endpoints (start/stop)
6. Test all endpoints (Postman or curl)

### Phase 3: Frontend (~45-60 min)
1. Analyze Settings UI (what exists already?)
2. Add load function (loadGatewaySettings)
3. Add save function (saveGatewaySetting)
4. Wire up event handlers
5. Test in browser (Settings modal)

### Phase 4: Migration (~30 min)
1. Verify database integration works
2. Remove in-memory variables
3. Replace reads with DB queries
4. Test Gateway start/stop

### Phase 5: Testing (~45 min)
1. Run all 9 test scenarios
2. Fix any issues found
3. Document any blockers
4. Report results to Robin

### Phase 6: Commit (~10 min)
1. Summarize changes
2. Ask Robin for commit permission
3. Commit with detailed message
4. Update TODO.md (mark task complete)

**Total**: 3-5 hours (depending on complexity discovered)

---

## 🚨 DANGER SCENARIOS (Why This Matters)

### Scenario 1: Server Crash Without Database
```
Gateway configured: Sample rate 10 MHz, time slice 0.5s, 5 apps enabled
User spends 15 minutes configuring for their hardware setup
Server crashes (power outage, Windows update, etc.)
Result: ALL CONFIG LOST → User must reconfigure from scratch
Impact: User frustration, data loss, unreliable system
```

**After Migration**: Config survives, automatic restore on restart ✅

### Scenario 2: Concurrent Sessions (Protocol 9 Danger)
```
Session A: Working on Gateway migration
Session B: Also started Gateway migration (prompt was outdated)
Result: Duplicate work, conflicts, confusion
```

**Prevention**: Protocol 9 Pre-Flight Check → Session B discovers existing work → STOP and ask Robin ✅

### Scenario 3: Breaking Gateway Functionality
```
Migration removes in-memory variables too early
Gateway start/stop breaks
Users can't control hardware
```

**Prevention**: Test thoroughly BEFORE removing in-memory variables ✅

### Scenario 4: Settings UI Not Wired
```
Backend migration complete
Frontend still hardcoded
Result: UI changes don't save, user confused
```

**Prevention**: Test all 9 scenarios, verify UI save works ✅

---

## 💡 Expected Challenges & Solutions

### Challenge 1: Gateway Already Uses Database Partially
**Solution**: Audit existing usage, extend (don't rebuild), ask Robin if unclear

### Challenge 2: Complex Internal State
**Question**: Does client_manager state need persistence?
**Solution**: STOP and ask Robin - this is architectural decision

### Challenge 3: TX Safety Triple-Lock State
**Question**: Should triple-lock survive restart?
**Solution**: STOP and ask Robin - security vs usability tradeoff

### Challenge 4: Settings UI Already Wired
**Discovery**: Settings modal already has event handlers
**Solution**: Test existing code first, extend (don't duplicate)

### Challenge 5: Dedicated Tables Needed
**Discovery**: Gateway needs structured tables (not just AppSetting)
**Solution**: Design schema, ask Robin for approval before implementing

---

## ✅ Success Criteria (How to Know You're Done)

### Functional Requirements
- ✅ Gateway config loaded from database on server start
- ✅ Settings UI loads current values from database
- ✅ Settings UI changes save to database immediately
- ✅ Gateway start/stop uses database config
- ✅ Init endpoint seeds defaults on first run

### Persistence Requirements
- ✅ Server restart: Config survives (Test 7 passes)
- ✅ Browser refresh: UI shows persisted values (Test 8 passes)
- ✅ Power cycle: Everything recovers (Test 9 passes)

### Code Quality Requirements
- ✅ No in-memory global variables for config
- ✅ All config reads go through database
- ✅ Error handling (db connection failures)
- ✅ Logging (info + error messages)
- ✅ @anchor comments added to new functions

### Documentation Requirements
- ✅ Config inventory document created (pre-migration snapshot)
- ✅ Changes documented (what was migrated)
- ✅ Test results recorded (which tests passed)
- ✅ TODO.md updated (migration task marked complete)

---

## 📝 Deliverables

### Code Changes
1. Backend endpoints (init, GET, POST)
2. Gateway control endpoint updates (start/stop)
3. Frontend functions (load, save, event handlers)
4. Removed in-memory variables

### Documentation
1. Config inventory (pre-migration)
2. Migration summary (what changed)
3. Test results (9 scenarios)
4. Blockers/questions (if any)

### Testing
1. All 9 tests passed
2. Screenshots (Settings UI before/after)
3. Database verification (show AppSetting entries)

---

## 🤝 Robin's Role

**You provide**: Technical execution, testing, documentation
**Robin decides**: Architecture choices, schema design, commit timing
**You ask Robin when**: Blockers, architecture conflicts, unexpected discoveries

**Examples of when to ask**:
- "Found existing gateway database tables - extend or migrate?"
- "TX safety state - should it persist across restarts?"
- "Client sessions - persist to DB or keep in-memory?"
- "Migration complete and tested - ready to commit?"

---

## 🎓 Remember

**This is a CRITICAL migration**:
- ⚠️ Gateway is production system (can't break it!)
- ⚠️ Complex codebase (5,547 lines, 10 modules)
- ⚠️ Multi-component (backend + frontend + gateway service)
- ⚠️ High stakes (config loss = frustrated users)

**Follow protocols STRICTLY**:
- Protocol 9: Check existing code FIRST
- Protocol 8: Database-first (hard switch)
- Protocol 7: Stop on blockers
- Protocol 6: Stay focused (no feature creep)
- Protocol 5: Ask before committing

**Take your time**:
- This is 3-5 hour task (not quick fix)
- Thoroughness > Speed
- Test everything (all 9 scenarios)
- Ask when uncertain

**You've got this!** 🚀

---

**Session Start**: When you're ready, begin with Protocol 9 Pre-Flight Check
**First Action**: Investigate existing Gateway architecture (check for database usage)
**First Output**: Config inventory document (what exists now?)

Good luck! 💪
