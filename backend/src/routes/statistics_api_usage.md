# Statistics API Usage Examples

## 1. Happiness scores (all agents)
- `GET /api/statistics/happiness/mean`
- `GET /api/statistics/happiness/variance`
- `GET /api/statistics/happiness/scores`

## 2. Happiness scores (specific agent)
- `GET /api/statistics/happiness/mean?agent_id=1`
- `GET /api/statistics/happiness/variance?agent_name=Alice`
- `GET /api/statistics/happiness/scores?user_id=2`

## 3. Relationship scores (all agents)
- `GET /api/statistics/relationships/mean`
- `GET /api/statistics/relationships/variance`
- `GET /api/statistics/relationships/scores`

## 4. Relationship scores (specific agent)
- `GET /api/statistics/relationships/mean?agent_id=1`
- `GET /api/statistics/relationships/variance?agent_name=Alice`
- `GET /api/statistics/relationships/scores?user_id=2`

### Query parameters
- `agent_id`, `user_id`, `agent_name`, `name` (可用於指定代理人)
- 回傳格式請參考各 endpoint 的 JSON 結構。

---

## 5. Chart plot API (POST)
- `POST /api/statistics/chart`
- Content-Type: application/json

### Request body parameters:
| 參數 | 類型 | 必填 | 可能值 | 說明 |
|------|------|------|--------|------|
| `stat_type` | string | ✓ | `"happiness"` \| `"relationship"` | 統計類型 |
| `metric` | string | ✓ | `"scores"` \| `"variance"` \| `"mean"` | 指標類型 |
| `scope` | string | ✓ | `"agent"` \| `"all"` \| `"all_by_agent"` | 數據範圍 |
| `agent_id` | number | ✗ | 任意整數 | 當 scope=agent 時必填（agent ID） |
| `agent_name` \| `name` | string | ✗ | 任意字串 | 當 scope=agent 時必填（代理人名稱） |
| `user_id` | number | ✗ | 任意整數 | agent_id 的別名 |
| `bins` | number | ✗ | 1-100 | 直方圖分箱數（已棄用，固定為 20） |
| `download` \| `auto_download` | boolean | ✗ | `true` \| `false` | 是否自動下載存檔（預設：false） |

### Body 範例：
```json
{
  "stat_type": "happiness",
  "metric": "scores",
  "scope": "all",
  "bins": 20,
  "download": true
}
```

### 指定代理人範例：
```json
{
  "stat_type": "relationship",
  "metric": "mean",
  "scope": "agent",
  "agent_id": 1,
  "download": false
}
```

### 各 agent 分組範例：
```json
{
  "stat_type": "happiness",
  "metric": "variance",
  "scope": "all_by_agent",
  "bins": 15
}
```

### 回傳格式：
```json
{
  "data": {
    "image_base64": "iVBORw0KGgo...",   // base64 編碼的 PNG 圖片
    "saved_path": "backend/database/agent_statistic/happiness_scores_all_20260208_120000.png"  // 若下載則包含檔案路徑
  },
  "timestamp": "2026-02-08 12:00:00",
  "http_status": 200
}
```

### 直方圖標準化
- **X 軸範圍**：固定為 -10 到 10
- **分箱數**：固定為 20（每個分箱寬度為 1）
- **Y 軸標籤**：`amount`（表示該分箱內的數據點數量）
- **適用於**：metric = `"scores"` 時的直方圖

### Scope 說明：
- **`"agent"`**: 單一代理人的數據（需提供 agent_id 或 agent_name）
- **`"all"`**: 所有代理人的合併數據
- **`"all_by_agent"`**: 所有代理人分別顯示（直方圖時各自獨立，長條圖時各 agent 為一欄）
