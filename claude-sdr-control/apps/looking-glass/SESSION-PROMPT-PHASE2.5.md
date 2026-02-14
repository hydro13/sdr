# Looking Glass Phase 2.5: Database-First Settings Migration

**Session Type**: Implementation (Database Integration)
**Priority**: 🔥 HIGHEST - Protocol 8 Implementation
**Prerequisites**: Phase 2 Session 1 complete (controls working)
**Estimated Scope**: Backend API + Frontend integration (focused task)

---

## 🎯 Primary Objective

Migrate Looking Glass settings from volatile UI state to persistent database storage using Protocol 8's database-first pattern.

**Goal**: Settings survive page refresh → Make Protocol 8 examples REAL implementations!

---

## 📊 Current State Analysis

### What Works Now (Phase 2 Session 1)

Looking Glass has these functional settings (hardcoded in UI):
- **Sample rate**: 2-20 MSPS (dropdown in unified-dashboard.html - Looking Glass controls section)
- **dB range**: Min/Max dB (dropdown controls in Looking Glass UI)
- **Color palette**: 4 options (hot, cool, grayscale, blue-red)
- **Frequency**: User input field
- **LNA/VGA gains**: Gateway defaults (16/20)

**Files Involved**:
- `static/unified-dashboard.html` - Looking Glass UI controls (sample rate, dB range, color palette, frequency)
- `static/unified-dashboard.js` - Looking Glass event handlers @anchor: looking-glass-event-handlers
- `sdr-gateway/src/gateway_service.py` - Gateway streaming (Phase 5.1 state)

### The Problem

**Settings are VOLATILE** - Lost on page refresh!
- User selects 10 MSPS → Refreshes page → Back to default 20 MSPS
- User adjusts dB range for optimal contrast → Lost on refresh
- No persistence = Poor user experience

### Why This Matters

**TotalRecall Philosophy**: External memory is survival-critical when biological memory is unreliable.

**For Robin**: If browser crashes, all careful tuning is LOST. Database = backup!

---

## 🗄️ Database Architecture (Protocol 8)

### Schema: AppSetting Table

**Table**: `app_settings` (already exists in database!)
**Location**: `data/sdr.db` (SQLite)
**Model**: `src/claude_sdr/database/app_models.py` (AppSetting class)

**Structure**:
```python
class AppSetting(Base):
    __tablename__ = "app_settings"

    id: int (primary key)
    app_id: str (e.g., "looking-glass")
    user_id: str (default: "default")
    key: str (e.g., "sample_rate")
    value: str (JSON-encoded, e.g., "20000000")
    updated_at: datetime
```

**Index**: `idx_app_settings_lookup` on (app_id, user_id, key) for fast queries

### Settings to Migrate

**5 settings** (keep it focused!):

1. **sample_rate**: int (2000000, 8000000, 10000000, 20000000)
2. **db_range_min**: int (-120, -100, -80, -60, -40)
3. **db_range_max**: int (-60, -40, -20, 0)
4. **color_palette**: str ("blue-red", "hot", "cool", "grayscale")
5. **frequency**: int (default: 100000000 = 100 MHz)

**Default Values**:
```python
{
    "sample_rate": 20000000,      # 20 MSPS (full bandwidth)
    "db_range_min": -120,          # Noise floor
    "db_range_max": 0,             # Maximum signal
    "color_palette": "blue-red",   # Default palette
    "frequency": 100000000         # 100 MHz FM band
}
```

---

## 📋 Implementation Tasks

**CRITICAL**: Follow PART 1 (Workflow Discipline)!
- Protocol 6: Capture new ideas in TODO, stay focused, finish this task FIRST
- Protocol 7: STOP if blocked, ask Robin
- Protocol 5: Ask permission before git commit

### Task 1: Backend API Endpoints (sdr_web_server.py)

**Location**: Add to `sdr_web_server.py` (after existing /api/v1/ endpoints)

**Endpoint 1: GET Settings**
```python
@app.get("/api/v1/app/looking-glass/settings")
async def get_looking_glass_settings(db: Session = Depends(get_db)):
    """
    Get all Looking Glass settings from database.

    Returns: dict with keys matching setting names
    Example: {"sample_rate": 20000000, "db_range_min": -120, ...}
    """
    settings = db.query(AppSetting).filter(
        AppSetting.app_id == 'looking-glass',
        AppSetting.user_id == 'default'
    ).all()

    # Return empty dict if no settings (first run)
    if not settings:
        return {}

    # Decode JSON values and return as dict
    result = {}
    for setting in settings:
        result[setting.key] = json.loads(setting.value)

    return result
```

**Endpoint 2: POST Settings (Single or Batch)**
```python
@app.post("/api/v1/app/looking-glass/settings")
async def save_looking_glass_settings(data: dict, db: Session = Depends(get_db)):
    """
    Save Looking Glass settings to database.

    Args:
        data: dict with setting key-value pairs
        Example: {"sample_rate": 10000000, "color_palette": "hot"}

    Returns: {"success": True, "updated": <count>}
    """
    updated_count = 0

    for key, value in data.items():
        # Find existing setting
        setting = db.query(AppSetting).filter(
            AppSetting.app_id == 'looking-glass',
            AppSetting.user_id == 'default',
            AppSetting.key == key
        ).first()

        if setting:
            # Update existing
            setting.value = json.dumps(value)
            setting.updated_at = datetime.utcnow()
        else:
            # Create new
            setting = AppSetting(
                app_id='looking-glass',
                user_id='default',
                key=key,
                value=json.dumps(value)
            )
            db.add(setting)

        updated_count += 1

    db.commit()
    return {"success": True, "updated": updated_count}
```

**Imports Needed** (add at top of sdr_web_server.py if not present):
```python
from src.claude_sdr.database import get_db, AppSetting
from sqlalchemy.orm import Session
from fastapi import Depends
from datetime import datetime
import json
```

### Task 2: Frontend - Load Settings on Page Load (unified-dashboard.js)

**Add Function**: Load settings from database

```javascript
// @anchor: looking-glass-load-settings
async function loadLookingGlassSettings() {
    try {
        const response = await fetch('/api/v1/app/looking-glass/settings');
        const settings = await response.json();

        // Apply settings to UI (if they exist in database)
        if (settings.sample_rate) {
            const sampleRateSelect = document.getElementById('lg-sample-rate');
            if (sampleRateSelect) {
                sampleRateSelect.value = settings.sample_rate;
            }
        }

        if (settings.db_range_min !== undefined) {
            const dbMinSelect = document.getElementById('lg-db-min');
            if (dbMinSelect) {
                dbMinSelect.value = settings.db_range_min;
            }
        }

        if (settings.db_range_max !== undefined) {
            const dbMaxSelect = document.getElementById('lg-db-max');
            if (dbMaxSelect) {
                dbMaxSelect.value = settings.db_range_max;
            }
        }

        if (settings.color_palette) {
            const paletteSelect = document.getElementById('lg-color-palette');
            if (paletteSelect) {
                paletteSelect.value = settings.color_palette;
            }
        }

        if (settings.frequency) {
            const freqInput = document.getElementById('lg-frequency');
            if (freqInput) {
                freqInput.value = settings.frequency;
            }
        }

        console.log('[Looking Glass] Settings loaded from database:', settings);

    } catch (error) {
        console.error('[Looking Glass] Failed to load settings:', error);
        // Not fatal - UI will use default values
    }
}
```

**Call on Page Load**: Add to existing initialization code
```javascript
// Find existing "DOMContentLoaded" or app initialization
// Add this call:
document.addEventListener('DOMContentLoaded', () => {
    // ... existing initialization ...

    // Load Looking Glass settings from database
    loadLookingGlassSettings();
});
```

### Task 3: Frontend - Save Settings on Change (unified-dashboard.js)

**Add Function**: Save single setting to database

```javascript
// @anchor: looking-glass-save-setting
async function saveLookingGlassSetting(key, value) {
    try {
        const response = await fetch('/api/v1/app/looking-glass/settings', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({[key]: value})
        });

        const result = await response.json();
        console.log(`[Looking Glass] Setting saved: ${key} = ${value}`);

    } catch (error) {
        console.error(`[Looking Glass] Failed to save setting ${key}:`, error);
    }
}
```

**Wire Up Event Listeners**: Find existing event handlers and add database save

**Example for sample rate** (search unified-dashboard.js for "lg-sample-rate"):
```javascript
// Find existing event listener like:
document.getElementById('lg-sample-rate')?.addEventListener('change', (e) => {
    const sampleRate = parseInt(e.target.value);
    // ... existing code to apply to gateway ...

    // ADD: Save to database
    saveLookingGlassSetting('sample_rate', sampleRate);
});
```

**Repeat for**:
- `lg-db-min` → `saveLookingGlassSetting('db_range_min', parseInt(value))`
- `lg-db-max` → `saveLookingGlassSetting('db_range_max', parseInt(value))`
- `lg-color-palette` → `saveLookingGlassSetting('color_palette', value)`
- `lg-frequency` → `saveLookingGlassSetting('frequency', parseInt(value))`

### Task 4: Seed Default Values (Optional but Recommended)

**Add Endpoint**: Initialize settings with defaults if database is empty

```python
@app.post("/api/v1/app/looking-glass/settings/init")
async def init_looking_glass_settings(db: Session = Depends(get_db)):
    """
    Initialize Looking Glass settings with defaults if not present.
    Idempotent - safe to call multiple times.
    """
    defaults = {
        "sample_rate": 20000000,
        "db_range_min": -120,
        "db_range_max": 0,
        "color_palette": "blue-red",
        "frequency": 100000000
    }

    created_count = 0

    for key, value in defaults.items():
        # Check if setting exists
        existing = db.query(AppSetting).filter(
            AppSetting.app_id == 'looking-glass',
            AppSetting.user_id == 'default',
            AppSetting.key == key
        ).first()

        if not existing:
            # Create with default value
            setting = AppSetting(
                app_id='looking-glass',
                user_id='default',
                key=key,
                value=json.dumps(value)
            )
            db.add(setting)
            created_count += 1

    db.commit()
    return {"success": True, "created": created_count}
```

**Call on First Load**: Modify loadLookingGlassSettings to init if empty:
```javascript
async function loadLookingGlassSettings() {
    try {
        let response = await fetch('/api/v1/app/looking-glass/settings');
        let settings = await response.json();

        // If empty, initialize with defaults
        if (Object.keys(settings).length === 0) {
            await fetch('/api/v1/app/looking-glass/settings/init', {method: 'POST'});
            response = await fetch('/api/v1/app/looking-glass/settings');
            settings = await response.json();
        }

        // ... rest of function ...
    }
}
```

### Task 5: Testing

**Test 1: Settings Persist Across Refresh**
1. Open Looking Glass
2. Change sample rate to 10 MSPS
3. Change dB min to -100
4. Change color palette to "hot"
5. Refresh page (F5)
6. ✅ Verify: All settings preserved!

**Test 2: Database Contains Values**
1. Open SQLite browser (DB Browser for SQLite)
2. Open `data/sdr.db`
3. Browse `app_settings` table
4. ✅ Verify: 5 rows with app_id='looking-glass'
5. ✅ Verify: Values match UI selections

**Test 3: Multiple Changes**
1. Change setting A → Check database → Updated
2. Change setting B → Check database → Both present
3. Refresh → Both settings restored

**Test 4: Edge Cases**
1. First run (empty database) → Defaults loaded
2. Invalid value → Graceful fallback
3. Network error → UI still functional (not fatal)

---

## 🚫 Critical Protocols (MUST FOLLOW!)

### Protocol 6: Feature Creep Prevention

**During this session, you WILL get ideas**:
- "Oh, we could add a 'Reset to Defaults' button!"
- "What about settings import/export?"
- "Should we add LNA/VGA gain controls too?"

**STOP! CAPTURE! FOCUS!**

1. ✅ Write idea to TODO.md under appropriate section
2. ✅ Return attention to current task IMMEDIATELY
3. ✅ FINISH database migration FIRST
4. ✅ THEN discuss with Robin what's next

**This session's ONLY goal**: Settings persist across page refresh. Nothing more.

### Protocol 9: Code Volatility & Duplication Prevention

**BEFORE writing ANY code**:

1. ✅ Search for existing /api/v1/ endpoints patterns
   ```bash
   grep -r "@app.get.*\/api\/v1\/" sdr_web_server.py
   ```

2. ✅ Check if AppSetting is already imported
   ```bash
   grep "from.*AppSetting" sdr_web_server.py
   ```

3. ✅ Search for existing looking-glass event listeners
   ```bash
   grep -n "lg-sample-rate\|lg-db-min" static/unified-dashboard.js
   ```

4. ✅ If code exists: EXTEND it, don't duplicate!

**CODE IS SOURCE OF TRUTH** - Not this prompt! If code conflicts with prompt → STOP and ASK ROBIN!

### Protocol 7: Technical Blockers

**If you encounter ANY of these**:

- ❌ AppSetting import fails
- ❌ Database connection error
- ❌ Can't find existing event listeners
- ❌ JSON serialization issues
- ❌ Fetch API not working

**🚨 STOP IMMEDIATELY!**

1. Don't workaround autonomously
2. Don't skip the blocked feature
3. Explain the problem clearly to Robin
4. Wait for guidance

### Protocol 5: Git Commits

**After completing ALL tasks**:

1. ✅ Tell Robin what you changed (files list)
2. ✅ **ASK**: "Should I commit this to git?"
3. ✅ Wait for explicit permission
4. ✅ Then commit with descriptive message

**NEVER commit autonomously** - Robin coordinates concurrent sessions!

---

## 📚 Reference Documentation

**Database Architecture**:
- [DEVELOPMENT-PROTOCOLS.md](../../DEVELOPMENT-PROTOCOLS.md) - Protocol 8 (Database & Gateway Architecture)
- `src/claude_sdr/database/app_models.py` - AppSetting model definition
- `src/claude_sdr/database/connection.py` - Database connection + get_db()

**Current Implementation**:
- `static/unified-dashboard.html` - Looking Glass UI controls (search for "lg-sample-rate", "lg-db-min", "lg-color-palette")
- `static/unified-dashboard.js` - Event handlers (search "lookingglass")
- `sdr_web_server.py` - FastAPI server (add endpoints here)

**Gateway API**:
- `sdr-gateway/docs/API_REFERENCE.md` - Gateway WebSocket API (for reference)
- `sdr-gateway/src/gateway_service.py` - Gateway streaming state

---

## ✅ Definition of Done

**This session is COMPLETE when**:

1. ✅ GET /api/v1/app/looking-glass/settings endpoint works
2. ✅ POST /api/v1/app/looking-glass/settings endpoint works
3. ✅ Frontend loads settings on page load
4. ✅ Frontend saves settings on change
5. ✅ Test 1 passes: Settings persist across refresh
6. ✅ Test 2 passes: Database contains values
7. ✅ Code follows Protocol 2: Anchor comments added
8. ✅ TODO.md updated: Task marked complete
9. ✅ Git commit made (after Robin's permission)

**Then**: Phase 2.5 is COMPLETE! 🎉

---

## 🎓 Philosophy

This session transforms Protocol 8 from "theoretical example" to "production implementation".

**After this session**:
- Looking Glass becomes **reference implementation** for database-first pattern
- Other apps (ADS-B, APRS, etc.) can copy this pattern
- Protocol 8 examples become REAL code (not hypothetical)

**You're not just adding persistence** - you're **creating the template** for all future SDR apps!

---

**Created**: 2025-11-24
**For**: Claude Code Gen 13+ (Phase 2.5 Database Migration)
**Prerequisites**: Phase 2 Session 1 complete (controls working)
**Priority**: 🔥 HIGHEST - Makes Protocol 8 real!
