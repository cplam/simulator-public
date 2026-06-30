# Frontend Documentation Index / 前端文件索引

This index provides an overview of all documentation organized by function.

此索引提供按功能組織的所有文件概覽。

---

## Directory Structure / 目錄結構

```
docs/
├── README.md                 # This index / 本索引
├── ui/                       # UI Components / UI 元件
│   ├── Overview.md           # UI architecture overview / UI 架構總覽
│   ├── AgentInfoWindow.md    # Agent info window subsystem / Agent 資訊視窗子系統
│   ├── Conversations.md      # Conversation system / 對話系統
│   ├── Interview.md          # Interview tab feature / 訪談分頁功能
│   ├── PlanTab.md            # Plan tab (Todo List) / 計畫分頁（待辦事項）
│   └── Relationship.md       # Relationship network visualization / 關係網絡視覺化
├── hooks/                    # React Hooks / React Hooks
│   └── Hooks.md              # Custom hooks documentation / 自訂 Hooks 文件
├── world/                    # World Rendering / 世界渲染
│   ├── Map.md                # Map rendering (WorldView) / 地圖渲染
│   ├── AgentRenderer.md      # Agent rendering system / Agent 渲染系統
│   └── VisionCone.md         # Vision cone visualization / 視野錐視覺化
├── types/                    # TypeScript Types / TypeScript 型別
│   └── Types.md              # Type definitions / 型別定義
└── dev/                      # Development / 開發
    ├── Frontend_log.md       # Development changelog / 開發日誌
    └── lint-plan.md          # Lint remediation plan / Lint 修復計畫
```

---

## Quick Navigation / 快速導覽

### UI Components / UI 元件

| Document / 文件 | Description / 說明 |
|-----------------|-------------------|
| [ui/Overview.md](ui/Overview.md) | Complete UI architecture, component relationships / 完整 UI 架構、元件關係 |
| [ui/AgentInfoWindow.md](ui/AgentInfoWindow.md) | Agent info window with tabs (Info, Plan, Memory, Relationship, Interview) / Agent 資訊視窗分頁 |
| [ui/Conversations.md](ui/Conversations.md) | Conversation system, WebSocket real-time updates / 對話系統、WebSocket 即時更新 |
| [ui/Interview.md](ui/Interview.md) | Interview chat feature, message caching / 訪談對話功能、訊息快取 |
| [ui/PlanTab.md](ui/PlanTab.md) | Plan tab (Todo List) / 計畫分頁（待辦事項） |
| [ui/Relationship.md](ui/Relationship.md) | Force-directed relationship graph / 力導向關係圖 |

### React Hooks / React Hooks

| Document / 文件 | Description / 說明 |
|-----------------|-------------------|
| [hooks/Hooks.md](hooks/Hooks.md) | Custom hooks: agent movement, camera, conversations, settings, world status / 自訂 Hooks：移動、鏡頭、對話、設定、世界狀態 |

### World Rendering / 世界渲染

| Document / 文件 | Description / 說明 |
|-----------------|-------------------|
| [world/Map.md](world/Map.md) | WorldView PixiJS rendering, tile system, facilities / WorldView PixiJS 渲染、磁磚系統、設施 |
| [world/AgentRenderer.md](world/AgentRenderer.md) | Agent visual representation, sprite animation / Agent 視覺呈現、精靈動畫 |
| [world/VisionCone.md](world/VisionCone.md) | Vision cone overlay, line of sight visualization / 視野錐覆蓋、視線視覺化 |

### TypeScript Types / TypeScript 型別

| Document / 文件 | Description / 說明 |
|-----------------|-------------------|
| [types/Types.md](types/Types.md) | Shared type definitions: Agent, Config, Conversation, Grid, World / 共用型別定義 |

### Development / 開發

| Document / 文件 | Description / 說明 |
|-----------------|-------------------|
| [dev/Frontend_log.md](dev/Frontend_log.md) | Development changelog, color coding reference / 開發日誌、顏色編碼參考 |
| [dev/lint-plan.md](dev/lint-plan.md) | ESLint remediation plan and phases / ESLint 修復計畫與階段 |

---

## Source File Coverage Matrix / 原始檔涵蓋矩陣

### App Entry / 應用程式入口

| Source File / 原始檔 | Documentation / 文件 | Status / 狀態 |
|---------------------|---------------------|---------------|
| `App.tsx` | [ui/Overview.md](ui/Overview.md) | ✅ Covered |
| `main.tsx` | (entry point / 入口) | ⚪ N/A |

### Hooks / Hooks

| Source File / 原始檔 | Documentation / 文件 | Status / 狀態 |
|---------------------|---------------------|---------------|
| `hooks/useAgentMovement.ts` | [hooks/Hooks.md](hooks/Hooks.md) | ✅ Full |
| `hooks/useAgentsRenderer.ts` | [hooks/Hooks.md](hooks/Hooks.md) | ✅ Full |
| `hooks/useCameraTracking.ts` | [hooks/Hooks.md](hooks/Hooks.md) | ✅ Full |
| `hooks/useConversations.ts` | [hooks/Hooks.md](hooks/Hooks.md) | ✅ Full |
| `hooks/useSettingsControls.ts` | [hooks/Hooks.md](hooks/Hooks.md) | ✅ Full |
| `hooks/useWorldStatus.ts` | [hooks/Hooks.md](hooks/Hooks.md) | ✅ Full |

### UI Components / UI 元件

| Source File / 原始檔 | Documentation / 文件 | Status / 狀態 |
|---------------------|---------------------|---------------|
| `ui/AgentsListWindow.tsx` | [ui/Overview.md](ui/Overview.md) | ✅ Covered |
| `ui/ConversationsWindow.tsx` | [ui/Conversations.md](ui/Conversations.md) | ✅ Full |
| `ui/ConversationToast.tsx` | [ui/Conversations.md](ui/Conversations.md) | ✅ Full |
| `ui/ErrorBoundary.tsx` | [ui/Overview.md](ui/Overview.md) | ✅ Covered |
| `ui/DebugPanel.tsx` | [ui/Overview.md](ui/Overview.md) | ✅ Covered |
| `ui/Minimap.tsx` | [ui/Overview.md](ui/Overview.md) | ✅ Covered |
| `ui/SettingsWindow.tsx` | [ui/Overview.md](ui/Overview.md) | ✅ Covered |
| `ui/TopActionBar.tsx` | [ui/Overview.md](ui/Overview.md) | ✅ Covered |
| `ui/WeatherIcon.tsx` | [ui/Overview.md](ui/Overview.md) | ✅ Covered |
| `ui/agentinfowindow/*` | [ui/AgentInfoWindow.md](ui/AgentInfoWindow.md) | ✅ Full |
| `ui/relationship/*` | [ui/Relationship.md](ui/Relationship.md) | ✅ Full |

### World Rendering / 世界渲染

| Source File / 原始檔 | Documentation / 文件 | Status / 狀態 |
|---------------------|---------------------|---------------|
| `world/map/WorldView.tsx` | [world/Map.md](world/Map.md) | ✅ Full |
| `world/map/GridDataProvider.tsx` | [world/Map.md](world/Map.md) | ✅ Full |
| `world/map/mapConfigLoader.ts` | [world/Map.md](world/Map.md) | ✅ Covered |
| `world/map/textureConfig.ts` | [world/Map.md](world/Map.md) | ✅ Covered |
| `world/map/areaFacilityConfig.ts` | [world/Map.md](world/Map.md) | ✅ Covered |
| `world/agent/AgentRenderer.ts` | [world/AgentRenderer.md](world/AgentRenderer.md) | ✅ Full |
| `world/agent/agentConfig.ts` | [world/AgentRenderer.md](world/AgentRenderer.md) | ✅ Covered |
| `world/camera/cameraUtils.ts` | [hooks/Hooks.md](hooks/Hooks.md) | ✅ Covered |
| `world/vision/VisionConeVisualizer.ts` | [world/VisionCone.md](world/VisionCone.md) | ✅ Full |

### Types / 型別

| Source File / 原始檔 | Documentation / 文件 | Status / 狀態 |
|---------------------|---------------------|---------------|
| `types/agent.ts` | [types/Types.md](types/Types.md) | ✅ Full |
| `types/config.ts` | [types/Types.md](types/Types.md) | ✅ Full |
| `types/conversation.ts` | [types/Types.md](types/Types.md) | ✅ Full |
| `types/facility.ts` | [types/Types.md](types/Types.md) | ✅ Full |
| `types/grid.ts` | [types/Types.md](types/Types.md) | ✅ Full |
| `types/mapConfig.ts` | [types/Types.md](types/Types.md) | ✅ Full |
| `types/world.ts` | [types/Types.md](types/Types.md) | ✅ Full |

---

## Coverage Summary / 涵蓋摘要

| Category / 類別 | Files / 檔案數 | Documented / 已文件化 | Coverage / 涵蓋率 |
|-----------------|---------------|----------------------|------------------|
| Hooks | 6 | 6 | 100% |
| UI Components | 18+ | 18+ | 100% |
| World Rendering | 9 | 9 | 100% |
| Types | 7 | 7 | 100% |
| **Total** | **40+** | **40+** | **100%** |
