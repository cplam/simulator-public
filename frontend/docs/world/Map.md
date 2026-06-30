# WorldView Map Rendering / WorldView 地圖渲染流程說明

This document explains how `WorldView.tsx` fetches map data from the backend, parses each cell's type, and renders the complete map.

本文件說明 `WorldView.tsx` 如何從後端取得地圖資料，解析每個格子的類型，最終渲染出完整的地圖。

---

## Table of Contents / 目錄

1. [Data Flow Overview / 資料流程概覽](#data-flow-overview--資料流程概覽)
2. [Backend Data Structure / 後端資料結構](#backend-data-structure--後端資料結構)
3. [Frontend Data Fetching / 前端資料獲取](#frontend-data-fetching--前端資料獲取)
4. [Data Transformation & Types / 資料轉換與類型定義](#data-transformation--types--資料轉換與類型定義)
5. [Texture Configuration / Texture 配置系統](#texture-configuration--texture-配置系統)
6. [Facility Rendering & Rotation / 設施渲染與旋轉處理](#facility-rendering--rotation--設施渲染與旋轉處理)
7. [Inspector Panel / Inspector 面板](#inspector-panel--inspector-面板)
8. [Rendering Flow / 渲染流程](#rendering-flow--渲染流程)

---

## Data Flow Overview / 資料流程概覽

```
┌─────────────────────────────────────────────────────────────────────────┐
│                           BACKEND                                       │
├─────────────────────────────────────────────────────────────────────────┤
│  map_config.json ──┐                                                    │
│  (area_types,      │                                                    │
│   facility_defs,   ├──► SandboxMap.py ──► API /world-map               │
│   IDs, categories) │       get_tiles()       (JSON Response)            │
│                    │                                                    │
│  world_map.json ───┘                                                    │
│  (areas, grids,                                                         │
│   facility)                                                             │
└────────────────────────────────┬────────────────────────────────────────┘
                                 │ HTTP GET
                                 ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                           FRONTEND                                      │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                         │
│  ┌──────────────────────┐     ┌──────────────────────────┐             │
│  │  GridDataProvider    │     │   textureConfig.ts       │             │
│  │  (資料獲取)           │     │  (Texture 定義 - 前端專屬) │             │
│  └──────────┬───────────┘     └──────────────────────────┘             │
│             │                                                           │
│             ▼                                                           │
│  ┌──────────────────────┐                                               │
│  │  setMapConfig()      │ ◄─── areaFacilityConfig.ts                   │
│  │  (設置全域配置)       │      (動態載入的區域/設施配置)                  │
│  └──────────┬───────────┘                                               │
│             │                                                           │
│             ▼                                                           │
│  ┌──────────────────────┐                                               │
│  │   WorldView.tsx      │                                               │
│  │   (PixiJS Rendering) │                                               │
│  └──────────────────────┘                                               │
│                                                                         │
└─────────────────────────────────────────────────────────────────────────┘
```

---

## Backend Data Structure / 後端資料結構

### 1. Map Configuration / 地圖配置（`map_config.json`）

Defines all area types and facilities, **including ID assignment**:

定義所有區域類型和設施，**包含 ID 分配**：

```json
{
  "version": 2,
  "area_types": {
    "road": { 
      "id": 0,
      "display_name": "Road", 
      "colour": [0.75, 0.75, 0.75], 
      "walled": false,
      "category": "infrastructure"
    },
    "apartment": {
      "id": 100,
      "display_name": "Apartment",
      "colour": [1, 0.65, 0],
      "walled": true,
      "category": "residential"
    }
  },
  "facility_definitions": {
    "bed": {
      "display_name": "Bed",
      "colour": [0.8, 0.8, 0.9],
      "dimension": [2, 1],
      "center": [0, 0],
      "allowed_category": ["residential"],
      "category": "furniture"
    }
  },
  "categories": {
    "infrastructure": { "display_name": "Infrastructure" },
    "residential": { "display_name": "Residential" },
    "furniture": { "display_name": "Furniture" }
  }
}
```

### 2. 地圖實例（`world_map.json`）

實際的地圖資料：

```json
{
  "config_ref": "map_config.json",
  "name": "Default Town",
  "width": 40,
  "height": 30,
  "areas": {
    "100": { "type": "apartment", "name": "Apartment 100" },
    "200": { "type": "school", "name": "ABC School" }
  },
  "grids": [[1, 0, 100, ...], ...],
  "facility": [
    { "name": "bed", "x": 3, "y": 1, "rotation": 0 }
  ]
}
```

**注意**：設施實例**必須**包含 `name`、`x`、`y`、`rotation`。

---

## 前端資料獲取

### GridDataProvider 元件

負責從後端獲取地圖資料並設置全域配置：

```tsx
const handleBackendSuccess = (snapshot: TileWorldSnapshot) => {
  // 從 snapshot.meta 設置地圖配置
  if (snapshot.meta?.facilityDefinitions || snapshot.meta?.areaTypes) {
    const config: MapConfig = {
      version: 1,
      areaTypes: snapshot.meta.areaTypes || {},
      facilityDefinitions: snapshot.meta.facilityDefinitions || {},
    };
    setMapConfig(config);  // 設置到 areaFacilityConfig 模組
  }
};
```

---

## 資料轉換與類型定義

### TileWorldSnapshot 介面

```typescript
export interface TilePaletteEntry {
  tileId: TileId;
  type: string | number;
  areaType?: string;
  displayName?: string;
  color?: number | string;
  walled?: boolean;
  category?: string;
}

export interface TileWorldSnapshot {
  version: number;
  width: number;
  height: number;
  tiles2D: TileId[][];
  palette?: TilePaletteEntry[];
  meta?: {
    facility?: FacilityMarker[];
    facilityDefinitions?: Record<string, FacilityDefinition>;
    areaTypes?: Record<string, AreaTypeConfig>;
    name?: string;
    description?: string;
  };
}
```

### FacilityMarker 介面

```typescript
export interface FacilityMarker {
  name: string;
  x: number;
  y: number;
  rotation: number;  // 0, 1, 2, 3 = 0°, 90°, 180°, 270°
  occupied: boolean;
  colour: string;
  displayName?: string;
  dimension?: [number, number];  // [width, height] - REQUIRED
  center?: [number, number];     // [cx, cy] - REQUIRED
  allowedCategory?: string[];
  category?: string;
}
```

---

## Texture 配置系統

**重要**：所有 texture/source 相關定義現在由前端管理，後端只處理遊戲邏輯。

### textureConfig.ts

```typescript
// 區域 texture 配置
export const areaTextures: Record<string, AreaTextureConfig> = {
  road: {
    source: "tiles/road_path.png",
    fallbackColor: "#bfbfbf",
  },
  apartment: {
    source: "tiles/house_main.png",
    fallbackColor: "#ffa500",
  },
};

// 設施 texture 配置
export const facilityTextures: Record<string, FacilityTextureConfig> = {
  bed: {
    source: "facilities/house_bed.png",
    fallbackColor: "#ccccff",
  },
};

// Helper 函數
export function getAreaTexture(areaType: string): AreaTextureConfig | undefined;
export function getFacilityTexture(facilityName: string): FacilityTextureConfig | undefined;
export function getAreaFallbackColor(areaType: string): string;
export function getFacilityFallbackColor(facilityName: string): string;
```

---

## 設施渲染與旋轉處理

### 旋轉系統

| rotation | 角度 | 說明 |
|----------|------|------|
| 0 | 0° | 北（無旋轉） |
| 1 | 90° | 東（順時針 90°） |
| 2 | 180° | 南 |
| 3 | 270° | 西（順時針 270°） |

### 渲染計算

```typescript
function drawFacilities(facilities: FacilityMarker[], world: Container, tileSize: number) {
  for (const f of facilities) {
    const dimension = f.dimension ?? [1, 1];
    const center = f.center ?? [0, 0];
    const rotation = f.rotation ?? 0;
    
    // 90° 或 270° 旋轉時交換寬高
    let width = dimension[0];
    let height = dimension[1];
    if (rotation === 1 || rotation === 3) {
      [width, height] = [height, width];
    }
    
    // 根據旋轉計算偏移量
    let offsetX = 0, offsetY = 0;
    switch (rotation) {
      case 0: offsetX = -center[0]; offsetY = -center[1]; break;
      case 1: offsetX = -center[1]; offsetY = -(dimension[0] - 1 - center[0]); break;
      case 2: offsetX = -(dimension[0] - 1 - center[0]); offsetY = -(dimension[1] - 1 - center[1]); break;
      case 3: offsetX = -(dimension[1] - 1 - center[1]); offsetY = -center[0]; break;
    }
    
    const drawX = (f.x + offsetX) * tileSize;
    const drawY = (f.y + offsetY) * tileSize;
    g.rect(drawX, drawY, width * tileSize, height * tileSize).fill(colorNum);
  }
}
```

---

## Inspector 面板

### InspectorHoverInfo 介面

```typescript
export interface InspectorHoverInfo {
  cellX: number;
  cellY: number;
  tileX: number;
  tileY: number;
  type: number | string;
  color: number;
  area: string;
  facility: string;
  category?: string;           // 區域 category
  facilityCategory?: string;   // 設施 category（當有設施時顯示）
}
```

### 顯示邏輯

- **無設施**：顯示區域的 category
- **有設施**：顯示設施的 category（優先）

```tsx
<KV 
  label="Category" 
  value={
    activeHoverInfo.facility && activeHoverInfo.facilityCategory
      ? activeHoverInfo.facilityCategory
      : activeHoverInfo.category || "—"
  } 
/>
```

---

## 渲染流程

```typescript
useEffect(() => {
  async function init() {
    const app = new Application();
    await app.init({ canvas, background, ... });
    
    const world = new Container();
    app.stage.addChild(world);
    
    // 繪製地磚（批次繪製）
    drawTiles(snapshot, world, tileSize, paletteRef, tiles2DRef);
    
    // 繪製設施（處理 dimension 和 rotation）
    if (facilities?.length > 0) {
      drawFacilities(facilities, world, tileSize);
    }
  }
  init();
}, [snapshot, facilities, tileSize, background]);
```

---

## 相關檔案

| 檔案 | 說明 |
|-----|------|
| `backend/database/map_config.json` | 地圖配置（區域類型、設施定義、ID 分配） |
| `backend/database/world_map.json` | 地圖實例（areas、grids、facility） |
| `backend/src/SandboxMap.py` | 地圖資料載入與驗證 |
| `backend/src/routes/world_status.py` | API 端點定義 |
| `frontend/src/world/map/textureConfig.ts` | **前端 texture 配置** |
| `frontend/src/world/map/GridDataProvider.tsx` | 資料獲取並設置配置 |
| `frontend/src/types/world.ts` | TileWorldSnapshot 型別定義 |
| `frontend/src/types/facility.ts` | FacilityMarker 型別定義 |
| `frontend/src/types/mapConfig.ts` | MapConfig 型別定義 |
| `frontend/src/world/map/WorldView.tsx` | PixiJS 渲染元件 |
| `frontend/src/world/map/areaFacilityConfig.ts` | 區域/設施配置管理 |
| `frontend/src/ui/DebugPanel.tsx` | Inspector 面板 |
