# Vision & Perception System / 視覺與感知系統

This document consolidates all vision and perception documentation: stimulus detection, line of sight mechanics, and interaction rules.

本文件整合所有視覺和感知文件：刺激偵測、視線機制和互動規則。

---

## Table of Contents / 目錄

1. [Vision Circle System / 視野圓系統](#1-vision-circle-system--視野圓系統)
2. [Line of Sight Rules / 視線規則](#2-line-of-sight-rules--視線規則)
3. [Stimulus & Interaction Mechanics / 刺激與互動機制](#3-stimulus--interaction-mechanics--刺激與互動機制)

---

# 1. Vision Circle System / 視野圓系統

## 1.1 Overview / 概覽

Agents use a **360-degree vision circle** to detect other agents. This is a simplified visibility system that doesn't require facing direction.

Agent 使用 **360 度視野圓**來偵測其他 agent。這是一個不需要面向方向的簡化可見性系統。

## 1.2 Detection Criteria / 偵測標準

| Criterion / 標準 | Description / 說明 |
|------------------|-------------------|
| Distance Check / 距離檢查 | Target must be within `vision_radius` (default: 4 units) |
| Line of Sight (LOS) / 視線 | No walls or obstacles block the direct path between agents |

**Implementation / 實作：** `Agent.get_visible_agents()`

```python
def get_visible_agents(self) -> List[str]:
    visible = []
    for other in self.sandbox.agent_manager.agents:
        if other.name == self.name: continue
        
        # 1. Distance Check / 距離檢查
        dist = math.dist(self.current_position, other.current_position)
        if dist > self.vision_radius: continue
        
        # 2. LOS Check / 視線檢查
        if self.sandbox.map.has_line_of_sight(self.current_position, other.current_position):
            visible.append(other.name)
    return visible
```

## 1.3 Configuration Parameters / 配置參數

| Parameter / 參數 | Default / 預設 | Description / 說明 |
|------------------|----------------|-------------------|
| `VISION_RADIUS` | 4 | Detection range in map units |
| `MOVING_SPEED` | 6 | Cells moved per tick during movement |

---

# 2. Line of Sight Rules / 視線規則

## 2.1 Overview / 概覽

The Line of Sight system uses **Bresenham's Line Algorithm** with sophisticated **indoor/outdoor rules**.

視線系統使用 **Bresenham 線演算法**搭配複雜的**室內/室外規則**。

| Factor / 因素 | Description / 說明 |
|---------------|-------------------|
| Distance / 距離 | Vision radius (default: 4 units) |
| Indoor/Outdoor Rules / 室內外規則 | Different visibility rules for indoor vs outdoor areas |
| Entry Passages / 入口通道 | Special handling for doorways and transitions |
| Obstacles / 障礙物 | Bresenham's line algorithm for obstacle detection |

---

## 2.2 Area Type Classification / 區域類型分類

### Indoor Areas / 室內區域

Can only see within the same area (different ID blocks vision).

只能看到相同區域內（不同 ID 會阻擋視線）。

| Area / 區域 | ID |
|-------------|-----|
| Apartment / 公寓 | 100 |
| School / 學校 | 200 |
| Supermarket / 超市 | 300 |
| Sports Center / 運動中心 | 600 |
| Cafe / 咖啡廳 | 700 |
| Library / 圖書館 | 800 |

### Outdoor Areas / 室外區域

Can see across different outdoor areas.

可以看到不同的室外區域。

| Area / 區域 | ID |
|-------------|-----|
| Road / 道路 | 0 |
| Grass / 草地 | 1 |
| Water / 水 | 2 |
| Park / 公園 | 400 |
| Basketball Court / 籃球場 | 500 |
| Bridge / 橋 | 1000 |

---

## 2.3 Visibility Rules / 可見性規則

### Rule 1a: Indoor Area Visibility / 規則 1a：室內區域可見性

When an agent is in an indoor tile (e.g., school id=200):

| Scenario / 情境 | Result / 結果 | Example / 範例 |
|-----------------|---------------|----------------|
| Same area ID / 相同區域 ID | ✅ Can see | 200 → 200 |
| Different area ID / 不同區域 ID | ❌ Blocked | 200 → 100 |
| Sign change (entry) / 符號變化 | ✅ Can see | 200 → -100 |

### Rule 1b: Outdoor Area Visibility / 規則 1b：室外區域可見性

When an agent is in an outdoor tile (e.g., grass id=1):

| Scenario / 情境 | Result / 結果 | Example / 範例 |
|-----------------|---------------|----------------|
| Same area ID / 相同區域 ID | ✅ Can see | 1 → 1 |
| Different outdoor ID / 不同室外 ID | ✅ Can see | 1 → 0 (grass → road) |
| To indoor area / 到室內區域 | ❌ Blocked | 1 → 200 |
| Sign change (entry) / 符號變化 | ✅ Can see | 1 → -100 |

### Rule 2: Entry Passages / 規則 2：入口通道

Any transition with a sign change is **always visible**:

- ✅ Positive → Negative (exiting a building)
- ✅ Negative → Positive (entering a building)
- Overrides all other blocking rules

---

## 2.4 Decision Tree / 決策樹

```
Can Agent A see Agent B? / Agent A 能看到 Agent B 嗎？
│
├─ Sign Changes? (negative ↔ positive)
│  └─ YES → ALLOWED ✅
│
├─ Same Area ID? (ignoring sign)
│  └─ YES → ALLOWED ✅
│
└─ Different Area IDs (same sign)
   │
   ├─ BOTH areas OUTDOOR?
   │  └─ YES → ALLOWED ✅
   │
   └─ ANY area INDOOR?
      └─ YES → BLOCKED ❌
```

---

## 2.5 Implementation / 實作

**Location / 位置:** `backend/src/SandboxMap.py`

#### `_get_area_type_indoor_status(tile_id: int) -> bool`

Determines if a tile ID belongs to an indoor or outdoor area.

#### `_can_traverse(from_tile_id: int, to_tile_id: int) -> bool`

Core logic for determining if traversal between two tiles is allowed.

```python
def _can_traverse(self, from_tile_id: int, to_tile_id: int) -> bool:
    # 1. Sign change (entry): Always allowed
    from_sign = from_tile_id >= 0
    to_sign = to_tile_id >= 0
    if from_sign != to_sign:
        return True
    
    # 2. Same area: Always allowed
    if abs(from_tile_id) == abs(to_tile_id):
        return True
    
    # 3. Different area IDs
    from_is_indoor = self._get_area_type_indoor_status(from_tile_id)
    if from_is_indoor:
        return False  # Indoor can't see different ID
    else:
        to_is_indoor = self._get_area_type_indoor_status(to_tile_id)
        return not to_is_indoor  # Outdoor can see outdoor only
```

#### `has_line_of_sight(start: List[int], end: List[int]) -> bool`

Checks if there's line of sight between two positions using Bresenham's Line Algorithm.

---

## 2.6 Examples / 範例

### Inside a School / 在學校內

```
Position: School (200) classroom
Visible targets:
✅ Another classroom (200) - same building
✅ School entrance (-200) - doorway
❌ Adjacent sports center (600) - through wall
❌ Outside grass (1) - through wall
```

### In a Park / 在公園

```
Position: Park (400)
Visible targets:
✅ Adjacent road (0) - both outdoor
✅ Grass nearby (1) - both outdoor
✅ Park entrance (-400) - doorway
❌ Building across street (200) - building blocks view
```

---

# 3. Stimulus & Interaction Mechanics / 刺激與互動機制

## 3.1 Stimulus Detection During Movement / 移動期間的刺激偵測

### Continuous Monitoring / 持續監控

Agents check their surroundings **every simulation minute** while moving. The system tracks which agents were seen in the previous tick to detect **newly visible agents**.

**Implementation / 實作：** `Agent.handle_continuous_job()`

### Reaction Decision / 反應決策

When an agent sees someone new, the system pauses movement and asks the agent's LLM to decide how to react.

| Decision / 決策 | Tool / 工具 | State Change / 狀態變化 |
|-----------------|-------------|------------------------|
| Stop and Speak / 停下並說話 | `speak_to_others` | `moving` → `chatting` |
| Ignore and Continue / 忽略並繼續 | (text only) | remains `moving` |

---

## 3.2 Message Buffer System / 訊息緩衝區系統

### The Problem / 問題

Early implementations had a critical issue: when Agent A spoke to Agent B, B would immediately respond, creating an **infinite recursion loop**.

### The Solution: Message Queue / 解決方案

Messages are now **queued** rather than processed immediately.

**Flow / 流程：**

```
1. Agent A calls speak_to_others("Bob", "Hi")
   ↓
2. AgentTools.speak_to_others() sets _just_spoke = True
   ↓
3. AgentManager.send_message() adds message to Bob's buffer
   ↓
4. On NEXT tick, Bob's handle_continuous_job() pops the message
   ↓
5. Bob's LLM processes and may reply
   ↓
6. If Bob replies, Alice gets the message in HER next tick
```

### Key Characteristics / 關鍵特性

| Feature / 功能 | Description / 說明 |
|----------------|-------------------|
| One message per tick / 每個 tick 一條訊息 | Prevents overwhelming the agent |
| FIFO processing / FIFO 處理 | Messages are handled in order received |
| Priority processing / 優先處理 | Messages are checked before other actions |

---

## 3.3 Conversation State Management / 對話狀態管理

### State Transitions / 狀態轉換

```
idle → (see agent) → moving → (decide to speak) → chatting → (conversation ends) → idle
```

### The `_just_spoke` Flag / `_just_spoke` 旗標

This flag prevents agents from getting **stuck in chatting state** when they decide not to continue a conversation.

**Logic / 邏輯：**
- Reset before each LLM call
- Set to `True` when `speak_to_others` is called
- If in chatting state but didn't speak → exit to idle

---

## 3.4 Distance Validation / 距離驗證

### Maximum Chat Distance / 最大聊天距離

The system validates distances before allowing interactions. Agents must be within the vision radius to initiate conversations.

### Validation Points / 驗證點

| Point / 點 | Location / 位置 | Action / 動作 |
|------------|-----------------|---------------|
| Before Sending / 發送前 | `AgentTools.speak_to_others()` | Check distance, fail if too far |
| On Receiving / 接收時 | `Agent.invoke()` | Ignore message if sender too far |

---

## 3.5 Complete Interaction Flow Example / 完整互動流程範例

**Scenario / 情境:** Alice is walking to the park. She sees Maya near the bench.

| Minute | Event / 事件 |
|--------|--------------|
| 1 | Alice sees Maya (newly visible) → `decide_on_visual_event(["Maya"])` → LLM decides to speak → `speak_to_others("Maya", "Hi!")` → Message added to Maya's buffer → Alice state → `chatting` |
| 2 | Maya processes Alice's message → LLM replies → `speak_to_others("Alice", "Hello!")` → Message added to Alice's buffer → Maya state → `chatting` |
| 3 | Alice processes reply → LLM decides not to reply → `_just_spoke = False` → State → `idle` |
| 4 | Maya's LLM decides conversation over → `_just_spoke = False` → State → `idle` |

---

## 3.6 Special Mechanics Summary / 特殊機制摘要

| Mechanism / 機制 | Purpose / 目的 | Key Implementation |
|------------------|----------------|-------------------|
| Vision Circle / 視野圓 | 360° agent detection | `Agent.get_visible_agents()` |
| Line of Sight / 視線 | Obstacle blocking | `SandboxMap.has_line_of_sight()` |
| Message Buffer / 訊息緩衝區 | Async communication | `Agent.event_buffer` |
| `_just_spoke` Flag | Prevent stuck states | `Agent._just_spoke` |
| Distance Validation | Realistic interactions | Vision radius distance checks |
| Visual Event Decision | React while moving | `Agent.decide_on_visual_event()` |

---

## 3.7 Common Edge Cases / 常見邊界情況

| Case / 情況 | Handling / 處理 |
|-------------|-----------------|
| Agent moves out of range mid-conversation | Distance validation fails, conversation ends naturally |
| Both agents try to speak simultaneously | Message buffer queuing, both messages delivered in sequence |
| Agent stuck in chatting state | `_just_spoke` flag auto-reset, returns to idle |
| Message arrives while agent is moving | Priority processing, agent decides to stop or continue |

---

## 3.8 Debugging Tips / 除錯提示

```python
# Check Vision System
visible = agent.get_visible_agents()
print(f"{agent.name} can see: {visible}")

# Check Message Buffer
print(f"{agent.name} has {len(agent.event_buffer)} pending messages")

# Check Conversation State
print(f"{agent.name} action: {agent.action_state['action']}")
print(f"Just spoke: {agent._just_spoke}")

# Check Distance Between Agents
dist = math.dist(agent_a.current_position, agent_b.current_position)
print(f"Distance: {dist:.2f} (chat max: 5, vision max: 10)")
```

---

## Testing / 測試

**Location / 位置:** `backend/tests/test_line_of_sight.py`

**Test Coverage / 測試覆蓋:**
- Basic functionality
- Indoor visibility rules
- Outdoor visibility rules
- Entry passages (sign changes)
- Area type detection
- Edge cases

```bash
pytest backend/tests/test_line_of_sight.py -v
# Results: 26 passed, 2 skipped ✅
```
