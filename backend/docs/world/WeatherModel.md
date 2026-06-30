# WeatherModel Module / WeatherModel 模組

The `WeatherModel` class implements a Markov-based weather state machine with seasonal variations, day/night cycles, and physical variables (temperature/humidity).

`WeatherModel` 類別實現基於馬可夫的天氣狀態機，包含季節變化、日夜週期和物理變數（溫度/濕度）。

---

## Table of Contents / 目錄

1. [Overview / 概覽](#1-overview--概覽)
2. [State Machine / 狀態機](#2-state-machine--狀態機)
3. [Day Cycle System / 日夜週期系統](#3-day-cycle-system--日夜週期系統)
4. [Physical Variables / 物理變數](#4-physical-variables--物理變數)
5. [Configuration / 配置](#5-configuration--配置)
6. [API Reference / API 參考](#6-api-reference--api-參考)

---

# 1. Overview / 概覽

The WeatherModel provides:

WeatherModel 提供：

| Feature / 功能 | Description / 說明 |
|----------------|-------------------|
| Markov transitions / 馬可夫轉換 | Probabilistic state changes between weather types / 天氣類型之間的機率性狀態變化 |
| Minimum duration / 最小持續時間 | States persist for minimum ticks before transitioning / 狀態在轉換前持續最少 tick 數 |
| Season weighting / 季節權重 | Seasonal biases affect transition probabilities / 季節偏差影響轉換機率 |
| Pulse events / 脈衝事件 | Rare sudden weather changes via Poisson process / 透過泊松過程的罕見突發天氣變化 |
| Day cycle / 日夜週期 | Sunrise/sunset calculation based on latitude/longitude / 基於經緯度的日出/日落計算 |
| Physical variables / 物理變數 | Temperature and humidity with diurnal cycles / 具有晝夜週期的溫度和濕度 |

---

# 2. State Machine / 狀態機

## 2.1 Weather States / 天氣狀態

Default states / 預設狀態：

| State / 狀態 | Description / 說明 |
|--------------|-------------------|
| `sunny` | Clear daytime / 晴朗白天 |
| `cloudy` | Overcast / 多雲 |
| `rainy` | Rain / 下雨 |
| `windy` | Strong wind / 強風 |
| `clear_night` | Clear nighttime / 晴朗夜晚 |

## 2.2 Transition Matrix / 轉換矩陣

Each state has probabilities to transition to other states:

每個狀態有轉換到其他狀態的機率：

```json
{
  "sunny": {"sunny": 0.65, "cloudy": 0.18, "rainy": 0.07, "windy": 0.05, "clear_night": 0.05},
  "cloudy": {"sunny": 0.25, "cloudy": 0.35, "rainy": 0.2, "windy": 0.1, "clear_night": 0.1},
  ...
}
```

## 2.3 Minimum Duration / 最小持續時間

States must persist for minimum ticks before transitioning:

狀態必須在轉換前持續最少 tick 數：

| State / 狀態 | Min Duration / 最小持續時間 |
|--------------|---------------------------|
| sunny | 6 ticks |
| cloudy | 4 ticks |
| rainy | 5 ticks |
| windy | 4 ticks |
| clear_night | 6 ticks |

## 2.4 Season Weighting / 季節權重

Four seasons modify transition probabilities:

四季修改轉換機率：

| Season / 季節 | Index / 索引 | Bias / 偏差 |
|---------------|--------------|-------------|
| Spring / 春 | 0 | More rain, wind / 更多雨、風 |
| Summer / 夏 | 1 | More sunny / 更多晴天 |
| Autumn / 秋 | 2 | More cloudy / 更多多雲 |
| Winter / 冬 | 3 | More wind, night / 更多風、夜晚 |

Season is calculated from day of year: `(day_of_year // 90) % 4`

季節從一年中的天數計算：`(day_of_year // 90) % 4`

## 2.5 Pulse Events / 脈衝事件

Rare sudden weather changes via Poisson process:

透過泊松過程的罕見突發天氣變化：

| Parameter / 參數 | Default / 預設 | Description / 說明 |
|------------------|----------------|-------------------|
| `lambda_per_tick` | 0.015 | Expected events per tick / 每 tick 預期事件數 |
| `target_bias` | windy: 0.5, rainy: 0.5 | Pulse target preferences / 脈衝目標偏好 |
| `magnitude` | 2.5 | Strength multiplier / 強度倍數 |
| `cooldown_ticks` | 2 | Minimum ticks between pulses / 脈衝之間的最少 tick |

---

# 3. Day Cycle System / 日夜週期系統

## 3.1 Solar Calculation / 太陽計算

Based on latitude, longitude, and day of year:

基於緯度、經度和一年中的天數：

| Variable / 變數 | Formula / 公式 |
|-----------------|----------------|
| Declination / 赤緯 | 23.44° × sin(360/365 × (day - 81)) |
| Day length / 日長 | (24/π) × arccos(-tan(lat) × tan(decl)) |
| Solar noon / 正午 | 12:00 - equation_of_time - longitude_offset |
| Sunrise / 日出 | solar_noon - day_length/2 |
| Sunset / 日落 | solar_noon + day_length/2 |

## 3.2 Day Phases / 日相

| Phase / 相位 | Description / 說明 |
|--------------|-------------------|
| `day` | Between dawn + twilight and dusk - twilight / 在黎明 + 曙暮光和黃昏 - 曙暮光之間 |
| `twilight` | Dawn/dusk transition periods / 黎明/黃昏過渡期 |
| `night` | After dusk + twilight until dawn - twilight / 黃昏 + 曙暮光後直到黎明 - 曙暮光 |

## 3.3 Daylight Fraction / 日光分數

Smooth 0-1 value indicating how "day" it is:

平滑的 0-1 值表示「白天」程度：

- `1.0` = Full daylight / 完全白天
- `0.5` = Twilight / 曙暮光
- `0.0` = Full night / 完全夜晚

Uses smoothstep interpolation during transitions.

在過渡期使用 smoothstep 插值。

## 3.4 Configuration Overrides / 配置覆蓋

Static sunrise/sunset can be configured:

可配置靜態日出/日落：

```json
{
  "day_cycle": {
    "latitude_deg": 35.6895,
    "longitude_deg": 139.6917,
    "timezone_offset_minutes": 540,
    "twilight_width": 1.3,
    "sunrise_hour": 7.0,      // Optional override
    "sunset_hour": 19.0       // Optional override
  }
}
```

---

# 4. Physical Variables / 物理變數

## 4.1 Temperature / 溫度

Mean-reverting temperature model:

均值回歸溫度模型：

| Season / 季節 | Baseline °C / 基準 |
|---------------|-------------------|
| Spring / 春 | 18 |
| Summer / 夏 | 28 |
| Autumn / 秋 | 20 |
| Winter / 冬 | 10 |

Daily cycle amplitude: ±6°C, peak at 15:00

日週期振幅：±6°C，15:00 達到峰值

```python
# Target temperature / 目標溫度
daily_cycle = sin(((hour - 15) / 24) * 2π)
target_temp = baseline + daily_cycle * 6

# Mean reversion / 均值回歸
self.temperature_c += 0.25 * (target_temp - self.temperature_c) + random(-0.3, 0.3)
```

## 4.2 Humidity / 濕度

Humidity targets by season:

按季節的濕度目標：

| Season / 季節 | Target / 目標 |
|---------------|---------------|
| Spring / 春 | 0.66 |
| Summer / 夏 | 0.56 |
| Autumn / 秋 | 0.61 |
| Winter / 冬 | 0.72 |

Diurnal cycle: Higher around dawn, lowest mid-afternoon.

晝夜週期：黎明附近較高，下午中段最低。

---

# 5. Configuration / 配置

Configuration file: `backend/database/weather_config.json`

配置檔案：`backend/database/weather_config.json`

```json
{
  "states": ["sunny", "cloudy", "rainy", "windy", "clear_night"],
  "transition": { ... },
  "min_duration": { ... },
  "season_weights": [ ... ],
  "pulse": {
    "lambda_per_tick": 0.015,
    "target_bias": {"windy": 0.5, "rainy": 0.5},
    "magnitude": 2.5,
    "cooldown_ticks": 2
  },
  "persistence_bias": 0.7,
  "max_persistence_multiplier": 6.0,
  "day_cycle": {
    "latitude_deg": 35.6895,
    "longitude_deg": 139.6917,
    "timezone_offset_minutes": 540,
    "twilight_width": 1.3,
    "sunrise_hour": 7.0,
    "sunset_hour": 19.0
  }
}
```

---

# 6. API Reference / API 參考

## 6.1 Core Methods / 核心方法

| Method / 方法 | Description / 說明 |
|---------------|-------------------|
| `step(current_datetime)` | Advance one tick, potentially transition state / 推進一個 tick，可能轉換狀態 |
| `get()` | Return current weather state string / 返回當前天氣狀態字串 |
| `get_details()` | Return full weather details dict / 返回完整天氣詳情字典 |
| `force_set(state, when)` | Force weather to specific state / 強制天氣為特定狀態 |
| `reload()` | Reload configuration from file / 從檔案重新載入配置 |

## 6.2 Day Cycle Methods / 日夜週期方法

| Method / 方法 | Description / 說明 |
|---------------|-------------------|
| `get_day_cycle_info(when)` | Get full day cycle information / 取得完整日夜週期資訊 |

### Day Cycle Info Response / 日夜週期資訊回應

```python
{
    "phase": "day",              # day/twilight/night
    "daylight_fraction": 0.85,  # 0-1
    "sunrise_local": "06:45",
    "sunset_local": "17:30",
    "solar_noon_local": "12:08",
    "sunrise_hour": 6.75,
    "sunset_hour": 17.5,
    "daylight_minutes": 645.0,
    "twilight_width_minutes": 78.0,
    "latitude_deg": 35.6895,
    "longitude_deg": 139.6917,
    "sunrise_local_iso": "2026-01-15T06:45:00",
    "sunset_local_iso": "2026-01-15T17:30:00",
    "reference_time_iso": "2026-01-15T14:30:00+00:00"
}
```

## 6.3 History / 歷史

Weather history is maintained (up to 500 entries):

維護天氣歷史（最多 500 筆）：

```python
weather_model.history  # List of past weather states with timestamps
```

---

# 7. Related Documentation / 相關文件

- [../database/weatherconfig.md](../database/weatherconfig.md) - Configuration schema / 配置架構
- [../core/SandboxTimer.md](../core/SandboxTimer.md) - Timer integration / 計時器整合
