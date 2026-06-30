# Conversations System / 對話系統

This document explains the architecture, data flow, and frontend/backend implementation details of the Agent conversation system.

本文件說明 Agent 對話系統的架構、資料流與前後端實作細節。

---

## Table of Contents / 目錄

1. [System Overview / 系統概覽](#系統概覽)
2. [Data Models / 資料模型](#資料模型)
3. [Backend Architecture / 後端架構](#後端架構)
4. [Frontend Architecture / 前端架構](#前端架構)
5. [API Endpoints / API 端點](#api-端點)
6. [WebSocket Communication / WebSocket 通訊](#websocket-通訊)
7. [Usage Flow / 使用流程](#使用流程)

---

## System Overview / 系統概覽

The conversation system is responsible for tracking, recording, and real-time broadcasting of interactive conversations between Agents.

對話系統負責追蹤、記錄與即時廣播 Agent 之間的互動對話。

```
┌─────────────────────────────────────────────────────────────────────┐
│                        Frontend (React)                              │
│  ┌─────────────────┐    ┌──────────────────┐    ┌────────────────┐  │
│  │ ConversationsWindow │  │ ConversationToast │  │ useConversations│  │
│  │  - 對話列表       │    │  - 新訊息通知     │    │  - 資料管理     │  │
│  │  - 訊息詳情       │    │  - 點擊跳轉       │    │  - WS 連線     │  │
│  └────────┬─────────┘    └────────┬──────────┘    └───────┬────────┘  │
│           │                        │                       │          │
│           └────────────────────────┼───────────────────────┘          │
│                                    │                                  │
└────────────────────────────────────┼──────────────────────────────────┘
                                     │
                    ┌────────────────┴────────────────┐
                    │           HTTP / WS             │
                    └────────────────┬────────────────┘
                                     │
┌────────────────────────────────────┼──────────────────────────────────┐
│                        Backend (Flask)                                │
│                                    │                                  │
│  ┌─────────────────────────────────┴─────────────────────────────┐   │
│  │                      AgentManager                              │   │
│  │  - conversations[]           對話記錄列表                      │   │
│  │  - _conversations_by_id{}    ID 快速查詢                       │   │
│  │  - _active_conversations{}   活躍對話索引                      │   │
│  │  - store_conversation_message()          記錄新訊息                        │   │
│  │  - end_conversation()        結束對話                          │   │
│  │  - list_conversations()      列出對話                          │   │
│  └──────────────────────────────────────────────────────────────┘   │
│                                    │                                  │
│                                    │ broadcast                        │
│                                    ▼                                  │
│  ┌──────────────────────────────────────────────────────────────┐   │
│  │                        ws.py                                  │   │
│  │  - WebSocket 端點 /api/conversations/ws                       │   │
│  │  - broadcast_conversation_event()                             │   │
│  └──────────────────────────────────────────────────────────────┘   │
└───────────────────────────────────────────────────────────────────────┘
```

---

## 資料模型

### Conversation 對話

```typescript
interface Conversation {
  id: number;                      // 唯一識別碼
  participants: string[];           // 參與者 (Agent 名稱列表)
  started_at: string;              // 開始時間 (ISO 格式)
  ended_at: string | null;         // 結束時間 (null 表示進行中)
  last_message_at: string;         // 最後訊息時間
  message_count: number;           // 訊息數量
  messages: ConversationMessage[]; // 訊息列表
  ended_reason?: string;           // 結束原因 (選填)
}
```

### ConversationMessage 訊息

```typescript
interface ConversationMessage {
  sender: string;              // 發送者名稱
  recipient: string;           // 接收者名稱
  addressed_to?: string | null; // 指定對象 (選填)
  content: string;             // 訊息內容
  timestamp: string;           // 時間戳記
  conversation_id: number;     // 所屬對話 ID
}
```

### ConversationFilters 篩選條件

```typescript
interface ConversationFilters {
  participantFilter?: string;           // 參與者名稱篩選
  statusFilter?: "all" | "active" | "ended";  // 狀態篩選
  timeRangeStart?: string;              // 時間範圍開始
  timeRangeEnd?: string;                // 時間範圍結束
}
```

---

## 後端架構

### AgentManager 對話管理

位於 `backend/src/AgentManager.py`，負責對話的核心邏輯。

#### 資料結構

```python
class AgentManager:
    _conversation_counter: int = 0           # 對話 ID 計數器
    conversations: List[Dict] = []           # 所有對話列表
    _conversations_by_id: Dict[int, Dict]    # ID → 對話映射
    _active_conversations: Dict[Tuple, int]  # 參與者組合 → 活躍對話 ID
```

#### 核心方法

| 方法 | 說明 |
|------|------|
| `store_conversation_message(sender, recipient, message, conversation_id?)` | 記錄訊息，自動建立或復用對話 |
| `end_conversation(conversation_id, reason?)` | 結束對話並記錄原因 |
| `list_conversations(participants?)` | 列出對話 (可依參與者篩選) |
| `get_active_conversation_id(participants)` | 取得活躍對話 ID |
| `reset_conversations()` | 清除所有對話 (測試用) |

#### 執行緒安全

對話操作使用 `threading.RLock` 確保執行緒安全：

```python
def store_conversation_message(self, sender_name, recipient_name, message, conversation_id=None):
    participants = self._conversation_key(sender_name, recipient_name)
    with self._lock:
        # 原子操作：檢查 → 建立/復用 → 記錄
        ...
```

這確保當 Alice 和 Bob 同時嘗試開始對話時，只會建立一個對話實例。

#### 對話鍵值 (Conversation Key)

參與者名稱會排序後作為鍵值，確保 `(Alice, Bob)` 和 `(Bob, Alice)` 對應同一對話：

```python
def _conversation_key(self, a: str, b: str) -> Tuple[str, str]:
    return tuple(sorted((str(a), str(b))))
```

### WebSocket 廣播

位於 `backend/src/ws.py`，負責即時推送更新。

```python
# 連線管理
_conversation_clients: Set = set()
_conversation_clients_lock = threading.Lock()

def broadcast_conversation_event(event_type: str, data: Dict) -> None:
    """廣播事件給所有連線的 WebSocket 客戶端"""
    message = json.dumps({"type": event_type, "data": data})
    
    with _conversation_clients_lock:
        clients = list(_conversation_clients)
    
    for client in clients:
        try:
            client.send(message)
        except Exception:
            # 清理斷線的客戶端
            ...
```

---

## 前端架構

### useConversations Hook

位於 `frontend/src/hooks/useConversations.ts`，封裝對話資料管理。

#### 選項

```typescript
interface UseConversationsOptions {
  apiBase?: string;           // API 基礎路徑，預設 "/api"
  pollIntervalMs?: number;    // 輪詢間隔，預設 10000ms
  agentNameFilter?: string;   // 篩選特定 Agent 的對話
  enableWebSocket?: boolean;  // 啟用 WebSocket，預設 true
}
```

#### Return Value / 回傳值

```typescript
interface UseConversationsResult {
  conversations: Conversation[];   // Filtered conversation list / 篩選後的對話列表
  isLoading: boolean;              // Loading state / 載入中狀態
  isConnected: boolean;            // WebSocket connection status / WebSocket 連線狀態
  error: string | null;            // Error message / 錯誤訊息
  latestEvent: ConversationWSNewMessageEvent | null;  // Latest message event (for Toast) / 最新訊息事件
  latestRelationshipEvent: ConversationWSRelationshipUpdatedEvent | null; // Latest relationship event / 最新關係更新事件
  filters: ConversationFilters;    // Current filter conditions / 目前篩選條件
  setFilters: Dispatch<...>;       // Set filter conditions / 設定篩選條件
  refetch: () => void;             // Manual reload / 手動重新載入
}
```

#### Features / 功能特點

1. **Initial Load / 初始載入**: Fetch all conversations via REST API / 透過 REST API 取得所有對話
2. **Real-time Updates / 即時更新**: WebSocket receives new messages, conversation ended, and relationship update events / WebSocket 接收新訊息、對話結束、及關係更新事件
3. **Auto Reconnect / 自動重連**: Reconnect 3 seconds after WebSocket disconnect / WebSocket 斷線後 3 秒自動重連
4. **Heartbeat / 心跳保活**: Send ping every 25 seconds / 每 25 秒發送 ping 保持連線
5. **Filter & Sort / 篩選排序**: Filter by status, participants, time range / 依狀態、參與者、時間範圍篩選
6. **Relationship Event Tracking / 關係事件追蹤**: Track latest relationship updates for Toast notifications / 追蹤最新關係更新以顯示 Toast 通知

### ConversationsWindow Component / ConversationsWindow 組件

Main conversation window with dual-panel interface.

對話記錄主視窗，雙欄式介面。

**Left Panel (30%) / 左側面板**:
- Conversation list / 對話列表
- Participant dropdown filter / 參與者下拉篩選
- Status filter (All / Active / Ended) / 狀態篩選
- Last message preview / 顯示最後訊息預覽

**Right Panel (70%) / 右側面板**:
- Conversation title / 對話標題
- Message bubbles (left/right aligned by sender) / 訊息氣泡
- Auto-scroll to latest message / 自動捲動至最新訊息
- Conversation end reason display / 對話結束原因顯示

### ConversationToast Component / ConversationToast 組件

New message notification, pops up at bottom-right.

新訊息通知，右下角彈出。

- Shows sender → recipient / 顯示發送者 → 接收者
- Message preview (max 50 chars) / 訊息內容預覽（最多 50 字元）
- Slide-in/fade-out animation / 滑入/淡出動畫
- Click to jump to conversation / 點擊跳轉至對應對話
- Auto-dismiss (default 3 seconds) / 自動消失（預設 3 秒）

### RelationshipUpdateToast Component / RelationshipUpdateToast 組件

Relationship update notification, pops up at bottom-right (above ConversationToast).

關係更新通知，右下角彈出（位置高於 ConversationToast）。

Located at / 位於 `frontend/src/ui/RelationshipUpdateToast.tsx`

**Features / 功能特點：**
- Distinguishes "New Relationship" and "Relationship Updated" / 區分「新關係」與「關係更新」
- New relationship: Green border, ✨ icon, "New Relationship" title / 新關係：綠色邊框、✨ 圖示
- Relationship update: Amber border, 🤝 icon, "Relationship Updated" title / 關係更新：琥珀色邊框、🤝 圖示
- Joint activity: 🎯 icon, shows activity name and location / 共同活動：🎯 圖示、顯示活動名稱與地點
- Score change colors: Green for increase, Red for decrease / 分數變化顏色：上升綠色、下降紅色

**Display Examples / 顯示範例：**
```
┌─────────────────────────────────┐
│ ✨ New Relationship             │
│ Alice & Bob                     │
│ ┌─────────────────────────────┐ │
│ │ Alice → Bob    NEW (0.50)   │ │
│ └─────────────────────────────┘ │
└─────────────────────────────────┘

┌─────────────────────────────────┐
│ 🎯 Bonded Over Activity         │
│ 📍 reading @ Library - Main     │
│ Alice & Bob                     │
│ ┌─────────────────────────────┐ │
│ │ Alice → Bob   0.50 → 0.65   │ │
│ └─────────────────────────────┘ │
└─────────────────────────────────┘
```

---

## API Endpoints / API 端點

### GET /api/agent/conversations

List all conversations. / 列出所有對話。

#### Query Parameters / 查詢參數

| Parameter / 參數 | Type / 類型 | Description / 說明 |
|------------------|-------------|-------------------|
| `participants` | string | Filter by participants (comma-separated) / 篩選特定參與者 |
| `conversation_id` | int | Filter by conversation ID / 篩選特定對話 ID |
| `include_messages` | bool | Include message content, default true / 是否包含訊息內容 |

#### Response Example / 回應範例

```json
{
  "data": {
    "count": 2,
    "conversations": [
      {
        "id": 1,
        "participants": ["Alice", "Bob"],
        "started_at": "2026-01-10 14:30:00",
        "ended_at": null,
        "last_message_at": "2026-01-10 14:35:22",
        "message_count": 5,
        "messages": [
          {
            "sender": "Alice",
            "recipient": "Bob",
            "message": "Hi Bob, how are you?",
            "timestamp": "2026-01-10 14:30:00",
            "conversation_id": 1
          }
        ]
      }
    ]
  },
  "timestamp": "2026-01-10T14:36:00.000Z",
  "http_status": 200
}
```

---

## WebSocket 通訊

### 連線端點

```
ws://{host}/api/conversations/ws
```

### 事件類型

#### connected - 連線成功

```json
{
  "type": "connected",
  "message": "Conversation updates enabled"
}
```

#### new_message - 新訊息

當有新訊息時，伺服器推送此事件：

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

#### conversation_ended - 對話結束

當對話結束時，伺服器推送此事件：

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

#### ping / pong - 心跳

客戶端發送 ping，伺服器回應 pong：

```json
// Client → Server
{ "type": "ping" }

// Server → Client
{ "type": "pong" }
```

#### relationship_updated - 關係更新

當 Agent 之間的關係更新時（對話結束後或共同活動後），伺服器推送此事件：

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
      },
      "Bob": {
        "updated": true,
        "is_new": true,
        "target": "Alice",
        "old_score": null,
        "new_score": 0.55
      }
    },
    "source": "conversation",
    "activity": null,
    "location": null
  }
}
```

**欄位說明：**
- `is_new`: 是否為新建立的關係
- `source`: 更新來源 (`"conversation"` 或 `"joint_activity"`)
- `activity` / `location`: 僅在 `source: "joint_activity"` 時有值

### 連線生命週期

```
1. 客戶端建立 WebSocket 連線
        ↓
2. 伺服器回傳 "connected" 事件
        ↓
3. 客戶端啟動心跳計時器 (每 25 秒)
        ↓
4. 伺服器推送 new_message / conversation_ended 事件
        ↓
5. 連線斷開時，客戶端 3 秒後自動重連
```

---

## 使用流程

### 開始對話

```
1. Agent A 呼叫 AgentTools 對話工具
        ↓
2. AgentManager.store_conversation_message() 被呼叫
        ↓
3. 檢查是否有現存活躍對話
   - 有：復用該對話
   - 無：建立新對話
        ↓
4. 訊息寫入對話記錄
        ↓
5. broadcast_conversation_event("new_message", ...) 廣播
        ↓
6. 前端 WebSocket 收到事件，更新 UI
        ↓
7. ConversationToast 顯示新訊息通知
```

### 結束對話

```
1. Agent 完成對話或逾時
        ↓
2. AgentManager.end_conversation() 被呼叫
        ↓
3. 設定 ended_at 和 ended_reason
        ↓
4. 從 _active_conversations 移除
        ↓
5. broadcast_conversation_event("conversation_ended", ...) 廣播
        ↓
6. 前端更新對話狀態為 "Ended"
```

### 查看對話記錄

```
1. 使用者點擊 TopActionBar [Conversations] 按鈕
        ↓
2. ConversationsWindow 開啟
        ↓
3. useConversations 發送 GET /api/agent/conversations
        ↓
4. 建立 WebSocket 連線接收即時更新
        ↓
5. 使用者選擇對話，右側顯示訊息詳情
```

---

## 相關文件

- [UI 架構說明](./ui.md)
- [Agent 資訊視窗](./agentinfowindow.md)
- [關係網絡說明](./relationship.md)
