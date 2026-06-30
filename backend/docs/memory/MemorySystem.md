# Memory System Documentation / 記憶系統文件

This document consolidates all memory-related documentation: core functions, reflection mechanism, and score calculation.

本文件整合所有記憶相關文件：核心函數、反思機制和評分計算。

---

## Table of Contents / 目錄

1. [Core Functions / 核心函數](#1-core-functions--核心函數)
2. [Memory Saving & Reflection / 記憶儲存與反思](#2-memory-saving--reflection--記憶儲存與反思)
3. [Score Calculation / 評分計算](#3-score-calculation--評分計算)

---

# 1. Core Functions / 核心函數

The `MemorySystem` class manages the storage, retrieval, and consolidation of agent memories. It supports both short-term and long-term memory streams and provides advanced retrieval mechanisms based on recency, relevance, importance, and happiness.

`MemorySystem` 類別管理 agent 記憶的儲存、檢索和整合。它支援短期和長期記憶流，並提供基於時效性、相關性、重要性和快樂度的進階檢索機制。

---

## 1.1 `store_memory(event)`

Stores a new memory event into the short-term memory stream.

將新記憶事件儲存到短期記憶流。

> **Note / 備註:** The Agent class also has a convenient wrapper `Agent.store_memory(details, importance, happiness, involved_agents)` in `AgentMemoryMixin` (`backend/src/agent/_memory.py`) which constructs the event dict and delegates to `MemorySystem.store_memory(event)`.
>
> Agent 類別在 `AgentMemoryMixin`（`backend/src/agent/_memory.py`）中也有便利包裝 `Agent.store_memory(details, importance, happiness, involved_agents)`，它會建構事件字典並委派給 `MemorySystem.store_memory(event)`。

**Input / 輸入:** `event` (Dict)

| Field / 欄位 | Type / 型別 | Description / 說明 |
|--------------|-------------|-------------------|
| `timestamp` | string | ISO format string / ISO 格式字串 |
| `details` | string | Text description of the memory / 記憶的文字描述 |
| `importance` | float | 1-10 scale / 1-10 範圍 |
| `happiness` | float | -10 to 10 scale / -10 到 10 範圍 |
| `involved_agents` | List[str] | List of agent names / agent 名稱列表 |

**Example / 範例:**
```python
memory_system.store_memory({
    "timestamp": "2023-10-27 10:00:00",
    "details": "Had a great coffee with Bob.",
    "importance": 7.0,
    "happiness": 8.0,
    "involved_agents": ["Bob"]
})
```

---

## 1.2 `retrieve_recent(k=5)`

Retrieves the `k` most recent memories based on timestamp.

根據時間戳記檢索最近的 `k` 個記憶。

| Parameter / 參數 | Type / 型別 | Description / 說明 |
|------------------|-------------|-------------------|
| `k` | int | Number of memories to retrieve / 要檢索的記憶數量 |

**Returns / 回傳:** List of strings (memory details) / 字串列表（記憶詳情）

```python
recent = memory_system.retrieve_recent(k=2)
# Returns: ["Had a great coffee...", "Woke up at 8am..."]
```

---

## 1.3 `retrieve_keysearch(keywords)`

Performs a keyword-based search across all memories (short-term and long-term).

在所有記憶（短期和長期）中執行基於關鍵字的搜尋。

| Parameter / 參數 | Type / 型別 | Description / 說明 |
|------------------|-------------|-------------------|
| `keywords` | List[str] | List of keywords to search for / 要搜尋的關鍵字列表 |

**Returns / 回傳:** List of strings (unique memory details containing any of the keywords) / 字串列表（包含任何關鍵字的唯一記憶詳情）

```python
results = memory_system.retrieve_keysearch(["coffee", "Bob"])
# Returns: ["Had a great coffee with Bob."]
```

---

## 1.4 `retrieve_scorebased(k=5, query=None)`

Retrieves the top-`k` memories based on a composite score of Recency, Relevance, Importance, and Happiness.

根據時效性、相關性、重要性和快樂度的綜合評分檢索前 `k` 個記憶。

**Score Formula / 評分公式:**
```
Score = Rank(Recency) + Rank(Relevance) + Rank(Importance) + Rank(Happiness)
```

| Parameter / 參數 | Type / 型別 | Description / 說明 |
|------------------|-------------|-------------------|
| `k` | int | Number of results / 結果數量 |
| `query` | List[str] | Query strings for semantic relevance calculation / 用於語義相關性計算的查詢字串 |

```python
# Find memories relevant to "eating" / 尋找與「吃」相關的記憶
results = memory_system.retrieve_scorebased(k=3, query=["eating lunch"])
```

---

## 1.5 `retrieve_general(k, keywords=None, query=None)`

A hybrid retrieval method that combines keyword search and score-based ranking.

結合關鍵字搜尋和基於評分排名的混合檢索方法。

**Logic / 邏輯:**
1. Filter memories using `keywords` / 使用 `keywords` 過濾記憶
2. If enough candidates found, rank them using `retrieve_scorebased` / 如果找到足夠候選項，使用 `retrieve_scorebased` 排名
3. If not enough candidates, fall back to searching all memories / 如果候選項不足，退回搜尋所有記憶

---

## 1.6 `move_short_to_long()`

Consolidates short-term memories into long-term memory.

將短期記憶整合到長期記憶。

**Logic / 邏輯:**
- Does **not** clear short-term memory (non-destructive) / **不**清除短期記憶（非破壞性）
- Selects top memories based on / 根據以下選擇頂級記憶：
  1. Highest Importance / 最高重要性
  2. Highest Absolute Happiness / 最高絕對快樂度
  3. Highest Relevance to Agent Goals / 與 Agent 目標最高相關性
- Copies selected memories to `long_term_memory` / 將選中的記憶複製到 `long_term_memory`
- Avoids duplicates / 避免重複

**Returns / 回傳:** List of new events added to long-term memory / 新增到長期記憶的事件列表

---

## 1.7 `clear_short_term()`

Explicitly clears the short-term memory stream.

明確清除短期記憶流。

**Usage / 用途:** Typically called after a sleep cycle or major context switch.

通常在睡眠週期或主要上下文切換後呼叫。

---

## 1.8 `initialize_longterm_embeddings()`

Batch-computes embeddings for all existing long-term memories.

批次計算所有現有長期記憶的嵌入向量。

**Usage / 用途:** Call this on system startup if loading agents with existing history.

如果載入具有現有歷史的 agent，在系統啟動時呼叫此函數。

---

## 1.9 `daily_reflection(M=5, K=3)` (on `AgentRelationshipMixin`, not MemorySystem)

> **Note / 備註:** This method lives in `backend/src/agent/_relationships.py` as part of `AgentRelationshipMixin`, not on `MemorySystem` itself. It is called via the Agent instance (e.g., `agent.daily_reflection(M=3, K=3)`). Documented here for completeness as it interacts heavily with the memory system.
>
> 此方法位於 `backend/src/agent/_relationships.py` 的 `AgentRelationshipMixin` 中，不在 `MemorySystem` 上。它透過 Agent 實例呼叫（如 `agent.daily_reflection(M=3, K=3)`）。因其密切使用記憶系統，故記錄於此。

Generates high-level abstract insights based on the agent's recent experiences and past history.

根據 agent 的近期經歷和過去歷史生成高層次抽象見解。

**Logic / 邏輯:**
1. Iterates `M` times / 迭代 `M` 次
2. In each iteration, selects `K` random memories from **long-term memory** / 每次迭代從**長期記憶**中隨機選擇 `K` 個記憶
3. Combines these with **all** current **short-term memories** and the agent's profile / 將這些與**所有**當前**短期記憶**和 agent 的個人資料結合
4. Prompts the LLM to generate a single profound insight / 提示 LLM 生成一個深刻見解
5. Stores the generated insight directly into **long-term memory** via `MemorySystem.add_long_term_memory()` / 將生成的見解透過 `MemorySystem.add_long_term_memory()` 直接儲存到**長期記憶**

| Parameter / 參數 | Default / 預設 | Actual Usage / 實際使用 | Description / 說明 |
|------------------|----------------|------------------------|-------------------|
| `M` | 5 | 3 (in `SimulationEngine._perform_daily_consolidation`) | Number of insights to generate / 要生成的見解數量 |
| `K` | 3 | 3 | Number of long-term memories to sample per insight / 每個見解要抽樣的長期記憶數量 |

---

## Helper Functions / 輔助函數

### `get_recency(event)`

Calculates a recency score (0 to 1) based on how much time has passed since the event.

根據事件發生後經過的時間計算時效性分數（0 到 1）。

**Formula / 公式:** `1 / (time_difference_in_units)` (decays as time passes) / （隨時間衰減）

### `get_relevance(event, query)`

Calculates the cosine similarity (0 to 1) between the event details and the query.

計算事件詳情和查詢之間的餘弦相似度（0 到 1）。

Uses `SentenceTransformer` (or fallback) to generate embeddings.

使用 `SentenceTransformer`（或後備方案）生成嵌入向量。

---

# 2. Memory Saving & Reflection / 記憶儲存與反思

Instead of simply logging raw events, agents "reflect" on every significant action or interaction.

Agent 不再簡單記錄原始事件，而是對每個重要的行動或互動進行「反思」。

---

## 2.1 Process Flow / 處理流程

| Step / 步驟 | English | 中文 |
|-------------|---------|------|
| 1. Event Capture | An action (e.g., moving, chatting, doing an activity) occurs | 發生一個動作（如移動、聊天、進行活動） |
| 2. Reflection (LLM) | The agent uses an LLM call to analyze the event based on its personality, goals, and recent memories | Agent 使用 LLM 呼叫，根據其個性、目標和近期記憶分析事件 |
| 3. Scoring | The LLM assigns an **Importance Score** (1-10) and a **Happiness Score** (-10 to 10) | LLM 分配**重要性分數**（1-10）和**快樂度分數**（-10 到 10） |
| 4. Storage | The reflected detail and scores are stored in the `MemorySystem` | 反思內容和分數儲存到 `MemorySystem` |

---

## 2.2 Event Triggers / 事件觸發

When an agent performs an action using `AgentTools` or internal methods, `create_memory_from_event(event_details)` is called.

當 agent 使用 `AgentTools` 或內部方法執行動作時，會呼叫 `create_memory_from_event(event_details)`。

| Trigger / 觸發 | Method / 方法 |
|----------------|---------------|
| Chatting / 聊天 | `response_to_chat`, `speak_to_others` |
| Movement / 移動 | `move_to_area` |
| Activity / 活動 | `do_activity` |
| External Events / 外部事件 | `invoke` |

---

## 2.3 The Reflection Prompt / 反思提示

The system constructs a prompt (`memory_reflection` in `prompts.json`) containing:

系統建構一個提示（`prompts.json` 中的 `memory_reflection`），包含：

| Component / 組件 | Description / 說明 |
|------------------|-------------------|
| Event Details / 事件詳情 | What just happened / 剛發生了什麼 |
| Agent Context / Agent 上下文 | Name, age, personality, goals / 姓名、年齡、個性、目標 |
| Recent Memories / 近期記憶 | Context of what happened recently / 最近發生事件的上下文 |

**Prompt Task / 提示任務：**

> "Reflect on this event based on your profile, goals, and past memories. Determine how important this event is to you (1 to 10) and your emotional reaction (happiness/sadness) on a scale from -10 (extremely sad) to 10 (extremely happy). Also provide a concise reflection or summary of the event."

---

## 2.4 LLM Output & Parsing / LLM 輸出與解析

The LLM returns a JSON object / LLM 回傳一個 JSON 物件：

```json
{
    "reflection": "I felt energized after the morning run.",
    "importance": 6.0,
    "happiness": 7.5
}
```

| Field / 欄位 | Description / 說明 |
|--------------|-------------------|
| `reflection` | Replaces or augments the raw event detail / 取代或補充原始事件詳情 |
| `importance` | Used for memory retrieval weighting (1-10) / 用於記憶檢索權重（1-10） |
| `happiness` | Used for memory retrieval weighting (-10 to 10) / 用於記憶檢索權重（-10 到 10） |

---

## 2.5 Fallback Mechanism / 後備機制

If the LLM fails to generate a valid response:

如果 LLM 無法生成有效的回應：

| Field / 欄位 | Default Value / 預設值 |
|--------------|----------------------|
| `details` | Original `event_details` / 原始 `event_details` |
| `importance` | `5.0` |
| `happiness` | `0.0` |

---

## 2.6 Code Integration / 程式碼整合

| File / 檔案 | Function / 函數 | Role / 角色 |
|-------------|-----------------|-------------|
| `Agent.py` | `create_memory_from_event(event_details)` | Main entry point for reflection / 反思的主要入口點 |
| `Agent.py` | `store_memory(...)` | Low-level storage / 低層儲存 |
| `AgentTools.py` | Various tools | Call `agent.create_memory_from_event(...)` / 呼叫 `agent.create_memory_from_event(...)` |
| `Utils.py` | `JsonUtils.extract_json(text)` | Helper to parse LLM output / 解析 LLM 輸出的輔助函數 |

---

# 3. Score Calculation / 評分計算

The final retrieval score for a memory event is a composite of four components.

記憶事件的最終檢索分數是四個組件的綜合。

---

## 3.1 Score Categories / 評分類別

### 3.1.1 Recency ($r_c$) / 時效性

Measures how much time has passed since the event occurred.

測量事件發生後經過了多少時間。

**Calculation / 計算:**

Let $\Delta t$ be the difference in hours between the current time and the event timestamp.

設 $\Delta t$ 為當前時間與事件時間戳記之間的小時差。

$$
r_c = \begin{cases} 
1.0 & \text{if } 0 \le \Delta t < 1.0 \\
\frac{1}{|\Delta t|} & \text{if } \Delta t \ge 1.0 
\end{cases}
$$

**Range / 範圍:** $(0, 1]$

### 3.1.2 Relevance ($r_e$) / 相關性

Measures the semantic similarity between the memory content and the query.

測量記憶內容與查詢之間的語義相似度。

**Calculation / 計算:**
$$
r_e = \cos(\theta) = \frac{\mathbf{A} \cdot \mathbf{B}}{\|\mathbf{A}\| \|\mathbf{B}\|}
$$

Where $\mathbf{A}$ is the memory embedding and $\mathbf{B}$ is the query embedding.

其中 $\mathbf{A}$ 是記憶嵌入，$\mathbf{B}$ 是查詢嵌入。

**Range / 範圍:** $[-1, 1]$

### 3.1.3 Importance ($i$) / 重要性

Measures how significant a memory is to the agent.

測量記憶對 agent 的重要程度。

**Implementation / 實作:** Generated by LLM during reflection, scale 1-10.

在反思過程中由 LLM 生成，範圍 1-10。

**Range / 範圍:** $[1, 10]$

### 3.1.4 Happiness ($h$) / 快樂度

Measures the emotional impact of the memory.

測量記憶的情緒影響。

**Note / 注意:** We use **absolute value** ($|h|$) because extreme sadness is as memorable as extreme happiness.

使用**絕對值**（$|h|$），因為極度悲傷與極度快樂一樣令人難忘。

**Range / 範圍:** $[0, 10]$ (after taking absolute value / 取絕對值後)

---

## 3.2 Distribution Problem / 分布問題

The four scores have different statistical distributions:

這四個分數具有不同的統計分布：

| Score / 分數 | Distribution / 分布 | Description / 說明 |
|--------------|---------------------|-------------------|
| Recency / 時效性 | Power-law / Exponential decay / 冪律/指數衰減 | Most memories have very low scores | 
| Relevance / 相關性 | Normal / Bell-shaped / 正態/鐘形 | Scores cluster around a mean |
| Importance/Happiness | Discrete / Uniform / 離散/均勻 | Integers spread across range |

**Why Min-Max is insufficient:** If we use simple Min-Max normalization, the *shape* of the distribution is preserved, causing "Relevance" to dominate.

---

## 3.3 Rank-Based Normalization / 基於排名正規化

To ensure equal weight, we use **Rank-Based (Percentile) Normalization**.

為確保相等權重，我們使用**基於排名（百分位數）正規化**。

**Algorithm / 演算法:**

For a set of candidate memories $M$ (size $N$), and for each score category:

1. **Calculate Raw Scores** - Compute raw values for all candidates
2. **Rank** - Sort and assign rank $R$ from $0$ to $N-1$
3. **Normalize** - Convert rank to a percentile:

$$
Score_{norm} = \frac{R}{N - 1}
$$

**Handling Ties / 處理平局:** Assign average rank of the group.

---

## 3.4 Final Score Calculation / 最終分數計算

$$
S_{final} = w_1 \cdot r_{c,norm} + w_2 \cdot r_{e,norm} + w_3 \cdot i_{norm} + w_4 \cdot h_{norm}
$$

By default / 預設: $w_1 = w_2 = w_3 = w_4 = 1$

---

## 3.5 Benefits / 優點

| Benefit / 優點 | Explanation / 說明 |
|----------------|-------------------|
| Distribution Agnostic / 分布無關 | Output is always flat Uniform distribution [0, 1] |
| Equal Variance / 相等變異 | Every component contributes equally |
| Robustness / 穩健性 | Outliers don't compress other scores |
