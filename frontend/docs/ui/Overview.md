# Frontend UI Architecture / 前端 UI 架構說明

This document explains the UI component structure, functions, and relationships under the `frontend/src/ui/` folder.

本文件說明 `frontend/src/ui/` 資料夾下的 UI 元件結構、功能與相互關係。

---

## Table of Contents / 目錄

1. [Folder Structure Overview / 資料夾結構總覽](#資料夾結構總覽)
2. [Component Relationship Diagram / 元件關係圖](#元件關係圖)
3. [Top-Level UI Components / 頂層 UI 元件](#頂層-ui-元件)
4. [Conversation System / 對話系統](#對話系統)
5. [Agent Info Window Subsystem / Agent 資訊視窗子系統](#agent-資訊視窗子系統)
6. [Relationship Network Subsystem / 關係網絡子系統](#關係網絡子系統)
7. [Component Interaction Flow / 元件互動流程](#元件互動流程)

---

## Folder Structure Overview / 資料夾結構總覽

```
frontend/src/ui/
├── AgentsListWindow.tsx      # Agent list window / Agent 列表視窗
├── ConversationsWindow.tsx   # Conversation records window / 對話記錄視窗
├── ConversationToast.tsx     # New message notification Toast / 新訊息通知 Toast
├── RelationshipUpdateToast.tsx # Relationship update Toast / 關係更新通知 Toast
├── EmptyConversations.tsx    # Empty conversation state component / 空對話狀態元件
├── ErrorBoundary.tsx         # Error boundary for graceful error handling / 錯誤邊界元件
├── DebugPanel.tsx            # Debug panel (FPS/Zoom/Inspector) / 除錯面板
├── Minimap.tsx               # Minimap component / 小地圖元件
├── SettingsWindow.tsx        # Settings window / 設定視窗
├── TopActionBar.tsx          # Top action button bar / 頂部動作按鈕列
├── WeatherIcon.tsx           # Weather icon component / 天氣圖示元件
├── worldStatusToggle.css     # World status toggle styles / 世界狀態切換樣式
├── agentinfowindow/          # Agent info window subsystem / Agent 詳細資訊視窗子系統
│   ├── AgentInfoWindow.tsx   # Main window container / 主視窗容器
│   ├── InformationTab.tsx    # Basic info tab / 基本資訊分頁
│   ├── PlanTab.tsx           # Plan tab / 計畫分頁
│   ├── MemoryStreamTab.tsx   # Memory stream tab / 記憶流分頁
│   ├── RelationshipTab.tsx   # Relationship tab / 關係分頁
│   ├── InterviewTab.tsx      # Interview tab / 訪談分頁
│   ├── ConversationsTab.tsx  # Conversations tab / 對話分頁
│   ├── types.ts              # Shared type definitions / 共用型別定義
│   ├── happinessColor.ts     # Happiness color mapping / 快樂值顏色映射
│   └── useAgentMemories.ts   # Memory data Hook / 記憶資料 Hook
└── relationship/             # Relationship network visualization / 關係網絡視覺化子系統
    ├── RelationshipWebWindow.tsx  # Relationship network main window / 關係網絡主視窗
    ├── ParameterPanel.tsx         # Physics parameter control panel / 力學參數控制面板
    ├── constants.ts               # Constants and style definitions / 常數與樣式定義
    ├── forceEngine.ts             # Physics simulation engine / 力學模擬引擎
    ├── relationshipLayout.ts      # Layout algorithm / 佈局演算法
    ├── simulationConstants.ts     # Simulation constants / 模擬常數
    └── README_parameters.md       # Parameter documentation / 參數說明文件
```

---

## Component Relationship Diagram / 元件關係圖

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                              App.tsx (Main App / 主應用)                     │
└────────────┬────────────────────┬───────────────────┬───────────────────────┘
             │                    │                   │
             ▼                    ▼                   ▼
┌────────────────────┐  ┌─────────────────┐  ┌───────────────────┐
│   TopActionBar     │  │   DebugPanel    │  │     Minimap       │
│  ┌──────────────┐  │  │  - FPS Display  │  │  - World Thumbnail│
│  │ Settings Btn │──┼──►  - Zoom Info    │  │  - Window Position│
│  │ Agents Btn   │──┼──►  - Inspector    │  │  - Click Recenter │
│  │ Relation Btn │──┼─┐   Toggle        │  └───────────────────┘
│  │ Convers. Btn │──┼─┼─┐               │
│  └──────────────┘  │ │ │└─────────────────┘
└────────────────────┘ │ │
                       │
       ┌───────────────┼───────────────────────────────────────┐
       │               │                                       │
       ▼               ▼                                       ▼
┌──────────────┐ ┌────────────────────┐        ┌───────────────────────────┐
│SettingsWindow│ │  AgentsListWindow  │        │  RelationshipWebWindow    │
│ - Debug Toggle│ │  - Search Agent    │        │  - Force-directed graph   │
│              │ │  - Sort (recent/    │        │  - Zoom/Pan control       │
└──────────────┘ │    name)           │        │  - Node/Edge interaction  │
                 │  - Grid display     │        │  - Parameter panel        │
                 └─────────┬──────────┘        └─────────────┬─────────────┘
                           │                                  │
                           │ Click Agent                      │
                           │                                  │
       ┌───────────────────┴──────────────────────────────────┘
       │
       │  ┌───────────────────────────┐     ┌───────────────────┐
       │  │   ConversationsWindow     │◄────│ ConversationToast │
       │  │  - Conversation list      │     │  - New message    │
       │  │  - Message details        │     │    notification   │
       │  │  - Real-time WebSocket    │     │  - Click to jump  │
       │  │  - Participant filter     │     └───────────────────┘
       │  └───────────────────────────┘            │
       │                                           ▼
       │                              ┌───────────────────────────┐
       │                              │ RelationshipUpdateToast   │
       │                              │  - Relationship update    │
       │                              │    notification           │
       │                              │  - New / Updated          │
       │                              │  - Joint activity         │
       │                              └───────────────────────────┘
       │
                           ▼                                  │ Double-click node
            ┌──────────────────────────────┐                  │
            │      AgentInfoWindow         │◄─────────────────┘
            │  ┌─────────────────────────┐ │
            │  │ Tab Navigation          │ │
            │  ├─────────────────────────┤ │
            │  │ Information │ Plan │... │ │
            │  └──────┬──────┴──────┴────┘ │
            │         │                    │
            │  ┌──────▼──────────────────┐ │
            │  │  InformationTab         │ │
            │  │  PlanTab                │ │
            │  │  MemoryStreamTab        │ │
            │  │  RelationshipTab ───────┼─┼──► Open RelationshipWebWindow
            │  │  InterviewTab           │ │
            │  └─────────────────────────┘ │
            └──────────────────────────────┘
```

---

## Top-Level UI Components / 頂層 UI 元件

### TopActionBar.tsx

Top action button bar providing quick access to main feature windows.

頂部動作按鈕列，提供快速存取主要功能視窗。

```typescript
interface TopActionBarProps {
  top: number;              // 頂部位置 (px)
  buttonSize: number;       // 按鈕尺寸
  buttonGap: number;        // 按鈕間距
  onOpenSettings: () => void;      // 開啟設定視窗
  onOpenAgents: () => void;        // 開啟 Agent 列表
  onOpenRelationship: () => void;  // 開啟關係網絡
  onOpenConversations: () => void; // 開啟對話記錄
  pauseUpdating: boolean;   // 是否暫停更新
}
```

**包含按鈕：**
- ⚙️ Settings - 開啟設定視窗
- 👤 Agents - 開啟 Agent 列表
- 🔗 Relationship - 開啟關係網絡視窗
- 💬 Conversations - 開啟對話記錄視窗

---

### DebugPanel.tsx

除錯面板，顯示即時效能資訊與 Inspector 功能。

```typescript
export interface DebugStats {
  fps: number;                    // 每秒幀數
  zoom: number;                   // 當前縮放等級
  mode: "Ultra" | "Low" | "Tiles"; // LOD 模式
}

export interface InspectorHoverInfo {
  cellX: number; cellY: number;   // 格子座標
  tileX: number; tileY: number;   // Tile 座標
  type: number | string;          // 格子類型
  color: number;                  // 顏色值
  area: string;                   // 區域名稱
  facility: string;               // 設施名稱
}
```

**功能：**
- 顯示 FPS、縮放、LOD 模式
- Inspector 開關切換
- 日夜週期資訊 (Phase, Sunrise, Sunset)
- 滑鼠懸停時顯示格子/Agent 詳細資訊

---

### Minimap.tsx

小地圖元件，提供世界縮圖與快速導航。

```typescript
interface MinimapProps {
  worldWidth: number;       // 世界寬度 (px)
  worldHeight: number;      // 世界高度 (px)
  cellSize: number;         // 格子大小
  camera: { x, y, zoom };   // 攝影機狀態
  canvasWidth: number;      // 主畫布寬度
  canvasHeight: number;     // 主畫布高度
  lowResCanvas?: HTMLCanvasElement;      // 低解析度 LOD
  ultraLowResCanvas?: HTMLCanvasElement; // 超低解析度 LOD
  onRecenter: (worldPxX, worldPxY) => void;  // 重定位回調
  agents?: MinimapAgentMarker[];  // Agent 標記 (預留)
}
```

**功能：**
- 繪製世界縮圖 (使用 LOD canvas)
- 顯示當前視窗範圍矩形
- 點擊/拖曳重定位攝影機

---

### SettingsWindow.tsx

設定視窗，控制除錯面板顯示。

```typescript
interface SettingsWindowProps {
  open: boolean;
  showDebugPanel: boolean;
  onToggleDebugPanel: () => void;
  onClose: () => void;
}
```

---

### AgentsListWindow.tsx

Agent 列表視窗，顯示所有 Agent 並支援搜尋與排序。

```typescript
interface AgentsListWindowProps {
  apiBase: string;
  onClose: () => void;
  onSelectAgent: (agent: AgentSummary) => void;
  recencyMap: Record<number, number>;  // 最近點擊時間戳
  open: boolean;
}
```

**功能：**
- 自動輪詢 `/agent/` API 更新列表
- 搜尋過濾
- 排序模式：最近點擊 / 名稱
- 反向排序切換
- Grid 佈局展示 Agent 卡片

---

### WeatherIcon.tsx

天氣圖示元件，根據天氣狀態顯示對應圖示。

---

## 對話系統

對話系統提供 Agent 之間對話的即時監控與歷史查閱功能。

### 主要檔案

| 檔案 | 說明 |
|------|------|
| `ConversationsWindow.tsx` | 對話記錄主視窗 |
| `ConversationToast.tsx` | 新訊息通知 Toast |
| `EmptyConversations.tsx` | 空對話狀態元件 |
| `useConversations.ts` (hooks) | 對話資料管理 Hook |

### ConversationsWindow.tsx

對話記錄主視窗，提供雙欄式介面瀏覽所有對話。

```typescript
interface ConversationsWindowProps {
  open: boolean;
  onClose: () => void;
  apiBase?: string;
  initialConversationId?: number | null;  // 預選特定對話
}
```

**功能：**
- **左側面板 (30%)**：對話列表
  - 參與者篩選 (下拉選單)
  - 狀態篩選 (All / Active / Ended)
  - 顯示參與者、最後訊息預覽、訊息數量、時間戳
  - 活躍/結束狀態標籤
- **右側面板 (70%)**：訊息詳情
  - 對話標題 (參與者名稱)
  - 訊息氣泡 (左右對齊區分發話者)
  - 自動捲動至最新訊息
  - 對話結束原因顯示
- **即時更新**：WebSocket 連線狀態指示器

### ConversationToast.tsx

新訊息 Toast 通知，當有新對話訊息時在右下角彈出。

```typescript
interface ConversationToastProps {
  event: ConversationWSNewMessageEvent | null;
  duration?: number;  // 自動消失時間 (ms)，預設 3000
  onClick?: (conversationId: number) => void;  // 點擊跳轉回調
}
```

**功能：**
- 顯示新訊息通知 (發送者 → 接收者)
- 訊息內容預覽 (最多 50 字元)
- 滑入/淡出動畫效果
- 點擊跳轉至對應對話
- 自動消失計時器

### EmptyConversations.tsx

空對話狀態佔位元件。

```typescript
interface EmptyConversationsProps {
  message?: string;   // 主標題，預設 "No conversations yet"
  subtext?: string;   // 副標題，預設 "Conversations will appear here as agents interact"
}
```

**使用場景：**
- 對話列表為空時
- 未選擇對話時 (右側面板)

### useConversations Hook

對話資料管理 Hook，位於 `hooks/useConversations.ts`。

```typescript
interface UseConversationsOptions {
  apiBase?: string;
  pollIntervalMs?: number;      // 輪詢間隔，預設 10000ms
  agentNameFilter?: string;     // 篩選特定 Agent 的對話
  enableWebSocket?: boolean;    // 啟用 WebSocket，預設 true
}

interface UseConversationsResult {
  conversations: Conversation[];
  isLoading: boolean;
  isConnected: boolean;          // WebSocket 連線狀態
  error: string | null;
  latestEvent: ConversationWSNewMessageEvent | null;  // 最新 WS 事件
  filters: ConversationFilters;
  setFilters: React.Dispatch<React.SetStateAction<ConversationFilters>>;
  refetch: () => void;
}
```

**功能：**
- REST API 初始載入 (`/api/agent/conversations`)
- WebSocket 即時更新 (新訊息、對話結束)
- 自動重連機制
- 篩選器狀態管理 (狀態篩選、參與者篩選)
- 按最近活動排序

---

## Agent 資訊視窗子系統

詳細說明請參閱 [agentinfowindow.md](./agentinfowindow.md)

### 主要檔案

| 檔案 | 說明 |
|------|------|
| `AgentInfoWindow.tsx` | 主視窗容器，管理分頁切換與資料載入 |
| `InformationTab.tsx` | 基本資訊分頁 (ID, 名稱, 性格, 身份等) |
| `PlanTab.tsx` | 計畫分頁（待辦清單） |
| `MemoryStreamTab.tsx` | 記憶流分頁 (搜尋, 排序, 分頁) |
| `RelationshipTab.tsx` | 關係分頁 (連結至關係網絡) |
| `InterviewTab.tsx` | 訪談分頁 |
| `types.ts` | 共用型別 `AgentInfoData` |
| `happinessColor.ts` | 快樂值 → 顏色映射函式 |
| `useAgentMemories.ts` | 記憶資料管理 Hook |

### AgentInfoWindow.tsx

```typescript
interface AgentInfoWindowProps {
  agent: AgentInfoData | null;
  open: boolean;
  onClose: () => void;
  onReturn: () => void;           // 返回列表
  onCenter?: (agent) => void;     // 置中攝影機
  onToggleTrack?: (agent) => void; // 切換追蹤
  trackingId?: number | null;
  onPrevAgent?: (id) => void;     // 上一個 Agent (循環)
  onNextAgent?: (id) => void;     // 下一個 Agent (循環)
  apiBase?: string;
  onOpenRelationshipWeb?: (agentId) => void;  // 開啟關係網絡
}
```

**功能：**
- 5 個分頁：Information, Today Plan, Memory Stream, Relationship, Interview
- Profile 快取機制 (全域 Map)
- 鍵盤左右切換 Agent
- 外部事件監聽 (`agent-info-force-tab`)

### types.ts

```typescript
export interface AgentInfoData {
  id: number;
  name: string;
  age?: number;
  x?: number; y?: number;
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

### MemoryStreamTab.tsx

記憶流分頁，提供豐富的篩選與排序功能。

**功能：**
- 文字搜尋
- 排序：時間 / 重要性 / 快樂值
- 篩選：記憶類型 (all/short/long)、涉及人物
- 分頁瀏覽 (5/10/20/50/100/all)
- 快樂值視覺化進度條

### useAgentMemories.ts

記憶資料管理 Hook，封裝：
- API 請求與快取
- ETag 支援
- 搜尋/排序/篩選邏輯
- 分頁計算

---

## 關係網絡子系統

詳細說明請參閱 [relationship.md](./relationship.md)

### 主要檔案

| 檔案 | 說明 |
|------|------|
| `RelationshipWebWindow.tsx` | 關係網絡主視窗 |
| `ParameterPanel.tsx` | 力學參數控制面板 |
| `constants.ts` | 常數、樣式、預設參數 |
| `forceEngine.ts` | 力學模擬引擎 |
| `relationshipLayout.ts` | 輻射狀分層佈局演算法 |
| `simulationConstants.ts` | 模擬閾值常數 |
| `README_parameters.md` | 參數完整說明文件 |

### RelationshipWebWindow.tsx

```typescript
interface RelationshipWebWindowProps {
  open: boolean;
  onClose: () => void;
  apiBase: string;
  focusAgentId?: number | null;  // 初始聚焦 Agent
}
```

**功能：**
- 力導向圖渲染 (SVG)
- 滑鼠滾輪縮放 / 拖曳平移
- 節點拖曳固定
- Shift+Click 篩選鄰居
- 雙擊開啟 Agent 資訊視窗
- 搜尋列即時建議
- 參數面板調整力學行為

### 力學參數

| 參數 | 預設值 | 說明 |
|------|--------|------|
| `centerStrength` | 0.0025 | 中心拉力強度 |
| `repulsionStrength` | 2600 | 節點間斥力強度 |
| `linkStrength` | 0.03 | 彈簧剛性 |
| `linkDistance` | 140 | 彈簧目標長度 (px) |
| `filterDepth` | 1 | BFS 篩選深度 |

### constants.ts

```typescript
// 邊顏色根據 relationship_score 計算
export function edgeColor(score: number | undefined): string;

// 邊寬度根據 score 絕對值
export function edgeWidth(score: number | undefined): number;

// 預設參數
export const DEFAULT_CENTER_STRENGTH = 0.0025;
export const DEFAULT_REPULSION_STRENGTH = 2600;
export const DEFAULT_LINK_STRENGTH = 0.03;
export const DEFAULT_LINK_DISTANCE = 140;

// 聚焦動畫
export const FOCUS_ANIM_DURATION = 650;
export const FOCUS_SCALE = 1.6;

// 雙向邊偏移
export const BIDIRECTIONAL_OFFSET = 2;
```

### 佈局與模擬

- **初始佈局**：`radialDegreeLayerLayout` 根據節點度數分層放置
- **力學模擬**：`forceEngine.applyForces` 每幀更新位置
- **閒置優化**：軟閒置後降低更新頻率，硬閒置後暫停模擬

---

## 元件互動流程

### 開啟 Agent 資訊的流程

```
1. TopActionBar [Agents 按鈕]
        ↓
2. AgentsListWindow 開啟
        ↓ (點擊 Agent 卡片)
3. AgentInfoWindow 開啟
        ↓ (點擊 Relationship 分頁 → "View Web" 按鈕)
4. RelationshipWebWindow 開啟 (聚焦該 Agent)
        ↓ (雙擊節點)
5. AgentInfoWindow 開啟/切換至該 Agent
```

### 對話視窗互動流程

```
1. TopActionBar [Conversations 按鈕]
        ↓
2. ConversationsWindow 開啟
        ↓ (選擇對話)
3. 右側面板顯示訊息詳情

--- 或透過 Toast 通知 ---

1. WebSocket 收到新訊息事件
        ↓
2. ConversationToast 彈出通知
        ↓ (點擊 Toast)
3. ConversationsWindow 開啟並跳轉至該對話
```

### 事件通訊

| 事件名稱 | 方向 | 用途 |
|----------|------|------|
| `agent-info-force-tab` | → AgentInfoWindow | 強制切換分頁 |
| `relationship-web-focus-agent` | → RelationshipWebWindow | 聚焦特定節點 |
| `relationship-web-node-click` | RelationshipWebWindow → | 節點雙擊開啟 Agent 資訊 |

### WebSocket 事件 (對話系統)

| 事件類型 | 說明 |
|----------|------|
| `conversation.new_message` | 新對話訊息，包含 conversation_id、sender、recipient、message |
| `conversation.ended` | 對話結束，包含 conversation_id、ended_reason |

---

## 相關文件

- [地圖渲染流程](./map.md)
- [Agent 資訊視窗詳細說明](./agentinfowindow.md)
- [關係網絡詳細說明](./relationship.md)
- [關係網絡參數說明](../src/ui/relationship/README_parameters.md)
