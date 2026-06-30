# Conversation API / 對話 API

This document consolidates all Conversation API documentation: overview, implementation lifecycle, and usage examples.

本文件整合所有對話 API 文件：概覽、實作生命週期和使用範例。

---

## Table of Contents / 目錄

1. [Overview / 概覽](#1-overview--概覽)
2. [Implementation & Lifecycle / 實作與生命週期](#2-implementation--lifecycle--實作與生命週期)
3. [Usage & Examples / 使用與範例](#3-usage--examples--使用與範例)

---

# 1. Overview / 概覽

## 1.1 What It Provides / 功能提供

| Feature / 功能 | Description / 說明 |
|----------------|-------------------|
| Unique conversation IDs / 唯一對話 ID | Session boundaries for each conversation / 每個對話的會話邊界 |
| Message grouping / 訊息分組 | All messages between two agents in the same session / 同一會話中兩個 agent 之間的所有訊息 |
| Distance-aware buffer / 距離感知緩衝區 | Async message buffer to avoid recursion / 非同步訊息緩衝區以避免遞迴 |
| Filtering / 過濾 | By participants or conversation id / 按參與者或對話 ID |
| Analytics / 分析 | Timestamps and end reasons / 時間戳記和結束原因 |

## 1.2 Quick Reference / 快速參考

| Action / 動作 | Endpoint / 端點 |
|---------------|-----------------|
| List conversations / 列出對話 | `GET /api/agent/conversations` |
| Filter by agents / 按 agent 過濾 | `GET /api/agent/conversations?participants=Alice,Bob` |
| Specific conversation / 特定對話 | `GET /api/agent/conversations?conversation_id=1` |
| Metadata only / 僅元數據 | `GET /api/agent/conversations?include_messages=false` |

---

# 2. Implementation & Lifecycle / 實作與生命週期

## 2.1 How IDs Work / ID 運作方式

| Mechanism / 機制 | Description / 說明 |
|------------------|-------------------|
| Global counter / 全域計數器 | Auto-incrementing counter assigns each new conversation ID while holding an RLock |
| Active map key / 活躍映射鍵 | Sorted pair `(agent_a, agent_b)` so A↔B and B↔A resolve to the same key |
| Serialization / 序列化 | Separate pairs never share an ID; concurrent creations are serialized by the lock |

## 2.2 Conversation Lifecycle / 對話生命週期

| Stage / 階段 | Description / 說明 |
|--------------|-------------------|
| 1. Creation / 創建 | First message between a pair creates a new conversation (if none active) |
| 2. Active / 活躍 | Subsequent messages for that pair reuse the active conversation ID |
| 3. Ending / 結束 | Auto-close on no-reply or distance; manual via `end_conversation(id, reason)` |
| 4. Restart / 重啟 | Next message after an ended session gets a fresh ID |

### Lifecycle Example (Alice ↔ Bob) / 生命週期範例

| Time / 時間 | Event / 事件 | Result / 結果 |
|-------------|--------------|---------------|
| T0 | Alice sends to Bob with no `conversation_id` | New ID 1 is created, message stored |
| T1 | Bob replies | Same ID 1 is reused |
| T2 | They stop talking | Idle timeout ends ID 1 with reason `no_reply` |
| T3 | Minutes later Alice pings again | New ID 2 starts; history for ID 1 stays intact |

## 2.3 Toolkit Functions (AgentManager) / 工具函數

| Function / 函數 | Description / 說明 |
|-----------------|-------------------|
| `store_conversation_message(sender, recipient, message, conversation_id=None)` | Reuse/create conversation, append message (atomic under RLock) |
| `send_message(sender, recipient, message, conversation_id=None)` | Public entry; buffers to recipient + records message |
| `end_conversation(conversation_id, reason=None)` | Mark ended, clear active map |
| `list_conversations(participants=None)` | Read conversations with metadata/messages |
| `reset_conversations()` | Test helper to clear state |

## 2.4 Start Flow (per message) / 啟動流程

```
1. Agent tool `speak_to_others` calls `AgentManager.send_message`
   ↓
2. `send_message` → `record_message`
   ↓
3. Check for active conversation
   ├─ Found → Reuse ID
   └─ Not found → Create new ID
   ↓
4. Append message to conversation
   ↓
5. Add to recipient's message buffer
```

## 2.5 End Flow / 結束流程

| Trigger / 觸發 | Reason / 原因 |
|----------------|---------------|
| No reply within timeout / 超時內無回覆 | `no_reply` |
| Distance exceeded / 距離超過 | `distance` |
| Manual call / 手動呼叫 | `manual` or custom |
| Conversation naturally concluded / 對話自然結束 | `concluded` |

---

# 3. Usage & Examples / 使用與範例

## 3.1 Endpoint / 端點

`GET /api/agent/conversations`

## 3.2 Query Parameters / 查詢參數

| Parameter / 參數 | Type / 型別 | Description / 說明 |
|------------------|-------------|-------------------|
| `participants` | string | Comma-separated 2 agent names or IDs (e.g., `Alice,Bob`) |
| `conversation_id` | integer | Specific conversation id |
| `include_messages` | boolean | Include full messages (default: true) |

## 3.3 Response Fields / 回應欄位

| Field / 欄位 | Type / 型別 | Description / 說明 |
|--------------|-------------|-------------------|
| `id` | integer | Unique conversation id |
| `participants` | string[] | Two agent names (sorted) |
| `started_at` | string | ISO timestamp |
| `ended_at` | string | ISO timestamp (if ended) |
| `last_message_at` | string | ISO timestamp |
| `ended_reason` | string | e.g., `no_reply`, `distance`, `manual` |
| `message_count` | integer | Number of messages |
| `messages` | array | List of messages (if included) |

## 3.4 Message Object / 訊息物件

| Field / 欄位 | Type / 型別 | Description / 說明 |
|--------------|-------------|-------------------|
| `sender` | string | Agent name who sent the message |
| `recipient` | string | Agent name who received the message |
| `message` | string | Message content |
| `timestamp` | string | ISO timestamp |
| `conversation_id` | integer | Parent conversation ID |

## 3.5 Sample Responses / 範例回應

### With Messages / 包含訊息

**Request / 請求:** `GET /api/agent/conversations?participants=Alice,Bob`

**Response / 回應:**
```json
[
  {
    "id": 1,
    "participants": ["Alice", "Bob"],
    "started_at": "2026-01-05T10:00:00Z",
    "ended_at": "2026-01-05T10:02:15Z",
    "last_message_at": "2026-01-05T10:02:15Z",
    "ended_reason": "no_reply",
    "message_count": 3,
    "messages": [
      {
        "sender": "Alice",
        "recipient": "Bob",
        "message": "Hi Bob, how are you?",
        "timestamp": "2026-01-05T10:00:00Z",
        "conversation_id": 1
      },
      {
        "sender": "Bob",
        "recipient": "Alice",
        "message": "I'm good, thanks! Working on the project.",
        "timestamp": "2026-01-05T10:01:00Z",
        "conversation_id": 1
      },
      {
        "sender": "Alice",
        "recipient": "Bob",
        "message": "Sounds great, let me know if you need help!",
        "timestamp": "2026-01-05T10:02:15Z",
        "conversation_id": 1
      }
    ]
  }
]
```

### Metadata Only / 僅元數據

**Request / 請求:** `GET /api/agent/conversations?include_messages=false`

**Response / 回應:**
```json
[
  {
    "id": 1,
    "participants": ["Alice", "Bob"],
    "message_count": 3,
    "last_message_at": "2026-01-05T10:02:15Z"
  }
]
```

## 3.6 Common Use Cases / 常見使用案例

| Use Case / 使用案例 | Endpoint / 端點 |
|---------------------|-----------------|
| Get all conversations / 取得所有對話 | `GET /api/agent/conversations` |
| Get conversations for specific pair / 取得特定配對的對話 | `GET /api/agent/conversations?participants=Alice,Bob` |
| Get specific conversation by ID / 按 ID 取得特定對話 | `GET /api/agent/conversations?conversation_id=1` |
| Get conversation counts only / 僅取得對話計數 | `GET /api/agent/conversations?include_messages=false` |

## 3.7 Error Responses / 錯誤回應

| Status / 狀態 | Description / 說明 |
|---------------|-------------------|
| 400 | Invalid parameters (e.g., participants count != 2) |
| 404 | Conversation not found |
| 500 | Server error |
