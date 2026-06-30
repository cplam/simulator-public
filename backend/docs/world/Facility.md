# Facility Class / Facility 類別

The `Facility` class represents interactive objects placed on the map that agents can interact with.

`Facility` 類別代表放置在地圖上供 agent 互動的互動物件。

---

## Table of Contents / 目錄

1. [Overview / 概覽](#1-overview--概覽)
2. [Properties / 屬性](#2-properties--屬性)
3. [Methods / 方法](#3-methods--方法)
4. [Usage Examples / 使用範例](#4-usage-examples--使用範例)

---

# 1. Overview / 概覽

Facilities are map objects like furniture, trees, or interactive stations that:

設施是地圖物件，如傢俱、樹木或互動站，它們：

| Function / 功能 | Description / 說明 |
|-----------------|-------------------|
| Occupy grid cells / 佔用網格單元 | Have dimensions and center point / 有尺寸和中心點 |
| Restrict placement / 限制放置 | Only allowed in certain area categories / 只允許在特定區域類別中 |
| Limit agents / 限制 agent | Can specify max agents at facility / 可指定設施的最大 agent 數 |
| Emit events / 發送事件 | Can trigger events when used / 使用時可觸發事件 |

---

# 2. Properties / 屬性

## 2.1 Instance Properties / 實例屬性

| Property / 屬性 | Type / 型別 | Description / 說明 |
|-----------------|-------------|-------------------|
| `name` | str | Facility type name (e.g., "table", "tree") / 設施類型名稱 |
| `x` | int | X coordinate on map / 地圖上的 X 座標 |
| `y` | int | Y coordinate on map / 地圖上的 Y 座標 |
| `rotation` | int | Rotation (0, 90, 180, 270) / 旋轉角度 |

## 2.2 Definition Properties / 定義屬性

From `facility_definitions` in map config:

來自地圖配置中的 `facility_definitions`：

| Property / 屬性 | Type / 型別 | Description / 說明 |
|-----------------|-------------|-------------------|
| `display_name` | str | Human-readable name / 人類可讀名稱 |
| `colour` | [r, g, b] | RGB color for rendering / 渲染用的 RGB 顏色 |
| `dimension` | [w, h] | Width and height in tiles / 以磁磚為單位的寬度和高度 |
| `center` | [x, y] | Offset from position to center / 從位置到中心的偏移 |
| `allowed_category` | List[str] | Area categories where placeable / 可放置的區域類別 |
| `category` | str | Facility category (furniture, decoration, etc.) / 設施類別 |

## 2.3 Optional Properties / 可選屬性

| Property / 屬性 | Default / 預設 | Description / 說明 |
|-----------------|----------------|-------------------|
| `max_agents` | -1 | Max agents that can use (-1 = unlimited) / 可使用的最大 agent 數（-1 = 無限） |
| `emit_events` | [] | Events emitted when facility is used / 使用設施時發送的事件 |
| `end_events` | [] | Events emitted when agent leaves / agent 離開時發送的事件 |

---

# 3. Methods / 方法

## 3.1 `__init__(map, properties, **kwargs)`

Create a new facility instance.

創建新的設施實例。

```python
facility = Facility(
    map=sandbox_map,
    properties=facility_definitions["table"],
    name="table",
    x=36,
    y=27,
    rotation=0
)
```

**Raises / 拋出:** `ValueError` if name, x, or y not provided.

## 3.2 `grid_in_facility(x, y) -> bool`

Check if a grid coordinate is within the facility's bounds.

檢查網格座標是否在設施範圍內。

```python
if facility.grid_in_facility(37, 28):
    print("Position is inside the facility")
```

**Logic / 邏輯:**
- Calculates half-width and half-height from dimensions
- Checks if (x, y) is within rectangle centered at facility position

## 3.3 `get_grids_in_range() -> list[tuple[int, int]]`

Returns available grid positions within or around the facility.

回傳設施內部或周圍的可用網格位置。

```python
grids = facility.get_grids_in_range()
print(grids)  # [(36, 27), (37, 27), ...]
```

**Logic / 邏輯:**

| Condition / 條件 | Return / 回傳 |
|------------------|---------------|
| `max_agents > 0` | Grids inside the facility bounds that match the facility's area type / 設施範圍內與設施區域類型匹配的網格 |
| `max_agents <= 0` | Surrounding grids (excluding corners and interior) that match the area type / 周圍網格（不含角落和內部）且與區域類型匹配 |

Only includes grids that match the facility's area type on the map (i.e., `map.grids[y][x] == map.grids[self.y][self.x]`).

只包含與地圖上設施區域類型匹配的網格。

## 3.4 `get_random_available_grid() -> tuple[int, int] | None`

Get an available grid position where an agent can stand to use the facility.

取得 agent 可以站立使用設施的可用網格位置。

```python
result = facility.get_random_available_grid()
if result:
    x, y = result
    agent.move_to(x, y)
```

**Returns / 回傳:** A `(x, y)` tuple, or `None` if no grids are available or max agents reached.

回傳 `(x, y)` 元組，或在無可用網格或達到最大 agent 數時回傳 `None`。

**Logic / 邏輯:**

1. Calls `get_grids_in_range()` to get candidate grids / 呼叫 `get_grids_in_range()` 取得候選網格
2. Removes occupied grids (agent or facility present) / 移除已佔用的網格
3. If `max_agents > 0` and agent count exceeds limit, returns `None` / 超過 agent 上限則回傳 `None`
4. Prefers the facility's own position if available / 優先回傳設施自身位置
5. Otherwise sorts remaining grids by angle (downward preference with rotation offset) / 否則按角度排序（向下偏好加旋轉偏移）

---

# 4. Usage Examples / 使用範例

## 4.1 Facility Definition / 設施定義

In `world_map.json`:

在 `world_map.json` 中：

```json
{
  "facility_definitions": {
    "table": {
      "display_name": "Table",
      "colour": [0.7, 0.5, 0.3],
      "dimension": [2, 2],
      "center": [0, 0],
      "allowed_category": ["residential", "education", "commercial"],
      "category": "furniture",
      "max_agents": 4
    }
  }
}
```

## 4.2 Facility Placement / 設施放置

In `world_map.json`:

在 `world_map.json` 中：

```json
{
  "areas": [
    {
      "name": "Classroom",
      "facility": [
        {"name": "table", "x": 36, "y": 27, "rotation": 0},
        {"name": "chair", "x": 35, "y": 27, "rotation": 90}
      ]
    }
  ]
}
```

## 4.3 Checking Facility Bounds / 檢查設施範圍

```python
# Get facility from map / 從地圖取得設施
facility = sandbox.map.get_facility_on_grid(36, 27)

# Check if agent position is inside / 檢查 agent 位置是否在內
if facility and facility.grid_in_facility(agent.x, agent.y):
    print(f"{agent.name} is at {facility.display_name}")
```

---

# 5. Related Documentation / 相關文件

- [../database/map_scheme.md](../database/map_scheme.md) - Map and facility schema / 地圖和設施架構
- [SandboxMap.md](SandboxMap.md) - Map management / 地圖管理
