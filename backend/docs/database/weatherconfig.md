# Weather Configuration Reference / 天氣設定參考

`backend/database/weather_config.json` drives the Markov-style weather state machine used by the sandbox. The keys map directly to the parameters consumed by `WeatherModel`.

`backend/database/weather_config.json` 驅動 sandbox 使用的馬可夫風格天氣狀態機。這些鍵直接對應到 `WeatherModel` 消耗的參數。

---

## Fields / 欄位

| Field / 欄位 | Type / 型別 | Purpose / 用途 |
| --- | --- | --- |
| `states` | `string[]` | Ordered list of weather regimes the model can occupy (e.g., `sunny`, `cloudy`, `rainy`, `windy`, `clear_night`). Adding/removing entries requires updating the matrices below. / 模型可佔據的天氣狀態有序列表（如 `sunny`、`cloudy`、`rainy`、`windy`、`clear_night`）。新增/移除條目需要更新下方的矩陣。 |
| `transition` | `Record[state, Record[state, float]]` | Baseline transition matrix. Each row must sum to ≈1.0. Values represent chance of moving from the row state to the column state. / 基線轉換矩陣。每行總和必須約為 1.0。值表示從行狀態移動到列狀態的機率。 |
| `day_cycle` | `Object` | Controls sunrise/sunset interpretation. Contains `latitude_deg`, `longitude_deg`, `timezone_offset_minutes`, `twilight_width`, `sunrise_hour`, and `sunset_hour`. / 控制日出/日落解釋。包含 `latitude_deg`、`longitude_deg`、`timezone_offset_minutes`、`twilight_width`、`sunrise_hour` 和 `sunset_hour`。 |
| `min_duration` | `Record[state, int]` | Minimum simulation steps a state should persist before freely transitioning. / 狀態在自由轉換前應持續的最小模擬步數。 |
| `season_weights` | `Array<Record[state, float>>` | Four seasonal adjustment maps (spring → winter). Values >1 boost probability, <1 dampens it. / 四個季節調整映射（春→冬）。值 >1 提高機率，<1 降低機率。 |
| `persistence_bias` | `number` | Linear gain applied each time the current state exceeds its `min_duration`. / 當前狀態超過其 `min_duration` 時應用的線性增益。 |
| `max_persistence_multiplier` | `number` | Safety cap for the persistence multiplier so states cannot become permanent. / 持久性乘數的安全上限，使狀態不會變成永久的。 |
| `pulse` | `Object` | Rare "event" configuration with `lambda_per_tick`, `magnitude`, `target_bias`, and `cooldown_ticks`. / 稀有「事件」配置，包含 `lambda_per_tick`、`magnitude`、`target_bias` 和 `cooldown_ticks`。 |

> **Note / 注意:** The simulator treats the in-game clock as local civil time. The `timezone_offset_minutes` and longitude only influence where solar noon lands.
> 
> 模擬器將遊戲內時鐘視為當地民用時間。`timezone_offset_minutes` 和經度只影響太陽正午的位置。

---

## How the Numbers Interact / 數值如何交互

### Process Flow / 處理流程

1. **Baseline / 基線** – Start with the row from `transition`. Example: when `cloudy`, there is a 0.35 base chance of staying cloudy.
   
   從 `transition` 的行開始。例如：當 `cloudy` 時，有 0.35 的基礎機率保持多雲。

2. **Physics modifiers / 物理修正** – Temperature/humidity feedback stretches or shrinks weights. High humidity pushes `rainy` and `cloudy`; dry, cool nights amplify `clear_night`.
   
   溫度/濕度反饋拉伸或收縮權重。高濕度推動 `rainy` 和 `cloudy`；乾燥涼爽的夜晚放大 `clear_night`。

3. **Persistence / 持久性** – If the state has not yet met `min_duration`, transition chances to other states are slashed (~95% reduction). Once minimum is met, each additional tick multiplies stay probability by `1 + persistence_bias`.
   
   如果狀態尚未達到 `min_duration`，轉換到其他狀態的機率會大幅降低（約 95% 減少）。一旦達到最小值，每個額外的 tick 將停留機率乘以 `1 + persistence_bias`。

4. **Seasonal weight / 季節權重** – The season map is multiplied last, nudging probabilities based on the calendar.
   
   季節映射最後相乘，根據日曆調整機率。

5. **Pulse events / 脈衝事件** – The Poisson pulse may trigger independently. When it hits, target states receive a `×magnitude` surge.
   
   泊松脈衝可能獨立觸發。當觸發時，目標狀態獲得 `×magnitude` 的激增。

---

## Example Scenario / 範例場景

**Input / 輸入**: 22:30 in autumn, humidity 0.45, temperature 14°C, current state `cloudy` for 4 ticks.

22:30 秋季，濕度 0.45，溫度 14°C，當前狀態 `cloudy` 持續 4 個 tick。

**Process / 過程**:
1. Transition row: `cloudy → clear_night` has weight 0.10 / 轉換行：`cloudy → clear_night` 權重 0.10
2. Night-time physics multiplies `clear_night` by ~1.8, pushing weight to 0.18 / 夜間物理將 `clear_night` 乘以約 1.8
3. State just met `min_duration` of 6, no penalties apply / 狀態剛達到 `min_duration` 6，無懲罰
4. Autumn weights multiply `clear_night` by 1.2 / 秋季權重將 `clear_night` 乘以 1.2
5. Final probability: `clear_night` ~30-35% / 最終機率：`clear_night` 約 30-35%

---

## Tweaking Tips / 調整提示

| Goal / 目標 | Method / 方法 |
|-------------|---------------|
| Make nights clearer / 使夜晚更清澈 | Raise `transition.*.clear_night`, tighten twilight window / 提高 `transition.*.clear_night`，收緊黃昏窗口 |
| Keep daytime sunny / 保持白天晴朗 | Move `sunset_hour` override earlier, damp night multiplier / 將 `sunset_hour` 覆寫提前，降低夜間乘數 |
| Calm windy streaks / 減緩連續大風 | Reduce `transition.windy.windy` and seasonal weights / 減少 `transition.windy.windy` 和季節權重 |
| Verify schedule / 驗證排程 | Check `/api/worldstatus/time` for computed `day_cycle` / 檢查 `/api/worldstatus/time` 以查看計算的 `day_cycle` |

> **Important / 重要:** Always ensure each transition row sums to 1.0 (±0.01) after edits.
> 
> 編輯後務必確保每個轉換行總和為 1.0（±0.01）。
