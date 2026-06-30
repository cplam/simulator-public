# AgentManager Reference / AgentManager 參考文件

> Last update / 最後更新: 2026-04-06

The `AgentManager` coordinates sandbox time-unit notifications with agent behaviors. It is implemented as a **composition-based orchestrator** that delegates to four specialist helpers. The public-facing `AgentManager` in `backend/src/AgentManager.py` is a shim that re-exports from `backend/src/management/`.

`AgentManager` 協調沙盒時間單位通知與代理行為。它以**基於組合的協調器**實現，委派給四個專門的輔助器。`backend/src/AgentManager.py` 中的公開 `AgentManager` 是一個重新匯出自 `backend/src/management/` 的墊片。

---

## Architecture / 架構

The manager delegates to four specialist components in `backend/src/management/`:

管理器委派給 `backend/src/management/` 中的四個專門組件：

| Component / 組件 | File / 檔案 | Responsibility / 職責 |
|------------------|-------------|----------------------|
| `ConversationStore` | `_conversation_store.py` | Atomic conversation CRUD with thread-safe deduplication / 具有執行緒安全去重的原子對話 CRUD |
| `RelationshipUpdater` | `_relationship_updater.py` | LLM-driven relationship scoring / LLM 驅動的關係評分 |
| `NotificationService` | `_notification_service.py` | WebSocket and queue-based event broadcasting / WebSocket 和基於佇列的事件廣播 |
| `SimulationEngine` | `_simulation_engine.py` | Per-minute tick loop and agent job scheduling / 每分鐘 tick 循環和代理任務排程 |

---

## Construction / 建構

```python
from backend.src.AgentManager import AgentManager
manager = AgentManager(sandbox.agent_objects, sandbox=sandbox)
manager.start()
```

The manager accepts any iterable of agent instances plus an optional sandbox reference. When the sandbox is supplied, the manager registers itself as a time-unit listener immediately.

管理器接受任何代理實例的可迭代對象以及可選的沙盒參考。當提供沙盒時，管理器會立即將自己註冊為時間單位監聽器。

---

## Examples / 範例

Below are small, copy-pasteable examples that show common usages of `AgentManager`.

以下是展示 `AgentManager` 常見用法的小型、可複製貼上的範例。

### 1) Basic construction and lifecycle / 基本建構與生命週期

```python
from backend.src.Sandbox import Sandbox
from backend.src.AgentManager import AgentManager

# sandbox is a singleton created elsewhere (app startup)
# 沙盒是在其他地方建立的單例（應用程式啟動時）
sandbox = Sandbox()
manager = AgentManager(sandbox.agent_objects, sandbox=sandbox)

# start background listener thread / 啟動背景監聽執行緒
manager.start()

# ... let the simulation run / 讓模擬運行 ...

# when shutting down / 關閉時
manager.stop()
```

### 2) Synchronous test usage / 同步測試用法

Use `drain_time_notifications()` in tests to consume queue entries on the test thread:

在測試中使用 `drain_time_notifications()` 在測試執行緒上消費佇列項目：

```python
def test_agent_gets_time_tick():
    s = Sandbox()
    s.set_paused(True)
    manager = AgentManager(s.agent_objects, sandbox=s)

    mock_agent = type("A", (), {"handle_job": lambda self, t: setattr(self, "last", t)})()
    manager.agents = [mock_agent]

    unit = s.get_time_unit_minutes()
    s.fast_forward_minutes(unit)

    # Drain on test thread / 在測試執行緒上排空
    manager.drain_time_notifications(timeout=1.0)

    assert hasattr(mock_agent, "last")
```

### 3) WebSocket bridge / WebSocket 橋接

Forward manager notifications to connected WebSocket clients:

將管理器通知轉發給已連接的 WebSocket 客戶端：

```python
@sock.route('/api/agent/manager/time/ws')
def ws_manager_time(ws):
    manager = current_app.config.get('AGENT_MANAGER')
    listener = manager.register_notification_listener()
    try:
        ws.send(json.dumps({'type': 'snapshot', 'notifications': manager.get_recent_notifications()}))
        while True:
            entry = listener.get()
            if entry is None:
                break
            ws.send(json.dumps({'type': 'update', 'notification': entry}))
    finally:
        manager.unregister_notification_listener(listener)
```

---

## Public API / 公開 API

### Time Management / 時間管理

| Method / 方法 | Description / 說明 |
|---------------|-------------------|
| `start()` | Launch a daemon thread for time notifications / 啟動時間通知的守護執行緒 |
| `stop()` | Stop the listener thread and release resources / 停止監聽執行緒並釋放資源 |
| `drain_time_notifications(timeout=None)` | Synchronously consume pending sandbox ticks / 同步消費待處理的沙盒時間刻度 |
| `get_recent_notifications()` | Return recent delivery records (up to 100) / 返回最近的傳遞記錄（最多 100 條）|
| `register_notification_listener()` | Subscribe to the dispatch feed with a queue / 使用佇列訂閱分發饋送 |
| `unregister_notification_listener(queue)` | Unsubscribe from the dispatch feed / 取消訂閱分發饋送 |

### Conversation Methods / 對話方法

| Method / 方法 | Description / 說明 |
|---------------|-------------------|
| `end_conversation(conversation_id, reason?)` | End a conversation and trigger relationship updates / 結束對話並觸發關係更新 |
| `list_conversations(participants?)` | List all conversations, optionally filtered / 列出所有對話，可選過濾 |

### Relationship Methods / 關係方法

| Method / 方法 | Description / 說明 |
|---------------|-------------------|
| `get_agents_in_same_venue(agent_name, venue)` | Find agents in same area + facility / 找到同一區域 + 設施的代理 |
| `update_relationships_after_joint_activity(...)` | Update relationships after shared activity / 共同活動後更新關係 |

---

## Conversation & Relationship Management / 對話與關係管理

The `AgentManager` also handles conversation tracking and relationship updates between agents.

`AgentManager` 還處理代理之間的對話追蹤和關係更新。

### Joint Activity Relationship Update / 共同活動關係更新

When agents share activities at the same venue, their relationships are updated:

當代理在同一地點共享活動時，他們的關係會更新：

```python
# When an agent completes an activity, check for co-located agents
# 當代理完成活動時，檢查共處的代理
co_located = manager.get_agents_in_same_venue("Alice", {"area": "Library", "facility": "Reading Room"})
if co_located:
    manager.update_relationships_after_joint_activity(
        agent_name="Alice",
        activity_name="reading",
        venue={"area": "Library", "facility": "Reading Room"},
        co_located_agents=co_located  # e.g., ["Bob", "Charlie"]
    )
```

This creates memories and broadcasts WebSocket events for frontend toast notifications.

這會建立記憶並廣播 WebSocket 事件以用於前端 Toast 通知。

---

## Dispatch Flow / 分發流程

When a time payload is pulled off the sandbox queue, the manager:

當從沙盒佇列中取出時間負載時，管理器會：

1. **Extract time / 提取時間**: Extracts the `%H:%M` value from `payload["current_time"]`
   從 `payload["current_time"]` 提取 `%H:%M` 值

2. **Notify agents / 通知代理**: Iterates over `self.agents` and calls `handle_job()`
   遍歷 `self.agents` 並呼叫 `handle_job()`

3. **Capture results / 捕獲結果**: Records `user_id` and `name` for each agent, noting exceptions
   記錄每個代理的 `user_id` 和 `name`，註記異常

4. **Store record / 儲存記錄**: Appends to `_recent_notifications` for API inspection
   附加到 `_recent_notifications` 以供 API 檢查

The WebSocket endpoint `WS /api/agent/manager/time/ws` streams these records to the API Checker UI.

WebSocket 端點 `WS /api/agent/manager/time/ws` 將這些記錄串流到 API Checker UI。

---

## Related Documentation / 相關文件

- [RelationshipSystem.md](./RelationshipSystem.md) - Relationship update mechanics / 關係更新機制
- [conversations.md](../../frontend/docs/conversations.md) - Frontend conversation system / 前端對話系統
