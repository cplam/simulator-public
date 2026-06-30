# Sandbox Configuration Reference / Sandbox 設定參考

> Last update / 最後更新: 2026-04-06

The file `backend/database/sandbox.json` controls the default clock and tick cadence used by the simulator backend. Editing these values lets you speed up or slow down the continuous loop without touching code.

檔案 `backend/database/sandbox.json` 控制模擬器後端使用的預設時鐘和節拍頻率。編輯這些值可讓您在不修改程式碼的情況下加速或減慢連續迴圈。

---

## Fields / 欄位

| Field / 欄位 | Description / 說明 |
|-------------|-------------------|
| `starting_time` | Human-readable timestamp that seeds the in-simulation clock when the sandbox is booted or reset. / 當 sandbox 啟動或重置時，用來初始化模擬時鐘的人類可讀時間戳記。 |
| `current_time` | The timestamp the sandbox should resume from. Overwritten automatically as the simulation advances. / sandbox 應該從此時間戳記恢復。隨著模擬進行會自動覆寫。 |
| `time_unit_minutes` | How many in-world minutes elapse per discrete simulation "step". Weather checks and certain time-based mechanics trigger once per step. / 每個離散模擬「步驟」經過多少遊戲內分鐘。天氣檢查和某些基於時間的機制每步觸發一次。 |
| `simulation_speed` | Multiplier converting real elapsed seconds into simulated seconds in the continuous loop. Higher values make the world advance faster. / 將實際經過秒數轉換為模擬秒數的倍數。較高的值使世界進行更快。 |
| `notification_gap` | In-game time (minutes) for the Sandbox Timer to send notifications to agents. Example: 15 means notify every 15 minutes. / SandboxTimer 發送通知給 agent 的遊戲內時間（分鐘）。例如：15 表示每 15 分鐘通知一次。 |
| `minimum_tick_seconds` | Sleep duration (in real seconds) between consecutive background loop iterations. Lower values increase responsiveness at the cost of more CPU usage. / 連續背景迴圈迭代之間的休眠時間（實際秒數）。較低的值增加響應性但消耗更多 CPU。 |
| `time_broadcast_interval_ms` | How often (in milliseconds) the sandbox pushes time updates to subscribers such as the API checker UI. / sandbox 推送時間更新給訂閱者（如 API checker UI）的頻率（毫秒）。 |
| `paused` *(optional)* | When present and `true`, the sandbox starts in a paused state until resumed through the API. / 當存在且為 `true` 時，sandbox 以暫停狀態啟動，直到透過 API 恢復。 |
| `reset_agent_memory` *(optional)* | When `true`, clears all agent memories on startup. Useful for clean experiments. / 為 `true` 時，啟動時清除所有代理記憶。適用於乾淨實驗。 |
| `reset_agent_relationships` *(optional)* | When `true`, resets all agent relationships on startup. / 為 `true` 時，啟動時重置所有代理關係。 |
| `spawn_all_same_position` *(optional)* | When `true`, all agents spawn at the same position for testing. / 為 `true` 時，所有代理在相同位置生成，用於測試。 |

---

## Example / 範例

```json
{
  "starting_time": "2026-05-01 07:00",
  "current_time": "2026-05-01 07:00",
  "time_unit_minutes": 1,
  "simulation_speed": 60.0,
  "notification_gap": 30,
  "minimum_tick_seconds": 0.1,
  "time_broadcast_interval_ms": 1000,
  "reset_agent_memory": true,
  "reset_agent_relationships": true,
  "spawn_all_same_position": true
}
```

---

## Tips / 提示

**For faster testing / 加速測試：**
- Reduce `time_unit_minutes` for denser updates / 減少 `time_unit_minutes` 以獲得更頻繁的更新
- Raise `simulation_speed` for faster real-time progression / 提高 `simulation_speed` 以加快即時進程

**For deterministic testing / 確定性測試：**
- Set `paused: true` and advance time manually via API endpoints / 設定 `paused: true` 並透過 API 端點手動推進時間


