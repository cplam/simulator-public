# Backend Documentation Index / 後端文件索引

This index provides an overview of all documentation organized by function.

此索引提供按功能組織的所有文件概覽。

---

## Directory Structure / 目錄結構

```
docs/
├── README.md                 # This index / 本索引
├── agent/                    # Agent system / Agent 系統
│   ├── AgentManager.md       # Agent lifecycle & management (composition pattern) / Agent 生命週期與管理（組合模式）
│   ├── AgentTools.md         # LLM tool selection flow / LLM 工具選擇流程
│   ├── RelationshipSystem.md # Relationship tracking / 關係追蹤
│   ├── DailyReflection.md    # Memory consolidation & insights / 記憶整合與洞察
│   ├── ConversationMechanics.md # Message flow & race conditions / 訊息流與競爭條件
│   └── ConcurrentActivityChatSystem.md # Multi-layer state system / 多層狀態系統
├── api/                      # REST & WebSocket APIs
│   ├── API_CHECKER.md        # API endpoint reference / API 端點參考
│   ├── ConversationAPI.md    # Conversation system (combined) / 對話系統（整合）
│   ├── TransportComparison.md# HTTP vs WebSocket / HTTP 與 WebSocket 比較
│   └── WebSocket.md          # WebSocket protocol / WebSocket 協定
├── core/                     # Core simulation / 核心模擬
│   ├── Sandbox.md            # Main simulation container / 主模擬容器
│   ├── SandboxTimer.md       # Time management / 時間管理
│   └── TimeConversion.md     # Time/tick/movement conversion guide / 時間、tick、移動換算指南
├── memory/                   # Memory system / 記憶系統
│   └── MemorySystem.md       # Core functions, reflection, scoring (combined) / 核心函數、反思、評分（整合）
├── perception/               # Vision & interaction / 視覺與互動
│   └── VisionSystem.md       # Vision, LoS, stimulus (combined) / 視覺、視線、刺激（整合）
├── world/                    # World systems / 世界系統
│   ├── WeatherModel.md       # Weather state machine / 天氣狀態機
│   └── Facility.md           # Map facilities / 地圖設施
├── utilities/                # Utility classes / 工具類別
│   └── Utils.md              # TimeUtils, JsonUtils / 時間與 JSON 工具
├── llm/                      # LLM integration / LLM 整合
│   └── LLM.md                # LLM module documentation / LLM 模組文件
└── database/                 # Data schemas / 資料架構
    ├── data.md               # Agent data schema / Agent 資料架構
    ├── map_scheme.md         # Map configuration schema / 地圖配置架構
    ├── SandboxConfig.md      # Sandbox configuration / Sandbox 配置
    └── weatherconfig.md      # Weather system config / 天氣系統配置
```

---

## Quick Navigation / 快速導覽

### Agent System / Agent 系統

| Document / 文件 | Description / 說明 |
|-----------------|-------------------|
| [agent/AgentManager.md](agent/AgentManager.md) | Agent lifecycle management, composition-based orchestrator with specialist helpers / Agent 生命週期管理、基於組合的協調器與專門輔助器 |
| [agent/AgentTools.md](agent/AgentTools.md) | LLM tool selection flow, available tools, decision process / LLM 工具選擇流程、可用工具、決策過程 |
| [agent/RelationshipSystem.md](agent/RelationshipSystem.md) | Relationship tracking, joint activity updates, score calculation / 關係追蹤、共同活動更新、分數計算 |
| [agent/DailyReflection.md](agent/DailyReflection.md) | Memory consolidation, insight generation, STM→LTM process / 記憶整合、洞察生成、STM→LTM 過程 |
| [agent/ConversationMechanics.md](agent/ConversationMechanics.md) | Message flow, conversation grouping, race condition prevention / 訊息流、對話分組、競爭條件預防 |
| [agent/ConcurrentActivityChatSystem.md](agent/ConcurrentActivityChatSystem.md) | Multi-layer state system (activity/conversation/movement), display priority / 多層狀態系統、顯示優先級 |

### API Documentation / API 文件

| Document / 文件 | Description / 說明 |
|-----------------|-------------------|
| [api/API_CHECKER.md](api/API_CHECKER.md) | Complete REST API endpoint reference / 完整 REST API 端點參考 |
| [api/ConversationAPI.md](api/ConversationAPI.md) | Conversation lifecycle, message handling, examples / 對話生命週期、訊息處理、範例 |
| [api/WebSocket.md](api/WebSocket.md) | WebSocket protocol, event types, real-time updates / WebSocket 協定、事件類型、即時更新 |
| [api/TransportComparison.md](api/TransportComparison.md) | HTTP REST vs WebSocket comparison / HTTP REST 與 WebSocket 比較 |

### Core Simulation / 核心模擬

| Document / 文件 | Description / 說明 |
|-----------------|-------------------|
| [core/Sandbox.md](core/Sandbox.md) | Main simulation container, singleton pattern, initialization / 主模擬容器、單例模式、初始化 |
| [core/SandboxTimer.md](core/SandboxTimer.md) | Time progression, listener system, simulation speed / 時間進程、監聽器系統、模擬速度 |
| [core/TimeConversion.md](core/TimeConversion.md) | Real time, in-game time, ticks, movement pacing, frontend/backend intervals / 真實時間、遊戲時間、ticks、移動節奏、前後端間隔 |

### Memory System / 記憶系統

| Document / 文件 | Description / 說明 |
|-----------------|-------------------|
| [memory/MemorySystem.md](memory/MemorySystem.md) | Memory storage, retrieval, reflection mechanism, score calculation / 記憶儲存、檢索、反思機制、評分計算 |

### Perception System / 感知系統

| Document / 文件 | Description / 說明 |
|-----------------|-------------------|
| [perception/VisionSystem.md](perception/VisionSystem.md) | Vision circle, line of sight rules, stimulus mechanics / 視野圓、視線規則、刺激機制 |

### LLM Integration / LLM 整合

| Document / 文件 | Description / 說明 |
|-----------------|-------------------|
| [llm/LLM.md](llm/LLM.md) | LLM module configuration, prompts, response handling / LLM 模組配置、提示、回應處理 |

### World Systems / 世界系統

| Document / 文件 | Description / 說明 |
|-----------------|-------------------|
| [world/WeatherModel.md](world/WeatherModel.md) | Markov weather state machine, day/night cycles, temperature / 馬可夫天氣狀態機、日夜週期、溫度 |
| [world/Facility.md](world/Facility.md) | Map facilities, placement, agent interaction / 地圖設施、放置、agent 互動 |

### Utility Classes / 工具類別

| Document / 文件 | Description / 說明 |
|-----------------|-------------------|
| [utilities/Utils.md](utilities/Utils.md) | TimeUtils (parsing/formatting), JsonUtils (serialization) / 時間工具（解析/格式化）、JSON 工具（序列化） |

### Database Schemas / 資料庫架構

| Document / 文件 | Description / 說明 |
|-----------------|-------------------|
| [database/data.md](database/data.md) | Agent JSON schema, required fields / Agent JSON 架構、必填欄位 |
| [database/map_scheme.md](database/map_scheme.md) | Map configuration, area types, tile IDs / 地圖配置、區域類型、磁磚 ID |
| [database/SandboxConfig.md](database/SandboxConfig.md) | Sandbox initialization config / Sandbox 初始化配置 |
| [database/weatherconfig.md](database/weatherconfig.md) | Weather system parameters / 天氣系統參數 |

---

## Document Consolidation Notes / 文件整合說明

The following files have been **combined** into single documents to reduce fragmentation:

以下檔案已**整合**為單一文件以減少碎片化：

### Memory System / 記憶系統
- `memorySystem/MemorySystem.md` → [memory/MemorySystem.md](memory/MemorySystem.md)
- `memorySystem/MemorySaving.md` → [memory/MemorySystem.md](memory/MemorySystem.md)
- `memorySystem/MemoryScoreCalculation.md` → [memory/MemorySystem.md](memory/MemorySystem.md)

### Conversation API / 對話 API
- `stimulus/ConversationAPI.md` → [api/ConversationAPI.md](api/ConversationAPI.md)
- `stimulus/ConversationAPI_Implementation.md` → [api/ConversationAPI.md](api/ConversationAPI.md)
- `stimulus/ConversationAPI_Usage.md` → [api/ConversationAPI.md](api/ConversationAPI.md)

### Vision System / 視覺系統
- `stimulus/LineOfSight.md` → [perception/VisionSystem.md](perception/VisionSystem.md)
- `stimulus/StimulusAndInteractionMechanics.md` → [perception/VisionSystem.md](perception/VisionSystem.md)

---

## File Renames / 檔案重新命名

| Original / 原始 | New / 新 | Reason / 原因 |
|-----------------|----------|---------------|
| `tool-selection-flow.md` | `agent/AgentTools.md` | More descriptive name / 更具描述性的名稱 |
| `api-compasion.md` | `api/TransportComparison.md` | Fix typo, clearer name / 修正拼寫、更清晰的名稱 |

---

## Contributing / 貢獻

When adding new documentation:

新增文件時：

1. Place it in the appropriate subfolder / 放在適當的子資料夾
2. Update this README index / 更新此 README 索引
3. Use bilingual format (English / 中文) / 使用雙語格式
4. Link to related documents / 連結到相關文件
```
