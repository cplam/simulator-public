# Interview Feature Documentation / 訪談功能詳細說明

This document details how `InterviewTab.tsx` implements the agent interview chat feature.

本文件詳細說明 `InterviewTab.tsx` 元件如何實現 Agent 訪談對話功能。

---

## Table of Contents / 目錄

1. [Overview / 概覽](#overview--概覽)
2. [Architecture Design / 架構設計](#architecture-design--架構設計)
3. [Message Cache Mechanism / 消息緩存機制](#message-cache-mechanism--消息緩存機制)
4. [Agent Switch Flow / Agent 切換流程](#agent-switch-flow--agent-切換流程)
5. [API Integration / API 集成](#api-integration--api-集成)
6. [UI Components / UI 組件](#ui-components--ui-組件)
7. [State Management / 狀態管理](#state-management--狀態管理)
8. [Debugging Guide / 調試指南](#debugging-guide--調試指南)

---

## Overview / 概覽

InterviewTab is a tab within AgentInfoWindow that allows users to have natural language conversations with agents. The implementation supports:

InterviewTab 是 AgentInfoWindow 中的一個分頁，允許用戶與 Agent 進行自然語言對話。該實現支援：

- ✅ Independent conversation records per agent / 多 Agent 獨立對話記錄
- ✅ Global message cache to prevent data loss / 全域消息緩存，避免數據丟失
- ✅ Auto save/load conversations when switching agents / 切換 Agent 時自動保存/加載對話
- ✅ Support for simulated and real LLM backends / 模擬和真實 LLM 後端支援
- ✅ Real-time error handling with visual feedback / 實時錯誤處理與視覺反饋

---

## Architecture Design / 架構設計

### Core Concept / 核心概念

```
┌─────────────────────────────────────────────┐
│   Global Message Cache / 全域消息緩存 (messageCache)  │
│    Map<agentId, Message[]>                  │
├─────────────────────────────────────────────┤
│  Agent 1: [msg1, msg2, ...]                │
│  Agent 2: [msg3, msg4, ...]                │
│  Agent 5: [msg5, msg6, ...]                │
└─────────────────────────────────────────────┘
         ▲                    ▲
         │ Read/讀          Write/寫 │
         │                    │
    ┌────┴────────────────────┴───┐
    │    InterviewTab State        │
    ├─────────────────────────────┤
    │ messages (current agent/當前 Agent) │
    │ inputText (input content/輸入框內容) │
    │ isLoading (sending state/發送中狀態) │
    └─────────────────────────────┘
```

### Global Cache vs Local State / 全域緩存 vs 本地狀態

| Level / 層級 | Purpose / 用途 | Lifecycle / 生命週期 |
|------|------|--------|
| Global Map (`messageCache`) | Cross-agent persistent conversations / 跨 Agent 持久化對話 | Component mount to unmount / 組件掛載到卸載 |
| Local State (`messages`) | Current agent runtime state / 當前 Agent 的運行狀態 | Reset on agent switch / Agent 切換時重置 |
| Ref (`previousAgentIdRef`) | Track previous agent ID / 追蹤上次 Agent ID | Across render cycles / 跨渲染週期 |
| Ref (`currentAgentIdRef`) | Track current agent ID / 追蹤當前 Agent ID | Across render cycles / 跨渲染週期 |

---

## Message Cache Mechanism / 消息緩存機制

### Data Structure / 數據結構

```typescript
interface Message {
  id: string;           // Unique ID / 唯一標識 (user-{timestamp}, agent-{timestamp}, error-{timestamp})
  sender: "user" | "agent";  // Message source / 消息來源
  text: string;         // Message content / 消息內容
  timestamp: string;    // Formatted timestamp / 格式化時間戳 (HH:MM)
}
```

### Cache Operations / 緩存操作

#### 1. Initialization (Component Mount) / 初始化（組件掛載）

```typescript
const [messages, setMessages] = useState<Message[]>(() => {
  const cached = messageCache.get(agent.id) || [];
  log(`Initializing messages for agent ${agent.id}`, { count: cached.length });
  return [...cached]; // 創建新陣列，避免引用問題
});
```

**關鍵點**：
- 使用初始化函數確保只執行一次
- 創建新陣列副本，避免直接修改全域緩存

#### 2. 保存消息到緩存

```typescript
useEffect(() => {
  log(`Saving ${messages.length} messages to cache for agent ${currentAgentIdRef.current}`);
  messageCache.set(currentAgentIdRef.current, messages);
}, [messages]);
```

**關鍵點**：
- 依賴 `messages` 變化觸發
- 使用 `currentAgentIdRef` 而非 `agent.id`
- 確保保存的是對應 Agent 的消息

#### 3. Agent 切換時的保存-加載

```typescript
useEffect(() => {
  if (previousAgentIdRef.current !== agent.id) {
    // 步驟 1: 保存舊 Agent 的消息
    messageCache.set(previousAgentIdRef.current, messages);
    
    // 步驟 2: 加載新 Agent 的消息
    const cachedMessages = messageCache.get(agent.id) || [];
    setMessages([...cachedMessages]);
    
    // 步驟 3: 重置 UI 狀態
    setInputText("");
    setIsLoading(false);
    
    // 步驟 4: 更新 Ref
    previousAgentIdRef.current = agent.id;
    currentAgentIdRef.current = agent.id;
    
    // 步驟 5: 自動滾動
    setTimeout(() => scrollToBottom(), 0);
  }
}, [agent.id]);
```

**執行順序很關鍵**：
1. ✅ 先保存舊 Agent
2. ✅ 再加載新 Agent
3. ✅ 重置所有狀態
4. ✅ 更新 Ref
5. ✅ 最後滾動

---

## Agent 切換流程

### 完整流程圖

```
用戶點擊 "Next Agent" 按鈕
    │
    ▼
AgentInfoWindow 調用 onNextAgent()
    │
    ▼ (修改 agent prop)
InterviewTab 接收新的 agent 對象
    │
    ▼
useEffect([agent.id]) 觸發
    │
    ├─► 檢查：previousAgentIdRef !== agent.id？
    │
    ├─ 是 →
    │   │
    │   ├─► messageCache.set(舊AgentId, 當前messages)
    │   │   (保存舊 Agent 的對話)
    │   │
    │   ├─► const cached = messageCache.get(新AgentId)
    │   │   (查詢新 Agent 是否有緩存對話)
    │   │
    │   ├─► setMessages([...cached])
    │   │   (加載新 Agent 的對話)
    │   │
    │   ├─► setInputText("")
    │   │   (清空輸入框)
    │   │
    │   ├─► setIsLoading(false)
    │   │   (重置加載狀態)
    │   │
    │   ├─► Refs 更新
    │   │   (previousAgentIdRef、currentAgentIdRef)
    │   │
    │   └─► scrollToBottom()
    │       (自動滾動到底部)
    │
    └─ 否 → 不做任何操作
    
    ▼
UI 重新渲染
    ├─► 消息列表更新
    ├─► 輸入框清空
    ├─► 加載指示器隱藏
    └─► 視圖自動滾動到底部
```

### 常見問題排除

❌ **問題：切換 Agent 後看到舊 Agent 的對話**

**原因：**
- 保存舊消息的邏輯在加載新消息之後執行
- 或者使用了錯誤的 Ref 變量

**解決：**
```typescript
// ❌ 錯誤：依賴 agent.id
useEffect(() => {
  messageCache.set(agent.id, messages);  // 會用新 agent.id 覆蓋舊數據！
}, [messages, agent.id]);

// ✅ 正確：依賴 currentAgentIdRef
useEffect(() => {
  messageCache.set(currentAgentIdRef.current, messages);
}, [messages]);
```

---

## API 集成

### 端點說明

#### 訪談端點（生產環境）

```
POST /api/agent/{agentId}/interview

Request:
{
  "message": "Hello, how are you?"
}

Response (200 OK):
{
  "data": {
    "response": "I'm doing well, thank you for asking!"
  }
}

Error Cases:
- 404: Agent 不存在
- 500: 服務器錯誤
- 502/503: 後端服務不可用
```

#### 模擬端點（測試環境）

```
POST /api/agent/{agentId}/interview-mock

用途：不調用真實 LLM 的快速測試
使用場景：開發、演示、不消耗 API 額度
```

### 啟用模擬模式

```typescript
// InterviewTab.tsx 頂部
const USE_MOCK_API = true;  // 改為 true

const endpointPath = USE_MOCK_API ? 'interview-mock' : 'interview';
const url = `${API_BASE}/agent/${agent.id}/${endpointPath}`;
```

### 錯誤處理流程

```typescript
const handleSendMessage = async () => {
  try {
    const response = await fetch(url, {...});
    
    if (!response.ok) {
      // HTTP 錯誤（4xx, 5xx）
      throw new Error(`HTTP error! status: ${response.status}`);
    }
    
    const data = await response.json();
    const agentResponse = data.data?.response || "Sorry...";
    
    // 成功，添加 Agent 回應
    setMessages(prev => [...prev, agentMessage]);
    
  } catch (error) {
    // 網絡錯誤、JSON 解析錯誤、超時等
    const errorMsg = error instanceof Error ? error.message : String(error);
    
    // 添加錯誤消息到對話
    setMessages(prev => [...prev, errorMessage]);
  }
};
```

### 超時配置

當前實現**沒有明確的超時控制**。建議添加：

```typescript
const FETCH_TIMEOUT = 30000; // 30 秒

const controller = new AbortController();
const timeoutId = setTimeout(() => controller.abort(), FETCH_TIMEOUT);

try {
  const response = await fetch(url, {
    ...options,
    signal: controller.signal
  });
} finally {
  clearTimeout(timeoutId);
}
```

---

## UI 組件

### 佈局結構

```
┌─────────────────────────────────────────┐
│        聊天頭部 (Chat Header)           │  12px padding
├─────────────────────────────────────────┤
│  [Agent Avatar] Agent Name              │  背景色: #252526
│                 Agent Identity          │
├─────────────────────────────────────────┤
│                                         │
│   消息列表容器 (Messages Container)     │  flex: 1
│   ┌─────────────────────────────────┐  │  overflow-y: auto
│   │ Agent: Hello there!             │  │
│   │                        12:34     │  │
│   │                                 │  │
│   │                    User: Hi!    │  │
│   │                          12:35   │  │
│   │                                 │  │
│   │ Agent: Typing...                │  │
│   └─────────────────────────────────┘  │
│                                         │
├─────────────────────────────────────────┤
│        輸入區域 (Input Area)            │  padding: 10px
│   ┌─────────────────────────────────┐  │
│   │ Type a message...    [Send]     │  │
│   └─────────────────────────────────┘  │
└─────────────────────────────────────────┘
```

### 消息卡片樣式

**Agent 消息**（左側）：
- 背景色：#2d2d30（深灰）
- 文字色：#cccccc（淺灰）
- 最大寬度：65%
- 時間戳：右對齐，11px 字號

**User 消息**（右側）：
- 背景色：#0e639c（VS Code 藍）
- 文字色：#cccccc
- 最大寬度：65%
- 時間戳：右對齐，11px 字號

**Typing 指示**：
- 動畫文字 "Typing..."
- 位於左側
- 對應 `isLoading` 狀態

---

## 狀態管理

### 狀態圖

```
                    ┌─────────┐
                    │  初始化 │
                    └────┬────┘
                         │
                    ▼
        ┌──────────────────────────┐
        │  readyToSend = true       │
        │  (inputText.trim() &&     │
        │   !isLoading)             │
        └──┬──────────────────┬─────┘
           │ 用戶輸入         │ Agent 切換
           ▼                  ▼
    ┌─────────────────┐  ┌──────────────┐
    │ readyToSend:yes │  │ readyToSend  │
    │ (啟用 Send)     │  │ = false      │
    └────────┬────────┘  │ (禁用 Send)  │
             │           │ 清空 Input   │
             │ 點擊 Send  │ setLoading:f │
             ▼           └──────────────┘
        ┌─────────────────┐
        │ isLoading:true  │ ◄─────────────────────┐
        │ (顯示 Typing)   │                       │
        │ (禁用 Input)    │                       │
        └────────┬────────┘                       │
                 │                                │
                 │ 等待 API 回應                  │
                 ▼                                │
        ┌─────────────────┐                       │
        │ API 返回        │                       │
        │ (成功 or 失敗)  │                       │
        └────────┬────────┘                       │
                 │                                │
        ┌────────┴────────┐                       │
        ▼                 ▼                       │
    (成功)            (失敗)                      │
    添加 Agent        添加 Error               │
    消息              消息                       │
        │                 │                      │
        └────────┬────────┘                      │
                 │                               │
                 ▼                               │
        ┌─────────────────┐                      │
        │ isLoading:false │ ─────────────────────┘
        │ (隱藏 Typing)   │
        │ (啟用 Input)    │
        └─────────────────┘
```

### 關鍵狀態變量

```typescript
const [messages, setMessages] = useState<Message[]>();  // 當前 Agent 的對話
const [inputText, setInputText] = useState("");         // 輸入框內容
const [isLoading, setIsLoading] = useState(false);      // 發送中狀態
const previousAgentIdRef = useRef<number>();          // 上次 Agent ID
const currentAgentIdRef = useRef<number>();           // 當前 Agent ID
```

---

## 調試指南

### 啟用調試日誌

在 `InterviewTab.tsx` 頂部：

```typescript
const DEBUG = true;  // 改為 true

const log = (msg: string, data?: any) => {
  if (DEBUG) {
    console.log(`[InterviewTab] ${msg}`, data || "");
  }
};
```

### 常見日誌輸出

```
[InterviewTab] Initializing messages for agent 1 { count: 0 }
[InterviewTab] Saving 0 messages to cache for agent 1
[InterviewTab] User message for agent 1: Hello
[InterviewTab] Sending request to http://localhost:5000/api/agent/1/interview
[InterviewTab] API response for agent 1: { data: { response: 'Hi there!' } }
[InterviewTab] Agent changed from 1 to 5
[InterviewTab] Saving 1 messages for old agent 1 before switching
[InterviewTab] Loading 0 messages for agent 5
```

### 調試步驟

#### 1. 驗證緩存是否正常工作

```javascript
// 在瀏覽器控制台執行
messageCache  // 應該能看到所有 Agent 的對話
```

#### 2. 驗證 API 連接

```javascript
// 測試 API 端點
fetch('/api/agent/1/interview', {
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({ message: 'test' })
}).then(r => r.json()).then(console.log);
```

#### 3. 檢查 Agent 切換邏輯

```javascript
// 檢查 Ref 值是否正確更新
console.log('previousAgentIdRef:', previousAgentIdRef.current);
console.log('currentAgentIdRef:', currentAgentIdRef.current);
```

#### 4. 驗證消息結構

```javascript
// 檢查保存的消息格式
messageCache.get(1)  // 應該返回 Message[] 陣列
```

### 常見問題診斷

| 問題 | 可能原因 | 解決方案 |
|------|--------|---------|
| 切換 Agent 後看到舊對話 | 保存邏輯錯誤、Ref 未更新 | 檢查 currentAgentIdRef 是否在正確時機更新 |
| 消息未保存 | useEffect 依賴項錯誤 | 確保 messages 在依賴項中 |
| API 無回應 | 後端未啟動、端點錯誤 | 檢查 API_BASE、端點路徑、後端日誌 |
| 輸入框不清空 | 未執行 setInputText("") | 驗證 Agent 切換的 useEffect 邏輯 |
| 自動滾動不工作 | Ref 或 useEffect 問題 | 檢查 messagesEndRef 綁定、scrollToBottom 時機 |

---

## 相關文件

- [Agent 資訊視窗](./agentinfowindow.md)
- [UI 架構總覽](./ui.md)
- [後端訪談 API](../../../backend/docs/API_CHECKER.md)
