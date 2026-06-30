# WebSocket Module Documentation / WebSocket 模組文件

This document describes the WebSocket module (`ws.py`) that handles real-time communication in the simulation.

本文件說明處理模擬系統即時通訊的 WebSocket 模組（`ws.py`）。

---

## Overview / 概覽

The `ws.py` module provides:
- Real-time WebSocket connections using Flask-Sock
- Broadcast functionality for conversation events
- Connection lifecycle management with automatic cleanup

`ws.py` 模組提供：
- 使用 Flask-Sock 的即時 WebSocket 連線
- 對話事件的廣播功能
- 具有自動清理的連線生命週期管理

---

## WebSocket Endpoint / WebSocket 端點

### `/api/conversations/ws`

Real-time updates for conversations and relationship changes.

對話和關係變更的即時更新。

**Connection Flow / 連線流程:**

```
1. Client connects / 客戶端連線
       ↓
2. Server sends "connected" message / 伺服器發送「已連線」訊息
       ↓
3. Client sends "ping" periodically / 客戶端定期發送 "ping"
       ↓
4. Server responds with "pong" / 伺服器回應 "pong"
       ↓
5. Server broadcasts events / 伺服器廣播事件
       ↓
6. Connection closed, cleanup / 連線關閉，清理
```

---

## Event Types / 事件類型

### `connected`

Sent when client connects successfully.

客戶端成功連線時發送。

```json
{
  "type": "connected",
  "message": "Conversation updates enabled"
}
```

### `pong`

Response to client ping (heartbeat).

對客戶端 ping 的回應（心跳）。

```json
{
  "type": "pong"
}
```

### `new_message`

New conversation message.

新對話訊息。

```json
{
  "type": "new_message",
  "data": {
    "conversation_id": 1,
    "participants": ["Alice", "Bob"],
    "message": {
      "sender": "Alice",
      "recipient": "Bob",
      "message": "Hello!",
      "timestamp": "2026-01-10 14:30:00",
      "conversation_id": 1
    }
  }
}
```

### `conversation_ended`

Conversation has ended.

對話已結束。

```json
{
  "type": "conversation_ended",
  "data": {
    "conversation_id": 1,
    "participants": ["Alice", "Bob"],
    "ended_at": "2026-01-10 14:45:00",
    "ended_reason": "Conversation naturally concluded"
  }
}
```

### `relationship_updated`

Relationship between agents has been updated.

Agent 之間的關係已更新。

```json
{
  "type": "relationship_updated",
  "data": {
    "conversation_id": 1,
    "participants": ["Alice", "Bob"],
    "updates": {
      "Alice": {
        "updated": true,
        "is_new": false,
        "target": "Bob",
        "old_score": 0.5,
        "new_score": 0.65
      }
    },
    "source": "conversation",
    "activity": null,
    "location": null
  }
}
```

**Source values / 來源值:**
- `"conversation"` - From conversation end / 來自對話結束
- `"joint_activity"` - From shared activity / 來自共同活動

---

## API Functions / API 函數

### `init_app(app)`

Initialize WebSocket with Flask application.

使用 Flask 應用程式初始化 WebSocket。

```python
from backend.src.ws import init_app

app = Flask(__name__)
init_app(app)
```

### `broadcast_conversation_event(event_type, data)`

Broadcast an event to all connected WebSocket clients.

向所有已連線的 WebSocket 客戶端廣播事件。

```python
from backend.src.ws import broadcast_conversation_event

broadcast_conversation_event("new_message", {
    "conversation_id": 1,
    "participants": ["Alice", "Bob"],
    "message": {...}
})
```

| Parameter / 參數 | Type / 型別 | Description / 說明 |
|------------------|-------------|-------------------|
| `event_type` | `str` | Event type name / 事件類型名稱 |
| `data` | `dict` | Event payload / 事件資料 |

---

## Thread Safety / 執行緒安全

The module uses `threading.Lock` to protect the client set:

模組使用 `threading.Lock` 保護客戶端集合：

- `_conversation_clients`: Set of connected WebSocket clients / 已連線的 WebSocket 客戶端集合
- `_conversation_clients_lock`: Lock for thread-safe access / 執行緒安全存取的鎖

**Automatic Cleanup / 自動清理:**
- Dead connections are detected during broadcast / 在廣播期間偵測到死掉的連線
- Failed sends trigger automatic removal / 發送失敗觸發自動移除

---

## Client Implementation / 客戶端實作

### JavaScript Example / JavaScript 範例

```javascript
const ws = new WebSocket('ws://localhost:5000/api/conversations/ws');

ws.onopen = () => {
  console.log('Connected');
  // Start heartbeat / 開始心跳
  setInterval(() => ws.send(JSON.stringify({type: 'ping'})), 25000);
};

ws.onmessage = (event) => {
  const data = JSON.parse(event.data);
  switch (data.type) {
    case 'connected':
      console.log('Connection confirmed');
      break;
    case 'new_message':
      handleNewMessage(data.data);
      break;
    case 'conversation_ended':
      handleConversationEnded(data.data);
      break;
    case 'relationship_updated':
      handleRelationshipUpdate(data.data);
      break;
  }
};

ws.onclose = () => {
  // Reconnect after 3 seconds / 3 秒後重新連線
  setTimeout(connect, 3000);
};
```

---

## Related Documentation / 相關文件

- [conversations.md](../../frontend/docs/conversations.md) - Frontend conversation system / 前端對話系統
- [AgentManager.md](./AgentManager.md) - Conversation management / 對話管理
- [RelationshipSystem.md](./RelationshipSystem.md) - Relationship events / 關係事件
