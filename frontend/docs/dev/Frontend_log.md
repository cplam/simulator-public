# Frontend Development Log / 前端開發日誌

This document tracks recent changes made to the frontend codebase, including bug fixes, feature additions, and refactoring efforts. Each entry includes a brief description of the change, the affected files, and the date of the change.

本文件追蹤前端程式碼庫的最新變更，包含錯誤修復、功能新增與重構工作。每筆記錄包含變更描述、影響的檔案與變更日期。

## Information / 資訊

### Color Coding / 顏色編碼:
- 🟢 Houses: Green (#27AE60) - main structure
- 🔵 Bedrooms: Blue (#3498DB)
- 🟣 Bathrooms: Purple (#9B59B6)
- 🟠 Dining Rooms: Orange (#F39C12)
- 🟢 Park: Light green (#2ECC71) with brown benches (#8B4513), forest green trees (#228B22), red slide (#FF6B6B)
- 🔵 School: Blue (#3498DB) with light blue classrooms (#5DADE2), purple library (#9B59B6)
- 🟠 Cafe: Orange (#E67E22) with dark orange tables (#D35400), red kitchen (#C0392B)
- 🟦 Grocery Store: Teal (#1ABC9C) with dark teal shelves (#16A085)
- ⬜ Roads: Light gray (#95A5A6) - 4 pixels wide



### Recent Changes:
- **2025-09-27**: Finish Grid Design and Area Design (#27AE60, #3498DB, #9B59B6, #F39C12, #2ECC71, #228B22, #FF6B6B, #5DADE2, #E67E22, #D35400, #C0392B, #1ABC9C, #16A085, #95A5A6)
- **2025-09-28**: Implement Camera Panning and Zooming, Facility Design,
- **2025-10 ~ 2026-04**: (Entries pending) Interview tab, Relationship web visualization, Vision cone refactor, Hooks consolidation, WebSocket implementations, Agent sprite animations, Conversation toast notifications, Save/Load system, Settings/Debug panel, Error boundary, Top action bar redesign.

> **Note / 備註:** This log has not been regularly updated since October 2025. The entries above for 2025-10 through 2026-04 are a summary of features added during that period and should be expanded with specific dates and details.




### Difficulities Encountered:
- Ensuring smooth camera transitions without jitter, there are some lagging issues when zooming in and out quickly.
- Balancing performance with rendering quality, especially when dealing with a large number of grid cells and interactive elements.