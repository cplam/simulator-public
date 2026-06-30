# LLM Agent Tool Selection and Usage Flow / LLM Agent 工具選擇與使用流程

## Overview / 概述

本文檔詳細說明 LLM Agent 如何發現、選擇和使用工具(例如 `retrieve`、`speak_to_others` 等)來完成任務。系統使用 OpenAI 的 Function Calling 機制，讓 LLM 能夠根據情境自動選擇並調用適當的工具。

---

## 核心組件 (Core Components)

### 1. **AgentTools** (`backend/src/AgentTools.py`)
定義所有可用的工具及其規格。工具被組織成不同類別：

- `memory_tools`: 記憶體相關工具 (例如 `retrieve`)
- `action_tools`: 行動相關工具 (例如 `speak_to_others`)
- `navigation_tools`: 導航相關工具 (例如 `move_to_area`)

每個工具以 JSON Schema 格式定義，包含：
- `name`: 工具名稱
- `description`: 工具功能描述 (LLM 用此判斷是否使用)
- `parameters`: 工具所需參數及其說明

### 2. **LLM** (`backend/src/LLM.py`)
處理與 LLM 的交互，包括：
- 發送提示詞和工具定義給 LLM
- 接收 LLM 的回應（可能包含工具調用請求）
- 執行工具調用
- 遞迴處理多輪工具調用

### 3. **Agent** (`backend/src/agent/`)
代表一個智能體，由多個 mixin 組成（位於 `backend/src/agent/` 下）：

| Mixin / 混入 | File / 檔案 | Responsibility / 職責 |
|-------------|-----------|---------------------|
| `AgentLLMMixin` | `_llm_invoke.py` | Core invoke loop, `get_profile()`, vision system |
| `AgentPersistenceMixin` | `_persistence.py` | Save/load snapshot functionality |
| `AgentRelationshipMixin` | `_relationships.py` | Relationships, daily reflection, interview mode |
| `AgentPlanningMixin` | `_planning.py` | Todo list generation and management |
| `AgentMemoryMixin` | `_memory.py` | Store/retrieve/score memories |
| `AgentConversationMixin` | `_conversation.py` | Respond to chat, visual event decisions |
| `AgentActivityMixin` | `_activity.py` | Activity lifecycle, navigation |
| `AgentMovementMixin` | `_movement.py` | Movement state, pathfinding, vision detection |
| `AgentStateMixin` | `_state.py` | Multi-layer state machine (activity/conversation/movement) |
| `AgentTickingMixin` | `_ticking.py` | Event buffer processing, per-tick handling |

每個 mixin 擁有：
- 個人資料、記憶、目標等屬性
- `tools` 屬性：AgentTools 實例
- 各種方法觸發 LLM 交互（例如 `response_to_chat`、`invoke`、`plan_todo_list`）

---

## 工具選擇與執行流程 (Tool Selection and Execution Flow)

### 階段 1: 工具定義準備

**涉及檔案與函數:**
- **`backend/src/AgentTools.py`** - 類別屬性 `memory_tools`, `action_tools`, `navigation_tools`

**步驟:**
1. 在 `AgentTools` 類別中，工具以 JSON Schema 格式預先定義
2. 每個工具包含清晰的 `description`，這是 LLM 選擇工具的關鍵

**範例工具定義:**
```python
memory_tools = [
    { 
        "type": "function",
        "function": {
            "name": "retrieve",
            "description": "Get relevant memory about yourself",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Query to retrieve relevant memory using a list of keywords or short phrases",
                    }
                },
                "required": ["query"],
            },
        },
    }
]
```

**預期結果:** 工具定義已準備好，可傳遞給 LLM

---

### 階段 2: 觸發 LLM 請求

**涉及檔案與函數:**
- **`backend/src/Agent.py`** - `response_to_chat()`, `invoke()`, `plan_todo_list()` 等方法

**步驟:**
1. 當 Agent 需要處理某個情境（例如回應聊天），相應方法被調用
2. 方法組裝提示詞 (prompt)：包含系統提示 (system) 和用戶輸入 (user)
3. 選擇適當的工具集傳遞給 LLM

**範例 - `response_to_chat` 方法:**
```python
def response_to_chat(self, name, message: str):
    self.store_memory(f"{name} says: {message}", importance=0.5, involved_agents=[name])
    
    # 準備提示詞屬性
    attributes = self.get_profile(get_memory=False)
    attributes['sender_name'] = name
    attributes['message'] = message
    attributes['recent_memories'] = self.memory_system.retrieve_recent(4)
    
    # 組裝系統提示和用戶輸入
    user = message
    system = Agent.prompts['system'].safe_substitute(**attributes)
    
    # 選擇工具集（這裡使用 memory_tools）
    tools = AgentTools.memory_tools
    
    # 調用 LLM
    response = MODEL.system_prompting(
        user=user, 
        system=system, 
        caller=self.tools,  # 傳遞 AgentTools 實例
        tools=tools
    )
    
    # 處理回應
    if isinstance(response, dict) and 'content' in response:
        response = response['content']
    
    self.store_memory(f"I told {name}: {response}", importance=0.5, involved_agents=[name])
    return response
```

**預期結果:** LLM 請求已發送，包含情境、系統提示和可用工具

---

### 階段 3: LLM 處理與工具選擇

**涉及檔案與函數:**
- **`backend/src/LLM.py`** - `system_prompting()`, `message_prompting()`

**步驟:**
1. `system_prompting()` 組裝訊息列表（system + user）
2. 調用 OpenAI API，傳遞訊息和工具定義
3. LLM 分析情境和工具描述，決定是否需要調用工具
4. 如需調用，LLM 返回 `tool_calls` 結構

**LLM 內部邏輯:**
```python
def system_prompting(self, user: str, system: str, caller: Any = None, 
                     tools: Any = None, temperature: float = DEFAULT_TEMPERATURE):
    # 組裝訊息
    messages = [
        {"role": "system", "content": system},
        {"role": "user", "content": user}
    ]
    
    # 調用 OpenAI API
    response = self.client.chat.completions.create(
        model=self.model,
        messages=messages,
        tools=tools,  # 工具定義傳遞給 LLM
        temperature=temperature
    ).choices[0].message
    
    # 處理可能的工具調用
    response = self.handle_tool_calls(messages, response, caller, tools)
    
    # 嘗試解析 JSON
    try:
        response = JsonUtils.to_dict(response)
        return json.loads(response)
    except Exception:
        return response
```

**LLM 決策範例:**
- **情境:** 用戶問 "Do you remember what we talked about yesterday?"
- **可用工具:** `retrieve` (memory_tools)
- **LLM 判斷:** 需要檢索記憶，選擇調用 `retrieve` 工具
- **返回:** `tool_calls` 包含函數名稱 `retrieve` 和參數 `{"query": ["yesterday", "conversation"]}`

**預期結果:** LLM 返回包含工具調用請求的回應

---

### 階段 4: 工具調用執行

**涉及檔案與函數:**
- **`backend/src/LLM.py`** - `handle_tool_calls()`
- **`backend/src/AgentTools.py`** - 工具實作方法 (例如 `retrieve()`, `speak_to_others()`)

**步驟:**
1. `handle_tool_calls()` 檢測回應中的 `tool_calls`
2. 根據工具名稱，從 `caller` 對象中找到對應的方法
3. 解析 LLM 提供的參數
4. 調用實際的工具方法
5. 將工具執行結果加入對話歷史
6. 遞迴調用 LLM 以獲取最終回應

**工具調用處理邏輯:**
```python
def handle_tool_calls(self, messages: list, response: Any, caller: Any, 
                      tools: Any, depth: int = 1) -> Any:
    # 防止無限遞迴
    if depth >= MAX_TOOLCALL_DEPTH: 
        return response
    
    # 記錄日誌
    if caller and hasattr(caller, 'store_log'):
        caller.store_log(response)
    
    # 提取 tool_calls
    tool_calls = getattr(response, "tool_calls", None)
    
    if tool_calls:
        # 建立可用函數映射
        available_functions = {}
        for tool in tools:
            func = tool.get("function", {})
            if func:
                # 從 caller 對象中獲取實際方法
                available_functions[func["name"]] = eval("caller." + func["name"])
        
        # 將 LLM 的回應加入對話歷史
        messages.append(response)
        
        # 逐一執行工具調用
        for tool_call in tool_calls:
            function_name = tool_call.function.name
            function_to_call = available_functions[function_name]
            function_args = json.loads(tool_call.function.arguments)
            
            # 獲取函數簽名並準備參數
            sig = inspect.signature(function_to_call)
            call_args = {
                k: function_args.get(k, v.default)
                for k, v in sig.parameters.items()
                if k in function_args or v.default is not inspect.Parameter.empty
            }
            
            # 執行工具
            function_response = function_to_call(**call_args)
            if function_response is None:
                return response
            function_response = str(function_response)
            
            # 將工具結果加入對話
            tool_message = {
                "role": "tool",
                "tool_call_id": tool_call.id,
                "name": function_name,
                "content": function_response,
            }
            messages.append(tool_message)
        
        # 遞迴調用 LLM 以獲取最終回應
        return self.message_prompting(
            messages, 
            caller=caller, 
            tools=tools, 
            temperature=DEFAULT_TEMPERATURE, 
            depth=depth+1
        )
    else:
        return response
```

**實際工具實作 - `retrieve` 範例:**
```python
# 在 AgentTools 類別中
def retrieve(self, query: list[str]) -> str:
    return self.agent.retrieve(query=query)

# 在 Agent 類別中
def retrieve(self, k: int = 4, q: int = 4, query: Optional[List[str]] = None):
    """
    Return list of dicts with timestamp, details & score.
    """
    memories = self.memory_system.retrieve_scorebased(k, query) if self.memory_system else []
    return memories
```

**預期結果:** 工具被執行，結果返回並加入對話歷史

---

### 階段 5: 最終回應生成

**涉及檔案與函數:**
- **`backend/src/LLM.py`** - `message_prompting()` (遞迴調用)

**步驟:**
1. 對話歷史現在包含：系統提示、用戶輸入、工具調用請求、工具執行結果
2. LLM 重新處理整個對話，結合工具結果生成最終回應
3. 回應返回給調用方法

**對話歷史範例:**
```json
[
    {"role": "system", "content": "Act as a friendly human..."},
    {"role": "user", "content": "Do you remember what we talked about yesterday?"},
    {
        "role": "assistant", 
        "tool_calls": [
            {
                "id": "call_123",
                "function": {
                    "name": "retrieve",
                    "arguments": "{\"query\": [\"yesterday\", \"conversation\"]}"
                }
            }
        ]
    },
    {
        "role": "tool",
        "tool_call_id": "call_123",
        "name": "retrieve",
        "content": "[{\"timestamp\": \"2025-11-27 15:30\", \"details\": \"Discussed project deadline\", \"score\": 0.92}]"
    }
]
```

**LLM 最終回應範例:**
```json
{
    "content": "Yes! We talked about the project deadline yesterday at 3:30pm. We discussed how to meet the upcoming deadline."
}
```

**預期結果:** 完整、基於工具結果的最終回應

---

## 完整範例：對話場景 (Complete Example: Chat Scenario)

### 場景設定
- **Agent 名稱:** Alice
- **對方:** Bob
- **訊息:** Bob 說："Do you remember our plan for the school event?"

### 執行流程

#### 步驟 1: 觸發 `response_to_chat`
```python
# backend/src/routes/agent.py 或 AgentManager 中調用
alice.response_to_chat("Bob", "Do you remember our plan for the school event?")
```

#### 步驟 2: 組裝提示詞和工具
```python
# Agent.response_to_chat() 內部
self.store_memory("Bob says: Do you remember our plan for the school event?", ...)

attributes = {
    "name": "Alice",
    "age": 22,
    "personality": "friendly, organized",
    "recent_memories": ["Attended meeting yesterday", "Bought groceries", ...],
    # ... 其他屬性
}

system = "Act as a friendly, organized human... Name: Alice, Age: 22, ..."
user = "Do you remember our plan for the school event?"
tools = AgentTools.memory_tools  # 包含 retrieve 工具
```

#### 步驟 3: LLM 第一次調用
```python
# LLM.system_prompting() 內部
messages = [
    {"role": "system", "content": system},
    {"role": "user", "content": user}
]

# OpenAI API 調用
response = openai_client.chat.completions.create(
    model="gpt-5.1",
    messages=messages,
    tools=[
        {
            "type": "function",
            "function": {
                "name": "retrieve",
                "description": "Get relevant memory about yourself",
                ...
            }
        }
    ]
)
```

**LLM 判斷:** 需要檢索關於 "school event" 的記憶

**LLM 回應:**
```python
response = {
    "role": "assistant",
    "tool_calls": [
        {
            "id": "call_abc123",
            "type": "function",
            "function": {
                "name": "retrieve",
                "arguments": "{\"query\": [\"school event\", \"plan\", \"Bob\"]}"
            }
        }
    ]
}
```

#### 步驟 4: 執行工具
```python
# LLM.handle_tool_calls() 內部
function_name = "retrieve"
function_to_call = caller.retrieve  # AgentTools.retrieve
function_args = {"query": ["school event", "plan", "Bob"]}

# 調用工具
function_response = caller.retrieve(query=["school event", "plan", "Bob"])
# 返回: [
#   {
#     "timestamp": "2025-11-25 14:00",
#     "details": "Bob and I planned the school event: book venue, arrange catering",
#     "score": 0.95
#   }
# ]

# 加入對話歷史
messages.append({
    "role": "tool",
    "tool_call_id": "call_abc123",
    "name": "retrieve",
    "content": str(function_response)
})
```

#### 步驟 5: LLM 第二次調用（遞迴）
```python
# LLM.message_prompting() 遞迴調用
response = openai_client.chat.completions.create(
    model="gpt-5.1",
    messages=[
        {"role": "system", "content": system},
        {"role": "user", "content": user},
        {"role": "assistant", "tool_calls": [...]},
        {"role": "tool", "name": "retrieve", "content": "[{...}]"}
    ],
    tools=[...]
)
```

**LLM 最終回應:**
```python
response = {
    "role": "assistant",
    "content": "Yes, I remember! We planned to book a venue and arrange catering for the school event. We discussed this on November 25th at 2pm."
}
```

#### 步驟 6: 返回結果
```python
# Agent.response_to_chat() 內部
response = "Yes, I remember! We planned to book a venue..."
self.store_memory(f"I told Bob: {response}", ...)
return response
```

---

## 工具類別與使用場景 (Tool Categories and Use Cases)

### 1. Memory Tools (`memory_tools`)
**用於:** 檢索 Agent 的記憶

**工具:**
- `retrieve(query: List[str])`: 基於關鍵字檢索相關記憶

**使用場景:**
- `response_to_chat()`: 回應聊天時需要回憶過去
- `plan_todo_list()`: 規劃待辦事項時參考歷史
- `invoke()`: 處理事件時需要相關背景

**範例:**
```python
# LLM 自動選擇調用
retrieve(query=["yesterday", "meeting", "project"])
# 返回相關記憶片段
```

### 2. Action Tools (`action_tools`)
**用於:** 執行實際行動

**工具:**
- `speak_to_others(others: str, message: str)`: 與其他 Agent 對話

**使用場景:**
- `invoke()`: Agent 決定主動與他人對話

**範例:**
```python
# LLM 決定需要與 Bob 對話
speak_to_others(others="Bob", message="Hey Bob, let's discuss the project!")
# 執行: 記錄行動狀態、儲存記憶、觸發對方 Agent 的 invoke
```

### 3. Navigation Tools (`navigation_tools`)
**用於:** 在地圖上移動

**工具:**
- `get_map_info()`: 獲取城市地圖信息
- `get_area_info(area_id: int)`: 獲取特定區域詳情
- `move_to_area(area_id: int)`: 移動到特定區域

**使用場景:**
- Agent 需要前往某地時

**範例:**
```python
# 1. LLM 先獲取地圖信息
get_map_info()
# 2. 獲取特定區域詳情
get_area_info(area_id=5)
# 3. 決定移動
move_to_area(area_id=5)
```

---

## 關鍵設計特點 (Key Design Features)

### 1. **工具描述驅動選擇**
LLM 僅根據工具的 `description` 和當前情境來決定是否調用工具。清晰、準確的描述至關重要。

### 2. **遞迴處理多輪調用**
`handle_tool_calls()` 使用遞迴和 `depth` 參數，允許 LLM 多次調用工具直到獲得足夠信息。最大深度為 `MAX_TOOLCALL_DEPTH = 5`。

### 3. **工具組合靈活性**
不同方法可傳遞不同的工具組合：
- `plan_todo_list()`: 只傳遞 `memory_tools`
- `invoke()`: 傳遞 `memory_tools + action_tools`

這確保 LLM 在不同情境下只能訪問相關工具。

### 4. **對話歷史累積**
每次工具調用的請求和結果都加入 `messages` 列表，LLM 能看到完整的對話流程，從而生成連貫的回應。

### 5. **錯誤處理**
- 工具返回 `None` 時，直接返回當前回應
- 達到最大遞迴深度時，停止工具調用
- JSON 解析失敗時，返回原始字串

---

## 總結 (Summary)

**工具選擇流程:**
1. **定義階段:** 在 `AgentTools.py` 中以 JSON Schema 定義工具
2. **觸發階段:** Agent 方法選擇並傳遞工具給 LLM
3. **選擇階段:** LLM 根據描述和情境決定調用哪些工具
4. **執行階段:** `handle_tool_calls()` 解析並執行工具調用
5. **生成階段:** LLM 結合工具結果生成最終回應

**核心原則:**
- **自動化:** LLM 自主決定工具使用，無需明確指令
- **情境感知:** 系統提示和工具描述引導 LLM 做出合適選擇
- **遞迴處理:** 支援多輪工具調用以獲取完整信息
- **模組化:** 工具定義、LLM 交互、實際執行分離，易於擴展

這種設計讓 Agent 能夠智能地利用工具完成複雜任務，同時保持代碼結構清晰和可維護性。
