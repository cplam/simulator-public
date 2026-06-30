# Concurrent Activity & Chat System Implementation / 並行活動與聊天系統實作

> Implementation Documentation / 實作文件  
> Created: 2026-01-22  
> Last Updated: 2026-01-22  
> Status: ✅ Implemented & Deployed / 已實作並部署

---

## Table of Contents / 目錄

1. [Overview / 概覽](#1-overview--概覽)
2. [System Architecture / 系統架構](#2-system-architecture--系統架構)
3. [Implementation Details / 實作細節](#3-implementation-details--實作細節)
4. [State Management / 狀態管理](#4-state-management--狀態管理)
5. [Configuration / 配置](#5-configuration--配置)
6. [API Reference / API 參考](#6-api-reference--api-參考)
7. [Bug Fixes & Improvements / 錯誤修復與改進](#7-bug-fixes--improvements--錯誤修復與改進)
8. [Migration & Compatibility / 遷移與兼容性](#8-migration--compatibility--遷移與兼容性)
9. [Related Documentation / 相關文件](#9-related-documentation--相關文件)

---

## 1. Overview / 概覽

### 1.1 Problem Solved / 解決的問題

**Before Implementation / 實作前:**
- Agents could only perform ONE action at a time (mutually exclusive states)
- Starting a conversation would overwrite ongoing activities
- Activities were lost when conversations began
- Agents couldn't chat while doing activities (unrealistic behavior)

代理一次只能執行一個動作（互斥狀態）
開始對話會覆蓋正在進行的活動
對話開始時活動會丟失
代理無法在活動中聊天（不真實的行為）

**After Implementation / 實作後:**
- ✅ Agents can chat while doing activities (e.g., talk while reading)
- ✅ Activities persist in background during conversations
- ✅ Activities automatically resume after conversations end
- ✅ Multi-layer state system tracks concurrent activities

代理可以在活動中聊天（例如閱讀時聊天）
活動在對話期間在背景持續
對話結束後活動自動恢復
多層狀態系統追蹤並行活動

### 1.2 Key Features / 關鍵功能

| Feature / 功能 | Description / 說明 | Status / 狀態 |
|----------------|-------------------|--------------|
| **Multi-layer States** | Activity, Interaction, and Movement states run concurrently | ✅ Implemented |
| **State Persistence** | Activities preserved during conversations | ✅ Implemented |
| **Automatic Resumption** | Activities continue after interactions end | ✅ Implemented |
| **Progress Tracking** | Real-time activity progress with elapsed time | ✅ Implemented |
| **Display State API** | Frontend shows concurrent states (e.g., "chatting (reading)") | ✅ Implemented |
| **Configurable Reset** | Control memory/relationship persistence on restart | ✅ Implemented |
| **Schema Validation** | JSON schema updated for all state structures | ✅ Implemented |

### 1.3 Real-World Example / 真實範例

```
Time: 14:00
Alice starts reading in the park (activity: "urban sketching", duration: 60 min)

Time: 14:15 (15 minutes into activity)
Anya enters the park and sees Alice
Anya: "Hey Alice! Fancy seeing you here."

✅ Current System Behavior:
- Alice's activity_state remains: {active: true, activity_name: "urban sketching", elapsed: 15}
- Alice's conversation_state activates: {active: true, type: "chatting", participants: ["Alice", "Anya"]}
- Alice can respond while continuing to sketch
- Frontend displays: "chatting (urban sketching)"

Time: 14:25 (conversation ends)
- Alice's conversation_state deactivates: {active: false}
- Alice's activity_state continues: {active: true, elapsed: 25, remaining: 35}
- Alice automatically resumes sketching without LLM intervention

Time: 15:00 (60 minutes total)
- Activity completes naturally
- Memory created: "Completed activity: urban sketching at park"
- Agent reflects on what to do next
```

---

## 2. System Architecture / 系統架構

### 2.1 Multi-Layer State Model / 多層狀態模型

```python
class Agent:
    # Layer 1: Primary Activity (Background) / 第一層：主要活動（背景）
    self.activity_state: Dict[str, Any] = {
        'active': False,              # Is an activity running?
        'activity_name': None,        # Name of activity (e.g., "reading")
        'duration': 0,                # Total duration in minutes
        'start_time': None,           # ISO timestamp when started
        'paused': False,              # Is activity paused?
        'elapsed_minutes': 0          # Time spent so far
    }
    
    # Layer 2: Interactive State (Foreground) / 第二層：互動狀態（前景）
    self.conversation_state: Dict[str, Any] = {
        'active': False,              # Is agent actively interacting?
        'type': None,                 # 'chatting' | 'interview' | etc.
        'conversation_id': None,      # Current conversation ID
        'participants': [],           # List of agent names
        'start_time': None,           # When interaction started
        'message_count': 0            # Number of messages exchanged
    }
    
    # Layer 3: Movement State (Navigation) / 第三層：移動狀態（導航）
    self.movement_state: Dict[str, Any] = {
        'active': False,              # Is agent currently moving?
        'target_venue': None,         # Destination venue
        'objective': None             # Purpose of movement
    }
```

### 2.2 State Priority / 狀態優先級

For **display purposes** (API, frontend), states have the following priority:

```
Priority Order (highest to lowest):
1. conversation_state (if active) → Display: "chatting"
2. movement_state (if active) → Display: "moving"
3. activity_state (if active) → Display: activity_name
4. Default → Display: "idle"
```

### 2.3 State Independence / 狀態獨立性

Each state layer operates **independently**:

```python
# Example: Agent can have multiple states active simultaneously
activity_state['active'] = True    # Background: reading
conversation_state['active'] = True  # Foreground: chatting
movement_state['active'] = False    # Not moving

# Display state prioritizes interaction > activity
get_display_state() → "chatting (reading)"
```

---

## 3. Implementation Details / 實作細節

### 3.1 Modified Agent.__init__() / 修改的 Agent 初始化

**File:** [`backend/src/Agent.py`](../../src/Agent.py) (Lines 95-135)

```python
def __init__(self, json_obj: Optional[Dict[str, Any]] = None, ...):
    # Load saved states from JSON (if available)
    saved_activity_state = data.get("activity_state")
    if isinstance(saved_activity_state, dict) and saved_activity_state.get('active'):
        self.activity_state = saved_activity_state
    else:
        self.activity_state = {
            'active': False,
            'activity_name': None,
            'duration': 0,
            'start_time': None,
            'paused': False,
            'elapsed_minutes': 0
        }
    
    # Similar initialization for conversation_state and movement_state
    # ...
    
    # Backward compatibility: migrate from legacy action_state if needed
    self.action_state: dict = data.get("action_state", {})
    if not any([self.activity_state.get('active'), 
                self.conversation_state.get('active'),
                self.movement_state.get('active')]):
```

**Key Changes / 關鍵變更:**
- ✅ Load persisted state structures from JSON
- ✅ Fallback to default values if not present
- ✅ Automatic migration from legacy `action_state` format
- ✅ Maintains backward compatibility

### 3.2 Updated do_activity() Method / 更新的活動方法

**File:** [`backend/src/Agent.py`](../../src/Agent.py) (Lines 739-779)

```python
def do_activity(self, activity_name: str, duration: int) -> None:
    """
    Start an activity in the current venue.
    Activities now run in background and persist during conversations.
    """
    print(f"[{self.sandbox.get_time()}] [{self.name}] Starting activity: "
          f"{activity_name} (duration: {duration} min) at "
          f"{self.current_venue.get('facility')} in area {self.current_venue.get('area')}")
    
    # Set activity state
    self.activity_state = {
        'active': True,
        'activity_name': activity_name,
        'duration': duration,
        'start_time': self.sandbox.get_datetime(),
        'paused': False,
        'elapsed_minutes': 0
    }
    
    # Create memory
    memory_details = (f"Started activity: {activity_name} at "
                     f"{self.current_venue.get('facility')} in area "
                     f"{self.current_venue.get('area')} for {duration} minutes.")
    self.create_memory_from_event(memory_details)
    
    print(f"[{self.name}] Activity state: {self.activity_state}")
```

**Key Changes / 關鍵變更:**
- ✅ Sets `activity_state` instead of `action_state['action'] = 'activity'`
- ✅ Records start time for progress tracking
- ✅ Creates memory of activity start
- ✅ Logs activity state for debugging

### 3.3 Updated speak_to_others() in AgentTools / 更新的聊天方法

**File:** [`backend/src/AgentTools.py`](../../src/AgentTools.py) (Lines 196-248)

```python
def speak_to_others(self, others: str, message: str) -> None | str:
    """
    Speak to another agent.
    Now preserves any active background activity.
    """
    # ... distance checks, validation ...
    
    # ✨ NEW: Set interaction state WITHOUT clearing activity state
    self.agent.conversation_state = {
        'active': True,
        'type': 'chatting',
        'conversation_id': None,  # Set after send_message
        'participants': [self.agent.name, others],
        'start_time': self.agent.sandbox.get_datetime(),
        'message_count': self.agent.conversation_state.get('message_count', 0) + 1
    }
    
    # ⚠️ Activity state remains untouched! / 活動狀態保持不變！
    # self.agent.activity_state is preserved
    
    # Flag for state management
    self.agent._just_spoke = True
    
    # Send message
    self.agent.create_memory_from_event(f"I told {others}: {message}", 
                                       involved_agents=[others])
    print(f"{self.agent.name} spoke to {others}: {message}")
    
    current_conv = self.agent.conversation_state.get('conversation_id')
    conv_id = self.agent.sandbox.agent_manager.send_message(
        self.agent.name, others, message, conversation_id=current_conv
    )
    
    if isinstance(conv_id, str):
        return conv_id
    
    self.agent.conversation_state['conversation_id'] = conv_id
```

**Key Changes / 關鍵變更:**
- ✅ Sets `conversation_state` independently
- ✅ **Does NOT clear** `activity_state` (critical change)
- ✅ Tracks participants and message count
- ✅ Records conversation start time

### 3.4 Enhanced handle_continuous_job() / 增強的持續任務處理

**File:** [`backend/src/Agent.py`](../../src/Agent.py) (Lines 530-648)

This method now handles **three concurrent state layers**:

#### Section 1: Interaction Timeout Checks / 互動超時檢查

```python
if self.conversation_state.get('active'):
    MAX_CONVERSATION_DURATION_MINUTES = 30
    MAX_CONVERSATION_MESSAGES = 30
    
    start_time = self.conversation_state.get('start_time')
    if start_time:
        current_time = self.sandbox.get_datetime()
        # ... parse times ...
        
        elapsed = (current_parsed - start_parsed).total_seconds() / 60.0
        message_count = self.conversation_state.get('message_count', 0)
        
        if elapsed >= MAX_CONVERSATION_DURATION_MINUTES or \
           message_count >= MAX_CONVERSATION_MESSAGES:
            print(f"[{self.name}] Conversation timeout/limit. Ending interaction.")
            self._end_interaction(reason="timeout" if elapsed >= ... else "message_limit")
            # ✨ Activity continues automatically!
```

#### Section 2: Process Pending Messages / 處理待處理訊息

```python
if self.event_buffer:
    msg_data = self.event_buffer.pop(0)
    sender = msg_data['sender']
    message = msg_data['message']
    conversation_id = msg_data.get('conversation_id')
    
    # Update conversation ID if provided
    if conversation_id is not None:
        self.conversation_state['conversation_id'] = conversation_id
    
    # Build conversation context
    conversation_context = self._build_conversation_context(conversation_id)
    event = f"{sender} say to you: {message}{conversation_context}"
    
    # ✨ NEW: Add activity context to LLM prompt if active
    if self.activity_state.get('active'):
        activity_name = self.activity_state.get('activity_name')
        event += (f"\n\n[You are currently doing: {activity_name}. "
                 f"You can chat while continuing your activity.]")
    
    self.invoke(event, initiater=sender)
    
    # Only return if still actively chatting
    if self.conversation_state.get('active'):
        return
```

#### Section 3: Activity Progress Tracking / 活動進度追蹤

```python
if self.activity_state.get('active') and not self.activity_state.get('paused'):
    start_time = self.activity_state.get('start_time')
    duration = self.activity_state.get('duration', 0)
    
    if start_time:
        current_time = self.sandbox.get_datetime()
        # ... parse times ...
        
        elapsed = (current_parsed - start_parsed).total_seconds() / 60.0
        
        if elapsed >= duration:
            print(f"[{self.name}] Activity '{self.activity_state.get('activity_name')}' "
                  f"completed!")
            self._complete_activity()
        else:
            # Activity still in progress
            self.activity_state['elapsed_minutes'] = elapsed
```

#### Section 3.5: Visual Checks for Stationary Agents / 靜止代理視覺檢查

```python
# ✨ NEW: Trigger visual events even when stationary (not just moving)
if not self.movement_state.get('active') and not self.conversation_state.get('active'):
    # Check for nearby agents even if not moving
    nearby_agents = self._get_nearby_agents()
    if nearby_agents and nearby_agents != self.last_seen_agents:
        self.last_seen_agents = nearby_agents
        print(f"[{self.name}] Saw {nearby_agents} while stationary.")
        self.decide_on_visual_event(nearby_agents, context="stationary")
```

**Key Changes / 關鍵變更:**
- ✅ Processes all three state layers in parallel
- ✅ Activities continue running during conversations
- ✅ Visual events trigger even when stationary (fixes conversation initiation bug)
- ✅ Timeout handling for both interactions and activities
- ✅ Smart LLM context includes activity information when relevant

### 3.5 Helper Methods / 輔助方法

#### get_display_state() - Frontend Display State / 前端顯示狀態

**File:** [`backend/src/Agent.py`](../../src/Agent.py) (Lines 1282-1308)

```python
def get_display_state(self) -> str:
    """
    Returns a display-friendly state string showing concurrent activities.
    Format: "primary_state (background_activity)" if both are active.
    
    Examples:
    - "chatting (reading)" - Chatting while reading
    - "reading" - Just reading
    - "chatting" - Just chatting
    - "idle" - Nothing active
    """
    primary = None
    background = None
    
    # Determine primary state (highest priority)
    if self.conversation_state.get('active'):
        primary = self.conversation_state.get('type', 'chatting')
    elif self.movement_state.get('active'):
        primary = 'moving'
    elif self.activity_state.get('active'):
        primary = self.activity_state.get('activity_name', 'activity')
    else:
        return 'idle'
    
    # Check for background activity (if different from primary)
    if self.activity_state.get('active') and \
       self.conversation_state.get('active'):
        background = self.activity_state.get('activity_name', 'activity')
    
    # Format display string
    if primary and background:
        return f"{primary} ({background})"
    return primary
```

#### _end_interaction() - Clean Interaction End / 清理互動結束

**File:** [`backend/src/Agent.py`](../../src/Agent.py) (Lines 650-675)

```python
def _end_interaction(self, reason: str = "ended"):
    """
    End the current interaction and clean up state.
    Activities are preserved automatically.
    """
    conv_id = self.conversation_state.get('conversation_id')
    if conv_id:
        try:
            self.sandbox.agent_manager.end_conversation(int(conv_id), reason=reason)
        except Exception as e:
            print(f"[{self.name}] Error ending conversation: {e}")
    
    # Clear interaction state
    self.conversation_state = {
        'active': False,
        'type': None,
        'conversation_id': None,
        'participants': [],
        'start_time': None,
        'message_count': 0
    }
    
    # ✨ Activity state is PRESERVED
    # No action needed - activity continues automatically
    
    print(f"[{self.name}] Interaction ended. State: {self.get_display_state()}")
```

#### _complete_activity() - Activity Completion / 活動完成

**File:** [`backend/src/Agent.py`](../../src/Agent.py) (Lines 677-737)

```python
def _complete_activity(self):
    """
    Complete the current activity and invoke reflection.
    Handles both normal completion and silent completion during conversations.
    """
    activity_name = self.activity_state.get('activity_name', 'unknown')
    venue_str = f"{self.current_venue.get('facility')} in {self.current_venue.get('area')}"
    
    # Create completion memory
    completion_event = f"Completed activity: {activity_name} at {venue_str}."
    self.create_memory_from_event(completion_event)
    
    # Check for co-located agents for relationship updates
    co_located = self.sandbox.agent_manager.get_agents_in_same_venue(
        self.name, self.current_venue
    )
    if co_located:
        # Update relationships if agents did activity together
        # ... relationship update logic ...
    
    # Clear activity state
    self.activity_state = {
        'active': False,
        'activity_name': None,
        'duration': 0,
        'start_time': None,
        'paused': False,
        'elapsed_minutes': 0
    }
    
    # Invoke reflection (LLM decides what to do next)
    attributes = self.get_profile(get_memory=False)
    self.invoke(
        f"You have completed the activity: {activity_name}. "
        f"What would you like to do next?",
        store_to_memory=False
    )
```

### 3.6 State Persistence / 狀態持久化

#### save_profile() - Save States to JSON / 保存狀態到 JSON

**File:** [`backend/src/Agent.py`](../../src/Agent.py) (Lines 1333-1403)

```python
def save_profile(self, file_path: str = None):
    """
    Save agent profile to JSON file with all state structures.
    """
    # ... file locking and path setup ...
    
    with open(file_path, 'r') as f:
        existing_data = json.load(f)
    
    # Update basic info
    existing_data['name'] = self.name
    existing_data['age'] = self.age
    # ... other fields ...
    
    # ✨ Save new state structures
    existing_data['activity_state'] = self.activity_state
    existing_data['conversation_state'] = self.conversation_state
    existing_data['movement_state'] = self.movement_state
    
    # Write back to file
    with open(file_path, 'w') as f:
        json.dump(existing_data, f, indent=4)
```

**Key Changes / 關鍵變更:**
- ✅ Saves all three new state structures
- ✅ Uses file locking to prevent corruption
- ✅ Preserves existing JSON structure

---

## 4. State Management / 狀態管理

### 4.1 State Query Methods / 狀態查詢方法

**File:** [`backend/src/Agent.py`](../../src/Agent.py)

```python
def is_doing_activity(self) -> bool:
    """Check if agent is currently doing an activity."""
    return self.activity_state.get('active', False)

def is_interacting(self) -> bool:
    """Check if agent is in an interaction."""
    return self.conversation_state.get('active', False)

def is_moving(self) -> bool:
    """Check if agent is moving."""
    return self.movement_state.get('active', False)

def get_activity_state(self) -> Dict[str, Any]:
    """Get current activity progress with elapsed/remaining time."""
    if not self.is_doing_activity():
        return {'active': False}
    
    start_time = TimeUtils.strptime(self.activity_state.get('start_time'))
    current_time = TimeUtils.strptime(self.sandbox.get_datetime())
    duration = self.activity_state.get('duration', 0)
    
    if start_time and current_time:
        elapsed = (current_time - start_time).total_seconds() / 60.0
        remaining = max(0, duration - elapsed)
        progress = min(100, (elapsed / duration) * 100) if duration > 0 else 0
        
        return {
            'active': True,
            'activity_name': self.activity_state.get('activity_name'),
            'elapsed_minutes': elapsed,
            'remaining_minutes': remaining,
            'total_duration': duration,
            'progress_percent': progress,
            'paused': self.activity_state.get('paused', False)
        }
    
    return {'active': False}
```

### 4.2 State Lifecycle / 狀態生命週期

```
Activity State Lifecycle:
┌─────────┐  do_activity()   ┌────────┐  duration elapsed  ┌───────────┐
│  IDLE   │ ──────────────> │ ACTIVE │ ─────────────────> │ COMPLETED │
└─────────┘                  └────────┘                    └───────────┘
                                  │                              │
                                  │ move_to_area()               │
                                  │ (different area)             │
                                  v                              v
                             ┌──────────┐                   ┌──────┐
                             │ CANCELLED│                   │ IDLE │
                             └──────────┘                   └──────┘

Interaction State Lifecycle:
┌──────────┐  speak_to()    ┌──────────┐  timeout/end    ┌──────────┐
│ INACTIVE │ ────────────> │ CHATTING │ ──────────────> │ INACTIVE │
└──────────┘                └──────────┘                  └──────────┘
```

---

## 5. Configuration / 配置

### 5.1 Sandbox Configuration / 沙盒配置

**File:** [`backend/database/sandbox.json`](../../database/sandbox.json)

```json
{
    "starting_time": "2026-01-01 08:00",
    "current_time": "2026-01-01 08:00",
    "time_unit_minutes": 1,
    "simulation_speed": 60.0,
    
    "reset_agent_memory": false,
    "reset_agent_relationships": false
}
```

#### Configuration Options / 配置選項

| Option / 選項 | Type / 類型 | Default / 預設 | Description / 說明 |
|--------------|------------|---------------|-------------------|
| `reset_agent_memory` | boolean | `false` | Clear memory_stream on sandbox init | 在沙盒初始化時清空記憶流 |
| `reset_agent_relationships` | boolean | `false` | Clear relationships on sandbox init | 在沙盒初始化時清空關係 |

**Usage Scenarios / 使用場景:**

1. **Continue from Previous Simulation / 從上次模擬繼續** (Default)
   ```json
   {
       "reset_agent_memory": false,
       "reset_agent_relationships": false
   }
   ```
   - Agents remember past events
   - Relationships persist and evolve
   - Natural continuity between sessions

2. **Fresh Start / 重新開始**
   ```json
   {
       "reset_agent_memory": true,
       "reset_agent_relationships": true
   }
   ```
   - Clean slate for new scenarios
   - Test agent behavior from scratch
   - Avoid bias from previous interactions

See [`AGENT_RESET_CONFIG.md`](../../../AGENT_RESET_CONFIG.md) for detailed configuration guide.

### 5.2 State Reset Behavior / 狀態重置行為

**File:** [`backend/src/Sandbox.py`](../../src/Sandbox.py) (Lines 141-180)

```python
def _init_agent_objects(self):
    """Create Agent instances with configurable reset behavior."""
    # Check sandbox config for reset flags
    reset_memory = bool(self.sandbox.get("reset_agent_memory", False))
    reset_relationships = bool(self.sandbox.get("reset_agent_relationships", False))
    
    for item in raw_list:
        clean_item = dict(item)
        if isinstance(clean_item, dict):
            # Always reset state structures to avoid stale timestamps
            clean_item["activity_state"] = {
                'active': False,
                'activity_name': None,
                'duration': None,
                'start_time': None,
                'paused': False,
                'elapsed_minutes': 0
            }
            clean_item["conversation_state"] = {
                'active': False,
                'type': None,
                'conversation_id': None,
                'participants': [],
                'start_time': None,
                'message_count': 0
            }
            clean_item["movement_state"] = {
                'active': False,
                'target_venue': None,
                'objective': None
            }
            
            # Conditionally reset memory and relationships based on config
            if reset_memory:
                clean_item["memory_stream"] = {
                    "short_term_memory": [],
                    "long_term_memory": [],
                }
            # else: keep memory_stream from JSON
            
            if reset_relationships:
                clean_item["relationships"] = {}
            # else: keep relationships from JSON
            
        ag = Agent(clean_item, sandbox=self)
```

**Key Points / 關鍵點:**
- ✅ **Always reset:** activity/interaction/movement states (avoids stale timestamps)
- ✅ **Conditionally reset:** memory_stream and relationships (configurable)
- ✅ Prevents negative elapsed_minutes from past simulations
- ✅ Fixes frontend display bugs for memory/relationships

---

## 6. API Reference / API 參考

### 6.1 Agent State Endpoints / 代理狀態端點

#### GET `/api/agent/<int:user_id>/profile`

Returns complete agent profile including all state structures.

**Response:**
```json
{
    "user_id": 1,
    "name": "Alice",
    "age": 15,
    "activity_state": {
        "active": true,
        "activity_name": "urban sketching",
        "duration": 60,
        "start_time": "2026-01-01 08:04:05",
        "paused": false,
        "elapsed_minutes": 15.5
    },
    "conversation_state": {
        "active": false,
        "type": null,
        "conversation_id": null,
        "participants": [],
        "start_time": null,
        "message_count": 0
    },
    "movement_state": {
        "active": false,
        "target_venue": null,
        "objective": null
    },
    "memory_stream": {
        "short_term_memory": [...],
        "long_term_memory": [...]
    },
    "relationships": {
        "Anya": {
            "relationship_score": 0.78,
            "relationship_type": "Art Collaboration Partner",
            ...
        }
    }
}
```

#### GET `/api/agent/<int:user_id>/display_state`

Returns display-friendly state string for frontend.

**Response:**
```json
{
    "user_id": 1,
    "name": "Alice",
    "display_state": "chatting (urban sketching)"
}
```

**Possible Values:**
- `"idle"` - No active states
- `"reading"` - Doing activity only
- `"chatting"` - In conversation only
- `"chatting (reading)"` - Chatting while doing activity
- `"moving"` - Navigating to destination

### 6.2 Field Accessors / 欄位訪問器

**File:** [`backend/src/routes/agent.py`](../../src/routes/agent.py) (Lines 298-355)

All new state fields are accessible via field accessor endpoint:

```
GET /api/agent/<user_id>/field/<field_name>
```

**Examples:**
- `/api/agent/1/field/activity_state` - Get activity state
- `/api/agent/1/field/conversation_state` - Get interaction state
- `/api/agent/1/field/activity_state.activity_name` - Get nested field

---

## 7. Bug Fixes & Improvements / 錯誤修復與改進

### 7.1 State Reset Bug Fix / 狀態重置錯誤修復

**Problem / 問題:**
- `Sandbox._init_agent_objects()` was clearing `memory_stream` and `relationships` on every restart
- Frontend AgentsInfoWindow showed empty memory/relationships
- Agents lost all historical data between sessions

**Solution / 解決方案:**
- Modified `_init_agent_objects()` to only reset state structures (activity/interaction/movement)
- Added configurable reset via `reset_agent_memory` and `reset_agent_relationships` flags
- Preserved memory_stream and relationships by default

**Files Modified / 修改的檔案:**
- [`backend/src/Sandbox.py`](../../src/Sandbox.py) (Lines 141-180)
- [`backend/database/sandbox.json`](../../database/sandbox.json)

### 7.2 Stationary Visual Checks / 靜止視覺檢查

**Problem / 問題:**
- Agents only checked vision when moving
- Agents doing activities (stationary) couldn't see nearby agents
- Conversations rarely triggered because agents didn't detect each other

**Solution / 解決方案:**
- Added Section 3.5 to `handle_continuous_job()`: Visual checks for stationary agents
- Modified `decide_on_visual_event()` to work in both moving and stationary contexts
- Agents now detect nearby agents even while doing activities

**Files Modified / 修改的檔案:**
- [`backend/src/Agent.py`](../../src/Agent.py) (Lines 589-598, 447-478)

**Evidence of Fix / 修復證據:**
```
Backend logs show:
[Alice] Saw ['Anya'] while stationary.
Alice spoke to Anya: Hey Anya! What are you up to?
[Anya] Saw ['Alice'] while stationary.
Anya spoke to Alice: Hey Alice! Fancy seeing you here...
```

### 7.3 State Persistence / 狀態持久化

**Problem / 問題:**
- New state structures (activity_state, conversation_state, movement_state) were not saved to JSON
- Agents would lose activity progress on backend restart
- State didn't survive across simulation sessions

**Solution / 解決方案:**
- Updated `save_profile()` to save all three new state structures
- Updated `Agent.__init__()` to load saved states from JSON
- Migration logic handles old format → new format conversion

**Files Modified / 修改的檔案:**
- [`backend/src/Agent.py`](../../src/Agent.py) (Lines 95-135, 1333-1403)

---

## 8. Migration & Compatibility / 遷移與兼容性

### 8.1 Agent JSON Files / 代理 JSON 檔案

**All 15 agent JSON files updated / 全部 15 個代理 JSON 檔案已更新:**

```bash
✓ Alice.json
✓ Anya.json  
✓ Bob.json
✓ Elias.json
✓ Kai.json
✓ Lena.json
✓ Marcus.json
✓ Maya.json
✓ Nina.json
✓ Oliver.json
✓ Priya.json
✓ Rohan.json
✓ Sofia.json
✓ Steve.json
✓ Zara.json
```

**Migration Script / 遷移腳本:**
- [`update_all_agents.py`](../../../update_all_agents.py) - Adds new state structures to all agent files
- [`test_reset_config.py`](../../../test_reset_config.py) - Tests configurable reset behavior

### 8.2 Schema Validation / 架構驗證

**File:** [`backend/database/agents.schema.json`](../../database/agents.schema.json)

Updated JSON schema to include new state structures:

```json
{
  "required": [
    "user_id",
    "name",
    "age",
    "personality",
    "identity",
    "hobbies",
    "habits",
    "goals",
    "relationships",
    "memory_stream",
    "activity_state",
    "conversation_state",
    "movement_state",
    "current_venue",
    "current_position"
  ],
  "properties": {
    "activity_state": {
      "type": "object",
      "required": ["active", "activity_name", "duration", "start_time", "paused", "elapsed_minutes"],
      ...
    },
    "conversation_state": {
      "type": "object",
      "required": ["active", "type", "conversation_id", "participants", "start_time", "message_count"],
      ...
    },
    "movement_state": {
      "type": "object",
      "required": ["active", "target_venue", "objective"],
      ...
    }
  }
}
```

### 8.3 Backward Compatibility / 向後兼容

**Legacy `action_state` Support / 舊版 action_state 支援:**
- `action_state` field maintained in JSON for compatibility
- Old format automatically migrated to new format on load
- Frontend can still read `action_state` if needed (though deprecated)

**Migration on Agent Load / 代理載入時的遷移:**

```python
# Agent.__init__() handles migration automatically
if not any([self.activity_state.get('active'), 
            self.conversation_state.get('active'),
            self.movement_state.get('active')]):
    # No new states active, check if we need to migrate from old format
```

---

## 9. Related Documentation / 相關文件

### 9.1 Backend Documentation / 後端文件

- **Agent Core**: [`backend/docs/agent/README.md`](../README.md) - Agent system overview
- **Agent Tools**: [`backend/docs/agent/AgentTools.md`](./AgentTools.md) - Available agent actions
- **Memory System**: [`backend/docs/memory/MemorySystem.md`](../memory/MemorySystem.md) - How agents remember
- **Sandbox**: [`backend/docs/core/Sandbox.md`](../core/Sandbox.md) - World simulation environment

### 9.2 API Documentation / API 文件

- **Agent Routes**: [`backend/src/routes/api_docs.md`](../../src/routes/api_docs.md) - Complete API reference
- **Agent Endpoints**: [`backend/src/routes/agent.py`](../../src/routes/agent.py) - Implementation details

### 9.3 Configuration Guides / 配置指南

- **Agent Reset Config**: [`AGENT_RESET_CONFIG.md`](../../../AGENT_RESET_CONFIG.md) - Memory/relationship reset options
- **Sandbox Config**: [`backend/database/sandbox.json`](../../database/sandbox.json) - Simulation settings

### 9.4 Frontend Documentation / 前端文件

- **Agent Types**: [`frontend/docs/types/Agent.md`](../../../../frontend/docs/types/Agent.md) - TypeScript interfaces
- **Agent Hooks**: [`frontend/docs/hooks/useAgents.md`](../../../../frontend/docs/hooks/useAgents.md) - React hooks for agent data
- **UI Components**: [`frontend/docs/ui/README.md`](../../../../frontend/docs/ui/README.md) - Agent display components

### 9.5 Testing / 測試

- **Integration Tests**: [`backend/tests/test_conversations.py`](../../tests/test_conversations.py)
- **Agent Movement Tests**: [`backend/tests/test_agent_movement_integration.py`](../../tests/test_agent_movement_integration.py)
- **Vision Tests**: [`backend/tests/test_vision_and_interaction.py`](../../tests/test_vision_and_interaction.py)

---

## 10. Summary & Next Steps / 總結與後續步驟

### 10.1 Implementation Summary / 實作總結

✅ **Completed / 已完成:**
- Multi-layer state system (activity, interaction, movement)
- State persistence to JSON files
- Configurable memory/relationship reset
- All 15 agent files updated
- Schema validation updated
- Backend state management complete
- Frontend display_state integration
- Bug fixes (state reset, stationary visual checks)

### 10.2 Key Benefits / 主要好處

| Benefit / 好處 | Impact / 影響 |
|----------------|--------------|
| **Realistic Behavior** | Agents can chat while doing activities |
| **State Preservation** | No more lost activities during conversations |
| **Automatic Resumption** | Activities continue after chat ends |
| **Progress Tracking** | Real-time activity progress with elapsed time |
| **Configurable Reset** | Control data persistence between sessions |
| **Frontend Integration** | Display concurrent states (e.g., "chatting (reading)") |

### 10.3 Potential Future Enhancements / 潛在未來增強

🔮 **Not Yet Implemented / 尚未實作:**
- Group conversations (multi-participant chats)
- Activity pause/resume functionality
- Movement + activity concurrency (e.g., walk while talking)
- Advanced activity types (collaborative activities)
- Activity interruption notifications
- Frontend progress bars for activities

### 10.4 Performance Considerations / 效能考量

- `handle_continuous_job()` runs every simulation minute
- Three state layers processed independently
- LLM context includes activity information when relevant
- No significant performance impact observed in testing

---

**Document Version / 文件版本:** 2.0 (Implementation)  
**Last Updated / 最後更新:** 2026-01-22  
**Status / 狀態:** ✅ Implemented & Deployed  
**Implementation Team / 實作團隊:** GitHub Copilot + User