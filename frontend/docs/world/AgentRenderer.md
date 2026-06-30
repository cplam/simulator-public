# Agent Renderer Documentation / Agent 渲染器文件

This document describes the agent rendering system in `frontend/src/world/agent/`.

本文件說明 `frontend/src/world/agent/` 中的 Agent 渲染系統。

---

## Table of Contents / 目錄

1. [Overview / 概覽](#overview--概覽)
2. [File Structure / 檔案結構](#file-structure--檔案結構)
3. [AgentRenderer Class / AgentRenderer 類別](#agentrenderer-class--agentrenderer-類別)
4. [Agent Configuration / Agent 配置](#agent-configuration--agent-配置)
5. [Visual Representation / 視覺呈現](#visual-representation--視覺呈現)
6. [Integration / 整合](#integration--整合)

---

## Overview / 概覽

The Agent Renderer system manages the visual representation of agents in the PixiJS world. It provides:

Agent 渲染器系統管理 PixiJS 世界中 Agent 的視覺呈現。它提供：

| Feature / 特性 | Description / 說明 |
|----------------|-------------------|
| Cross markers / 十字標記 | Diamond-shaped agent markers (fallback mode) / 菱形 Agent 標記（後備模式） |
| State-based colors / 狀態顏色 | Different colors for idle, moving, talking, etc. / 閒置、移動、對話等不同顏色 |
| Direction rotation / 方向旋轉 | Markers rotate based on facing direction / 標記根據面向方向旋轉 |
| Sprite animations / 精靈動畫 | Per-agent directional textures with 6-frame walk cycles in 4 cardinal directions (front/back/left/right) / 每個 Agent 的方向紋理，具有 4 個基本方向的 6 幀行走動畫 |
| Activity bubbles / 活動氣泡 | Floating text bubbles showing current action above agent / 顯示當前動作的浮動文字氣泡 |
| Name labels / 名稱標籤 | Optional agent name display / 可選的 Agent 名稱顯示 |

---

## File Structure / 檔案結構

```
world/agent/
├── AgentRenderer.ts    # Main renderer class / 主要渲染器類別
├── agentConfig.ts      # Color and size configuration / 顏色與大小配置
└── index.ts            # Module exports / 模組匯出
```

---

## AgentRenderer Class / AgentRenderer 類別

### Constructor / 建構函數

```typescript
interface AgentRendererOptions {
  tileSize: number;              // Tile size in pixels
  spriteType?: AgentSpriteType;  // "cross" | "sprite" (default: "cross")
  showLabels?: boolean;          // Show name labels (default: false)
  sizeMultiplier?: number;       // Base size multiplier (default: 1)
}

const renderer = new AgentRenderer(worldContainer, {
  tileSize: 32,
  showLabels: true,
});
```

### Key Methods / 主要方法

| Method / 方法 | Description / 說明 |
|---------------|-------------------|
| `updateAgents(agents: AgentRenderState[])` | Update all agent visuals / 更新所有 Agent 視覺 |
| `setZoom(zoom: number)` | Update zoom level for scaling / 更新縮放比例 |
| `dispose()` | Clean up all resources / 清理所有資源 |

### Internal Structure / 內部結構

```typescript
interface AgentVisual {
  id: number;
  container: Container;    // PixiJS container for agent
  graphics: Graphics;      // Graphics object for cross marker
  sprite?: Sprite;         // Optional sprite image
  label?: Text;            // Optional name label
  lastFacing: FacingDirection;
}
```

### Rendering Flow / 渲染流程

```
┌─────────────────────────────────────────────────────────────────────┐
│                        updateAgents()                                │
├─────────────────────────────────────────────────────────────────────┤
│  1. For each agent in render state:                                 │
│     ├── Get or create AgentVisual                                   │
│     ├── Calculate pixel position: x * tileSize, y * tileSize        │
│     ├── Update container position                                   │
│     ├── Update color based on actionState                           │
│     ├── Update rotation based on facing direction                   │
│     └── Update label text if enabled                                │
│                                                                     │
│  2. Remove visuals for agents no longer in state                    │
└─────────────────────────────────────────────────────────────────────┘
```

---

## Agent Configuration / Agent 配置

### Color Mapping / 顏色映射

**File / 檔案**: `agentConfig.ts`

```typescript
export const AGENT_COLORS: AgentColorMap = {
  default: "#ffeb3b",      // Bright yellow
  idle: "#ffeb3b",         // Yellow (idle)
  sleeping: "#9e9e9e",     // Gray (sleeping)
  talking: "#43aa58",      // Green (talking)
  moving: "#1e90ff",       // Blue (moving)
  activity: "#a06b1b",     // Brown (activity)
  "not applicable": "#ffeb3b",
};
```

### Size Configuration / 大小配置

| Constant / 常數 | Value / 值 | Description / 說明 |
|-----------------|-----------|-------------------|
| `AGENT_MARKER_BASE_SIZE` | 12 | Base marker size in pixels / 基礎標記大小（像素） |
| `AGENT_MARKER_ROTATE_DEG` | 45 | Rotation to form diamond / 旋轉角度形成菱形 |
| `AGENT_MARKER_STROKE_SCALE` | 5.0 | Stroke width multiplier / 描邊寬度倍率 |
| `AGENT_HOVER_RADIUS_CELLS` | 3 | Hover detection radius / 懸停檢測半徑 |

### State-Based Size Overrides / 狀態大小覆蓋

```typescript
export const AGENT_STATE_SIZE_OVERRIDE: { [state: string]: number } = {
  // moving: 14,  // Example: larger marker when moving
};
```

---

## Visual Representation / 視覺呈現

### Cross Marker / 十字標記

The default marker is a rotated cross (diamond shape):

預設標記是旋轉的十字（菱形）：

```
    ▲
   ╱ ╲
  ◀   ▶
   ╲ ╱
    ▼
```

### Facing Direction / 面向方向

| Direction / 方向 | Rotation / 旋轉 |
|------------------|-----------------|
| `up` / 上 | 0° |
| `right` / 右 | 90° |
| `down` / 下 | 180° |
| `left` / 左 | 270° |

### Zoom Handling / 縮放處理

Markers scale inversely with zoom to maintain consistent visual size:

標記根據縮放反向縮放以維持一致的視覺大小：

```typescript
const strokeWidth = AGENT_MARKER_STROKE_SCALE / this.currentZoom;
```

---

## Integration / 整合

### With useAgentsRenderer Hook / 與 useAgentsRenderer Hook 整合

```typescript
// In App.tsx or WorldView.tsx
const { agents } = useAgentsRenderer({ apiBase: "/api" });

// Pass to AgentRenderer
agentRenderer.updateAgents(agents);
```

### With WorldView / 與 WorldView 整合

```
┌─────────────────────────────────────────────────────────────────────┐
│                           WorldView.tsx                              │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│  ┌───────────────────┐     ┌───────────────────┐                    │
│  │  Tile Rendering   │     │  Facility Layer   │                    │
│  │  (z-index: 0)     │     │  (z-index: 10)    │                    │
│  └───────────────────┘     └───────────────────┘                    │
│                                                                      │
│  ┌───────────────────────────────────────────────────────────────┐  │
│  │                    AgentRenderer                               │  │
│  │                    (z-index: 1000)                             │  │
│  │  ┌─────────┐  ┌─────────┐  ┌─────────┐                        │  │
│  │  │ Agent 1 │  │ Agent 2 │  │ Agent 3 │  ...                   │  │
│  │  └─────────┘  └─────────┘  └─────────┘                        │  │
│  └───────────────────────────────────────────────────────────────┘  │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

---

## Sprite Type Extension / 精靈類型擴展

The renderer is designed to support future sprite-based animations:

渲染器設計為支援未來的精靈動畫：

```typescript
export type AgentSpriteType = "cross" | "sprite";

// Future implementation:
if (this.options.spriteType === "sprite") {
  // Load and display animated sprite
  // Support walk cycles, idle animations, etc.
}
```

### Marker Image / 標記圖片

The system preloads `/assets/agents.png` for sprite-based rendering when available.

系統預載 `/assets/agents.png` 供精靈渲染使用。

---

## Performance Considerations / 效能考量

| Aspect / 方面 | Strategy / 策略 |
|---------------|-----------------|
| Object pooling / 物件池 | Reuse AgentVisual objects / 重用 AgentVisual 物件 |
| Batch updates / 批次更新 | Update all agents in single frame / 單幀更新所有 Agent |
| Texture caching / 紋理快取 | Preload marker texture / 預載標記紋理 |
| Conditional labels / 條件標籤 | Only create labels when enabled / 僅在啟用時建立標籤 |
