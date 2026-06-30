# Relationship Network Subsystem / 關係網絡子系統

This document details the component architecture and physics simulation in `frontend/src/ui/relationship/`.

本文件詳細說明 `frontend/src/ui/relationship/` 資料夾的元件架構與力學模擬原理。

---

## Table of Contents / 目錄

1. [Overview / 概覽](#overview--概覽)
2. [File Structure / 檔案結構](#file-structure--檔案結構)
3. [Main Window Component / 主視窗元件](#main-window-component--主視窗元件)
4. [Physics Simulation / 力學模擬系統](#physics-simulation--力學模擬系統)
5. [Layout Algorithm / 佈局演算法](#layout-algorithm--佈局演算法)
6. [Parameter Controls / 參數控制](#parameter-controls--參數控制)
7. [Interaction Features / 互動功能](#interaction-features--互動功能)
8. [Performance Optimization / 效能優化](#performance-optimization--效能優化)

---

## Overview / 概覽

The Relationship Web Window (`RelationshipWebWindow`) uses a force-directed graph to visualize interpersonal relationships between all agents.

關係網絡視窗 (`RelationshipWebWindow`) 使用力導向圖（Force-Directed Graph）視覺化呈現所有 Agent 之間的人際關係。

**Key Features / 主要特色：**
- Radial layered initial layout / 輻射狀分層初始佈局
- Custom physics simulation engine / 自訂力學模擬引擎
- Real-time parameter adjustment / 即時參數調整
- Depth filtering (BFS) / 深度篩選（BFS）
- Bidirectional edge separation rendering / 雙向邊分離渲染

---

## File Structure / 檔案結構

```
relationship/
├── RelationshipWebWindow.tsx  # Main window component / 主視窗元件
├── ParameterPanel.tsx         # Parameter control panel / 參數控制面板
├── constants.ts               # Constants and styles / 常數與樣式
├── forceEngine.ts             # Physics simulation engine / 力學模擬引擎
├── relationshipLayout.ts      # Layout algorithm / 佈局演算法
├── simulationConstants.ts     # Simulation thresholds / 模擬閾值
└── README_parameters.md       # Parameter documentation / 參數詳細說明
```

---

## Main Window Component / 主視窗元件

### RelationshipWebWindow.tsx

Main container responsible for:

主要容器，負責：

- Data fetching and graph construction / 資料獲取與圖建構
- SVG rendering / SVG 渲染
- Window controls (zoom, pan) / 視窗控制（縮放、平移）
- Event handling / 事件處理

#### Props Interface / Props 介面

```typescript
interface RelationshipWebWindowProps {
  open: boolean;
  onClose: () => void;
  apiBase: string;
  focusAgentId?: number | null;  // Initial focus / 初始聚焦
}
```

#### Data Structure / 資料結構

```typescript
interface GraphData {
  nodes: AgentSummaryLite[];   // { user_id, name }
  edges: RelationshipEdgeSim[]; // { source, target, score?, type? }
}
```

#### API 請求

優先使用聚合 API，失敗時 fallback：

```typescript
// 主要 API
const aggUrl = `${apiBase}/agent/relationships/all`;

// Fallback: 逐一請求
for (const ag of baseList) {
  fetch(`${apiBase}/agent/${ag.user_id}/relationships`);
}
```

---

## 力學模擬系統

### forceEngine.ts

實作四種力的計算與速度積分：

#### 1. 中心拉力 (Center Pull)

將節點拉向原點：

$$F_c = -k_c \cdot \vec{p}$$

- $k_c$: `centerStrength` (預設 0.0025)
- $\vec{p}$: 節點位置向量

#### 2. 節點斥力 (Repulsion)

節點兩兩互斥（反平方定律）：

$$F_r = k_r \cdot \frac{\hat{d}}{||\vec{d}||^2}$$

- $k_r$: `repulsionStrength` (預設 2600)
- $\vec{d}$: 兩節點間的位移向量

#### 3. 彈簧力 (Link Spring)

連接的節點間存在彈簧力：

$$F_s = k_s \cdot (||\vec{d}|| - L) \cdot \hat{d}$$

- $k_s$: `linkStrength` (預設 0.03)
- $L$: `linkDistance` (預設 140px)

#### 4. 阻尼 (Damping)

每幀衰減速度：

$$\vec{v}_{new} = \vec{v} \cdot 0.9$$

### 積分流程

```typescript
function applyForces(state, nodes, edges, params, dt) {
  // 1. 初始化缺失的速度
  // 2. 計算 O(N²) 斥力
  // 3. 計算彈簧力
  // 4. 應用中心拉力
  // 5. 積分位置: p += v * dt
  // 6. 阻尼衰減: v *= 0.9
}
```

---

## 佈局演算法

### relationshipLayout.ts

提供 `radialDegreeLayerLayout` 函式，根據節點度數分層放置：

```typescript
interface LayoutOptions {
  baseRadius: number;      // 內圈半徑 (預設 90)
  layerGap: number;        // 層間距 (預設 150)
  minArcLen: number;       // 最小弧長 (預設 95)
  centerSingleFirst: boolean; // 度數最高者置中
}

function radialDegreeLayerLayout(
  nodes: AgentSummaryLite[],
  edges: RelationshipEdgeRaw[],
  options?: LayoutOptions
): Record<number, { x: number; y: number }>;
```

**分層邏輯：**
1. 計算每個節點的度數（入+出）
2. 度數最高者置於中心
3. 其餘按度數分層，外層度數較低
4. 每層節點均勻分佈於圓周

---

## 參數控制

### ParameterPanel.tsx

側邊參數控制面板，提供：

| 控制項 | 參數 | 範圍 |
|--------|------|------|
| 深度滑桿 | `filterDepth` | 1 ~ 6 |
| 中心拉力 | `centerStrength` | 0.001 ~ 0.02 |
| 斥力強度 | `repulsionStrength` | 500 ~ 8000 |
| 彈簧剛性 | `linkStrength` | 0.001 ~ 0.2 |
| 彈簧長度 | `linkDistance` | 40 ~ 400 |
| 力學開關 | `enableForces` | on/off |

### constants.ts

預設值與 UI 樣式：

```typescript
// 預設參數
export const DEFAULT_CENTER_STRENGTH = 0.0025;
export const DEFAULT_REPULSION_STRENGTH = 2600;
export const DEFAULT_LINK_STRENGTH = 0.03;
export const DEFAULT_LINK_DISTANCE = 140;

// 滑桿範圍
export const FORCE_PARAM_LIMITS = {
  center: { min: 0.001, max: 0.02, step: 0.0005 },
  repulsion: { min: 500, max: 8000, step: 100 },
  linkStrength: { min: 0.001, max: 0.2, step: 0.005 },
  linkDistance: { min: 40, max: 400, step: 10 },
};

// 邊顏色函式 (score -1~1 映射)
export function edgeColor(score: number | undefined): string;

// 邊寬度函式 (|score| 映射 1~4)
export function edgeWidth(score: number | undefined): number;
```

---

## 互動功能

### 視窗控制

| 操作 | 功能 |
|------|------|
| 滑鼠滾輪 | 以游標為中心縮放 |
| 拖曳背景 | 平移視窗 |
| 拖曳節點 | 固定節點位置 |

### 節點互動

| 操作 | 功能 |
|------|------|
| 單擊 | 清除搜尋高亮 |
| Shift+單擊 | 切換篩選（僅顯示 N 層鄰居） |
| 雙擊 | 開啟 Agent 資訊視窗 |

### 搜尋功能

```typescript
// 即時建議
graph.nodes.filter(n => 
  n.name.toLowerCase().includes(searchTerm.toLowerCase())
);

// 鍵盤導航
ArrowDown/ArrowUp: 切換建議項
Enter: 選擇並聚焦
Escape: 關閉建議
```

### 聚焦動畫

```typescript
const FOCUS_ANIM_DURATION = 650;  // ms
const FOCUS_SCALE = 1.6;          // 目標縮放

// 使用 easeOutCubic 緩動
const easeOutCubic = (t) => 1 - Math.pow(1 - t, 3);
```

---

## 效能優化

### simulationConstants.ts

閒置偵測閾值：

```typescript
export const IDLE_SOFT_THRESHOLD_MS = 3000;   // 軟閒置
export const IDLE_HARD_THRESHOLD_MS = 8000;   // 硬閒置
export const IDLE_SPEED_THRESHOLD = 0.5;      // 速度閾值
export const SLOW_MODE_INTERVAL_MS = 100;     // 慢速模式間隔
```

### 閒置模式

1. **正常模式**：每幀更新
2. **軟閒置**：3 秒無互動且速度低於閾值 → 降低更新頻率
3. **硬閒置**：8 秒無互動 → 暫停模擬

### 喚醒機制

任何互動（縮放、平移、拖曳、參數變更）會：
1. 重設閒置計時器
2. 恢復正常更新頻率
3. 重啟模擬（若已暫停）

```typescript
const wakeSimulation = useCallback(() => {
  lastInteractionRef.current = performance.now();
  if (simPausedRef.current || slowModeRef.current) {
    simPausedRef.current = false;
    slowModeRef.current = false;
    runSimulation();
  }
}, [runSimulation]);
```

---

## 雙向邊渲染

當 A→B 與 B→A 同時存在時：

```typescript
// 計算垂直偏移向量
const dx = pB.x - pA.x;
const dy = pB.y - pA.y;
const len = Math.sqrt(dx*dx + dy*dy);
const perpX = -dy / len * BIDIRECTIONAL_OFFSET;
const perpY = dx / len * BIDIRECTIONAL_OFFSET;

// 較大 ID 的源節點使用 +偏移，較小 ID 使用 -偏移
const sign = source > target ? 1 : -1;
startX += perpX * sign;
startY += perpY * sign;
```

---

## 外部事件

### 接收事件

```typescript
// 聚焦特定節點
window.addEventListener("relationship-web-focus-agent", (e) => {
  const id = e.detail.user_id;
  // 平移 + 縮放動畫至該節點
});
```

### 發送事件

```typescript
// 雙擊節點時
const evt = new CustomEvent("relationship-web-node-click", {
  detail: { user_id: id, tab: "relationship" }
});
window.dispatchEvent(evt);
```

---

## 返回上層

← [UI 架構總覽](./ui.md)
