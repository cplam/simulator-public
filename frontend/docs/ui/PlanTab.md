# Plan Tab Documentation / Plan 分頁說明（Todo List）

This document explains how the Plan tab in the Agent Info window fetches and displays the agent's todo list.

本文件說明前端 Agent Info 視窗的 Plan 分頁如何取得與顯示代理人的代辦清單。

---

## UI Usage / 使用方式（UI）

In the Agent Info window, switch to the "Plan" tab to see the agent's Todo List.

在 Agent Info 視窗中切換到「Plan」分頁，會看到代理人的 Todo List。

---

## Backend API / 後端 API

The Plan tab uses the single-field access endpoint to read the todo list:

Plan 分頁使用單欄位存取端點讀取代辦清單：

| Endpoint / 端點 | Purpose / 用途 |
|-----------------|----------------|
| `GET /api/agent/<user_id>/todo` | Read Todo list / 讀取 Todo |

To generate (or update) plans, use this test endpoint:

若需要讓代理人產生（或更新）計畫，可使用以下測試端點：

- Generate Todo / 產生 Todo：`GET /api/agent/<user_id>/test_todo`

Note: The "generate" endpoint triggers LLM computation and updates the agent's fields in memory. The Plan tab will display the latest results on next read.

注意：上述「產生」端點會觸發 LLM 計算，並在記憶體中更新該代理人的對應欄位；Plan 分頁下次讀取即會顯示最新結果。

---

## Frontend Implementation / 前端實作重點

實作檔案：`frontend/src/ui/agentinfowindow/PlanTab.tsx`

- 以 `apiBase` 與 `agent.id` 動態組裝路徑。
- 呼叫 `GET /api/agent/<id>/todo` 取得代辦清單。
- 顯示格式：
  - 字串類型：直接顯示。
  - 陣列類型：列出每個項目的 `name`（或以 JSON fallback 顯示）。
  - 物件類型：列出每個 key-value。

---

## 常見問題（FAQ）

1. Todo 顯示為空？
   - 若尚未執行產生端點，可能尚無資料。可先呼叫：
     - Todo：`/api/agent/<id>/test_todo`
   - 若仍為空，請檢查後端日誌或網路請求是否成功。

2. 產生端點回傳有資料，但 Plan 分頁仍顯示空？
   - 請確認 Plan 分頁使用的是單欄位端點 `GET /api/agent/<id>/todo`。
   - 若回傳字串而非 JSON，後端是否已正確解析 LLM 的 JSON（例如 markdown 代碼塊包裹）？目前後端已新增穩健解析邏輯。

---

## 範例流程

1. 呼叫 `GET /api/agent/1/test_todo` 產生代辦清單。
2. Plan 分頁顯示 Todo List，前端請求 `GET /api/agent/1/todo`。
3. 看到代理人的代辦清單內容。

---

## 開發測試建議

- 後端可透過 `backend/tests/` 的相關測試驗證 todo 端點與欄位存取。
