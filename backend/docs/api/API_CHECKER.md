# Backend API Checker Guide / 後端 API 檢查器指南

This backend exposes a simple UI to explore and verify API endpoints. The UI lives at `/` and renders a top navigation bar with categories and sub-categories.

後端提供簡單的 UI 來探索和驗證 API 端點。UI 位於 `/`，渲染帶有類別和子類別的頂部導航欄。

---

## Features / 功能

| Feature / 功能 | Description / 說明 |
|----------------|-------------------|
| Top bar categories / 頂部類別欄 | Hoverable sub-menus / 可懸停的子選單 |
| Dynamic menu / 動態選單 | Loaded from JSON config at runtime / 運行時從 JSON 配置載入 |
| Endpoint indicator / 端點指示器 | Shows current endpoint with Refresh button / 顯示當前端點並附有重新整理按鈕 |
| Response viewer / 回應檢視器 | Shows JSON payload, HTTP status, and timestamp / 顯示 JSON 負載、HTTP 狀態和時間戳記 |
| Error handling / 錯誤處理 | Displays HTTP status and body content / 顯示 HTTP 狀態和回應內容 |

---

## How to Use / 如何使用

### 1. Start the backend server / 啟動後端伺服器
```bash
cd backend
python app.py
```

### 2. Open the UI / 開啟 UI
Visit / 訪問 http://127.0.0.1:5000/

### 3. Explore APIs / 探索 API
- Hover a category, click a sub-item / 懸停類別，點擊子項目
- The main window displays the API response / 主視窗顯示 API 回應
- Use Refresh button to re-call the last endpoint / 使用重新整理按鈕重新呼叫最後的端點

---

## Menu Configuration / 選單配置

The menu is loaded from `backend/static/menu_config.json` at runtime.

選單在運行時從 `backend/static/menu_config.json` 載入。

**Example / 範例:**
```json
[
  {
    "label": "World Status",
    "items": [
      { "label": "Time", "endpoint": "/api/worldstatus/time" },
      { "label": "Weather", "endpoint": "/api/worldstatus/weather" },
      { "label": "World Map", "endpoint": "/api/worldstatus/world-map" }
    ]
  },
  {
    "label": "Agent",
    "items": [
      { "label": "Agent 1", "endpoint": "/api/agent/1" },
      { "label": "Agent Manager Stream", "endpoint": "/api/agent/manager/time/ws", "method": "WS" }
    ]
  }
]
```

### Adding Menu Items / 新增選單項目

| Action / 動作 | Method / 方法 |
|---------------|---------------|
| Add category / 新增類別 | Append object with `label` and `items` / 附加帶有 `label` 和 `items` 的物件 |
| Add sub-item / 新增子項目 | Push object with `label` and `endpoint` into `items` / 將帶有 `label` 和 `endpoint` 的物件推入 `items` |

---

## Implementing New API Endpoints / 實作新 API 端點

Create routes in `backend/src/routes/routes.py` using Flask Blueprints.

使用 Flask Blueprints 在 `backend/src/routes/routes.py` 中創建路由。

**Example / 範例:**
```python
from flask import Blueprint, jsonify
from datetime import datetime

system_bp = Blueprint('system', __name__, url_prefix='/api')

@system_bp.get('/health')
def health():
    data = {"status": "ok"}
    return jsonify({
        "data": data,
        "timestamp": datetime.utcnow().isoformat() + 'Z',
        "http_status": 200
    }), 200
```

Register the blueprint in `backend/app.py`:

在 `backend/app.py` 中註冊 blueprint：

```python
from src.routes.system import system_bp
app.register_blueprint(system_bp)
```

---

## Key Endpoints / 關鍵端點

### World Map Snapshot / 世界地圖快照

```
GET /api/worldstatus/world-map
```

Returns stored map metadata / 返回儲存的地圖元數據。

**Query Parameters / 查詢參數:**

| Parameter / 參數 | Description / 說明 |
|------------------|-------------------|
| `?full=true` | Fetch complete snapshot including palette, RLE stream / 取得完整快照，包含調色盤、RLE 串流 |
| `?x=100&y=200&width=128&height=128` | Retrieve a rectangular region / 取得矩形區域 |

**POST Parameters / POST 參數:**

| Parameter / 參數 | Description / 說明 |
|------------------|-------------------|
| `?commit=false` | Update only in-memory cache / 僅更新記憶體快取 |
| `?backup=true` | Keep backup of previous snapshot / 保留先前快照的備份 |
| `?autosave=true` | Persist and archive to history / 持久化並存檔至歷史 |

### Agent Manager Stream / Agent 管理器串流

```
WS /api/agent/manager/time/ws
```

WebSocket endpoint showing time-unit notifications.

顯示時間單位通知的 WebSocket 端點。

**Message Format / 訊息格式:**
```json
{
  "type": "update",
  "time_unit_minutes": 1,
  "notification": {
    "current_time": "2025-10-10 16:05",
    "agent_count": 2,
    "agents": [
      {"user_id": 1, "name": "Alice"},
      {"user_id": 2, "name": "Steve"}
    ]
  }
}
```

---

## Centralized Instances / 集中式實例

Shared objects are created in `app.py` and stored on `app.config`:

共享物件在 `app.py` 中創建並儲存在 `app.config` 上：

```python
from src.Sandbox import Sandbox
from src.AgentManager import AgentManager

sandbox = Sandbox()
app.config['SANDBOX'] = sandbox
agent_manager = AgentManager(getattr(sandbox, 'agent_objects', []), sandbox=sandbox)
agent_manager.start()
app.config['AGENT_MANAGER'] = agent_manager
```

**Access in handlers / 在處理器中存取:**
```python
from flask import current_app
sandbox = current_app.config['SANDBOX']
manager = current_app.config['AGENT_MANAGER']
```

---

## Troubleshooting / 疑難排解

| Issue / 問題 | Solution / 解決方案 |
|--------------|-------------------|
| Import warnings for Flask / Flask 的匯入警告 | Install dependencies / 安裝依賴項: `pip install -r requirements.txt` |
| Menu not loading / 選單無法載入 | Check `menu_config.json` syntax / 檢查 `menu_config.json` 語法 |
| WebSocket not connecting / WebSocket 無法連線 | Ensure backend is running / 確保後端正在運行 |
