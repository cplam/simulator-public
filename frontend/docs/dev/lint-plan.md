# Frontend Lint & Type Remediation Plan / 前端 Lint 與型別修復計畫

_Last updated / 最後更新: 2026-04-06_

> **Status / 狀態:** This plan was drafted in October 2025. Phase completion status should be verified by running `npm run lint` and comparing results against the baseline below.

## Current Lint Baseline / 目前 Lint 基準

Running `npm run lint` today reports >120 findings. Dominant categories:

執行 `npm run lint` 目前回報超過 120 個問題。主要類別：

- **`@typescript-eslint/no-explicit-any`** — frequent placeholder types across canvas camera, data loaders, and relationship graph utilities. / 在畫布攝影機、資料載入器與關係圖工具中頻繁使用佔位型別。
- **React hooks rules** — missing dependencies and a conditional hook invocation in `RelationshipWebWindow.tsx`. / 缺少依賴項與 `RelationshipWebWindow.tsx` 中的條件式 Hook 調用。
- **Formatting/prettier** — large JSX render blocks diverge from the flat config formatting expectations. / 大型 JSX 渲染區塊與扁平配置格式化期望不符。
- **General hygiene** — `no-empty`, `prefer-const`, and unused variables/parameters sprinkled through UI helpers. / UI 輔助函數中散佈 `no-empty`、`prefer-const` 與未使用的變數/參數。

Because of the existing backlog we currently down-scope the CI lint command (see workflow) so it still guards new regressions while we chip away at the legacy surface.

由於現有積壓，我們目前縮小 CI lint 命令範圍（見工作流程），以便在處理舊有問題的同時仍能防止新的回歸。

## Proposed Remediation Phases / 建議修復階段

1. **Stabilise hook usage / 穩定化 Hook 使用**
   - Refactor `RelationshipWebWindow.tsx` so all hooks execute unconditionally. / 重構 `RelationshipWebWindow.tsx` 使所有 Hook 無條件執行。
   - Audit components flagged for missing dependencies; prefer extracting stable callbacks with `useCallback` / `useMemo` or disable specific dependencies with rationale. / 審核標記為缺少依賴項的元件；優先使用 `useCallback` / `useMemo` 提取穩定回調或附帶理由禁用特定依賴項。

2. **Type tightening**
   - Replace `any` in shared data contracts (agent summaries, map history entries, canvas camera payloads).
   - Introduce lightweight `types/` modules for JSON assets (`world_map.json`, `agents.json`) so UI code can import shared interfaces.
   - Convert helper functions returning loose objects into typed generics where possible.

3. **Formatting pass**
   - Run Prettier (matching the ESLint config) on high-noise files such as `MapDataWindow.tsx` and `RelationshipWebWindow.tsx`.
   - Adopt component-level snippets to keep JSX indentation manageable (wrap large inline style objects into constants when they repeat).

4. **Cleanup & enable stricter rules**
   - After phases 1–3, re-enable the temporarily disabled rules in CI.
   - Consider adding `eslint-plugin-unused-imports` or TS compiler `noUnusedLocals` for early detection.

## Questions for domain experts

- **Relationship graph interactions**: confirm the intended behaviour when the window is closed. A refactor of the pointer handlers may slightly alter timing; please clarify any invariants that must be preserved (e.g. simulation wake cadence, drag cancellation).
- **Canvas camera payloads**: provide shape definitions for inspector hover info, stats, and grid metadata so we can replace the current `any` usage without guesswork.
- **Map history API**: are there backend typings or OpenAPI specs that we can mirror on the frontend? That would eliminate the ad-hoc JSON parsing sprinkled through `useMapHistory.ts`.

Once we have confirmation on the above, we can open focused PRs for each phase and gradually tighten CI thresholds.
