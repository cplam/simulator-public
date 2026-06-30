# Relationship System Documentation / 關係系統文件

This document explains how agent relationships are managed, updated, and how the relationship scores are calculated within the simulation.

本文件說明 Agent 關係如何管理、更新，以及關係分數如何在模擬中計算。

---

## 1. Relationship Data Structure / 關係資料結構

Each agent maintains a dictionary of relationships with other agents they have interacted with. The data for a single relationship includes:

每個 Agent 維護一個與其互動過的其他 Agent 的關係字典。單一關係的資料包含：

| Field / 欄位 | Description / 說明 |
|--------------|-------------------|
| **Target Agent** / 目標代理 | The name/ID of the other agent / 另一個 Agent 的名稱/ID |
| **Relationship Score** ($S_{rel}$) / 關係分數 | A float between 0.0 and 1.0 representing the closeness / 介於 0.0 到 1.0 之間，代表關係親密度 |
| **Relationship Type** / 關係類型 | A string descriptor (e.g., "Classmate", "Close Friend") / 字串描述（如「同學」、「摯友」）|
| **Information** / 資訊 | General knowledge the agent has about the target / Agent 對目標的一般認知 |
| **Collective Memory Description** / 共同記憶描述 | A summary of shared experiences and history / 共同經歷與歷史的摘要 |
| **Last Updated** / 最後更新 | Timestamp of the last successful update / 最後成功更新的時間戳記 |

---

## 2. Update Mechanism / 更新機制

The relationship update process is triggered (typically at the end of each simulated day) via the `agent.update_relationships()` method.

關係更新過程透過 `agent.update_relationships()` 方法觸發（通常在每個模擬日結束時）。

### 2.1 Workflow / 工作流程

1. **Memory Retrieval / 記憶檢索**: The system aggregates all Short-Term Memories (STM) and Long-Term Memories (LTM) of the agent.
   系統彙總 Agent 的所有短期記憶（STM）和長期記憶（LTM）。

2. **Filtering / 過濾**: For each known relationship, the system filters for memories that:
   對於每個已知關係，系統過濾出符合以下條件的記憶：
   - Involve the specific target agent / 涉及特定目標 Agent
   - Occurred *after* the `last_updated` timestamp / 發生在 `last_updated` 時間戳之後

3. **Prompt Construction / 提示詞建構**: If new relevant memories are found, a prompt is constructed containing:
   如果找到新的相關記憶，則建構包含以下內容的提示詞：
   - The agent's profile / Agent 的個人資料
   - The target agent's name / 目標 Agent 的名稱
   - The current state of the relationship / 關係的當前狀態
   - The list of new memories / 新記憶列表

4. **LLM Processing / LLM 處理**: The Large Language Model (LLM) processes this context to generate the new relationship state.
   大型語言模型（LLM）處理此上下文以產生新的關係狀態。

5. **State Update / 狀態更新**: The agent's relationship record is updated with the new values.
   Agent 的關係記錄更新為新值。

---

## 3. Relationship Score Calculation / 關係分數計算

Unlike memory retrieval scores which are calculated deterministically via formulas, the **Relationship Score** is determined by the LLM based on semantic analysis of interactions.

與透過公式確定性計算的記憶檢索分數不同，**關係分數**由 LLM 基於互動的語義分析來決定。

### 3.1 Factors / 考量因素

The LLM is instructed to consider the following factors when updating the score:

LLM 在更新分數時被指示考慮以下因素：

1. **Memory Importance ($I$)** / 記憶重要性: High-importance events have a greater impact.
   高重要性事件具有更大的影響。

2. **Memory Happiness ($H$)** / 記憶快樂度:
   - Positive happiness scores tend to increase the relationship score / 正面快樂分數傾向增加關係分數
   - Negative happiness scores tend to decrease it / 負面快樂分數傾向降低關係分數

3. **Recency & Frequency** / 近期性與頻率: Recent interactions and high frequency accelerate score changes.
   近期互動和高頻率會加速分數變化。

4. **Previous State** / 先前狀態: The calculation is iterative, ensuring continuity.
   計算是迭代的，確保連續性。

### 3.2 Logic / 邏輯

The prompt explicitly directs the LLM:
提示詞明確指示 LLM：

> "The relationship score (0.0 to 1.0) should be updated based on the importance, happiness, and recency of the memories. Higher importance and happiness (positive or negative) should have a larger impact. Recent memories weigh more."
> 
> 「關係分數（0.0 到 1.0）應根據記憶的重要性、快樂度和近期性來更新。較高的重要性和快樂度（正面或負面）應有更大的影響。近期記憶權重更高。」

This allows for complex social dynamics, such as:
這允許複雜的社交動態，例如：

- A single betrayal drastically dropping a high score / 單次背叛大幅降低高分數
- Consistent small positive interactions slowly building trust / 持續的小型正面互動緩慢建立信任

---

## 4. Collective Memory / 共同記憶

The **Collective Memory Description** serves as a compressed narrative of the relationship. During the update, the LLM synthesizes the current collective memory with new memories to create an updated summary.

**共同記憶描述**作為關係的壓縮敘事。在更新期間，LLM 將當前的共同記憶與新記憶合成，創建更新的摘要。

---

## 5. New Relationship Creation / 新關係建立

When two agents who have never interacted before meet (either through conversation or joint activity), a new relationship is automatically created with default values:

當兩個從未互動過的 Agent 首次相遇時（無論是透過對話還是共同活動），系統會自動建立具有預設值的新關係：

| Field / 欄位 | Default Value / 預設值 |
|--------------|------------------------|
| `relationship_score` | 0.5 |
| `relationship_type` | "acquaintance" / 「點頭之交」 |
| `last_updated` | "1970-01-01 00:00:00" |
| `information` | "" |
| `collective_memory_description` | "" |

This is handled in `Agent.update_relationship_for()` which checks if a relationship exists before attempting to update it.

這由 `Agent.update_relationship_for()` 處理，它會在嘗試更新前檢查關係是否存在。

---

## 6. Joint Activity Relationship Updates / 共同活動關係更新

Relationships can now be updated not only through conversations but also when agents share activities in the same venue.

關係現在不僅可以透過對話更新，還可以在 Agent 在同一地點共享活動時更新。

### 6.1 Trigger Mechanism / 觸發機制

When an agent completes an activity (tracked in `action_state`), the system:

當 Agent 完成活動（在 `action_state` 中追蹤）時，系統會：

1. Checks for co-located agents in the same venue / 檢查同一地點的共處 Agent
2. For each co-located agent, triggers a relationship update / 對每個共處 Agent 觸發關係更新
3. Creates a memory of the shared activity / 建立共同活動的記憶
4. Broadcasts a WebSocket event to the frontend / 向前端廣播 WebSocket 事件

### 6.2 Implementation Flow / 實作流程

```
1. Agent 完成活動 (handle_job 偵測到 elapsed >= duration)
        ↓
2. AgentManager.get_agents_in_same_venue() 找到共處 Agent
        ↓
3. AgentManager.update_relationships_after_joint_activity() 被呼叫
        ↓
4. 對每個共處 Agent：
   - 檢查是否為新關係 (is_new 旗標)
   - 呼叫 agent.update_relationship_for(other_name)
   - 儲存個人資料
   - 建立記憶：「在 {地點} 與 {其他人} 一起做 '{活動}'。」
        ↓
5. 廣播 "relationship_updated" 事件，source: "joint_activity"
```

### 6.3 Co-location Detection / 共處偵測

Two agents are considered co-located when they share the same:

兩個 Agent 在以下條件相同時被視為共處：

- **Area / 區域**: The general zone (e.g., "Library", "Park") / 一般區域（如「圖書館」、「公園」）
- **Facility / 設施**: The specific location (e.g., "Main Hall") / 特定地點（如「大廳」）

This is determined by comparing `agent.current_venue` dictionaries.

這透過比較 `agent.current_venue` 字典來決定。

---

## 7. WebSocket Relationship Events / WebSocket 關係事件

Relationship updates are broadcast via WebSocket to enable real-time frontend notifications.

關係更新透過 WebSocket 廣播以啟用即時前端通知。

### 7.1 Event Structure / 事件結構

```json
{
  "type": "relationship_updated",
  "data": {
    "conversation_id": 1,           // 對話 ID（共同活動為 null）
    "participants": ["Alice", "Bob"],
    "updates": {
      "Alice": {
        "updated": true,
        "is_new": false,            // 是否為新關係
        "target": "Bob",
        "old_score": 0.5,           // 舊分數
        "new_score": 0.65           // 新分數
      }
    },
    "source": "conversation",       // 來源："conversation" 或 "joint_activity"
    "activity": "reading",          // 活動名稱（僅共同活動）
    "location": "Library - Main Hall" // 地點（僅共同活動）
  }
}
```

### 7.2 Event Sources / 事件來源

| Source / 來源 | Trigger / 觸發條件 | Fields / 欄位 |
|---------------|-------------------|---------------|
| `conversation` | Conversation ends / 對話結束 | `conversation_id`, `participants`, `updates` |
| `joint_activity` | Activity completes with co-located agents / 共處 Agent 完成活動 | `participants`, `updates`, `activity`, `location` |

---

## 8. LLM Rate Limit Handling / LLM 速率限制處理

The relationship update process calls the LLM to evaluate new relationship scores. To handle API rate limits gracefully, the `LLM.py` module implements automatic retry with exponential backoff.

關係更新過程呼叫 LLM 來評估新的關係分數。為了優雅地處理 API 速率限制，`LLM.py` 模組實作了具有指數退避的自動重試。

### 8.1 Retry Configuration / 重試配置

| Parameter / 參數 | Value / 值 | Description / 說明 |
|------------------|-----------|-------------------|
| `max_retries` | 3 | Maximum retry attempts / 最大重試次數 |
| `base_delay` | 1.0s | Initial delay / 初始延遲 |
| Backoff / 退避 | Exponential / 指數 | 1s → 2s → 4s |

### 8.2 Handled Errors / 處理的錯誤

- `RateLimitError`: When API rate limit is exceeded (HTTP 429) / 當 API 速率限制超出時
- `APIError`: General API errors that may be transient / 可能是暫時性的一般 API 錯誤

### 8.3 Implementation / 實作

```python
def _call_with_retry(func, max_retries=3, base_delay=1.0):
    for attempt in range(max_retries):
        try:
            return func()
        except (RateLimitError, APIError) as e:
            if attempt == max_retries - 1:
                raise  # 最後一次嘗試時重新拋出
            delay = base_delay * (2 ** attempt)  # 指數退避
            print(f"[LLM] Rate limit hit, retrying in {delay}s...")
            time.sleep(delay)
```

This ensures that relationship updates and other LLM-dependent operations have resilience against temporary API unavailability.

這確保關係更新和其他依賴 LLM 的操作對暫時性 API 不可用具有彈性。
