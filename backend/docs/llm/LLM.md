# LLM Module Documentation / LLM 模組文件

This document describes the LLM (Large Language Model) module that handles AI interactions in the simulation.

本文件說明模擬系統中處理 AI 互動的 LLM（大型語言模型）模組。

---

## Overview / 概覽

The `LLM.py` module provides:
- OpenAI API integration with custom base URL
- Sentence embeddings for semantic search
- Tool/function calling support
- Rate limit handling with exponential backoff

`LLM.py` 模組提供：
- 自訂基礎 URL 的 OpenAI API 整合
- 語義搜尋用的句子嵌入
- 工具/函數呼叫支援
- 具有指數退避的速率限制處理

---

## Classes / 類別

### Tokenizer

Singleton class for sentence embeddings using SentenceTransformer.

使用 SentenceTransformer 進行句子嵌入的單例類別。

```python
tokenizer = Tokenizer()
embeddings = tokenizer.encode(["Hello world", "How are you"])
```

| Method / 方法 | Description / 說明 |
|---------------|-------------------|
| `encode(texts, normalize=True, numpy=True)` | Encode texts to embeddings / 將文字編碼為嵌入向量 |

**Features / 特點:**
- Uses `all-MiniLM-L6-v2` model (lightweight, fast) / 使用輕量快速的模型
- Falls back to hash-based embeddings if model unavailable / 模型不可用時回退到基於雜湊的嵌入
- Supports environment variable `SIM_DISABLE_EMBEDDINGS=1` to disable / 支援環境變數禁用

---

### LLM

Base class for language model interactions.

語言模型互動的基礎類別。

```python
from backend.src.LLM import LLM

model = LLM('DeepSeek-V3')
response = model.single_prompting(user="What is 2+2?")
```

| Method / 方法 | Description / 說明 |
|---------------|-------------------|
| `single_prompting(user, caller, tools, temperature)` | Simple prompt without system message / 不帶系統訊息的簡單提示 |
| `system_prompting(user, system, caller, tools, temperature, force_toolcall_message)` | Prompt with system message and tool support / 帶系統訊息和工具支援的提示 |
| `history_prompting(user, caller, system, history, tools, temperature, force_toolcall_message, stop_force_check)` | Prompt with conversation history / 帶對話歷史的提示 |
| `message_prompting(messages, caller, tools, temperature, depth, force_toolcall_message, stop_force_check)` | Direct message list prompt (used by recursive tool calls) / 直接訊息列表提示（用於遞迴工具呼叫） |

---

### Model Configuration / 模型配置

The default model is configured in `backend/src/agent/_constants.py`:

預設模型在 `backend/src/agent/_constants.py` 中配置：

```python
MODEL = LLM('DeepSeek-V3')
```

---

## Configuration / 配置

| Constant / 常數 | Value / 值 | Description / 說明 |
|-----------------|-----------|-------------------|
| `BASE_URL` | `https://aihubmix.com/v1` | API endpoint / API 端點 |
| `DEFAULT_TEMPERATURE` | 0.6 | Response randomness / 回應隨機性 |
| `MAX_TOOLCALL_DEPTH` | 8 | Max recursive tool calls / 最大遞迴工具呼叫次數 |
| `_API_SEMAPHORE` | 2 | Max concurrent API calls / 最大並行 API 呼叫數 |

---

## Rate Limit Handling / 速率限制處理

The module implements automatic retry with exponential backoff for API rate limits.

模組實作了具有指數退避的自動重試來處理 API 速率限制。

### Configuration / 配置

| Parameter / 參數 | Value / 值 | Description / 說明 |
|------------------|-----------|-------------------|
| `max_retries` | 3 | Maximum retry attempts / 最大重試次數 |
| `base_delay` | 1.0s | Initial delay / 初始延遲 |
| Backoff / 退避 | Exponential / 指數 | 1s → 2s → 4s |

### Handled Errors / 處理的錯誤

- `RateLimitError`: API rate limit exceeded (HTTP 429) / API 速率限制超出
- `APIError`: General transient API errors / 一般暫時性 API 錯誤

### Implementation / 實作

```python
def _call_with_retry(func, max_retries=3, base_delay=1.0):
    for attempt in range(max_retries):
        try:
            return func()
        except (RateLimitError, APIError) as e:
            if attempt == max_retries - 1:
                raise  # Re-raise on final attempt / 最後一次嘗試時重新拋出
            delay = base_delay * (2 ** attempt)  # Exponential backoff / 指數退避
            print(f"[LLM] Rate limit hit, retrying in {delay}s...")
            time.sleep(delay)
```

---

## Tool Calling / 工具呼叫

The LLM supports OpenAI-style function calling for agent actions.

LLM 支援 OpenAI 風格的函數呼叫以供 Agent 行動使用。

### Flow / 流程

```
1. Agent prepares prompt with tools / Agent 準備帶工具的提示
       ↓
2. LLM.system_prompting() sends to API / 發送到 API
       ↓
3. API returns tool_calls (if any) / API 返回工具呼叫（如有）
       ↓
4. LLM executes tool via caller.tools / 透過 caller.tools 執行工具
       ↓
5. Result appended to messages / 結果附加到訊息
       ↓
6. Recursive call if more tools needed / 如需更多工具則遞迴呼叫
       ↓
7. Final response returned / 返回最終回應
```

### Example / 範例

```python
tools = AgentTools.memory_tools + AgentTools.action_tools

response = model.system_prompting(
    user="What should I do next?",
    system="You are an agent in a simulation...",
    caller=agent,
    tools=tools
)
```

---

## Environment Variables / 環境變數

| Variable / 變數 | Default / 預設 | Description / 說明 |
|-----------------|---------------|-------------------|
| `SIM_DISABLE_EMBEDDINGS` | `0` | Set to `1` to disable embeddings / 設為 `1` 禁用嵌入 |
| `TRANSFORMERS_NO_TF` | `1` | Disable TensorFlow in transformers / 在 transformers 中禁用 TensorFlow |
| `USE_TF` | `0` | Disable TensorFlow globally / 全域禁用 TensorFlow |

---

## Related Documentation / 相關文件

- [tool-selection-flow.md](../tool-selection-flow.md) - Detailed tool selection process / 詳細工具選擇流程
- [RelationshipSystem.md](../RelationshipSystem.md) - LLM usage in relationships / LLM 在關係中的使用
- [MemorySystem.md](../memorySystem/MemorySystem.md) - Memory embeddings / 記憶嵌入
