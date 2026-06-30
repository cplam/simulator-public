# Map Data Schema Documentation / 地圖資料結構文件

This document describes the map system data structure, including the configuration file (`map_config.json`) and map instance files (`world_map.json` / `map_template.json`).

本文件說明地圖系統的資料結構，包含配置檔（`map_config.json`）和地圖實例檔（`world_map.json` / `map_template.json`）。

---

## Table of Contents / 目錄

1. [架構概覽](#架構概覽)
2. [map_config.json 配置檔](#map_configjson-配置檔)
3. [world_map.json 地圖實例](#world_mapjson-地圖實例)
4. [ID 分配規則](#id-分配規則)
5. [設施放置規則](#設施放置規則)
6. [驗證規則](#驗證規則)

---

## 架構概覽

地圖系統採用**配置與實例分離**的架構：

```
┌─────────────────────────────────────────────────────────────────┐
│                    map_config.json                              │
│  ┌─────────────────┐  ┌─────────────────┐  ┌───────────────┐   │
│  │   area_types    │  │ facility_defs   │  │  categories   │   │
│  │ (區域類型定義)   │  │ (設施定義)       │  │ (分類定義)     │   │
│  └─────────────────┘  └─────────────────┘  └───────────────┘   │
└───────────────────────────────┬─────────────────────────────────┘
                                │ 引用
                                ▼
┌─────────────────────────────────────────────────────────────────┐
│                    world_map.json                               │
│  ┌─────────────────┐  ┌─────────────────┐  ┌───────────────┐   │
│  │     areas       │  │     grids       │  │   facility    │   │
│  │ (區域實例映射)   │  │ (格子資料)       │  │ (設施實例)     │   │
│  └─────────────────┘  └─────────────────┘  └───────────────┘   │
└─────────────────────────────────────────────────────────────────┘
```

### 分離的優點

1. **配置集中管理**：所有區域類型、設施定義在一個檔案中
2. **地圖獨立**：多個地圖可以共用同一套配置
3. **前後端一致**：後端負責遊戲邏輯，前端負責渲染（texture 在前端定義）
4. **易於擴展**：新增區域/設施只需修改配置檔

---

## map_config.json 配置檔

### 結構

```json
{
  "$schema": "./map_config.schema.json",
  "version": 2,
  "description": "Map configuration...",
  
  "area_types": { ... },
  "facility_definitions": { ... },
  "categories": { ... }
}
```

### area_types（區域類型）

每個區域類型定義其基礎屬性：

```json
{
  "area_types": {
    "road": {
      "id": 0,
      "display_name": "Road",
      "colour": [0.75, 0.75, 0.75],
      "walled": false,
      "category": "infrastructure"
    },
    "grass": {
      "id": 1,
      "display_name": "Grass",
      "colour": [0.5, 0.8, 0.5],
      "walled": true,
      "category": "nature"
    },
    "apartment": {
      "id": 100,
      "display_name": "Apartment",
      "colour": [1, 0.65, 0],
      "walled": true,
      "category": "residential"
    }
  }
}
```

| 欄位 | 類型 | 必填 | 說明 |
|------|------|------|------|
| `id` | number | ✓ | 基礎 tile ID（<100 為通用類型，>=100 保留給具名區域） |
| `display_name` | string | ✓ | 顯示名稱 |
| `colour` | [r, g, b] | ✓ | RGB 顏色（0-1 範圍） |
| `walled` | boolean | ✓ | 是否阻擋移動 |
| `category` | string | ✓ | 分類 key |

### facility_definitions（設施定義）

每個設施**必須**定義 `dimension` 和 `center`，並使用 **allowed_category** 來描述允許的區域分類（對應 `area_types` 中的 `category`）：

```json
{
  "facility_definitions": {
    "bed": {
      "display_name": "Bed",
      "colour": [0.8, 0.8, 0.9],
      "dimension": [2, 1],
      "center": [0, 0],
      "allowed_category": ["residential"],
      "category": "furniture"
    },
    "sofa": {
      "display_name": "Sofa",
      "colour": [0.5, 0.3, 0.2],
      "dimension": [3, 1],
      "center": [1, 0],
      "allowed_category": ["residential"],
      "category": "furniture"
    }
  }
}
```

| 欄位 | 類型 | 必填 | 說明 |
|------|------|------|------|
| `display_name` | string | ✓ | 顯示名稱 |
| `colour` | [r, g, b] | ✓ | RGB 顏色 |
| `dimension` | [w, h] | ✓ | 尺寸 [寬, 高] |
| `center` | [x, y] | ✓ | 旋轉中心點（相對於左上角） |
| `allowed_category` | string \| string[] | ✓ | 允許放置的區域**分類**（可傳單值或陣列） |
| `category` | string | ✓ | 分類 key |

### categories（分類）

用於 UI 分組顯示：

```json
{
  "categories": {
    "infrastructure": { "display_name": "Infrastructure" },
    "residential": { "display_name": "Residential" },
    "furniture": { "display_name": "Furniture" }
  }
}
```

---

## world_map.json 地圖實例

### 結構

```json
{
  "config_ref": "map_config.json",
  "name": "Default Town",
  "description": "...",
  "width": 40,
  "height": 30,
  "areas": { ... },
  "grids": [ ... ],
  "facility": [ ... ]
}
```

### areas（區域實例）

將具名區域（ID >= 100）映射到配置中的區域類型：

```json
{
  "areas": {
    "100": { "type": "apartment", "name": "Apartment 100" },
    "101": { "type": "apartment", "name": "Apartment 101" },
    "200": { "type": "school", "name": "ABC Secondary School" },
    "300": { "type": "supermarket", "name": "Supermarket" }
  }
}
```

| 欄位 | 類型 | 說明 |
|------|------|------|
| `type` | string | 對應 `map_config.json` 中的 area_types key |
| `name` | string | 該區域的具體名稱 |

### grids（格子資料）

2D 陣列，每個值是 tile ID：

```json
{
  "grids": [
    [1, 0, 100, 100, 1, 1, ...],
    [1, 0, 100, -100, 100, 100, ...],
    ...
  ]
}
```

- **正數 ID**：一般格子
- **負數 ID**：入口點（entry point），Agent 可從此進入該區域

### facility（設施實例）

每個設施實例**必須**包含 `name`、`x`、`y`、`rotation`：

```json
{
  "facility": [
    {
      "name": "bed",
      "x": 3,
      "y": 1,
      "rotation": 0
    },
    {
      "name": "bed",
      "x": 10,
      "y": 1,
      "rotation": 1
    }
  ]
}
```

| 欄位 | 類型 | 必填 | 說明 |
|------|------|------|------|
| `name` | string | ✓ | 對應 facility_definitions 的 key |
| `x` | number | ✓ | 中心點 X 座標 |
| `y` | number | ✓ | 中心點 Y 座標 |
| `rotation` | number | ✓ | 旋轉（0=N, 1=E/90°, 2=S/180°, 3=W/270°） |

---

## ID 分配規則

```
┌────────────────┬─────────────────────────────────────┐
│    ID 範圍     │               用途                   │
├────────────────┼─────────────────────────────────────┤
│      0         │ road（道路）                         │
│      1         │ grass（草地）                        │
│    2-99        │ 保留給未來通用類型                    │
│   100-199      │ 住宅區（apartment）                  │
│   200-299      │ 教育區（school）                     │
│   300-399      │ 商業區（supermarket）                │
│   400-499      │ 休閒區（park）                       │
│   500-599      │ 運動區（basketball_court）           │
│   600-699      │ 運動中心（sports_center）            │
│   700-799      │ 商業區（cafe）                       │
│   800-899      │ 教育區（library）                    │
│   900-999      │ 裝飾（decoration blocks）            │
│   1000-1099    │ 基礎設施（bridge）                   │
│   1100-1399    │ 住宅區（dormitories, band room）     │
│   1400+        │ 休閒區（karaoke_room 等）            │
└────────────────┴─────────────────────────────────────┘
```

---

## 設施放置規則

### 必要條件

1. **設施必須在 facility_definitions 中定義**
2. **dimension 和 center 為必填欄位**
3. **center 必須在 dimension 範圍內**：`0 <= center[0] < dimension[0]` 且 `0 <= center[1] < dimension[1]`

### 邊界檢查

設施的**所有部分**都必須：

1. 在地圖範圍內
2. 在**同一個區域實例**內（不能跨區域）
3. 區域分類需符合 `allowed_category`
4. 不在入口點（負數 ID）上

### 旋轉系統

```
rotation = 0 (N)     rotation = 1 (E/90°)
┌─┬─┬─┐              ┌─┐
│ │C│ │              │ │
└─┴─┴─┘              ├─┤
                     │C│
                     ├─┤
                     │ │
                     └─┘

rotation = 2 (S/180°)  rotation = 3 (W/270°)
┌─┬─┬─┐                ┌─┐
│ │C│ │                │ │
└─┴─┴─┘                ├─┤
                       │C│
                       ├─┤
                       │ │
                       └─┘
```

旋轉計算公式：
```
相對中心偏移: (_x, _y) = (i - center[0], j - center[1])

rotation 0: 不變
rotation 1 (90°):  (_x, _y) = (_y, -_x)
rotation 2 (180°): (_x, _y) = (-_x, -_y)
rotation 3 (270°): (_x, _y) = (-_y, _x)

最終位置: (x + _x, y + _y)
```

---

## 驗證規則

`SandboxMap.validate()` 執行以下檢查：

1. **地圖尺寸一致性**
   - `len(grids) == height`
   - 每行長度 == width

2. **Tile ID 有效性**
   - 每個 tile ID（取絕對值）必須在 palette 中存在
  - `areas` 區段引用的 `type` 必須存在於 `map_config.json` 的 `area_types` 中

3. **入口點可達性**
   - 負數 ID 的格子必須相鄰至少一個 `walled=false` 的格子

4. **設施有效性**
   - 必須有 name、x、y、rotation
   - rotation 必須是 0-3
   - 設施定義必須有 dimension 和 center

5. **設施可放置性**
  - 所有格子在地圖範圍內
  - 所有格子在同一區域實例內
  - 區域分類符合 `allowed_category`
  - 不在入口點上，且不與其他設施重疊

---

## 相關檔案

| 檔案 | 說明 |
|-----|------|
| `backend/database/map_config.json` | 地圖配置（區域類型、設施定義） |
| `backend/database/world_map.json` | 當前使用的地圖實例 |
| `backend/database/map_template.json` | 地圖模板 |
| `backend/src/SandboxMap.py` | 地圖載入與驗證邏輯 |
| `frontend/src/world/map/textureConfig.ts` | 前端 texture 配置 |
