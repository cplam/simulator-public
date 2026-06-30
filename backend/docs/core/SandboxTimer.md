# SandboxTimer Module / SandboxTimer 模組

The `SandboxTimer` class manages continuous simulation time progression and listener notifications.

`SandboxTimer` 類別管理連續模擬時間進程和監聽器通知。

---

## Table of Contents / 目錄

1. [Overview / 概覽](#1-overview--概覽)
2. [Configuration / 配置](#2-configuration--配置)
3. [Lifecycle / 生命週期](#3-lifecycle--生命週期)
4. [Time Advancement / 時間推進](#4-time-advancement--時間推進)
5. [Listener System / 監聽器系統](#5-listener-system--監聽器系統)
6. [Internal Mechanics / 內部機制](#6-internal-mechanics--內部機制)

---

# 1. Overview / 概覽

The SandboxTimer runs a background thread that:

SandboxTimer 執行一個背景執行緒：

| Function / 功能 | Description / 說明 |
|-----------------|-------------------|
| Continuous loop / 連續迴圈 | Advances simulation time based on real-time elapsed / 根據實際經過時間推進模擬時間 |
| Simulation speed / 模擬速度 | Multiplies real-time to simulation time (default: 60x) / 將實際時間乘以倍數得到模擬時間（預設：60 倍） |
| Time broadcasts / 時間廣播 | Publishes time updates to registered listeners / 向註冊的監聽器發布時間更新 |
| Time unit events / 時間單位事件 | Fires discrete events at configured intervals / 在配置的間隔觸發離散事件 |
| Weather updates / 天氣更新 | Steps the weather model at appropriate intervals / 在適當間隔更新天氣模型 |

---

# 2. Configuration / 配置

Configuration is read from `sandbox.json`:

配置從 `sandbox.json` 讀取：

| Parameter / 參數 | Default / 預設 | Description / 說明 |
|------------------|----------------|-------------------|
| `simulation_speed` | 60.0 | Real-to-sim time multiplier (60 = 1 real sec = 1 sim min) / 實際到模擬時間倍數 |
| `minimum_tick_seconds` | 0.2 | Minimum real-time between loop iterations / 迴圈迭代之間的最小實際時間 |
| `time_broadcast_interval_ms` | 500 | Milliseconds between time broadcasts / 時間廣播之間的毫秒數 |
| `time_unit_minutes` | 30 | Minutes per discrete time unit / 每個離散時間單位的分鐘數 |

### `apply_config()`

Reloads configuration from sandbox object:

從 sandbox 物件重新載入配置：

```python
def apply_config(self) -> None:
    cfg = self._sandbox.sandbox
    self._simulation_speed = float(cfg.get("simulation_speed", 60.0))
    self._minimum_tick_seconds = max(0.05, float(cfg.get("minimum_tick_seconds", 0.2)))
    interval_ms = float(cfg.get("time_broadcast_interval_ms", 500))
    self._broadcast_interval = max(0.1, interval_ms / 1000.0)
```

---

# 3. Lifecycle / 生命週期

## 3.1 Starting / 啟動

```python
timer = SandboxTimer(sandbox)
timer.start()  # Starts background thread
```

| Method / 方法 | Description / 說明 |
|---------------|-------------------|
| `start()` | Starts the continuous loop thread (daemon) / 啟動連續迴圈執行緒（daemon） |
| `stop()` | Signals thread to stop and waits for join / 發送停止信號並等待加入 |

## 3.2 Thread Details / 執行緒詳情

- Thread name: `sandbox-continuous-time`
- Daemon: `True` (won't block process exit)
- Uses `threading.Event` for clean shutdown

## 3.3 Reset / 重置

```python
timer.on_sandbox_reset()  # Called when sandbox resets
```

Resets internal state:
- Reloads config
- Clears weather buffer
- Resets broadcast timing
- Clears pending time unit events

---

# 4. Time Advancement / 時間推進

## 4.1 Public Methods / 公開方法

| Method / 方法 | Description / 說明 |
|---------------|-------------------|
| `advance_one_unit()` | Advance by `time_unit_minutes` / 推進一個 `time_unit_minutes` |
| `fast_forward_minutes(minutes)` | Advance by specified minutes / 推進指定分鐘數 |
| `fast_forward_seconds(seconds)` | Advance by specified seconds / 推進指定秒數 |
| `set_paused(paused)` | Set pause state, returns new state / 設定暫停狀態，返回新狀態 |
| `toggle_paused()` | Toggle pause state / 切換暫停狀態 |
| `get_time_state()` | Get current time payload / 取得當前時間載荷 |

## 4.2 Time Payload / 時間載荷

The time state payload includes:

時間狀態載荷包含：

```python
{
    "current_time": "01-15 14:30",           # Human readable
    "current_time_iso": "2026-01-15T14:30:00+00:00",
    "paused": False,
    "time_unit_minutes": 30,
    "simulation_speed": 60.0,
    "current_time_epoch_ms": 1768502200000,
    "day_cycle": {
        "phase": "day",                       # day/twilight/night
        "daylight_fraction": 0.85,
        "sunrise_local": "06:45",
        "sunset_local": "17:30",
        ...
    }
}
```

---

# 5. Listener System / 監聽器系統

## 5.1 Event Types / 事件類型

| Event / 事件 | Description / 說明 |
|--------------|-------------------|
| `time` | Continuous time updates (periodic broadcasts) / 連續時間更新（定期廣播） |
| `time_unit` | Discrete time unit boundary events / 離散時間單位邊界事件 |

## 5.2 Registration / 註冊

```python
# Register for time updates / 註冊時間更新
listener = sandbox.timer.register_time_listener(events={"time"})

# Register for discrete unit events / 註冊離散單位事件
unit_listener = sandbox.timer.register_time_listener(events={"time_unit"})

# Register for all events / 註冊所有事件
all_listener = sandbox.timer.register_time_listener(events={"all"})
```

## 5.3 Receiving Events / 接收事件

```python
import queue

listener = timer.register_time_listener(events={"time_unit"})
try:
    while True:
        payload = listener.get(timeout=5.0)
        print(f"Time unit: {payload['current_time']}")
except queue.Empty:
    print("No event received")
finally:
    timer.unregister_time_listener(listener)
```

## 5.4 Payload Format / 載荷格式

Each event payload includes an `event_type` field:

每個事件載荷包含 `event_type` 欄位：

```python
{
    "event_type": "time_unit",  # or "time"
    "current_time": "01-15 14:30",
    ...
}
```

---

# 6. Internal Mechanics / 內部機制

## 6.1 Continuous Loop / 連續迴圈

The background thread runs this loop:

背景執行緒執行此迴圈：

```python
def _continuous_loop(self) -> None:
    while not self._stop_event.is_set():
        # 1. Wait minimum tick interval / 等待最小 tick 間隔
        if self._stop_event.wait(self._minimum_tick_seconds):
            break
        
        # 2. Calculate real-time delta / 計算實際時間差
        now = datetime.now(timezone.utc)
        real_delta = (now - self._last_real_update).total_seconds()
        
        # 3. If not paused, advance simulation time / 如果未暫停，推進模擬時間
        if not self._sandbox.paused and real_delta > 0:
            sim_seconds = real_delta * self._simulation_speed
            self._advance_sim_seconds_locked(sim_seconds)
        
        # 4. Broadcast if interval elapsed / 如果間隔已過則廣播
        if self._broadcast_elapsed >= self._broadcast_interval:
            self._broadcast_time_locked()
```

## 6.2 Time Unit Scheduling / 時間單位排程

Time unit events are scheduled when simulation crosses unit boundaries:

當模擬跨越單位邊界時排程時間單位事件：

```python
def _schedule_time_unit_events_locked(self, previous_dt, new_dt):
    # Calculate indices / 計算索引
    prev_index = self._compute_time_unit_index(previous_dt)
    new_index = self._compute_time_unit_index(new_dt)
    
    # Schedule events for each crossed boundary / 為每個跨越的邊界排程事件
    for idx in range(prev_index + 1, new_index + 1):
        boundary_dt = base + timedelta(minutes=idx * minutes)
        self._time_unit_events.append(boundary_dt)
```

## 6.3 Weather Integration / 天氣整合

Weather model steps at fixed 10 game-minute intervals:

天氣模型每 10 遊戲分鐘更新一次：

```python
# Accumulate simulation minutes / 累積模擬分鐘
self._weather_buffer_minutes += sim_seconds / 60.0

# Step weather every 10 game-minutes / 每 10 遊戲分鐘更新天氣
weather_interval = 10.0
steps = int(self._weather_buffer_minutes // weather_interval)
if steps > 0:
    for _ in range(steps):
        self._sandbox.weather_model.step(self._sandbox.current_time)
    self._weather_buffer_minutes -= steps * weather_interval
```

---

# 7. Thread Safety / 執行緒安全

All public methods acquire the sandbox lock:

所有公開方法都取得 sandbox 鎖：

```python
def fast_forward_seconds(self, seconds: float) -> str:
    with self._lock:
        # ... time advancement logic
        return self._build_time_payload_locked()["current_time"]
```

Internal methods ending in `_locked` assume lock is already held.

以 `_locked` 結尾的內部方法假設鎖已被持有。

---

# 8. Related Documentation / 相關文件

- [Sandbox.md](Sandbox.md) - Parent sandbox class / 父 sandbox 類別
- [../agent/AgentManager.md](../agent/AgentManager.md) - Uses time_unit events / 使用 time_unit 事件
- [../database/sandbox.md](../database/sandbox.md) - Configuration schema / 配置架構
