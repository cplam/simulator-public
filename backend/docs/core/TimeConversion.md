# Time Conversion Guide / 時間換算指南

This document explains how to convert between real time, simulation ticks, in-game time, movement pacing, and frontend-backend communication intervals.

本文說明如何在「真實時間、模擬 ticks、遊戲內時間、移動節奏、前後端通訊頻率」之間做換算。

---

## 1. Terms / 名詞定義

| Term | Meaning |
|---|---|
| `real time` | Wall-clock time in seconds / 實際經過的秒數 |
| `time unit tick` | One in-game minute boundary event / 一個遊戲分鐘邊界事件 |
| `time event` | Continuous simulation broadcast used by movement updates / 連續模擬廣播，用於移動更新 |
| `movement step` | One successful position advance by the backend / 後端成功前進一格 |
| `frontend poll` | Frontend HTTP fetch interval for render state / 前端抓取渲染狀態的輪詢間隔 |

---

## 2. Current Runtime Values / 目前運行值

These are the values currently in use in this workspace.

目前工作區使用的設定如下。

| Constant / Setting | Current value | File to edit |
|---|---:|---|
| `time_unit_minutes` | `1` | [backend/database/sandbox.json](../../database/sandbox.json) |
| `simulation_speed` | `60.0` | [backend/database/sandbox.json](../../database/sandbox.json) |
| `minimum_tick_seconds` | `0.05` | [backend/database/sandbox.json](../../database/sandbox.json) |
| `time_broadcast_interval_ms` | `100` | [backend/database/sandbox.json](../../database/sandbox.json) |
| `movement_cooldown_ticks` | `3` | [backend/database/sandbox.json](../../database/sandbox.json) |
| `MOVING_SPEED` | `1` | [backend/src/agent/_constants.py](../../src/agent/_constants.py) |

Frontend polling is currently set in [frontend/src/App.tsx](../../../frontend/src/App.tsx) and [frontend/src/hooks/useAgentsRenderer.ts](../../../frontend/src/hooks/useAgentsRenderer.ts).

前端輪詢目前設定在 [frontend/src/App.tsx](../../../frontend/src/App.tsx) 與 [frontend/src/hooks/useAgentsRenderer.ts](../../../frontend/src/hooks/useAgentsRenderer.ts)。

---

## 3. Core Conversion Equations / 核心換算公式

### 3.1 Real time to in-game time / 真實時間轉遊戲時間

Let:

- $R$ = real seconds
- $S$ = `simulation_speed` = in-game seconds per real second

Then:

$$G_{sec} = R \times S$$

$$G_{min} = \frac{R \times S}{60}$$

Current values:

$$G_{sec} = R \times 60$$

$$G_{min} = R$$

So with `simulation_speed = 60`, **1 real second = 60 in-game seconds = 1 in-game minute**.

所以當 `simulation_speed = 60` 時，**1 秒真實時間 = 60 秒遊戲時間 = 1 分鐘遊戲時間**。

### 3.2 Continuous tick to in-game time / 連續 tick 轉遊戲時間

Let:

- $B$ = `time_broadcast_interval_ms` in milliseconds
- $T$ = one continuous time event in seconds = $B / 1000$

Then:

$$\text{in-game seconds per time event} = T \times S$$

$$\text{in-game minutes per time event} = \frac{T \times S}{60}$$

Current values:

$$T = 0.1\text{ s}$$

$$0.1 \times 60 = 6\text{ in-game seconds} = 0.1\text{ in-game minute}$$

So **one backend time event currently represents about 6 in-game seconds**.

所以**現在每個 backend time event 約等於 6 秒遊戲時間**。

### 3.3 Time-unit tick to in-game time / time-unit tick 轉遊戲時間

`time_unit_minutes = 1` means one time-unit tick is one in-game minute boundary.

`time_unit_minutes = 1` 代表每個 time-unit tick 就是 1 個遊戲分鐘邊界。

Formula:

$$\text{1 time-unit tick} = \texttt{time_unit_minutes} \text{ in-game minutes}$$

Current value:

$$\text{1 time-unit tick} = 1\text{ in-game minute}$$

### 3.4 Movement step to in-game time / 移動一步轉遊戲時間

Backend movement now advances **one map cell only when the movement cooldown expires**.

後端移動目前是**每當 movement cooldown 到期，才前進一格**。

Let:

- $C$ = `movement_cooldown_ticks`
- $T$ = `time_broadcast_interval_ms / 1000`
- $S$ = `simulation_speed`

Then:

$$\text{real seconds per movement step} = C \times T$$

$$\text{in-game seconds per movement step} = C \times T \times S$$

$$\text{in-game minutes per movement step} = \frac{C \times T \times S}{60}$$

Current values:

$$\text{real seconds per movement step} = 3 \times 0.1 = 0.3\text{ s}$$

$$\text{in-game seconds per movement step} = 3 \times 0.1 \times 60 = 18\text{ s}$$

$$\text{in-game minutes per movement step} = 0.3\text{ min}$$

So **1 movement step currently costs about 0.3 real seconds or 18 in-game seconds**.

所以**現在移動 1 格大約是 0.3 秒真實時間，或 18 秒遊戲時間**。

### 3.5 Frontend-backend communication interval / 前後端通訊間隔

The frontend render-state fetch currently polls the backend on a fixed interval.

前端渲染狀態目前是固定輪詢後端。

Current interval in the app:

$$\text{frontend poll interval} = 50\text{ ms} = 0.05\text{ s}$$

That means the frontend may request render data up to:

$$\frac{1}{0.05} = 20\text{ times per second}$$

This polling frequency is independent of the backend movement step frequency.

這個輪詢頻率和後端移動步頻是獨立的。

---

## 4. How the Current System Fits Together / 目前系統如何串起來

### 4.1 Time progression / 時間推進

The continuous timer in [backend/src/SandboxTimer.py](../../src/SandboxTimer.py) does two things:

1. Advance in-game clock using `simulation_speed`
2. Broadcast `time` and `time_unit` events

[backend/src/SandboxTimer.py](../../src/SandboxTimer.py) 的 continuous timer 會做兩件事：

1. 用 `simulation_speed` 推進遊戲時鐘
2. 廣播 `time` 與 `time_unit` 事件

### 4.2 Agent movement / Agent 移動

Movement is controlled in [backend/src/agent/_movement.py](../../src/agent/_movement.py).

移動邏輯在 [backend/src/agent/_movement.py](../../src/agent/_movement.py)。

The agent moves one map cell only when:

1. `handle_continuous_job()` runs
2. The movement cooldown counter reaches `movement_cooldown_ticks`
3. `MOVING_SPEED` is applied to choose how many path nodes to advance in that step

agent 只有在以下情況才會前進一格：

1. `handle_continuous_job()` 被執行
2. movement cooldown counter 到達 `movement_cooldown_ticks`
3. 再用 `MOVING_SPEED` 決定這一步要跨多少 path node

In this workspace, `MOVING_SPEED = 1`, so each actual movement step advances one path node.

在目前設定下 `MOVING_SPEED = 1`，所以每次實際 movement step 只前進一個 path node。

### 4.3 Conversation impact / 對話影響

Conversation and message processing still happen inside `handle_continuous_job()` even when movement is throttled.

即使移動被節流，conversation 與 message 處理仍然會在 `handle_continuous_job()` 中執行。

That means slowing movement with `movement_cooldown_ticks` does **not** directly slow conversation processing.

所以用 `movement_cooldown_ticks` 放慢移動，**不會直接把對話處理一起變慢**。

However, slower movement can still change when an agent meets another agent, so it can indirectly change conversation timing and outcomes.

但移動變慢仍可能改變 agent 何時遇到別人，因此會**間接**影響對話時機與結果。

---

## 5. Where to Edit / 要改哪裡

| Goal | File / constant |
|---|---|
| Change in-game minute length per time-unit tick | [backend/database/sandbox.json](../../database/sandbox.json) → `time_unit_minutes` |
| Change simulation speed globally | [backend/database/sandbox.json](../../database/sandbox.json) → `simulation_speed` |
| Change backend timer wake-up granularity | [backend/database/sandbox.json](../../database/sandbox.json) → `minimum_tick_seconds` |
| Change backend time broadcast interval | [backend/database/sandbox.json](../../database/sandbox.json) → `time_broadcast_interval_ms` |
| Change real movement pacing without changing conversation cadence too much | [backend/database/sandbox.json](../../database/sandbox.json) → `movement_cooldown_ticks` |
| Change how many path nodes are consumed per movement step | [backend/src/agent/_constants.py](../../src/agent/_constants.py) → `MOVING_SPEED` |
| Change frontend render polling interval | [frontend/src/App.tsx](../../../frontend/src/App.tsx) and [frontend/src/hooks/useAgentsRenderer.ts](../../../frontend/src/hooks/useAgentsRenderer.ts) |

---

## 6. Quick Cheat Sheet / 快速速查

- **1 time-unit tick** = `time_unit_minutes` in-game minutes
- **1 backend time event** = `time_broadcast_interval_ms / 1000 * simulation_speed` in-game seconds
- **1 movement step** = `movement_cooldown_ticks * time_broadcast_interval_ms / 1000 * simulation_speed` in-game seconds
- **1 frontend poll** = `50 ms` currently

- **1 個 time-unit tick** = `time_unit_minutes` 個遊戲分鐘
- **1 個 backend time event** = `time_broadcast_interval_ms / 1000 * simulation_speed` 個遊戲秒
- **1 次 movement step** = `movement_cooldown_ticks * time_broadcast_interval_ms / 1000 * simulation_speed` 個遊戲秒
- **1 次前端輪詢** = 目前 `50 ms`
