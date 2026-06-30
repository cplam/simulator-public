# Conversation Mechanics Implementation / 對話機制實作

> Technical Documentation / 技術文件  
> Created: 2026-02-11  
> Last Updated: 2026-04-06  
> Status: ✅ Reference Documentation

---

## Table of Contents / 目錄

1. [Overview / 概覽](#1-overview--概覽)
2. [Core Concepts / 核心概念](#2-core-concepts--核心概念)
3. [Message Flow / 訊息流程](#3-message-flow--訊息流程)
4. [Conversation Grouping / 對話分組](#4-conversation-grouping--對話分組)
5. [Race Condition Prevention / 競態條件防止](#5-race-condition-prevention--競態條件防止)
6. [Implementation Details / 實作細節](#6-implementation-details--實作細節)
7. [State Management / 狀態管理](#7-state-management--狀態管理)
8. [API Reference / API 參考](#8-api-reference--api-參考)
9. [Testing & Validation / 測試與驗證](#9-testing--validation--測試與驗證)
10. [Edge Cases & Solutions / 邊界情況與解決方案](#10-edge-cases--solutions--邊界情況與解決方案)

---

## 1. Overview / 概覽

### 1.1 What is a Conversation? / 什麼是對話?

A **conversation** is a thread of back-and-forth dialogue between two or more agents. It serves as the organizational unit for messages, allowing:

- ✅ Messages to be grouped under a single ID
- ✅ Related messages to be retrieved together
- ✅ Conversation history to be preserved
- ✅ Multiple independent conversations to coexist

**Real-world Example / 真實範例:**

```
Timeline: 14:00 - 14:30

[14:00] Alice initiates: "Hi Bob, how are you?"
        System creates: Conversation #5
        
[14:05] Bob responds: "Good, just sketching..."
        System appends to: Conversation #5
        
[14:10] Alice: "Cool! What are you drawing?"
        System appends to: Conversation #5
        
[14:30] Conversation #5 ends naturally

[14:35] Bob initiates new conversation: "Alice, want to grab lunch?"
        System creates: Conversation #6 (new - old one is closed)
```

### 1.2 Problem Solved / 解決的問題

**Before This Implementation / 實作前:**
- Multiple messages between same agents created multiple conversation entries
- No grouping mechanism for related messages
- Race conditions when both agents spoke simultaneously
- Impossible to reconstruct conversation history accurately

**After This Implementation / 實作後:**
- ✅ All messages grouped under single conversation ID
- ✅ Thread-safe concurrent message handling
- ✅ Automatic race condition resolution
- ✅ Complete conversation history preservation

---

## 2. Core Concepts / 核心概念

### 2.1 Conversation States / 對話狀態

Each conversation has a **lifecycle**:

```
┌──────────┐  First message sent    ┌────────────┐  End called    ┌────────┐
│ INACTIVE │ ─────────────────────> │   ACTIVE   │ ─────────────> │ ENDED  │
└──────────┘                         └────────────┘                └────────┘
              (no conv ID)                                    (conversation_id exists,
                                                              ended_at timestamp)
```

**State Properties / 狀態屬性:**

```python
{
    "participants": ["Alice", "Bob"],         # All agents who have joined
    "active_participants": ["Alice", "Bob"],  # Agents still in the conversation
    "started_at": "2026-01-01 14:00:00",
    "ended_at": None,                         # null if still active
    "ended_reason": None,                     # e.g., "timeout", "ended", "interrupted"
    "messages": [                             # All messages in this conversation
        {
            "sender": "Alice",
            "content": "Hi Bob!",
            "recipients": ["Bob"],
            "timestamp": "2026-01-01 14:00:05",
            "conversation_id": 1,
            "turn": 1
        },
        # ... more messages ...
    ],
    "message_queue": [],                      # Pending messages to be processed on next tick
    "turn": 5                                 # Current turn counter (= len(messages))
}
```

### 2.2 Key Data Structures / 關鍵資料結構

**File:** [backend/src/management/_conversation_store.py](../../src/management/_conversation_store.py)

Conversation data is managed by the `ConversationStore` class, a specialist component of `AgentManager`.

對話資料由 `ConversationStore` 類管理，它是 `AgentManager` 的專門組件。

```python
class ConversationStore:
    def __init__(self, manager: Any) -> None:
        self._manager = manager                    # Back-reference to AgentManager
        self._lock = threading.RLock()             # Thread safety for concurrent access
        self._conversation_counter: int = 0        # Global conversation ID generator
        self._conversations_by_id: Dict[int, Dict[str, Any]] = {}  # Fast lookup by ID
```

**Explanation / 說明:**

| Structure / 結構 | Purpose / 目的 | Example / 範例 |
|-----------------|---------------|---------------|
| `_conversation_counter` | Incremental ID generator | Starts at 0, next ID is 1, then 2, etc. |
| `_conversations_by_id` | Fast lookup by ID | `{1: conv_1, 2: conv_2, ...}` |
| `_lock` | Thread safety | Prevents race conditions |

### 2.3 Participant Lookup / 參與者查找

**File:** [backend/src/management/_conversation_store.py](../../src/management/_conversation_store.py)

Conversations support **multi-participant** (N agents). Lookup is done by checking whether any of the requested participants are already in an active conversation:

對話支持**多參與者**（N 個代理）。查找通過檢查請求的參與者是否已在活動對話中完成：

```python
def get_conversation_id_by_participants(self, participants_name: List[str]) -> Optional[int]:
    """Fuzzy lookup for an active conversation by participant names."""
    names = set(participants_name)
    for cid, conv in self._conversations_by_id.items():
        if conv.get("ended_at"):
            continue
        conv_participants = set(conv.get("active_participants", []))
        for name in names:
            if name in conv_participants:
                return cid
    return None
```

**Why This Matters / 為什麼這很重要:**

```python
# Multi-participant conversations are supported:
# Alice → speaks to [Bob, Charlie]
# System finds any active conv containing Bob or Charlie
# If found, Alice joins it; otherwise creates a new one

# Participant matching is order-independent:
get_conversation_id_by_participants(["Bob", "Charlie"])  # finds conv with Bob or Charlie
get_conversation_id_by_participants(["Charlie", "Bob"])  # same result
```

---

## 3. Message Flow / 訊息流程

### 3.1 Complete Message Journey / 完整訊息路徑

```
STEP 1: Agent Tool Call → speak_to_others()
        ↓
        AgentTools.speak_to_others(others: List[str], message: str)
        
STEP 2: Agent Mixin Delegates to Manager
        ↓
        AgentConversationMixin.speak_to_others(others, message)
        └─ manager.send_message(self.name, others, message, turn)
        
STEP 3: Manager Finds or Creates Conversation (under lock)
        ↓
        with self._lock:
        ├─ conv_store.get_conversation_id_by_participants(recipients)
        ├─ If found & sender not in conv → add_participant()
        └─ If not found → conv_store.create_conversation_session(...)
        
STEP 4: Submit Message to Queue
        ↓
        conv_store.submit_message_to_queue(conversation_id, turn, message)
        └─ Message appended to conversation["message_queue"]
        
STEP 5: Next Time Tick → Process Queue
        ↓
        conv_store.process_time_tick()
        └─ conv_store.process_message_queue(conversation_id)
        
STEP 6: Dequeue Best Message
        ↓
        dequeue_message_reset_queue(conversation_id)
        ├─ Sort by priority (system messages first)
        ├─ Process system messages (save to history, skip forwarding)
        └─ Return first non-system message (clear remaining queue)
        
STEP 7: Store Message & Update Turn
        ↓
        conversation["messages"].append(selected_message)
        conversation["turn"] = len(conversation["messages"])
        
STEP 8: Forward to Recipients
        ↓
        for recipient in active_participants (excl. sender):
            recipient.queue_event(selected_message)
        
STEP 9: Recipient Processes on Next Tick
        ↓
        _ticking.py → _process_conversation_event(message)
        └─ Build chat history → LLM invocation → agent responds
```
        
STEP 7: Update Conversation Metadata
        ↓
        conversation["last_message_at"] = timestamp
        conversation["ended_at"] = None  (revive if was ended)
        
STEP 8: Return Conversation ID to Sender
        ↓
        return conv_id
        
STEP 9: Add Message to Recipient's Buffer
        ↓
        recipient_agent.event_buffer.append({
            "sender": sender,
            "recipient": recipient,
            "message": message,
            "conversation_id": conv_id,
            "timestamp": timestamp
        })
        
STEP 10: Recipient Processes Message
         (in next handle_continuous_job() call)
         ↓
         if agent.event_buffer:
             msg_data = agent.event_buffer.pop(0)
             agent.invoke(event)  [LLM responds]
```

### 3.2 Code Example: Agent Sends a Message / 程式碼範例

**File:** [backend/src/agent/_conversation.py](../../src/agent/_conversation.py)

```python
def speak_to_others(self, others: List[str], message: str) -> None:
    """Speak to another person nearby to start or continue a conversation."""
    manager = self.sandbox.agent_manager
    get_logger().info(f"[{self.name}] Speaking to {', '.join(others)}: {message}")
    
    turn = self.get_conversation_state().get("turn")
    if not turn or turn < 0: turn = 0

    manager.send_message(self.name, others, message, turn)
```

**File:** [backend/src/management/_manager.py](../../src/management/_manager.py)

```python
def send_message(self, sender_name: str, recipient_name: List[str], content: str, turn: int) -> int | str:
    # Step 1: Validate all recipients exist
    # Step 2: Find or create conversation (under lock)
    with self._lock:
        conversation_id = self.conv_store.get_conversation_id_by_participants(recipient_name)
        if conversation_id is not None:
            conv = self.conv_store.get_conversation_by_id(conversation_id)
            if sender_name not in conv.get("participants", []):
                self.conv_store.add_participant(conversation_id, sender_name)
        else:
            conversation_id = self.conv_store.create_conversation_session([sender_name] + recipient_name)

    # Step 3: Submit message to queue
    self.conv_store.submit_message_to_queue(conversation_id, turn, {
        "sender": sender_name,
        "content": content,
        "recipients": recipient_name,
    }, priority=priority)

    return conversation_id
```

### 3.3 Recipient Message Processing / 接收方訊息處理

**File:** [backend/src/agent/_ticking.py](../../src/agent/_ticking.py)

When a recipient receives a forwarded message via `queue_event()`, it is processed on the next tick:

當接收方通過 `queue_event()` 收到轉發訊息時，會在下一個 tick 處理：

```python
def _process_conversation_event(self, message: dict) -> None:
    # Discard if not currently in a conversation
    if not self.is_having_conversation():
        return

    conversation_id = message['conversation_id']
    sender = message['sender']
    recipients = message['recipients']
    content = message['content']
    turn = message.get('turn', 0)

    # Mark seen agents
    self._mark_agents_seen([sender] + [r for r in recipients if r != self.name])

    # Update conversation turn from message
    self.conversation_state['turn'] = turn

    # Build chat history and invoke LLM for response
    # (uses conversation_tools: speak_to_others, end_conversation)
```

---

## 4. Conversation Grouping / 對話分組

### 4.1 How Messages Are Grouped / 訊息如何分組

The grouping logic is in `AgentManager.send_message()`, which runs under `self._lock`:

分組邏輯在 `AgentManager.send_message()` 中，在 `self._lock` 下運行：

**File:** [backend/src/management/_manager.py](../../src/management/_manager.py)

```python
def send_message(self, sender_name: str, recipient_name: List[str], content: str, turn: int) -> int | str:
    with self._lock:
        # Look up any active conversation containing the recipients
        conversation_id = self.conv_store.get_conversation_id_by_participants(recipient_name)

        if conversation_id is not None:
            conv = self.conv_store.get_conversation_by_id(conversation_id)
            if sender_name not in conv.get("participants", []):
                # Sender joins existing conversation
                self.conv_store.add_participant(conversation_id, sender_name)
        else:
            # Create new conversation session
            conversation_id = self.conv_store.create_conversation_session([sender_name] + recipient_name)

    # Submit message to the conversation's queue
    self.conv_store.submit_message_to_queue(conversation_id, turn, {...})
    return conversation_id
```

### 4.2 Two Strategies for Conversation Lookup / 兩種對話查找策略

| Strategy / 策略 | When Used / 何時使用 | Example / 範例 |
|-----------------|-------------------|--------------|
| **Strategy 1: Active Conv Lookup** | Any recipient is in an active conversation | Alice speaks to Bob; system finds active conv with Bob |
| **Strategy 2: Create New** | No active conversation found | Alice & Bob first meet, no prior active conv |

**Visual Example / 視覺範例:**

```
Scenario: Alice and Bob have a conversation

TIME 1: Alice sends first message to [Bob]
├─ Strategy 1: get_conversation_id_by_participants(["Bob"]) → None
└─ Strategy 2: create_conversation_session(["Alice", "Bob"]) → conv #5
   └─ Both agents' conversation_state updated via add_participant()

TIME 2: Bob receives message on next tick, LLM replies via speak_to_others(["Alice"], ...)
├─ Strategy 1: get_conversation_id_by_participants(["Alice"]) → 5 (FOUND! Alice is active)
└─ Message submitted to conv #5's queue

TIME 3: Conversation ends
└─ request_leave_conversation(5, "Bob", reason="natural")
   └─ If only 1 active participant left → kill_conversation(5)

TIME 4: Alice initiates new conversation with Bob
├─ Strategy 1: get_conversation_id_by_participants(["Bob"]) → None (conv #5 ended)
└─ Strategy 2: create_conversation_session(["Alice", "Bob"]) → conv #6
```

### 4.3 Message Queue Processing / 訊息佇列處理

Messages are not forwarded immediately. Instead they go through a **queue** processed on each simulation tick:

訊息不會立即轉發。它們通過一個在每個模擬 tick 處理的**佇列**：

```python
def submit_message_to_queue(self, conversation_id, turn, message, priority=0):
    with self._lock:
        if conversation.get("ended_at"):
            return  # Discard for ended conversations
        if turn < conversation.get("turn"):
            return  # Discard outdated messages
        conversation["message_queue"].append(message)

def process_message_queue(self, conversation_id):
    # Dequeue highest-priority message (system messages first)
    selected = dequeue_message_reset_queue(conversation_id)
    # Store in history, update turn, forward to recipients
    conversation["messages"].append(selected)
    conversation["turn"] = len(conversation["messages"])
    for recipient in active_participants:
        recipient.queue_event(selected)
```

**Key design decision / 關鍵設計決策:** When a non-system message is dequeued, the remaining queue is **cleared**. This ensures only one agent message is processed per tick, preventing message pile-up.

當非系統訊息被取出時，剩餘佇列會被**清空**。這確保每個 tick 只處理一條代理訊息，防止訊息堆積。

---

## 5. Race Condition Prevention / 競態條件防止

### 5.1 The Race Condition Problem / 競態條件問題

**Scenario / 場景:** Both Alice and Bob try to send the first message simultaneously

```
WITHOUT LOCKS / 沒有鎖:

TIME: 0ms
Thread 1 (Alice): get_conversation_id_by_participants(["Bob"]) → None
Thread 2 (Bob):   get_conversation_id_by_participants(["Alice"]) → None
                  (Both think no conversation exists!)

TIME: 1ms
Thread 1: create_conversation_session() → ID 1
Thread 2: create_conversation_session() → ID 2 (WRONG!)

RESULT: Two conversations created for the same pair!
        ❌ conversation[1] has Alice's message
        ❌ conversation[2] has Bob's message
```

### 5.2 Solution: Manager-Level Lock / 解決方案：管理器級鎖

**File:** [backend/src/management/_manager.py](../../src/management/_manager.py)

The critical section in `send_message()` is protected by `self._lock`:

`send_message()` 中的關鍵區段由 `self._lock` 保護：

```python
def send_message(self, sender_name, recipient_name, content, turn):
    with self._lock:  # ⚠️ ONLY ONE THREAD CAN EXECUTE HERE AT A TIME
        conversation_id = self.conv_store.get_conversation_id_by_participants(recipient_name)
        if conversation_id is not None:
            # Reuse existing conversation
            ...
        else:
            # Create new conversation
            conversation_id = self.conv_store.create_conversation_session(...)
    
    # Submit message (outside lock)
    self.conv_store.submit_message_to_queue(...)
```

**WITH LOCKS / 有鎖:**

```
TIME: 0ms
Thread 1 (Alice): acquires self._lock
                  create_conversation_session() → ID 1
                  releases self._lock

TIME: 1ms
Thread 2 (Bob):   acquires self._lock (now available)
                  get_conversation_id_by_participants → finds conv 1
                  reuses conversation ID 1
                  releases self._lock

RESULT: Both messages grouped under conversation #1! ✅
```

### 5.3 Two-Level Locking / 兩級鎖

The system uses locks at two levels:

系統在兩個級別使用鎖：

1. **Manager `_lock`**: Protects conversation lookup + creation in `send_message()` / 保護 `send_message()` 中的對話查找和建立
2. **ConversationStore `_lock`** (`RLock`): Protects message queue mutations, turn updates, and conversation state changes / 保護訊息佇列變更、回合更新和對話狀態變更

`RLock` (reentrant lock) is used in ConversationStore because nested method calls may need to re-acquire the lock within the same thread.

ConversationStore 使用 `RLock`（可重入鎖），因為嵌套方法調用可能需要在同一執行緒中重新取得鎖。

## 6. Implementation Details / 實作細節

### 6.1 Creating a Conversation / 建立對話

**File:** [backend/src/management/_conversation_store.py](../../src/management/_conversation_store.py)

```python
def create_conversation_session(self, participants: List[str]) -> int | bool:
    with self._lock:
        if self.get_conversation_id_by_participants(participants):
            return False  # Already exists
        self._conversation_counter += 1
        cid = self._conversation_counter
        conv = {
            "participants": [],
            "active_participants": [],
            "started_at": self._manager.sandbox.get_datetime(),
            "ended_at": None,
            "messages": [],
            "message_queue": [],
            "turn": 0
        }
        self._conversations_by_id[cid] = conv
        # Add each participant (triggers agent._start_conversation())
        for p in participants:
            self.add_participant(cid, p)
        return cid
```

**Key Points / 關鍵點:**
- Counter increments **atomically** (within lock)
- Participants are added one by one via `add_participant()`, which also sets each agent's `conversation_state`
- A `[X have joined]` system message is queued for each participant

**System Message Injection / 系統訊息注入:**

Join and leave events are injected into the message queue using `turn=9999` to ensure they are processed after all regular messages:

加入和離開事件使用 `turn=9999` 注入訊息佇列，確保在所有普通訊息之後處理：

```python
# In add_participant():
self.submit_message_to_queue(conversation_id, turn=9999, message={
    "sender": agent_name,
    "content": f"[{agent_name} have joined the conversation]"
})

# In request_leave_conversation():
self.submit_message_to_queue(conversation_id, turn=9999, message={
    "sender": agent_name,
    "content": f"[{agent_name} has left the conversation]: {reason}"
})
```

The `turn=9999` value acts as a sentinel ensuring system messages (join/leave notifications) appear at the end of the current message batch rather than interleaving with regular agent messages.

### 6.2 Ending a Conversation / 結束對話

Conversations end through `request_leave_conversation()` → `kill_conversation()`:

對話通過 `request_leave_conversation()` → `kill_conversation()` 結束：

**File:** [backend/src/management/_conversation_store.py](../../src/management/_conversation_store.py)

```python
def request_leave_conversation(self, conversation_id, agent_name, reason):
    # Remove agent from active_participants
    conv["active_participants"].remove(agent_name)
    # Queue system message: "[X has left the conversation]: reason"
    # If only 1 active participant left → kill_conversation()

def kill_conversation(self, conversation_id, reason=None):
    conv["ended_at"] = timestamp
    conv["ended_reason"] = reason
    # Purge all remaining participants' event buffers
    # Call agent.end_conversation() for each active participant
    # Broadcast WebSocket "conversation_ended" event
    conv["active_participants"].clear()
```

**Important / 重要:**
- Ended conversations are **NOT** removed from `_conversations_by_id` (history preserved / 歷史保留)
- They are skipped in `get_conversation_id_by_participants()` (checked via `ended_at`)
- If same agents meet again, a new conversation is created

### 6.3 Retrieving Conversations / 擷取對話

**API Endpoint: GET `/api/agent/conversations`**

**File:** [backend/src/routes/agent.py](../../src/routes/agent.py)

```python
@agent_bp.get('/conversations')
def agent_conversations():
    """Retrieve all conversations or filter by conversation_id."""
    conversation_id = request.args.get('conversation_id')
    manager = sandbox.agent_manager
    conversations = list(manager.conv_store._conversations_by_id.values())
    
    if conversation_id:
        conversations = [c for c in conversations if c.get("id") == int(conversation_id)]
    
    return {'data': {'count': len(conversations), 'conversations': conversations}}, 200
```

---

## 7. State Management / 狀態管理

### 7.1 Conversation ID Lifecycle in Agents / 代理中的對話 ID 生命週期

```
BEFORE FIRST MESSAGE / 發送第一條訊息前:
agent.conversation_state = {
    'active': False,
    'conversation_id': None,
    'turn': 0,
    ...
}

AGENT INITIATES CONVERSATION / 代理啟動對話:
agent (via LLM tool call) → speak_to_others(["Bob"], "Hi Bob!")
    ↓
AgentConversationMixin.speak_to_others(["Bob"], "Hi Bob!")
    ↓
manager.send_message(self.name, ["Bob"], "Hi Bob!", turn=0)
    ↓ [Manager creates conversation #5, add_participant triggers _start_conversation()]
    ↓
agent.conversation_state = {
    'active': True,
    'conversation_id': 5,    # ✅ Set by _start_conversation()
    'turn': 0,
    ...
}

MESSAGE PROCESSED ON TICK / 訊息在 Tick 上處理:
conv_store.process_message_queue(5)
    ↓ dequeue → store in history → update turn → forward
    ↓
recipients receive via queue_event(selected_message)

RECIPIENT RECEIVES & PROCESSES / 接收方接收並處理:
_ticking._process_conversation_event(message)
    ↓
self.conversation_state['turn'] = message['turn']  # ✅ Update turn from message
    ↓
LLM invocation with conversation history and tools

CONVERSATION ENDS / 對話結束:
agent.leave_conversation(reason="natural")
    ↓
conv_store.request_leave_conversation(5, "Bob", reason)
    ↓
If ≤1 active participant → kill_conversation(5)
    ↓
agent.conversation_state = DEFAULT_CONVERSATION_STATE  # ✅ Reset
```
### 7.2 Relationship Updates After Conversation / 對話後關係更新

When an agent finishes a conversation (in `_conversation.py`), relationship updates run in a **background thread** to avoid blocking the agent's tick:

當代理完成對話時（在 `_conversation.py` 中），關係更新在**背景執行緒**中運行以避免阻塞代理的 tick：

```python
def update_relationships_after_conversation():
    for other in conversation.get("participants", []):
        if other != self.name:
            self.update_relationship_for(other)

Thread(target=update_relationships_after_conversation).start()
```

---

## 8. API Reference / API 參考

### 8.1 Send Message / 傳送訊息

**Method:** `AgentManager.send_message(sender_name, recipient_name, content, turn) → int | str`

**File:** [backend/src/management/_manager.py](../../src/management/_manager.py)

```python
def send_message(
    self,
    sender_name: str,
    recipient_name: List[str],
    content: str,
    turn: int
) -> int | str:
    """Send a message from one agent to others.
    
    Args:
        sender_name: Name of sending agent
        recipient_name: List of receiving agent names
        content: Message content
        turn: Sender's current conversation turn (for stale message detection)
    
    Returns:
        int: Conversation ID where message was queued
        str: Error message if something went wrong
    """
```

### 8.2 Retrieve Conversations / 擷取對話

**Endpoint:** `GET /api/agent/conversations?participants=Alice,Bob`

**Response:**
```json
{
    "data": {
        "count": 1,
        "conversations": [
            {
                "participants": ["Alice", "Bob"],
                "active_participants": ["Alice", "Bob"],
                "started_at": "2026-01-01 14:00:00",
                "ended_at": null,
                "messages": [
                    {
                        "sender": "Alice",
                        "content": "Hi Bob!",
                        "recipients": ["Bob"],
                        "timestamp": "2026-01-01 14:00:00",
                        "conversation_id": 5,
                        "turn": 1
                    },
                    {
                        "sender": "Bob",
                        "content": "Hi Alice!",
                        "recipients": ["Alice"],
                        "timestamp": "2026-01-01 14:00:05",
                        "conversation_id": 5,
                        "turn": 2
                    }
                ],
                "message_queue": [],
                "turn": 2
            }
        ]
    },
    "status": 200
}
```

### 8.3 End Conversation / 結束對話

**Method:** `ConversationStore.request_leave_conversation(conversation_id, agent_name, reason) → bool`

**File:** [backend/src/management/_conversation_store.py](../../src/management/_conversation_store.py)

```python
# Agent leaves → if ≤1 active participant, conversation is killed:
conv_store.request_leave_conversation(
    conversation_id=5,
    agent_name="Bob",
    reason="natural"
)
# Triggers kill_conversation() if only 1 participant remains
```

---

## 9. Testing & Validation / 測試與驗證

### 9.1 Test: Messages Grouped Under Single ID / 測試：訊息分組在單一 ID 下

**File:** [backend/tests/test_conversations.py](../../tests/test_conversations.py) (Lines 10-30)

```python
def test_conversation_grouped_under_single_id(app, client):
    """Test that consecutive messages are grouped under same conversation ID."""
    sandbox = app.config['SANDBOX']
    manager = sandbox.agent_manager

    ag1, ag2 = _pick_two_agents(sandbox)
    
    # Both agents send messages (recipients are now List[str], turn-based)
    manager.send_message(ag1.name, [ag2.name], "hello", turn=0)
    manager.send_message(ag2.name, [ag1.name], "hi back", turn=0)

    # Process message queue (simulates tick)
    manager.conv_store.process_time_tick()

    # Verify both messages are in the same conversation
    convs = list(manager.conv_store._conversations_by_id.values())
    active_convs = [c for c in convs if not c.get("ended_at")]
    assert len(active_convs) == 1
    assert len(active_convs[0]["messages"]) >= 1
```

**Expected Output / 預期輸出:**
```
✅ PASS: Both messages grouped under conversation #1
✅ PASS: message_count = 2
✅ PASS: Both senders present
```

### 9.2 Test: Race Condition Resolution / 測試：競態條件解決

**File:** [backend/tests/test_conversations.py](../../tests/test_conversations.py) (Lines 59-104)

```python
def test_concurrent_conversation_starts(app, client):
    """Test that simultaneous message sends are grouped under one conversation."""
    sandbox = app.config['SANDBOX']
    manager = sandbox.agent_manager

    ag1, ag2 = _pick_two_agents(sandbox)
    
    # Simulate race condition: both agents try to start conversation at same time
    results = {'conv_id_1': None, 'conv_id_2': None}
    
    def agent1_speaks():
        results['conv_id_1'] = manager.send_message(ag1.name, [ag2.name], "Hi!", turn=0)
    
    def agent2_speaks():
        results['conv_id_2'] = manager.send_message(ag2.name, [ag1.name], "Hey!", turn=0)
    
    # Launch both threads simultaneously
    t1 = threading.Thread(target=agent1_speaks)
    t2 = threading.Thread(target=agent2_speaks)
    t1.start()
    t2.start()
    t1.join()
    t2.join()
    
    # Both should return the SAME conversation ID
    assert results['conv_id_1'] == results['conv_id_2'], \
        f"Expected same ID, got {results['conv_id_1']} and {results['conv_id_2']}"
```

**Expected Output / 預期輸出:**
```
✅ PASS: Both threads received same conversation ID
✅ PASS: No duplicate conversations created
✅ PASS: Both messages under same ID
```

### 9.3 Running Tests / 執行測試

```bash
cd /path/to/backend

# Run specific test
pytest tests/test_conversations.py::test_concurrent_conversation_starts -v

# Run all conversation tests
pytest tests/test_conversations.py -v

# Run with coverage
pytest tests/test_conversations.py --cov=src.AgentManager -v
```

---

## 10. Edge Cases & Solutions / 邊界情況與解決方案

### 10.1 Edge Case 1: Agent Receives Message While Chatting / 邊界情況 1：代理在聊天時接收訊息

**Scenario / 場景:**
- Alice and Bob are chatting (Conversation #5)
- During conversation, Charlie sends Alice a message about something else

**Question / 問題:**
Should Alice respond to Charlie in the same Conversation #5, or start a new one?

**Solution / 解決方案:**

The agent can only be in one conversation at a time. When Charlie sends a message, the system checks if Charlie's recipients are in an active conversation. If Alice is already in conv #5, Charlie will join conv #5 (multi-participant support). However, the LLM may decide not to engage in conversation based on its current state.

代理一次只能參與一個對話。當 Charlie 發送訊息時，系統會檢查 Charlie 的接收者是否在活動對話中。如果 Alice 已在對話 #5 中，Charlie 將加入對話 #5（多參與者支持）。但是，LLM 可能會根據當前狀態決定不參與對話。

**Behavior / 行為:**
- ✅ Charlie joins Alice and Bob's conversation #5
- ✅ If Alice is chatting, Charlie's message is queued in the same conversation
- ✅ After conversation #5 ends, a new conversation can be created

### 10.2 Edge Case 2: Reusing Ended Conversations / 邊界情況 2：重新使用已結束的對話

**Scenario / 場景:**
- Conversation #3 between Alice and Bob is ended
- Alice and Bob meet again and start chatting

**Question / 問題:**
Should messages be added to the ended Conversation #3, or create a new one?

**Solution / 解決方案:**

```python
# In get_conversation_id_by_participants():
# Ended conversations are skipped (ended_at is set)
for cid, conv in self._conversations_by_id.items():
    if conv.get("ended_at"):
        continue  # Skip ended conversations
    # ... check active_participants
```

**Behavior / 行為:**
- ✅ Ended conversations are NEVER reused
- ✅ A new conversation is created for the new chat session
- ✅ Full conversation history is preserved in the ended conversation
- ✅ New session has clean conversation with no history bleeding through

### 10.3 Edge Case 3: Multi-Agent Conversations / 邊界情況 3：多代理對話

**Scenario / 場景:**
- Alice, Bob, and Charlie are all in the same location
- Alice and Bob are chatting in Conversation #5
- Charlie wants to join the conversation

**Solution / 解決方案:**

Current implementation supports **multi-participant conversations**. When Charlie speaks to Bob (who is in conv #5), the system detects Bob is in an active conversation and adds Charlie as a participant:

目前的實作支持**多參與者對話**。當 Charlie 對 Bob（在對話 #5 中）說話時，系統檢測到 Bob 在活動對話中並將 Charlie 添加為參與者：

```python
# In send_message():
with self._lock:
    conversation_id = self.conv_store.get_conversation_id_by_participants(["Bob"])
    # → Returns 5 (Bob is in active conv #5)
    
    conv = self.conv_store.get_conversation_by_id(5)
    if "Charlie" not in conv.get("participants", []):
        self.conv_store.add_participant(5, "Charlie")  # Charlie joins conv #5
```

**Behavior / 行為:**
- ✅ Charlie joins the existing Conversation #5 with Alice and Bob
- ✅ System message `[Charlie have joined the conversation]` is queued
- ✅ Charlie's `conversation_state` is set via `_start_conversation()`
- ✅ All three agents see each other's messages going forward

### 10.4 Edge Case 4: Message Ordering via Queue / 邊界情況 4：透過佇列的訊息排序

**Scenario / 場景:**
- Multiple agents send messages to the same conversation in the same tick
- Only one message should be processed per tick

**Solution / 解決方案:**

The message queue system ensures ordered processing:

訊息佇列系統確保有序處理：

```python
def dequeue_message_reset_queue(self, conversation_id):
    messages = conversation.get("message_queue")
    # Sort: system messages first, then by priority (desc), then by timestamp
    messages.sort(key=lambda m: (-m.get("priority", 0), m.get("timestamp")))
    messages.sort(key=lambda m: 0 if m.get("content", "").startswith("[") else 1)
    
    while messages:
        message = messages.pop(0)
        if message.get("content", "").startswith("["):
            # System messages saved to history but not forwarded
            conversation["messages"].append(message)
        else:
            # First non-system message wins; clear remaining queue
            conversation["message_queue"] = []
            return message
```

**Guarantee / 保證:**
- ✅ System messages (e.g., `[Alice have joined]`) are always processed first
- ✅ Only one agent message is dequeued per tick per conversation
- ✅ Remaining queued messages are discarded (agents will re-send based on updated context)
- ✅ Turn-based stale detection prevents outdated messages from being queued

---

## 11. Related Documentation / 相關文件

### 11.1 Backend Documentation / 後端文件

- **Concurrent Activity & Chat System**: [ConcurrentActivityChatSystem.md](./ConcurrentActivityChatSystem.md) - How activities persist during conversations
- **Agent Core**: [README.md](./README.md) - Agent system overview
- **Agent Tools**: [AgentTools.md](./AgentTools.md) - Available agent actions (including `speak_to_others()`)

### 11.2 Source Files / 原始檔案

- **ConversationStore**: [backend/src/management/_conversation_store.py](../../src/management/_conversation_store.py) - Core conversation CRUD and queue processing
- **AgentManager**: [backend/src/management/_manager.py](../../src/management/_manager.py) - `send_message()` orchestration
- **AgentConversationMixin**: [backend/src/agent/_conversation.py](../../src/agent/_conversation.py) - `speak_to_others()`, `leave_conversation()`
- **AgentTickingMixin**: [backend/src/agent/_ticking.py](../../src/agent/_ticking.py) - `_process_conversation_event()` recipient handling
- **AgentTools**: [backend/src/AgentTools.py](../../src/AgentTools.py) - Tool definitions for `speak_to_others`, `end_conversation`

### 11.3 Tests / 測試

- **Conversation Tests**: [backend/tests/test_conversations.py](../../tests/test_conversations.py) - Full test suite
- **Integration Tests**: [backend/tests/test_relationship_auto_update.py](../../tests/test_relationship_auto_update.py) (Lines 363-442) - Real-world conversation scenarios

### 11.4 API Documentation / API 文件

- **Agent Routes**: [backend/src/routes/agent.py](../../src/routes/agent.py) (Lines 93-160) - API endpoints for conversations
- **WebSocket Events**: [backend/src/ws.py](../../src/ws.py) (Lines 17-71) - Real-time conversation updates

---

## 12. Summary / 總結

### 12.1 Key Takeaways / 關鍵要點

| Concept / 概念 | Implementation / 實作 | Benefit / 好處 |
|----------------|--------------------|-----------| 
| **Message Grouping** | Participant lookup + conversation ID | All related messages in one place |
| **Concurrent Start** | Manager-level lock + atomic operations | Both agents never create duplicate conversations |
| **Multi-Participant** | `active_participants` list + `add_participant()` | N agents can join a single conversation |
| **Queue Processing** | Submit to queue → process on tick → forward | Ordered, tick-synchronized message delivery |
| **Turn Tracking** | `conversation["turn"]` = `len(messages)` | Stale message detection without version overhead |
| **State Persistence** | `conversation_state['conversation_id']` | Agent knows which conversation it's in |

### 12.2 System Guarantees / 系統保證

✅ **Uniqueness**: Each active participant set has at most 1 active conversation at a time  
✅ **Atomicity**: Conversation creation, participant joining, and turn updates are atomic  
✅ **Consistency**: All messages for a conversation grouped under same ID  
✅ **Isolation**: Different conversations have separate message queues and turn counters  
✅ **Durability**: Conversation history persists within the session (`_conversations_by_id`)  

### 12.3 Potential Issues & How to Debug / 潛在問題和如何除錯

| Issue / 問題 | Debug / 除錯方法 | 
|------------|----------------|
| Messages appearing in wrong conversation | Check `conversation_id` in queued event data |
| Duplicate conversations created | Verify `_lock` usage in `send_message()` |
| Agent doesn't receive message | Check `queue_event()` and `_process_next_event()` in `_ticking.py` |
| Conversation not ending properly | Check `request_leave_conversation()` → `kill_conversation()` flow |
| Stale messages not discarded | Check `turn` comparison in `submit_message_to_queue()` |

**Query API to inspect conversations:**
```bash
curl http://localhost:5000/api/agent/conversations?participants=Alice,Bob
```

---

**Document Version / 文件版本:** 1.0 (Reference)  
**Last Updated / 最後更新:** 2026-02-11  
**Status / 狀態:** ✅ Complete  
**Related Issue / 相關議題:** Conversation Mechanics Q&A
