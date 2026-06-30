# React Hooks Documentation / React Hooks 文件

This document describes all custom React hooks in `frontend/src/hooks/`.

本文件說明 `frontend/src/hooks/` 中所有自訂 React Hooks。

---

## Table of Contents / 目錄

1. [Overview / 概覽](#overview--概覽)
2. [useAgentMovement](#useagentmovement)
3. [useAgentsRenderer](#useagentsrenderer)
4. [useCameraTracking](#usecameratracking)
5. [useConversations](#useconversations)
6. [useSettingsControls](#usesettingscontrols)
7. [useWorldStatus](#useworldstatus)

---

## Overview / 概覽

| Hook | Purpose / 用途 |
|------|----------------|
| `useAgentMovement` | Single agent movement with smooth interpolation / 單一 Agent 移動與平滑插值 |
| `useAgentsRenderer` | All agents rendering state management / 所有 Agent 渲染狀態管理 |
| `useCameraTracking` | Camera position calculation with boundary awareness / 攝影機位置計算與邊界感知 |
| `useConversations` | Conversation list with WebSocket real-time updates / 對話列表與 WebSocket 即時更新 |
| `useSettingsControls` | UI settings state (inspector, debug panel, fullscreen) / UI 設定狀態 |
| `useWorldStatus` | World time, weather, pause state via WebSocket / 世界時間、天氣、暫停狀態 |

---

## useAgentMovement

**File / 檔案**: `useAgentMovement.ts`

Manages individual agent movement with smooth position interpolation between discrete path steps.

管理單一 Agent 移動，在離散路徑步驟間進行平滑位置插值。

### Interface / 介面

```typescript
interface UseAgentMovementOptions {
  agentId: number;
  apiBase?: string;          // Default: "/api"
  smoothDuration?: number;   // Default: 300ms
  pollInterval?: number;     // Default: 100ms
}

interface SmoothMovementState {
  current_position: [number, number];  // Real position from backend
  smoothPosition: [number, number];    // Interpolated position
  predictedNextPosition: [number, number] | null;  // Predicted next position for continuous interpolation
  movement_path: [number, number][];
  path_index: number;
  is_moving: boolean;
  target_position: [number, number] | null;
  progress: number;
  facing: FacingDirection;             // For sprite animation
}
```

### Usage / 使用方式

```typescript
const { state, isConnected } = useAgentMovement({
  agentId: 1,
  smoothDuration: 300,
});

// state.smoothPosition provides interpolated coordinates
// state.facing provides direction for animation
```

### Features / 特性

| Feature / 特性 | Description / 說明 |
|----------------|-------------------|
| Smooth interpolation / 平滑插值 | Animates between discrete positions / 在離散位置間動畫過渡 |
| WebSocket connection / WebSocket 連線 | Real-time movement updates / 即時移動更新 |
| Facing direction / 面向方向 | Calculates direction for sprite animation / 計算精靈動畫方向 |

---

## useAgentsRenderer

**File / 檔案**: `useAgentsRenderer.ts`

Manages rendering state for all agents with position polling and smooth interpolation.

管理所有 Agent 的渲染狀態，包含位置輪詢與平滑插值。

### Interface / 介面

```typescript
interface UseAgentsRendererOptions {
  apiBase?: string;           // Default: "/api"
  pollIntervalMs?: number;    // Default: 500ms
  smoothDuration?: number;    // Default: 300ms
  enableSmoothing?: boolean;  // Default: true
}

// Returns array of AgentRenderState
interface AgentRenderState {
  id: number;
  name: string;
  age: number;
  position: [number, number];  // Current interpolated position
  facing: FacingDirection;
  actionState: string;
  color: string;
}
```

### Usage / 使用方式

```typescript
const { agents, isLoading } = useAgentsRenderer({
  apiBase: "/api",
  pollIntervalMs: 500,
});

// agents is an array of AgentRenderState for rendering
```

### Data Flow / 資料流程

```
┌─────────────────────────────────────────────────────────────┐
│                    useAgentsRenderer                         │
├─────────────────────────────────────────────────────────────┤
│  1. Poll /api/agent/ for agent list                         │
│  2. Fetch position for each agent                           │
│  3. Update interpolation state                              │
│  4. Animation frame loop for smooth rendering               │
│                                                             │
│  API Calls:                                                 │
│  - GET /api/agent/                (list)                    │
│  - GET /api/agent/{id}?fields=current_position              │
└─────────────────────────────────────────────────────────────┘
```

---

## useCameraTracking

**File / 檔案**: `useCameraTracking.ts`

Calculates camera position to keep agent centered while respecting map boundaries.

計算攝影機位置以保持 Agent 置中，同時遵守地圖邊界。

### Interface / 介面

```typescript
interface CameraTrackingConfig {
  viewportWidth: number;
  viewportHeight: number;
  tileSize: number;
  mapWidth: number;
  mapHeight: number;
  centerPadding?: number;  // Default: 0.2 (0.0-1.0)
}

interface CameraTrackingResult {
  calculateCameraPosition: (agentPosition: [number, number]) => [number, number];
  isNearBoundary: (agentPosition: [number, number]) => boolean;
}
```

### Usage / 使用方式

```typescript
const { calculateCameraPosition, isNearBoundary } = useCameraTracking({
  viewportWidth: 800,
  viewportHeight: 600,
  tileSize: 32,
  mapWidth: 100,
  mapHeight: 80,
});

const [cameraX, cameraY] = calculateCameraPosition(agentPosition);
```

### Algorithm / 演算法

| Step / 步驟 | Description / 說明 |
|-------------|-------------------|
| 1. Calculate ideal center / 計算理想中心 | `agentPixel - viewport/2` |
| 2. Apply boundary clamping / 套用邊界限制 | `clamp(0, maxCamera)` |
| 3. Return camera position / 回傳攝影機位置 | `[cameraX, cameraY]` |

---

## useConversations

**File / 檔案**: `useConversations.ts`

Manages conversation list with REST polling and WebSocket real-time updates.

管理對話列表，結合 REST 輪詢與 WebSocket 即時更新。

### Interface / 介面

```typescript
interface UseConversationsOptions {
  apiBase?: string;           // Default: "/api"
  pollIntervalMs?: number;    // Default: 10000ms
  agentNameFilter?: string;   // Filter by agent name
  enableWebSocket?: boolean;  // Default: true
}

interface UseConversationsResult {
  conversations: Conversation[];
  allConversations: Conversation[];  // Raw conversations before filtering
  isLoading: boolean;
  isConnected: boolean;
  error: string | null;
  latestEvent: ConversationWSNewMessageEvent | null;
  latestRelationshipEvent: ConversationWSRelationshipUpdatedEvent | null;
  filters: ConversationFilters;
  setFilters: React.Dispatch<React.SetStateAction<ConversationFilters>>;
  refetch: () => void;
}
```

### WebSocket Events / WebSocket 事件

| Event Type / 事件類型 | Description / 說明 |
|----------------------|-------------------|
| `new_message` | New message in conversation / 對話中的新訊息 |
| `conversation_ended` | Conversation ended / 對話結束 |
| `relationship_updated` | Relationship score changed / 關係分數變更 |

### Usage / 使用方式

```typescript
const {
  conversations,
  isConnected,
  latestEvent,
  latestRelationshipEvent,
} = useConversations({
  apiBase: "/api",
  enableWebSocket: true,
});

// latestEvent triggers toast notifications
// latestRelationshipEvent triggers relationship toasts
```

---

## useSettingsControls

**File / 檔案**: `useSettingsControls.ts`

Manages UI settings state including inspector, debug panel, and fullscreen mode.

管理 UI 設定狀態，包含檢查器、除錯面板與全螢幕模式。

### Interface / 介面

```typescript
// Returns object with state and handlers
interface SettingsControlsResult {
  showInspector: boolean;
  setShowInspector: (value: boolean) => void;
  showDebugPanel: boolean;
  setShowDebugPanel: (value: boolean) => void;
  settingsWindowOpen: boolean;
  openSettingsWindow: () => void;
  closeSettingsWindow: () => void;
  toggleInspector: () => void;
  toggleDebugPanel: () => void;
  fullscreenMode: boolean;
  setFullscreenMode: (value: boolean) => void;
  toggleFullscreenMode: () => void;
}
```

### Keyboard Shortcuts / 鍵盤快捷鍵

| Shortcut / 快捷鍵 | Action / 動作 |
|------------------|---------------|
| `Shift + F` | Toggle fullscreen mode / 切換全螢幕模式 |

### Usage / 使用方式

```typescript
const {
  showInspector,
  toggleInspector,
  fullscreenMode,
  toggleFullscreenMode,
} = useSettingsControls(false);
```

---

## useWorldStatus

**File / 檔案**: `useWorldStatus.ts`

Manages world status (time, weather, pause state) via WebSocket connection.

透過 WebSocket 連線管理世界狀態（時間、天氣、暫停狀態）。

### Interface / 介面

```typescript
interface DayCycleState {
  phase?: string;              // "day" | "night" | "dawn" | "dusk"
  sunrise_local?: string;
  sunset_local?: string;
  solar_noon_local?: string;
  daylight_fraction?: number;  // 0.0 - 1.0
}

interface UseWorldStatusResult {
  worldTime: string;
  weather: string | null;
  backendError: string | null;
  worldPaused: boolean;
  pauseUpdating: boolean;
  dayCycle: DayCycleState | null;
  togglePause: () => Promise<void>;
  setWorldPaused: (paused: boolean) => void;
  changeWeather: (newWeather: string) => Promise<void>;
}
```

### WebSocket Data / WebSocket 資料

```json
{
  "current_time": "2024-01-15 14:30:00",
  "paused": false,
  "day_cycle": {
    "phase": "day",
    "daylight_fraction": 0.7
  }
}
```

### Usage / 使用方式

```typescript
const {
  worldTime,
  weather,
  worldPaused,
  dayCycle,
  togglePause,
} = useWorldStatus("/api");

// Display world time and control pause state
```

### Connection Flow / 連線流程

```
┌─────────────────────────────────────────────────────────────┐
│                     useWorldStatus                           │
├─────────────────────────────────────────────────────────────┤
│  1. Connect to /api/worldstatus/time/ws                     │
│  2. Receive time updates via WebSocket                      │
│  3. Auto-reconnect on disconnect (2s delay)                 │
│  4. togglePause() calls POST /api/worldstatus/pause         │
└─────────────────────────────────────────────────────────────┘
```

---

## Hook Dependencies Diagram / Hook 依賴關係圖

```
┌─────────────────────────────────────────────────────────────────────┐
│                              App.tsx                                 │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│  ┌──────────────────┐  ┌──────────────────┐  ┌──────────────────┐   │
│  │ useWorldStatus   │  │ useConversations │  │useSettingsControls│   │
│  │ (time, weather)  │  │ (chat, events)   │  │ (UI state)        │   │
│  └────────┬─────────┘  └────────┬─────────┘  └────────┬─────────┘   │
│           │                     │                     │             │
│           └─────────────────────┼─────────────────────┘             │
│                                 ▼                                   │
│  ┌──────────────────────────────────────────────────────────────┐   │
│  │                     useAgentsRenderer                         │   │
│  │              (all agents position & state)                    │   │
│  └───────────────────────────┬──────────────────────────────────┘   │
│                              │                                      │
│                              ▼                                      │
│  ┌──────────────────────────────────────────────────────────────┐   │
│  │                     useCameraTracking                         │   │
│  │              (camera position calculation)                    │   │
│  └──────────────────────────────────────────────────────────────┘   │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

---

## Best Practices / 最佳實踐

| Practice / 實踐 | Description / 說明 |
|-----------------|-------------------|
| Cleanup on unmount / 卸載時清理 | All hooks properly clean up WebSocket connections and timers / 所有 Hooks 正確清理 WebSocket 連線與計時器 |
| Reconnection logic / 重連邏輯 | WebSocket hooks auto-reconnect on disconnect / WebSocket Hooks 斷線時自動重連 |
| Memoization / 記憶化 | Use `useCallback` for stable function references / 使用 `useCallback` 確保函數參考穩定 |
| Error handling / 錯誤處理 | All hooks expose error state for UI feedback / 所有 Hooks 公開錯誤狀態供 UI 反饋 |
