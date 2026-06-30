# Sandbox Module / Sandbox 模組

The `Sandbox` class is the central singleton that manages world state, time progression, agents, map, and weather.

`Sandbox` 類別是管理世界狀態、時間進程、agent、地圖和天氣的中心單例。

---

## Table of Contents / 目錄

1. [Overview / 概覽](#1-overview--概覽)
2. [Singleton Pattern / 單例模式](#2-singleton-pattern--單例模式)
3. [Initialization / 初始化](#3-initialization--初始化)
4. [Core Components / 核心組件](#4-core-components--核心組件)
5. [Public API / 公開 API](#5-public-api--公開-api)

---

# 1. Overview / 概覽

The Sandbox is the top-level container for the simulation:

Sandbox 是模擬的頂層容器：

| Component / 組件 | Description / 說明 |
|------------------|-------------------|
| `agents` | Raw agent JSON definitions loaded from database / 從資料庫載入的原始 agent JSON 定義 |
| `agent_objects` | Instantiated `Agent` objects / 實例化的 `Agent` 物件 |
| `map` | `SandboxMap` instance for world geometry / 世界幾何的 `SandboxMap` 實例 |
| `timer` | `SandboxTimer` for continuous time management / 連續時間管理的 `SandboxTimer` |
| `agent_manager` | `AgentManager` for agent coordination / agent 協調的 `AgentManager` |
| `weather_model` | `WeatherModel` for weather state machine / 天氣狀態機的 `WeatherModel` |

---

# 2. Singleton Pattern / 單例模式

The Sandbox uses a singleton pattern to ensure only one instance exists.

Sandbox 使用單例模式確保只存在一個實例。

```python
class Sandbox:
    _instance: Optional["Sandbox"] = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    @classmethod
    def get_instance(cls) -> Optional["Sandbox"]:
        """Return existing instance or None (doesn't create new)."""
        return cls._instance
```

| Method / 方法 | Description / 說明 |
|---------------|-------------------|
| `Sandbox()` | Creates or returns the singleton instance / 創建或返回單例實例 |
| `Sandbox.get_instance()` | Returns existing instance without creating / 返回現有實例但不創建 |

---

# 3. Initialization / 初始化

On first instantiation, the Sandbox:

首次實例化時，Sandbox：

| Step / 步驟 | Action / 動作 |
|-------------|---------------|
| 1 | Load agent JSON files from `backend/database/agents/` (max 3, set by `MAX_AGENT`) / 從 `backend/database/agents/` 載入 agent JSON 檔案（最多 3 個，由 `MAX_AGENT` 設定） |
| 2 | Load sandbox config from `backend/database/sandbox.json` / 從 `backend/database/sandbox.json` 載入 sandbox 配置 |
| 3 | Initialize `SandboxMap` from `world_map.json` (100×60 grid; falls back to `world_map_default.json` if missing) / 從 `world_map.json` 初始化 `SandboxMap`（100×60 網格；若不存在則回退至 `world_map_default.json`） |
| 4 | Parse `starting_time` and `current_time` / 解析 `starting_time` 和 `current_time` |
| 5 | Initialize `WeatherModel` / 初始化 `WeatherModel` |
| 6 | Instantiate `Agent` objects via `_init_agent_objects()` / 透過 `_init_agent_objects()` 實例化 `Agent` 物件 |
| 7 | Start `SandboxTimer` / 啟動 `SandboxTimer` |
| 8 | Start `AgentManager` / 啟動 `AgentManager` |

### Configuration / 配置

| Field / 欄位 | Default / 預設 | Description / 說明 |
|--------------|----------------|-------------------|
| `starting_time` | "2026-01-01 08:00" | Initial simulation time / 初始模擬時間 |
| `current_time` | Same as starting | Resume point (auto-updated) / 恢復點（自動更新） |
| `time_unit_minutes` | 30 | Minutes per discrete time unit / 每個離散時間單位的分鐘數 |
| `paused` | false | Whether simulation is paused / 模擬是否暫停 |

---

# 4. Core Components / 核心組件

## 4.1 Agent Management / Agent 管理

```python
# Quick lookups / 快速查詢
sandbox.agents_by_id[1]      # Get agent by user_id
sandbox.agents_by_name["Alice"]  # Get agent by name
sandbox.agent_objects        # List of all Agent instances
```

### `_init_agent_objects()`

Creates `Agent` instances from loaded JSON data:

從載入的 JSON 資料創建 `Agent` 實例：

- Imports `Agent` class locally to avoid circular dependencies
- Creates quick lookup dictionaries (`agents_by_id`, `agents_by_name`)
- Handles failures gracefully (logs error, continues with others)

## 4.2 Map Access / 地圖存取

| Method / 方法 | Description / 說明 |
|---------------|-------------------|
| `get_map()` | Returns map in tiles format for frontend / 返回前端用的磁磚格式地圖 |
| `get_map_raw()` | Returns raw template format (grids + palette) / 返回原始模板格式 |
| `get_map_info()` | Returns list of areas / 返回區域列表 |
| `get_area_info(area_id)` | Returns info for specific area / 返回特定區域資訊 |

## 4.3 Time Delegation / 時間委派

Time management is delegated to `SandboxTimer`:

時間管理委派給 `SandboxTimer`：

| Method / 方法 | Delegates To / 委派給 |
|---------------|----------------------|
| `get_time_state()` | `timer.get_time_state()` |
| `advance_one_unit()` | `timer.advance_one_unit()` |
| `fast_forward_minutes(m)` | `timer.fast_forward_minutes(m)` |
| `fast_forward_seconds(s)` | `timer.fast_forward_seconds(s)` |
| `register_time_listener()` | `timer.register_time_listener()` |
| `unregister_time_listener()` | `timer.unregister_time_listener()` |

---

# 5. Public API / 公開 API

## 5.1 Agent Access / Agent 存取

| Method / 方法 | Returns / 回傳 | Description / 說明 |
|---------------|----------------|-------------------|
| `list_agents_summary()` | `List[Dict]` | Summary of all agents (id, name, age, action) |
| `get_agent(user_id)` | `Agent` | Get agent by user_id |


Converts heterogeneous action_state payloads into concise strings:

將異質的 action_state 轉換為簡潔字串：

```python
# If action is "activity", return activity_name
# Otherwise check keys: action, current_action, status, state, label, name, description
# Fall back to first non-empty string value
```

## 5.2 Time Access / 時間存取

| Method / 方法 | Returns / 回傳 | Format / 格式 |
|---------------|----------------|---------------|
| `get_current_time()` | `str` | "MM-DD HH:MM" |
| `get_datetime()` | `str` | "YYYY-MM-DD HH:MM:SS" |
| `get_date()` | `str` | "YYYY-MM-DD (Day)" |
| `get_time()` | `str` | "HH:MM" |
| `current_time_dt` | `datetime` | Python datetime object |

## 5.3 Lifecycle / 生命週期

| Method / 方法 | Description / 說明 |
|---------------|-------------------|
| `shutdown()` | Stops the timer thread / 停止計時器執行緒 |
| `run()` | Async placeholder (not implemented) / 非同步佔位符（未實作） |

---

# 6. Thread Safety / 執行緒安全

The Sandbox uses an `RLock` for thread-safe access:

Sandbox 使用 `RLock` 進行執行緒安全存取：

```python
self._lock = threading.RLock()

# Used in time-related methods / 用於時間相關方法
with self._lock:
    return TimeUtils.format_short_time(self.current_time)
```

---

# 7. Related Documentation / 相關文件

- [SandboxTimer.md](SandboxTimer.md) - Time management details / 時間管理詳情
- [../world/WeatherModel.md](../world/WeatherModel.md) - Weather state machine / 天氣狀態機
- [../database/sandbox.md](../database/sandbox.md) - Configuration schema / 配置架構
