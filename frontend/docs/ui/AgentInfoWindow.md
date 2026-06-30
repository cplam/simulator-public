# Agent Info Window Subsystem / Agent 資訊視窗子系統

This document details the component architecture and functionality of `frontend/src/ui/agentinfowindow/`.

本文件詳細說明 `frontend/src/ui/agentinfowindow/` 資料夾的元件架構與功能。

---

## Table of Contents / 目錄

1. [Overview / 概覽](#overview--概覽)
2. [File Structure / 檔案結構](#file-structure--檔案結構)
3. [Main Window Component / 主視窗元件](#main-window-component--主視窗元件)
4. [Tab Components / 分頁元件](#tab-components--分頁元件)
5. [Helper Modules / 輔助模組](#helper-modules--輔助模組)
6. [Data Flow / 資料流程](#data-flow--資料流程)

---

## Overview / 概覽

The Agent Info Window (`AgentInfoWindow`) is a multi-tab dialog for displaying detailed information about a single agent. It supports six main tabs:

Agent 資訊視窗 (`AgentInfoWindow`) 是一個多分頁對話框，用於顯示單一 Agent 的詳細資訊。支援六個主要分頁：

1. **Information** - Basic info (ID, name, personality, identity) / 基本資料（ID、名稱、性格、身份等）
2. **Plan** - Plan tab showing the agent's Todo List / 計畫分頁，顯示代理人的代辦清單
3. **Memory Stream** - Memory browsing and search / 記憶流瀏覽與搜尋
4. **Relationship** - Interpersonal relationship overview / 人際關係概覽
5. **Interview** - Interview chat interface / 訪談對話介面
6. **Conversations** - Filtered conversation history for this agent / 此代理的過濾對話歷史

---

## File Structure / 檔案結構

```
agentinfowindow/
├── AgentInfoWindow.tsx    # Main window & tab management / 主視窗容器與分頁管理
├── InformationTab.tsx     # Basic info tab / 基本資訊分頁
├── PlanTab.tsx            # Plan tab (Todo List) / 計畫分頁
├── MemoryStreamTab.tsx    # Memory stream tab / 記憶流分頁
├── RelationshipTab.tsx    # Relationship tab / 關係分頁
├── InterviewTab.tsx       # Interview tab / 訪談分頁
├── ConversationsTab.tsx   # Conversations tab / 對話歷史分頁
├── types.ts               # Shared type definitions / 共用型別定義
├── happinessColor.ts      # Happiness color mapping / 快樂值顏色映射
└── useAgentMemories.ts    # Memory data Hook / 記憶資料管理 Hook
```

---

## Main Window Component / 主視窗元件

### AgentInfoWindow.tsx

Main container component responsible for:

主要容器元件，負責：

- Tab switching logic / 分頁切換邏輯
- Profile data loading and caching / Profile 資料載入與快取
- Toolbar (return, center, track, prev/next agent) / 工具列（返回、置中、追蹤、上/下一個 Agent）
- Keyboard navigation support / 鍵盤導航支援

#### Props Interface / Props 介面

```typescript
interface AgentInfoWindowProps {
  agent: AgentInfoData | null;  // Current agent data / 當前 Agent 資料
  open: boolean;                 // Is open / 是否開啟
  onClose: () => void;           // Close callback / 關閉回調
  onReturn: () => void;          // Return to list callback / 返回列表回調
  onCenter?: (agent: AgentInfoData) => void;      // Center camera / 置中攝影機
  onToggleTrack?: (agent: AgentInfoData) => void; // Toggle tracking / 切換追蹤
  trackingId?: number | null;    // Currently tracking agent ID / 目前追蹤的 Agent ID
  onPrevAgent?: (currentId: number) => void;  // Previous agent / 上一個 Agent
  onNextAgent?: (currentId: number) => void;  // Next agent / 下一個 Agent
  apiBase?: string;              // API base URL / API 基礎 URL
  onOpenRelationshipWeb?: (agentId: number) => void; // Open relationship web / 開啟關係網絡
}
```

#### Profile Cache Mechanism / Profile 快取機制

Uses a global Map to cache loaded agent profiles, avoiding duplicate requests:

使用全域 Map 快取已載入的 Agent profile，避免重複請求：

```typescript
const profileCacheRef = useRef<Map<number, any>>(
  (window as any).__AGENT_PROFILE_CACHE__ || new Map()
);
```

#### API 請求策略

1. **優先使用 Batch API**：
   ```typescript
   fetch(`${apiBase}/agent/batch?ids=${agent.id}&fields=${core.join(",")}`)
   ```

2. **Fallback 至單一 API**：
   ```typescript
   fetch(`${apiBase}/agent/${agent.id}`)
   ```

3. **補齊缺失欄位**：
   ```typescript
   fetch(`${apiBase}/agent/${agent.id}/${field}`)
   ```

---

## 分頁元件

### InformationTab.tsx

顯示 Agent 基本資訊，分為三個區塊：

1. **Roles** - User ID、名稱、年齡、性格、身份
2. **Current State** - 當前地點、動作狀態、位置座標
3. **Profile** - 興趣、習慣、目標

```typescript
interface InformationTabProps {
  agent: AgentInfoData;
  fullProfile: any;        // 完整 profile 資料
  loadingProfile: boolean; // 載入中狀態
}
```

---

### PlanTab.tsx

顯示 Agent 的代辦清單資料：

- Todo List：`GET /api/agent/<id>/todo`

使用目前選取之代理人的 `user_id` 呼叫單欄位端點，避免錯配。

若需要產生（或刷新）計畫，可在後端測試頁呼叫：

- 產生 Todo：`GET /api/agent/<id>/test_todo`

更多細節請參考：[Plan 分頁說明](./plan-tab.md)

---

### MemoryStreamTab.tsx

記憶流瀏覽介面，提供豐富的篩選與排序功能。

```typescript
interface MemoryStreamTabProps {
  agentId: number;
  apiBase: string;
  active: boolean;              // 是否為當前分頁
  fullProfile: any;
  setFullProfile: Dispatch<SetStateAction<any>>;
}
```

#### 功能特色

| 功能 | 說明 |
|------|------|
| 文字搜尋 | 搜尋記憶內容或涉及人物 |
| 排序模式 | 時間 / 重要性 / 快樂值 |
| 記憶類型 | all / short / long |
| 涉及人物篩選 | 下拉選單篩選特定人物 |
| 分頁瀏覽 | 5/10/20/50/100/all 筆每頁 |
| Debug 面板 | 顯示 ETag 與快取資訊 |

#### 記憶卡片視覺化

每則記憶顯示：
- 時間戳
- 記憶內容
- 涉及人物
- 重要性 & 快樂值數值
- 進度條（寬度=重要性，顏色=快樂值）

---

### RelationshipTab.tsx

顯示 Agent 人際關係列表，並提供連結至關係網絡視窗。

```typescript
interface RelationshipTabProps {
  relationships: any;
  loading: boolean;
  onOpenWeb: () => void;  // 開啟完整關係網絡視窗
}
```

---

### InterviewTab.tsx

訪談對話介面，可與 Agent 進行互動式問答。支援多 Agent 獨立對話記錄與緩存。

```typescript
interface InterviewTabProps {
  agent: AgentInfoData;
}
```

#### 主要功能

| 功能 | 說明 |
|------|------|
| 多 Agent 獨立對話 | 每個 Agent 有獨立的訪談對話記錄 |
| 消息緩存機制 | 全域 Map 快取每個 Agent 的對話歷史 |
| Agent 切換 | 自動保存舊 Agent 對話，加載新 Agent 對話 |
| LLM 集成 | 支援模擬 API 端點與真實 LLM 調用 |
| 實時互動 | 即時輸入、發送與回應顯示 |
| 自動滾動 | 新消息到達時自動滾動到底部 |

#### 消息緩存流程

```
Agent 切換時的邏輯：
1. 保存舊 Agent 的當前對話消息到全域快取
   messageCache.set(oldAgentId, messages)
   
2. 加載新 Agent 的對話記錄（如果存在）
   cachedMessages = messageCache.get(newAgentId) || []
   
3. 重置 UI 狀態
   - 清空輸入框 (setInputText(""))
   - 重置加載狀態 (setIsLoading(false))
   - 自動滾動到底部
```

#### API 端點

**生產模式**（USE_MOCK_API = false）：
```
POST /api/agent/{agentId}/interview
Content-Type: application/json

{
  "message": "user message text"
}

Response:
{
  "data": {
    "response": "agent response text"
  }
}
```

**模擬模式**（USE_MOCK_API = true）：
```
POST /api/agent/{agentId}/interview-mock
```

#### 調試模式

設置 `DEBUG = true` 可在瀏覽器控制台查看詳細日誌：
- 消息保存/加載事件
- Agent 切換事件
- API 請求與回應
- 錯誤詳情

詳細信息請參閱 [Interview 功能詳細說明](./interview.md)

---

## 輔助模組

### types.ts

共用型別定義：

```typescript
export interface AgentInfoData {
  id: number;
  name: string;
  age?: number;
  x?: number;
  y?: number;
  // 延遲載入欄位
  personality?: string[];
  identity?: string;
  hobbies?: string[];
  habits?: string[];
  goals?: string[];
  current_position?: [number, number];
  current_venue?: string;
}
```

---

### happinessColor.ts

根據快樂值 (-1 ~ 1) 計算對應顏色：

```typescript
export function happinessColor(value: number): string {
  // 負值 → 藍色系
  // 正值 → 暖色系
  // 0 → 中性灰
}
```

---

### useAgentMemories.ts

記憶資料管理 Custom Hook，封裝：

- **狀態管理**：搜尋詞、排序模式、分頁等
- **API 請求**：支援 ETag 快取
- **計算屬性**：篩選後項目、總頁數、最大重要性值

```typescript
export const useAgentMemories = ({
  agentId,
  apiBase,
  active,
  fullProfile,
  setFullProfile,
}) => {
  // 回傳 { state, setters, computed }
};
```

---

## 資料流程

```
┌─────────────────────────────────────────────────────────────────┐
│                    AgentInfoWindow                              │
│  ┌──────────────────────────────────────────────────────────┐   │
│  │  Profile 快取 (全域 Map)                                  │   │
│  └──────────────────────────────────────────────────────────┘   │
│                          │                                      │
│                          ▼                                      │
│  ┌──────────────────────────────────────────────────────────┐   │
│  │  useEffect: 載入 fullProfile                              │   │
│  │  1. 檢查快取 → 有則直接使用                               │   │
│  │  2. Batch API → /agent/batch?ids=X&fields=...            │   │
│  │  3. Fallback → /agent/X                                   │   │
│  │  4. 補齊缺失 → /agent/X/{field}                           │   │
│  └──────────────────────────────────────────────────────────┘   │
│                          │                                      │
│            ┌─────────────┼─────────────────┐                    │
│            ▼             ▼                 ▼                    │
│  ┌──────────────┐ ┌────────────┐  ┌───────────────┐             │
│  │InformationTab│ │MemoryStream│  │RelationshipTab│             │
│  │              │ │    Tab     │  │               │             │
│  │ - 顯示資料   │ │ - 獨立 API │  │ - fullProfile │             │
│  │              │ │ - 自身快取 │  │ .relationships│             │
│  └──────────────┘ └────────────┘  └───────────────┘             │
└─────────────────────────────────────────────────────────────────┘
```

---

## 返回上層

← [UI 架構總覽](./ui.md)
