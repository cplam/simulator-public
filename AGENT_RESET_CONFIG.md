# Agent Data Reset Configuration Guide

## Overview
The simulation now supports configurable reset behavior for agent memory and relationships through `sandbox.json`.

## Configuration Options

Add these fields to `backend/database/sandbox.json`:

```json
{
    "reset_agent_memory": false,
    "reset_agent_relationships": false
}
```

### `reset_agent_memory` (boolean)
- **`false`** (default): Agents retain their memory_stream from previous simulations
- **`true`**: Agents start with empty short_term_memory and long_term_memory

### `reset_agent_relationships` (boolean)
- **`false`** (default): Agents retain their relationships from previous simulations
- **`true`**: Agents start with no relationships

## Usage Scenarios

### 1. Continue from Previous Simulation (Default)
```json
{
    "reset_agent_memory": false,
    "reset_agent_relationships": false
}
```
- ✅ Agents remember past events
- ✅ Relationships persist and evolve
- ✅ Natural continuity between sessions
- 📱 Frontend displays all historical data

### 2. Fresh Start
```json
{
    "reset_agent_memory": true,
    "reset_agent_relationships": true
}
```
- ✅ Clean slate for new scenarios
- ✅ Test agent behavior from scratch
- ✅ Avoid bias from previous interactions
- 📱 Frontend shows empty memory/relationships initially

### 3. Keep Relationships, Reset Memories
```json
{
    "reset_agent_memory": true,
    "reset_agent_relationships": false
}
```
- ✅ Agents know each other but forget specific events
- ✅ Useful for testing relationship-based scenarios
- 📱 Frontend shows relationships but no memories

### 4. Keep Memories, Reset Relationships
```json
{
    "reset_agent_memory": false,
    "reset_agent_relationships": true
}
```
- ✅ Agents remember events but not their connections
- ✅ Useful for testing relationship formation
- 📱 Frontend shows memories but no relationships

## What Always Gets Reset
Regardless of configuration, these are **always reset** on simulation start:
- ✅ `activity_state` - No ongoing activities
- ✅ `conversation_state` - No active conversations
- ✅ `movement_state` - No navigation in progress

This prevents stale timestamps and ensures clean state transitions.

## Frontend Behavior
- The AgentsInfoWindow tab will correctly display:
  - **Relationships**: Shows data based on `reset_agent_relationships` setting
  - **Memory Stream**: Shows data based on `reset_agent_memory` setting
- No UI bugs regardless of configuration choice

## Testing
Run the test script to verify configuration:
```bash
cd /Users/automatocti/Documents/ust/course/FYP/simulator
python test_reset_config.py
```

## Example Workflow

### For Development/Testing (Fresh Start)
1. Edit `backend/database/sandbox.json`:
   ```json
   {
       "reset_agent_memory": true,
       "reset_agent_relationships": true
   }
   ```
2. Start backend: `cd backend && python app.py`
3. Agents start with clean state

### For Continuous Simulation (Preserve Data)
1. Edit `backend/database/sandbox.json`:
   ```json
   {
       "reset_agent_memory": false,
       "reset_agent_relationships": false
   }
   ```
2. Start backend: `cd backend && python app.py`
3. Agents continue from where they left off

## Notes
- Changes to `sandbox.json` only take effect when backend restarts
- Agent JSON files are not modified by reset flags (original data preserved)
- You can switch between modes at any time by editing config and restarting
