# TypeScript Type Definitions / TypeScript 型別定義

This document describes all TypeScript type definitions in `frontend/src/types/`.

本文件說明 `frontend/src/types/` 中所有 TypeScript 型別定義。

---

## Table of Contents / 目錄

1. [Overview / 概覽](#overview--概覽)
2. [Agent Types / Agent 型別](#agent-types--agent-型別)
3. [Conversation Types / 對話型別](#conversation-types--對話型別)
4. [Grid Types / 格子型別](#grid-types--格子型別)
5. [World Types / 世界型別](#world-types--世界型別)
6. [Facility Types / 設施型別](#facility-types--設施型別)
7. [Config Types / 配置型別](#config-types--配置型別)
8. [MapConfig Types / 地圖配置型別](#mapconfig-types--地圖配置型別)

---

## Overview / 概覽

| File / 檔案 | Purpose / 用途 |
|-------------|----------------|
| `agent.ts` | Agent marker and render state types / Agent 標記與渲染狀態型別 |
| `conversation.ts` | Conversation and WebSocket event types / 對話與 WebSocket 事件型別 |
| `grid.ts` | Grid cell and data types / 格子與資料型別 |
| `world.ts` | World snapshot and tile types / 世界快照與磁磚型別 |
| `facility.ts` | Facility marker types / 設施標記型別 |
| `config.ts` | Configuration types / 配置型別 |
| `mapConfig.ts` | Map configuration types / 地圖配置型別 |
| `index.ts` | Re-exports all types / 重新匯出所有型別 |

---

## Agent Types / Agent 型別

**File / 檔案**: `agent.ts`

### FacingDirection / 面向方向

```typescript
export type FacingDirection = "north" | "south" | "east" | "west";
```

Used for sprite animation direction.

用於精靈動畫方向。

### AgentMarker / Agent 標記

```typescript
export interface AgentMarker {
  id: number;
  name: string;
  age: number;
  x: number;
  y: number;
  action_state: string;
  /** Emoji icon representing the current action (e.g. 💬, 🏃) */
  action_icon: string;
  color: string;
  facing?: FacingDirection;
}
```

Base data for rendering agent on map.

在地圖上渲染 Agent 的基礎資料。

### AgentRenderState / Agent 渲染狀態

```typescript
export interface AgentRenderState extends AgentMarker {
  smoothX: number;      // Interpolated X position
  smoothY: number;      // Interpolated Y position
  isMoving: boolean;
  facing: FacingDirection;
}
```

Extended state with smooth position interpolation.

包含平滑位置插值的擴展狀態。

### Helper Function / 輔助函數

```typescript
export function calculateFacingDirection(dx: number, dy: number): FacingDirection;
```

| Delta / 差值 | Direction / 方向 |
|-------------|-----------------|
| dx > 0 | `"east"` |
| dx < 0 | `"west"` |
| dy > 0 | `"south"` |
| dy < 0 | `"north"` |

---

## Conversation Types / 對話型別

**File / 檔案**: `conversation.ts`

### ConversationMessage / 對話訊息

```typescript
export interface ConversationMessage {
  sender: string;
  recipient: string;
  addressed_to?: string | null;
  content: string;
  timestamp: string;
  conversation_id: number;
}
```

### Conversation / 對話

```typescript
export interface Conversation {
  id: number;
  participants: string[];
  started_at: string;
  ended_at: string | null;
  last_message_at: string;
  message_count: number;
  messages: ConversationMessage[];
  ended_reason?: string;
  relationship_updated?: Record<string, RelationshipUpdateInfo>;
}
```

### RelationshipUpdateInfo / 關係更新資訊

```typescript
export interface RelationshipUpdateInfo {
  updated: boolean;
  is_new?: boolean;
  target: string;
  old_score?: number | null;
  new_score?: number | null;
}
```

### WebSocket Events / WebSocket 事件

```typescript
export type ConversationWSEventType = 
  | "connected" 
  | "new_message" 
  | "conversation_ended" 
  | "relationship_updated" 
  | "pong";

export interface ConversationWSNewMessageEvent {
  type: "new_message";
  data: {
    conversation_id: number;
    participants: string[];
    message: ConversationMessage;
  };
}

export interface ConversationWSEndedEvent {
  type: "conversation_ended";
  data: {
    conversation_id: number;
    participants: string[];
    ended_at: string;
    ended_reason: string | null;
  };
}

export interface ConversationWSRelationshipUpdatedEvent {
  type: "relationship_updated";
  data: {
    conversation_id: number;
    participants: [string, string];
    updates: Record<string, RelationshipUpdateInfo>;
  };
}
```

### Filters / 篩選器

```typescript
export interface ConversationFilters {
  statusFilter: "all" | "active" | "ended";
}
```

---

## Grid Types / 格子型別

**File / 檔案**: `grid.ts`

### CellType Enum / 格子類型列舉

```typescript
export enum CellType {
  EMPTY = 0,
  PATH = 1,
  FACILITY = 2,
  OBSTACLE = 3,
}
```

### GridCell / 格子

```typescript
export interface GridCell {
  wwwtype: CellType;
  color: number;
  properties?: {
    name?: string;
    capacity?: number;
    facilityType?: string;
    [key: string]: any;
  };
}
```

### GridData / 格子資料

```typescript
export type GridData = GridCell[][];
```

---

## World Types / 世界型別

**File / 檔案**: `world.ts`

### TileId / 磁磚 ID

```typescript
export type TileId = number;
```

### TilePaletteEntry / 磁磚調色盤項目

```typescript
export interface TilePaletteEntry {
  tileId: TileId;
  type: string;           // Area type key (e.g., "apartment")
  displayName?: string;   // UI display name
  color?: number | string;
  walled?: boolean;       // Blocks movement
  category?: string;
  indoor?: boolean;
}
```

### TileWorldSnapshot / 磁磚世界快照

```typescript
export interface TileWorldSnapshot {
  version: number;
  width: number;
  height: number;
  cellSize?: number;
  palette?: TilePaletteEntry[];
  tiles2D: TileId[][];    // [y][x]
  meta?: {
    facility?: unknown[];
    facilityDefinitions?: Record<string, unknown>;
    areaTypes?: Record<string, unknown>;
    name?: string;
    description?: string;
    [key: string]: unknown;
  };
}
```

### TileWorldDiff / 磁磚世界差異

```typescript
export interface TileDiffCell {
  x: number;
  y: number;
  tileId: TileId;
}

export interface TileWorldDiff {
  version: number;
  cells: TileDiffCell[];
  paletteAppend?: TilePaletteEntry[];
  meta?: Record<string, unknown>;
}
```

---

## Facility Types / 設施型別

**File / 檔案**: `facility.ts`

### FacilityMarker / 設施標記

```typescript
export interface FacilityMarker {
  id: string;
  type: string;
  x: number;
  y: number;
  width: number;
  height: number;
  rotation?: number;
  properties?: Record<string, unknown>;
}
```

---

## Config Types / 配置型別

**File / 檔案**: `config.ts`

General configuration type definitions for application settings.

應用程式設定的一般配置型別定義。

---

## MapConfig Types / 地圖配置型別

**File / 檔案**: `mapConfig.ts`

### AreaTypeConfig / 區域類型配置

```typescript
export interface AreaTypeConfig {
  id?: number;
  displayName: string;
  colour: string;       // hex color
  walled: boolean;
  category: string;
}
```

### FacilityDefinition / 設施定義

```typescript
export interface FacilityDefinition {
  displayName: string;
  colour: string;                // hex color
  dimension: [number, number];   // [width, height]
  center: [number, number];      // [x, y] offset
  allowedCategory: string[];
  category: string;
}
```

### MapConfig / 地圖配置

```typescript
export interface MapConfig {
  version: number;
  areaTypes: Record<string, AreaTypeConfig>;
  facilityDefinitions: Record<string, FacilityDefinition>;
  categories?: Record<string, { displayName: string }>;
}
```

---

## Type Usage Diagram / 型別使用關係圖

```
┌─────────────────────────────────────────────────────────────────────┐
│                              App.tsx                                 │
└────────────────────────────────────┬────────────────────────────────┘
                                     │
         ┌───────────────────────────┼───────────────────────────┐
         │                           │                           │
         ▼                           ▼                           ▼
┌─────────────────┐    ┌──────────────────────┐    ┌──────────────────┐
│  AgentRenderState│    │   TileWorldSnapshot   │    │   Conversation   │
│  AgentMarker     │    │   TilePaletteEntry    │    │ ConversationMsg  │
│  FacingDirection │    │   FacilityMarker      │    │ WSEvents         │
└─────────────────┘    └──────────────────────┘    └──────────────────┘
         │                           │                           │
         │ Used by                   │ Used by                   │ Used by
         ▼                           ▼                           ▼
┌─────────────────┐    ┌──────────────────────┐    ┌──────────────────┐
│ useAgentsRenderer│    │      WorldView        │    │ useConversations │
│ AgentRenderer    │    │   GridDataProvider    │    │ConversationsWindow│
└─────────────────┘    └──────────────────────┘    └──────────────────┘
```

---

## Import Examples / 匯入範例

```typescript
// Import specific types
import { AgentRenderState, FacingDirection } from "../types/agent";
import { Conversation, ConversationMessage } from "../types/conversation";
import { TileWorldSnapshot, FacilityMarker } from "../types/world";

// Import all types from index
import type { 
  AgentRenderState, 
  Conversation, 
  TileWorldSnapshot,
  GridData 
} from "../types";
```

---

## Best Practices / 最佳實踐

| Practice / 實踐 | Description / 說明 |
|-----------------|-------------------|
| Use `type` imports / 使用 type 匯入 | `import type { X }` for type-only imports / 僅型別匯入使用 `import type` |
| Prefer interfaces / 偏好介面 | Use `interface` for object shapes / 物件結構使用 `interface` |
| Use enums sparingly / 謹慎使用列舉 | Prefer union types when possible / 可能時優先使用聯合型別 |
| Document with JSDoc / 使用 JSDoc 文件化 | Add JSDoc comments for complex types / 為複雜型別添加 JSDoc 註解 |
