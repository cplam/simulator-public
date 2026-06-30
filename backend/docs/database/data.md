# Agent Data Structure / Agent 資料結構說明

This document describes the data structure for agents in the simulation system.

本文件說明模擬系統中 Agent 的資料結構。

---

## Overview / 概覽

The top level is a JSON array, with each element being an agent object.

頂層為一個 JSON 陣列，每個元素是一位 agent 的物件。

- Top level / 頂層: `Agent[]`
  - Type / 型別: `array`
  - Range / 範圍: 0..N agent objects / 0..N 筆 agent 物件

---

## Agent Object Fields / Agent 物件欄位

| Field / 欄位 | Type / 型別 | Range / 範圍 | Description / 說明 |
|--------------|-------------|--------------|-------------------|
| `user_id` | `integer` | Positive integer (unique) / 正整數（建議唯一） | Unique identifier / 唯一識別碼 |
| `name` | `string` | Non-empty string / 非空字串 | Agent name / Agent 名稱 |
| `age` | `integer` | >= 0 (typically 0-120) / >= 0（通常 0-120） | Agent age / Agent 年齡 |
| `personality` | `string[]` | Free text tags / 自由文字標籤 | Personality traits (e.g., "friendly") / 性格特徵 |
| `identity` | `string` | Free text / 自由文字 | Role/identity description / 角色/身分描述 |
| `hobbies` | `string[]` | Free text / 自由文字 | List of interests / 興趣列表 |
| `habits` | `string[]` | Free text / 自由文字 | List of habits / 習慣列表 |
| `goals` | `string[]` | Free text / 自由文字 | List of goals / 目標列表 |
| `relationships` | `object` | See below / 見下方 | Relationships with other agents / 與其他 Agent 的關係 |
| `memory_stream` | `object` | See below / 見下方 | Memory storage / 記憶儲存 |
| `current_position` | `[number, number]` | [x, y] coordinates / [x, y] 座標 | Current grid position / 當前格子位置 |
| `current_venue` | `object` | {area, facility} | Current location info / 當前地點資訊 |
| `activity_state` | `object` | See below / 見下方 | Current activity state / 當前活動狀態 |
| `conversation_state` | `object` | See below / 見下方 | Current conversation state / 當前對話狀態 |
| `movement_state` | `object` | See below / 見下方 | Current movement state / 當前移動狀態 |

---

## Relationships Object / 關係物件

Keys are other agent names, values are relationship objects.

鍵為其他 Agent 名稱，值為關係物件。

| Field / 欄位 | Type / 型別 | Range / 範圍 | Description / 說明 |
|--------------|-------------|--------------|-------------------|
| `relationship_score` | `number` | [-1, 1] | Closeness level / 親近程度 |
| `relationship_type` | `string` | Free text / 自由文字 | Relationship type (e.g., "friend") / 關係類型 |
| `information` | `string` | Free text / 自由文字 | Knowledge about the other agent / 對對方的了解 |
| `collective memory description` | `string` | Free text / 自由文字 | Shared experiences summary / 共同經歷摘要 |
| `last_updated` | `string` | Datetime string / 日期時間字串 | Last update timestamp / 最後更新時間 |

---

## Memory Stream Object / 記憶流物件

| Field / 欄位 | Type / 型別 | Description / 說明 |
|--------------|-------------|-------------------|
| `short_term_memory` | `MemoryEvent[]` | Recent memories / 短期記憶 |
| `long_term_memory` | `MemoryEvent[]` | Consolidated memories / 長期記憶 |

---

## MemoryEvent Object / 記憶事件物件

| Field / 欄位 | Type / 型別 | Range / 範圍 | Description / 說明 |
|--------------|-------------|--------------|-------------------|
| `timestamp` | `string` | ISO 8601 or `YYYY-MM-DD HH:MM` | Event time / 事件時間 |
| `details` | `string` | Free text / 自由文字 | Memory description / 記憶描述 |
| `involved_agents` | `string[]` | Agent names / Agent 名稱 | Agents involved / 相關 Agent |
| `importance` | `number` | [0.0, 1.0] | Importance score / 重要性分數 |
| `happiness` | `number` | [-1.0, 1.0] | Emotional score / 情緒分數 |

---

## Activity State Object / 活動狀態物件

| Field / 欄位 | Type / 型別 | Description / 說明 |
|--------------|-------------|-------------------|
| `active` | `boolean` | Whether an activity is in progress / 是否正在進行活動 |
| `activity_name` | `string \| null` | Name of current activity / 當前活動名稱 |
| `duration` | `number \| null` | Activity duration in minutes / 活動持續時間（分鐘） |
| `start_time` | `string \| null` | Activity start time / 活動開始時間 |
| `paused` | `boolean` | Whether activity is paused / 活動是否暫停 |
| `elapsed_minutes` | `number` | Elapsed minutes since start / 已經過的分鐘數 |

## Conversation State Object / 對話狀態物件

| Field / 欄位 | Type / 型別 | Description / 說明 |
|--------------|-------------|-------------------|
| `active` | `boolean` | Whether a conversation is in progress / 是否正在對話 |
| `type` | `string \| null` | Conversation type / 對話類型 |
| `conversation_id` | `string \| null` | Current conversation ID / 當前對話 ID |
| `participants` | `string[]` | List of conversation participants / 對話參與者列表 |
| `start_time` | `string \| null` | Conversation start time / 對話開始時間 |
| `message_count` | `integer` | Number of messages exchanged / 已交換訊息數量 |

## Movement State Object / 移動狀態物件

| Field / 欄位 | Type / 型別 | Description / 說明 |
|--------------|-------------|-------------------|
| `active` | `boolean` | Whether the agent is moving / 是否正在移動 |
| `target_venue` | `string \| null` | Destination venue / 目標地點 |
| `objective` | `string \| null` | Reason for movement / 移動原因 |

---

## Tree Diagram / 樹狀圖

```
Agent[]
└─ Agent
   ├─ user_id: integer
   ├─ name: string
   ├─ age: integer
   ├─ personality: string[]
   ├─ identity: string
   ├─ hobbies: string[]
   ├─ habits: string[]
   ├─ goals: string[]
   ├─ relationships: object
   │  └─ <AgentName>: object
   │     ├─ relationship_score: number (-1–1)
   │     ├─ relationship_type: string
   │     ├─ information: string
   │     ├─ collective memory description: string
   │     └─ last_updated: string
   ├─ memory_stream: object
   │  ├─ short_term_memory: MemoryEvent[]
   │  └─ long_term_memory: MemoryEvent[]
   ├─ current_position: [number, number]
   ├─ current_venue: object
   │  ├─ area: string
   │  └─ facility: string
   ├─ activity_state: object
   │  ├─ active: boolean
   │  ├─ activity_name: string | null
   │  ├─ duration: number | null
   │  ├─ start_time: string | null
   │  ├─ paused: boolean
   │  └─ elapsed_minutes: number
   ├─ conversation_state: object
   │  ├─ active: boolean
   │  ├─ type: string | null
   │  ├─ conversation_id: string | null
   │  ├─ participants: string[]
   │  ├─ start_time: string | null
   │  └─ message_count: integer
   └─ movement_state: object
      ├─ active: boolean
      ├─ target_venue: string | null
      └─ objective: string | null

MemoryEvent
├─ timestamp: string
├─ details: string
├─ involved_agents: string[]
├─ importance: number
└─ happiness: number
```

---

## Notes / 備註

For backward compatibility with legacy key names (e.g., `Personality`/`Goals`, `habbits`, `memory stream`, `relationship score`/`type`), the program can maintain read compatibility, but output data should use the snake_case naming convention described above.

若需兼容舊資料鍵名（例如 `Personality`/`Goals`、`habbits`、`memory stream`、`relationship score`/`type`），程式端可保留讀取相容，但輸出資料建議統一為上述蛇形命名（snake_case）。

