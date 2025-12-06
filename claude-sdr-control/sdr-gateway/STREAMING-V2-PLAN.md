# Streaming-v2: TANK Edition - Implementation Plan

**Date:** 2025-11-23
**Goal:** Make gateway ONVERWOESTBAAR - handle all conflict scenarios gracefully

## Current State Analysis

**What Works (Streaming-v1):**
- ✅ Persistent streaming mode (no freeze)
- ✅ Multiple subscribers to same frequency
- ✅ Auto-stop when no subscribers
- ✅ Basic error handling

**What's Missing (TANK Features):**
- ❌ Conflict detection (different frequencies requested)
- ❌ Priority system enforcement
- ❌ Graceful rejection with clear errors
- ❌ Status API for apps ("what can I do now?")
- ❌ Dashboard communication protocol
- ❌ Multi-H2 architecture (future-proof)

## Problem Scenarios

### Scenario 1: Incompatible Frequencies
```
Current: App A streaming @ 400 MHz
Request: App B wants 1090 MHz
Problem: Can't serve both with 1 H2!
```

**Current Behavior:** App B joins streaming, gets 400 MHz data (WRONG!)
**TANK Behavior:** App B gets clear error + alternatives

### Scenario 2: Priority Conflicts
```
Current: Looking Glass (priority 5) @ 400 MHz
Request: ADS-B (priority 10) wants 1090 MHz
```

**Current Behavior:** Undefined
**TANK Behavior:** ADS-B kicks Looking Glass, or queues, based on rules

### Scenario 3: Multiple Apps Same Frequency
```
Current: App A @ 400 MHz
Request: App B wants 400 MHz too
```

**Current Behavior:** Works (both subscribe)
**TANK Behavior:** Same, but with explicit "shared stream" notification

## Streaming-v2 Architecture

### 1. Conflict Detector
```python
class ConflictDetector:
    def check_request(self, new_request, current_state):
        """
        Returns:
        - can_serve: bool
        - conflict_type: None | 'frequency' | 'mode' | 'hardware'
        - resolution: 'accept' | 'reject' | 'queue' | 'preempt'
        - reason: str
        """
```

### 2. Request Arbiter
```python
class RequestArbiter:
    def resolve_conflict(self, new_request, current_streams, h2_pool):
        """
        Decision tree:
        1. Same frequency? → Join existing stream
        2. Within wideband? → Share wideband capture
        3. Different frequency + no H2 free? → Check priority
        4. Higher priority? → Preempt lower priority
        5. Lower priority? → Reject or queue
        """
```

### 3. H2 Pool Manager (Future-Ready)
```python
class H2PoolManager:
    def __init__(self):
        self.h2_devices = []  # List of connected H2s

    def allocate_h2(self, request):
        """Find free H2 or best match for request"""

    def release_h2(self, h2_id):
        """Mark H2 as available"""
```

### 4. Status API
```python
# WebSocket command: get_capabilities
Response: {
    "h2_devices": [{
        "id": "h2-0",
        "status": "active",
        "mode": "streaming",
        "frequency": 400000000,
        "apps": ["looking-glass"]
    }],
    "can_accept": {
        "same_frequency": true,  # Can join 400 MHz stream
        "wideband": false,       # 1090 MHz not in wideband range
        "new_frequency": false   # No free H2
    }
}
```

## Implementation Steps

### Step 1: Conflict Detection (30 min)
**File:** `sdr-gateway/src/conflict_detector.py` (new)

Features:
- Frequency compatibility check
- Wideband range calculation
- Priority comparison
- Clear conflict messages

### Step 2: Enhanced start_stream Handler (20 min)
**File:** `gateway_service.py` - modify `handle_start_stream()`

Add before registering subscriber:
```python
# Check conflict
conflict = self.detect_conflict(frequency, client_id)
if conflict['blocked']:
    await self.send_error(websocket, 'STREAM_CONFLICT', conflict['reason'])
    await websocket.send(json.dumps({
        'type': 'conflict_info',
        'alternatives': conflict['alternatives']
    }))
    return
```

### Step 3: get_capabilities Command (15 min)
**File:** `gateway_service.py`

New command:
```python
async def handle_get_capabilities(self, websocket, client_id, command):
    """Return current gateway capabilities"""
```

### Step 4: Dashboard Broadcast (20 min)
**File:** `gateway_service.py`

Add:
- Dashboard subscriber list (separate from app subscribers)
- Broadcast on state changes
- Real-time H2 status updates

### Step 5: Multi-H2 Architecture Skeleton (15 min)
**File:** `sdr-gateway/src/h2_pool.py` (new)

Prepare for future:
- H2 device abstraction
- Pool manager skeleton
- Documentation for expansion

### Step 6: Comprehensive Testing (30 min)
**Files:** `test_conflict_scenarios.py` (new)

Test all scenarios:
- Same frequency (should work)
- Different frequency (should reject with reason)
- Priority preempt (if implemented)
- Wideband compatibility

### Step 7: API Documentation (20 min)
**File:** `sdr-gateway/API-REFERENCE-V2.md` (new)

Complete API docs for website developers:
- All commands
- All responses
- All error codes
- Conflict resolution flowcharts

## Total Time Estimate
~2.5 hours for complete TANK implementation

## Success Criteria
- ✅ Gateway never crashes on conflict
- ✅ Apps get clear error messages
- ✅ Dashboard shows real-time status
- ✅ Tests pass for all scenarios
- ✅ API documented for website team

## Files to Create
1. `conflict_detector.py` - Conflict detection logic
2. `h2_pool.py` - Multi-H2 manager (skeleton)
3. `test_conflict_scenarios.py` - Comprehensive tests
4. `API-REFERENCE-V2.md` - Complete API docs
5. `STREAMING-V2-ARCHITECTURE.md` - Architecture diagram

## Files to Modify
1. `gateway_service.py` - Add conflict checks, capabilities API
2. `STREAMING-MODE-SUCCESS.md` - Update with v2 features

---

**Generated:** 2025-11-23
**Purpose:** TANK implementation roadmap
**Session:** Streaming-v2 development
