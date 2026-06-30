# Vision Cone Visualization / 視野錐視覺化

This document describes the vision cone visualization system in `frontend/src/world/vision/`.

本文件說明 `frontend/src/world/vision/` 中的視野錐視覺化系統。

---

## Table of Contents / 目錄

1. [Overview / 概覽](#overview--概覽)
2. [VisionConeVisualizer Class / VisionConeVisualizer 類別](#visionconevisualizer-class--visionconevisualizer-類別)
3. [Configuration / 配置](#configuration--配置)
4. [Rendering / 渲染](#rendering--渲染)
5. [Integration / 整合](#integration--整合)

---

## Overview / 概覽

The Vision Cone Visualizer renders the visible area for each agent as a semi-transparent circular overlay. This helps users understand what each agent can "see" in the simulation.

視野錐視覺化器將每個 Agent 的可見區域渲染為半透明圓形覆蓋層。這幫助使用者了解每個 Agent 在模擬中能「看到」什麼。

```
┌─────────────────────────────────────────────────────────────────────┐
│                         World View                                   │
│                                                                      │
│              ╭──────────────╮                                        │
│            ╱                  ╲                                      │
│           │    Vision Cone     │                                     │
│           │   (semi-transparent)│                                    │
│           │        ◆           │  ← Agent                           │
│           │      Agent         │                                     │
│            ╲                  ╱                                      │
│              ╰──────────────╯                                        │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

---

## VisionConeVisualizer Class / VisionConeVisualizer 類別

### Constructor / 建構函數

```typescript
interface VisionConeVisualizerOptions {
  visionRadius?: number;  // Default: 10 tiles
  color?: number;         // Default: 0xcccccc (light grey)
  alpha?: number;         // Default: 0.35
}

const visualizer = new VisionConeVisualizer({
  visionRadius: 10,
  color: 0xcccccc,
  alpha: 0.35,
});
```

### Methods / 方法

| Method / 方法 | Description / 說明 |
|---------------|-------------------|
| `render(world, agents, tileSize)` | Render vision cones for all agents / 為所有 Agent 渲染視野錐 |
| `setVisible(visible: boolean)` | Toggle visibility / 切換可見性 |
| `isVisible(): boolean` | Check visibility state / 檢查可見性狀態 |
| `destroy()` | Clean up resources / 清理資源 |

---

## Configuration / 配置

### Default Constants / 預設常數

| Constant / 常數 | Value / 值 | Description / 說明 |
|-----------------|-----------|-------------------|
| `VISION_CONE_COLOR` | `0xcccccc` | Light grey / 淺灰色 |
| `VISION_CONE_ALPHA` | `0.35` | Semi-transparent / 半透明 |
| `VISION_RADIUS` | `10` | Default radius in tiles / 預設半徑（磁磚單位） |

### Customization / 自訂

```typescript
// Create visualizer with custom settings
const visualizer = new VisionConeVisualizer({
  visionRadius: 15,        // Larger vision range
  color: 0x4CAF50,         // Green tint
  alpha: 0.25,             // More transparent
});
```

---

## Rendering / 渲染

### Render Flow / 渲染流程

```
┌─────────────────────────────────────────────────────────────────────┐
│                          render()                                    │
├─────────────────────────────────────────────────────────────────────┤
│  1. Get or create vision cone layer (z-index: 5)                    │
│  2. Clear previous vision cones                                     │
│  3. For each agent:                                                 │
│     ├── Create Graphics circle                                      │
│     ├── Position at agent.smoothX * tileSize, agent.smoothY * tileSize│
│     ├── Radius = visionRadius * tileSize                            │
│     ├── Fill with color and alpha                                   │
│     └── Add stroke outline for clarity                              │
│  4. Add all circles to layer                                        │
└─────────────────────────────────────────────────────────────────────┘
```

### Layer Management / 圖層管理

The vision cone layer is positioned between the map and agents:

視野錐圖層位於地圖與 Agent 之間：

| Layer / 圖層 | Z-Index | Content / 內容 |
|--------------|---------|----------------|
| Tiles / 磁磚 | 0 | Ground, buildings / 地面、建築物 |
| Vision Cones / 視野錐 | 5 | Agent visible areas / Agent 可見區域 |
| Facilities / 設施 | 10 | Furniture, objects / 家具、物件 |
| Agents / Agent | 1000 | Agent markers / Agent 標記 |

### Circle Rendering / 圓形渲染

```typescript
// Each agent's vision cone
const circle = new Graphics();
circle.circle(
  agent.smoothX * tileSize,    // X position in pixels
  agent.smoothY * tileSize,    // Y position in pixels
  this.options.visionRadius * tileSize,  // Radius in pixels
);
circle.fill({
  color: this.options.color,
  alpha: this.options.alpha,
});
```

---

## Integration / 整合

### With WorldView / 與 WorldView 整合

```typescript
// In WorldView.tsx
import { VisionConeVisualizer } from "../vision/VisionConeVisualizer";

// Create visualizer
const visionVisualizer = new VisionConeVisualizer();

// In render loop
if (showVisionCones) {
  visionVisualizer.render(world, agents, tileSize);
}
```

### Toggle Visibility / 切換可見性

```typescript
// Toggle vision cone display
const toggleVisionCones = () => {
  if (visionVisualizer.isVisible()) {
    visionVisualizer.setVisible(false);
  } else {
    visionVisualizer.render(world, agents, tileSize);
    visionVisualizer.setVisible(true);
  }
};
```

---

## Backend Coordination / 後端協調

The frontend vision cone visualization works in coordination with the backend vision system:

前端視野錐視覺化與後端視覺系統協調運作：

| Component / 元件 | Role / 角色 |
|------------------|-------------|
| Frontend VisionConeVisualizer | Visual display only / 僅視覺顯示 |
| Backend VisionSystem | Actual visibility calculations / 實際可見性計算 |
| Backend Line of Sight | Wall/obstacle blocking / 牆壁/障礙物阻擋 |

### Vision Circle vs Line of Sight / 視野圓 vs 視線

```
┌─────────────────────────────────────────────────────────────────────┐
│                                                                      │
│           Vision Circle (Frontend)       Line of Sight (Backend)    │
│                                                                      │
│              ╭──────────╮                    ╭──────────╮            │
│            ╱              ╲                ╱    ████      ╲          │
│           │      ◆        │              │  ◆  ████ (wall)│          │
│           │    Agent      │              │ Agent blocked │          │
│            ╲              ╱                ╲              ╱          │
│              ╰──────────╯                    ╰──────────╯            │
│                                                                      │
│   Simple radius display           Backend calculates blocked tiles  │
└─────────────────────────────────────────────────────────────────────┘
```

---

## Performance / 效能

| Aspect / 方面 | Strategy / 策略 |
|---------------|-----------------|
| Layer reuse / 圖層重用 | Single container for all vision cones / 所有視野錐共用單一容器 |
| Clear and redraw / 清除重繪 | Full clear each frame / 每幀完全清除 |
| Conditional rendering / 條件渲染 | Only render when visible / 僅在可見時渲染 |
| Graphics objects / 圖形物件 | Create new Graphics per agent per frame / 每 Agent 每幀建立新 Graphics |

### Optimization Notes / 優化注意

- Vision cones are recreated each frame for simplicity
- For large agent counts, consider object pooling
- The z-index sorting ensures proper layering

- 為簡化起見，視野錐每幀重新建立
- 對於大量 Agent，考慮物件池
- z-index 排序確保正確分層
