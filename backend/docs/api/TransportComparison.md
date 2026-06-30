# API Transport Comparison / API 傳輸協定比較

> Last update / 最後更新: 11/10/2025

This document summarizes existing HTTP/SSE services and evaluates whether WebSocket is needed for each endpoint. The table is organized by task for easy protocol selection.

本文件彙整後端現有的 HTTP/SSE 服務，並逐項評估是否需要改用 WebSocket。表格採「任務導向」整理，便於依需求選擇合適的傳輸協定。

## Summary

- **主要協定**：目前以 RESTful JSON API 為主，世界時間改用 WebSocket，其餘即時狀態仍採 SSE。
- **整體判斷**：大多數任務屬於請求-回應或低頻操作，維持 REST/SSE 最簡潔；只有在需要雙向高頻互動時才建議導入 WebSocket。
- **擴充建議**：若未來有多人協作地圖或代理人即時事件推播，可新增 WebSocket 通道，搭配現有 REST 端點提供初始狀態。

| 任務 / 端點群組 | 現況（協定 / 模式） | 存取特性 | WebSocket 適配度 | 建議 |
| --- | --- | --- | --- | --- |
| 首頁 `GET /` | HTTP + Template Render | 單次頁面載入 | 低 | 維持現況，WebSocket 無實質加值。 |
| 代理人列表 `GET /api/agent/` | REST / JSON | 偶爾查詢，可快取 | 低 | 保持 REST，結構清楚且易測試。 |
| 代理人細節 `GET /api/agent/<id>` | REST / JSON | 單次或偶發查詢 | 低 | 如需監看可另建推播，現階段維持 REST。 |
| 指定欄位 `GET /api/agent/<id>/<field>` | REST | 與細節相同 | 低 | 維持 REST。 |
| 記憶體（短/長） `GET /memories/...` | REST + pagination | 需排序/篩選，有大量資料 | 低 | REST 便於分頁與快取；即時性不高。 |
| 記憶體分頁 `GET /memories` | REST + ETag | Pull 模式，高查詢頻率 | 低 | REST + ETag 已優化，無需 WebSocket。 |
| 規劃測試 `GET /test_planning_*` | REST | 即時性低，屬同步請求 | 低 | REST 足矣。 |
| 關係總覽 `GET /relationships/all` | REST | 量大但非即時 | 低 | 搭配 Cache；不必 WebSocket。 |
| 搜尋 `GET /search` | REST | 中頻查詢 | 低 | REST 明確；若日後要即時自動補全再評估 WebSocket。 |
| 批次欄位 `GET /batch` | REST | 一次取多筆 | 低 | REST 合適。 |
| 世界地圖讀取 `GET /worldstatus/world-map` | REST | 可帶區域參數 | 低 | REST + query 足夠；多人共編才需 WebSocket。 |
| 世界地圖更新 `POST /world-map` | REST | 單次狀態變更 | 中 | 若需多人協作同步，可額外加 WebSocket 推播。 |
| 世界地圖歷史 `GET/DELETE /world-map/history...` | REST | 檔案管理，低頻 | 低 | 維持 REST。 |
| 世界地圖歷史載入 `POST /world-map/load` | REST | 單次操作 | 低 | REST 足夠。 |
| 世界時間 `GET /time` | REST | 讀取單筆狀態 | 低 | REST 提供初始狀態，搭配 stream 更新。 |
| 世界時間推進 `POST /time/advance` | REST | 指令型操作 | 低 | REST 最清楚。 |
| 環境重置 `POST /reset` | REST | 指令操作 | 低 | REST。 |
| 暫停狀態 `GET/POST /pause` | REST | 指令 + 狀態查詢 | 低 | REST 即足夠。 |
| 天氣狀態 `GET/POST /weather*` | REST | 低頻更新 | 低 | REST 易於維護；details/history 亦適合 REST。 |
| 世界時間串流 `WS /api/worldstatus/time/ws` | WebSocket | 伺服器主動推播，可雙向握手 | 中 | 已改為 WebSocket，適合持續更新；可再擴充自訂訊息。 |
| 天氣串流 `GET /weather/stream` | HTTP SSE | 同上 | 中 | 同上。 |

## Evaluation Criteria

- **請求-回應 vs. 雙向互動**：單次查詢或明確指令，REST 最直覺；需要長連線交換資料或多方同步，才考慮 WebSocket。
- **更新頻率**：低頻或可容忍輪詢者用 REST/SSE；高頻事件或需要低延遲推播可評估 WebSocket。
- **拓撲管理成本**：WebSocket 需連線池管理、負載平衡、授權，再加上狀態同步；若需求尚未成熟會增加維運複雜度。
- **瀏覽器支援**：SSE 原生支援且簡單；WebSocket 雖廣泛支援，但客端需自行管理訊息分類、重連機制。

## Future Considerations

1. **多使用者地圖協作**：若未來要多人同時編輯地圖，建議設計 WebSocket 事件（例如「tile-updated」）並維持 REST 端點提供初始載入。  
2. **代理人即時事件流**：若要顯示代理人動態、對話或提醒，可導入 WebSocket 或訊息佇列推播，同時保留 REST 作初始同步。  
3. **串流升級策略**：現有 SSE 若需客製訂閱或雙向控制，可使用相同 URL 升級為 WebSocket；需規劃驗證、節流與訊息格式。  

> ⚠️ 建議在導入 WebSocket 前先確認需求是否真的需要雙向即時互動，並規劃負載與安全策略，以免增加不必要的維運成本。

