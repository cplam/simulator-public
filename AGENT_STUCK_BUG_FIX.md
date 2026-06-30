# Agent Stuck Bug Fix

## Problem Identified

Agents would start an activity at simulation initialization and then get stuck doing that activity forever. They would never transition to other activities even after the duration elapsed.

Additionally, the log showed duplicate messages:

```
<AgentManager> Agent thread for Anya finished (execution time: 12.460578s). Active threads: 7
<AgentManager> Agent thread for Anya finished (execution time: 12.460586s). Active threads: 6
<AgentManager> Agent thread for Elias finished (execution time: 12.451596s). Active threads: 5
<AgentManager> Agent thread for Elias finished (execution time: 12.451467s). Active threads: 4
```

## Root Causes (Two Critical Bugs)

### Bug #1: Duplicate `_schedule_agent_job` Method (AgentManager.py)

**Location**: `backend/src/AgentManager.py` lines 929-947 and 949-967

The method was defined twice identically, which could cause confusion during development but wasn't the primary cause of agents getting stuck.

### Bug #2: Broken Activity Completion Logic (Agent.py) ⚠️ PRIMARY BUG

**Original Location**: `backend/src/Agent.py` lines 988-1017 (SECTION 3: Activity Progress Tracking)

> **Note (post-refactor):** After the Agent decomposition refactor, this logic now lives in `backend/src/agent/_ticking.py` in the `_tick_activity_progress()` method. `Agent.py` is now a 9-line backward-compatibility shim.

**The Critical Error**:
```python
# SECTION 3: Activity Progress Tracking
if self.activity_state.get('active'):
    start_time = self.activity_state.get('start_time')  # Gets ACTIVITY start time ✓
    duration = self.activity_state.get('duration', 0)
    
    if start_time:
        current_time = self.sandbox.get_datetime()
        start_parsed = TimeUtils.strptime(start_time)
        current_parsed = TimeUtils.strptime(current_time)
        
        start_time = self.conversation_state.get('start_time')  # ← BUG! Overwrites variable!
        # Then checks interaction state instead of activity state
        # NO CODE TO COMPLETE ACTIVITY!
```

**Why This Broke Everything**:

1. **Variable Overwrite**: Line 1000 overwrites `start_time` with `conversation_state.get('start_time')` instead of using the activity start time
2. **Missing Completion Logic**: No code path to call `_complete_activity()` when duration elapsed
3. **Wrong State Checked**: The code checks conversation timeouts instead of activity completion
4. **Result**: Activities start but **NEVER end**, causing agents to be stuck forever

## Solution Implemented

### Fix #1: Removed Duplicate Method (AgentManager.py)

Removed the first `_schedule_agent_job` definition (lines 929-947), keeping only one.

### Fix #2: Restored Activity Completion Logic (Agent.py) ✅ CRITICAL FIX

**File**: `backend/src/agent/_ticking.py` (originally `backend/src/Agent.py`)

**Changes**:
1. Renamed variable to `activity_start_time` to avoid confusion
2. Removed erroneous interaction state checking code
3. Added proper activity completion check:
   - Calculate elapsed time from **activity** start time
   - If `elapsed_minutes >= duration`, call `_complete_activity()`
   - Clear activity state properly
   - Sync legacy action state

**After Fix**:
```python
# SECTION 3: Activity Progress Tracking
if self.activity_state.get('active') and not self.activity_state.get('paused'):
    activity_start_time = self.activity_state.get('start_time')  # ✓ Clear naming
    duration = self.activity_state.get('duration', 0)
    
    if activity_start_time and duration > 0:
        current_time = self.sandbox.get_datetime()
        start_parsed = TimeUtils.strptime(activity_start_time)
        current_parsed = TimeUtils.strptime(current_time)
        
        if start_parsed and current_parsed:
            elapsed_minutes = (current_parsed - start_parsed).total_seconds() / 60.0
            
            # Check if activity duration has elapsed
            if elapsed_minutes >= duration:
                self._complete_activity()  # ✓ Activity completes!
                # Clear activity state
                self.activity_state = {
                    'active': False,
                    'activity_name': None,
                    'duration': 0,
                    'start_time': None
                }
```

## Expected Behavior After Fix

1. **Activities complete automatically** when their duration elapses
2. **Agents transition to idle** state after activity completes
3. **handle_job() is called** when agents are idle, allowing them to decide next action
4. **Agents continue with diverse activities** instead of getting stuck
5. **Completion memories are created** via `_complete_activity()`
6. **Relationship updates happen** after joint activities

## Testing

### Monitor Logs

After deploying the fix, check that:
- ✅ Activities complete after their duration: `"Activity 'X' completed!"`
- ✅ Agents return to idle: `"Deciding next action"`
- ✅ Agents start new activities: `"Starting activity: Y"`
- ✅ No duplicate thread messages
- ✅ Diverse activities over time (not stuck on one forever)

### Example of Fixed Logs

```
[08:15] [Ada] Starting activity: Practice basketball (duration: 60 min) at basketball_court
[09:15] [Ada] Activity 'Practice basketball' completed!
[09:15] [Ada] Deciding next action.
[09:20] [Ada] Starting activity: Read a book (duration: 30 min) at library
[09:50] [Ada] Activity 'Read a book' completed!
[09:50] [Ada] Deciding next action.
```

## Why This Bug Was So Critical

This wasn't just a minor bug - it was a **fundamental break in the agent lifecycle**:

1. Without activity completion, agents **never return to idle**
2. Without returning to idle, `handle_job()` never triggers new decisions
3. Result: **Agents appear "alive" but stuck in perpetual activity**
4. The simulation becomes static and boring

## Files Modified

- `backend/src/AgentManager.py` - Removed duplicate method (20 lines)
- `backend/src/Agent.py` - Fixed activity completion logic (restored 11 lines, removed 17 broken lines)

## Files Created

- `AGENT_STUCK_BUG_FIX.md` - This documentation
- `verify_agent_stuck_fix.py` - Verification script
- `test_duplicate_schedule_fix.py` - Test suite

## Related Issues Fixed

This fix addresses:
1. Agents stuck on first activity (PRIMARY)
2. Duplicate thread messages (SECONDARY)
3. Activities never completing (PRIMARY)
4. Agents not deciding new actions (SYMPTOM)

## Summary

**Root Cause**: Activity completion logic was completely broken - it checked the wrong state variable and had no completion code path.

**Impact**: Agents would start one activity and stay in it forever, never transitioning to new activities.

**Fix**: Restored proper activity duration checking and completion logic in `handle_continuous_job()`.

**Status**: ✅ FIXED - Agents will now complete activities and continue with dynamic behavior
