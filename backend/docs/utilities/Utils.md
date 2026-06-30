# Utility Classes / 工具類別

This document covers the utility classes in `Utils.py`: `TimeUtils` and `JsonUtils`.

本文件涵蓋 `Utils.py` 中的工具類別：`TimeUtils` 和 `JsonUtils`。

---

## Table of Contents / 目錄

1. [TimeUtils](#1-timeutils)
2. [JsonUtils](#2-jsonutils)

---

# 1. TimeUtils

Static methods for parsing and formatting datetime strings.

用於解析和格式化日期時間字串的靜態方法。

## 1.1 Methods / 方法

### `parse_human_time(s: str) -> Optional[datetime]`

Parse a human-readable time string into a datetime object.

將人類可讀的時間字串解析為 datetime 物件。

| Input Format / 輸入格式 | Example / 範例 |
|-------------------------|----------------|
| `YYYY-MM-DD HH:MM` | "2025-10-10 16:00" |

```python
from backend.src.Utils import TimeUtils

dt = TimeUtils.parse_human_time("2025-10-10 16:00")
# Returns: datetime(2025, 10, 10, 16, 0)

dt = TimeUtils.parse_human_time(None)
# Returns: None

dt = TimeUtils.parse_human_time("invalid")
# Returns: None
```

### `format_short_time(dt: datetime) -> str`

Format a datetime object as a short string.

將 datetime 物件格式化為簡短字串。

| Output Format / 輸出格式 | Example / 範例 |
|--------------------------|----------------|
| `MM-DD HH:MM` | "10-10 16:00" |

```python
from datetime import datetime
from backend.src.Utils import TimeUtils

s = TimeUtils.format_short_time(datetime(2025, 10, 10, 16, 0))
# Returns: "10-10 16:00"
```

### `format_human_time(dt: datetime) -> str`

Format a datetime object as a human-readable string with weekday name.

將 datetime 物件格式化為包含星期名稱的人類可讀字串。

| Output Format / 輸出格式 | Example / 範例 |
|--------------------------|----------------|
| `MM-DD HH:MM (Weekday)` | "10-10 16:00 (Friday)" |

```python
from datetime import datetime
from backend.src.Utils import TimeUtils

s = TimeUtils.format_human_time(datetime(2025, 10, 10, 16, 0))
# Returns: "10-10 16:00 (Friday)"
```

### `get_current_time() -> str`

Get current system time as formatted string.

取得當前系統時間的格式化字串。

```python
now = TimeUtils.get_current_time()
# Returns: "01-15 14:30" (current time)
```

### `strptime(s: str) -> Optional[datetime]`

Parse time string with fallback formats.

使用後備格式解析時間字串。

| Tries Format / 嘗試格式 | Example / 範例 |
|-------------------------|----------------|
| `YYYY-MM-DD HH:MM:SS` | "2025-10-10 16:00:00" |
| `HH:MM` (fallback) | "16:00" |

```python
dt = TimeUtils.strptime("2025-10-10 16:00:00")
# Returns: datetime(2025, 10, 10, 16, 0, 0)

dt = TimeUtils.strptime("16:00")
# Returns: datetime(1900, 1, 1, 16, 0) - date defaults to 1900-01-01
```

---

# 2. JsonUtils

Static methods for JSON serialization and extraction.

用於 JSON 序列化和擷取的靜態方法。

## 2.1 Methods / 方法

### `to_dict(obj: Any) -> Any`

Recursively convert Python objects to JSON-serializable dictionaries.

遞迴將 Python 物件轉換為 JSON 可序列化的字典。

**Conversion Rules / 轉換規則:**

| Input Type / 輸入型別 | Output / 輸出 |
|-----------------------|---------------|
| `None`, `str`, `int`, `float`, `bool` | Unchanged / 不變 |
| `dict` | Recursively convert values / 遞迴轉換值 |
| `list`, `tuple`, `set` | Convert to list, recurse elements / 轉換為列表，遞迴元素 |
| Objects with `isoformat()` | ISO format string / ISO 格式字串 |
| Objects with `__dict__` | Convert attributes to dict / 將屬性轉換為字典 |
| Unknown types | `str(obj)` fallback / 後備 |

```python
from backend.src.Utils import JsonUtils
from datetime import datetime

# Convert datetime / 轉換 datetime
result = JsonUtils.to_dict(datetime(2025, 1, 15, 14, 30))
# Returns: "2025-01-15T14:30:00"

# Convert custom object / 轉換自訂物件
class Person:
    def __init__(self):
        self.name = "Alice"
        self.age = 25

result = JsonUtils.to_dict(Person())
# Returns: {"name": "Alice", "age": 25}

# Convert nested structures / 轉換巢狀結構
result = JsonUtils.to_dict({
    "users": [Person(), Person()],
    "timestamp": datetime.now()
})
# Returns: {"users": [{"name": "Alice", ...}, ...], "timestamp": "2025-..."}
```

### `extract_json(text: str) -> Any`

Extract JSON from a text string, handling markdown code blocks.

從文字字串擷取 JSON，處理 markdown 程式碼區塊。

**Extraction Logic / 擷取邏輯:**

| Input Format / 輸入格式 | Handling / 處理 |
|-------------------------|-----------------|
| Plain JSON | Parse directly / 直接解析 |
| ` ```json ... ``` ` | Extract content between markers / 擷取標記之間的內容 |
| ` ``` ... ``` ` | Extract content between markers / 擷取標記之間的內容 |
| Invalid JSON | Returns `None` / 返回 `None` |

```python
from backend.src.Utils import JsonUtils

# Plain JSON / 純 JSON
result = JsonUtils.extract_json('{"name": "Alice"}')
# Returns: {"name": "Alice"}

# Markdown code block / Markdown 程式碼區塊
text = '''
Here is the response:
```json
{"importance": 7, "happiness": 5}
```
'''
result = JsonUtils.extract_json(text)
# Returns: {"importance": 7, "happiness": 5}

# Invalid JSON / 無效 JSON
result = JsonUtils.extract_json("not valid json")
# Returns: None
```

**Use Cases / 使用案例:**

| Use Case / 使用案例 | Description / 說明 |
|---------------------|-------------------|
| LLM response parsing / LLM 回應解析 | Extract JSON from AI model responses / 從 AI 模型回應擷取 JSON |
| Memory reflection / 記憶反思 | Parse reflection scores from LLM output / 從 LLM 輸出解析反思分數 |
| Tool selection / 工具選擇 | Parse tool calls from agent decisions / 從 agent 決策解析工具呼叫 |

---

# 3. Common Usage Patterns / 常見使用模式

## 3.1 In Memory System / 在記憶系統中

```python
from backend.src.Utils import JsonUtils

# Parse LLM reflection response / 解析 LLM 反思回應
llm_response = '''
```json
{
    "reflection": "I enjoyed the conversation",
    "importance": 7,
    "happiness": 8
}
```
'''

parsed = JsonUtils.extract_json(llm_response)
if parsed:
    memory.store_memory({
        "details": parsed["reflection"],
        "importance": parsed["importance"],
        "happiness": parsed["happiness"]
    })
```

## 3.2 In Sandbox Timer / 在 Sandbox 計時器中

```python
from backend.src.Utils import TimeUtils

# Parse config time / 解析配置時間
starting_time = TimeUtils.parse_human_time(config.get("starting_time"))
if starting_time is None:
    starting_time = datetime.now()

# Format for API response / 格式化 API 回應
return {
    "current_time": TimeUtils.format_short_time(sandbox.current_time)
}
```

## 3.3 In API Serialization / 在 API 序列化中

```python
from backend.src.Utils import JsonUtils

# Serialize agent for API / 序列化 agent 供 API 使用
def get_agent_json(agent):
    return JsonUtils.to_dict({
        "name": agent.name,
        "position": agent.current_position,
        "memory": agent.memory_stream,
        "last_action_time": agent.last_action_time
    })
```

---

# 4. Related Documentation / 相關文件

- [../memory/MemorySystem.md](../memory/MemorySystem.md) - Uses JsonUtils for LLM parsing / 使用 JsonUtils 解析 LLM
- [../core/SandboxTimer.md](../core/SandboxTimer.md) - Uses TimeUtils for time formatting / 使用 TimeUtils 格式化時間
- [../agent/AgentTools.md](../agent/AgentTools.md) - Uses JsonUtils for tool responses / 使用 JsonUtils 處理工具回應
