import React from "react";
import { happinessColor } from "./happinessColor";
import { useAgentMemories } from "./useAgentMemories.ts";

interface MemoryStreamTabProps {
  agentId: number;
  apiBase: string;
  active: boolean; // 是否為目前分頁 (避免非 active 時過度請求)
  fullProfile: any;
  setFullProfile: React.Dispatch<React.SetStateAction<any>>;
}

export const MemoryStreamTab: React.FC<MemoryStreamTabProps> = ({
  agentId,
  apiBase,
  active,
  fullProfile,
  setFullProfile,
}) => {
  const { state, setters, computed } = useAgentMemories({
    agentId,
    apiBase,
    active,
    fullProfile,
    setFullProfile,
  });
  const {
    memoryQuery,
    memoryViewMode,
    pageSize,
    sortMode,
    sortOrder,
    remoteTotal,
    remoteLoading,
    etagDebug,
    showDebug,
    distinctInvolved,
    involvedFilter,
    memoryPage,
  } = state as any;
  const {
    setMemoryQuery,
    setMemoryViewMode,
    setPageSize,
    setSortMode,
    setSortOrder,
    setShowDebug,
    setInvolvedFilter,
    setMemoryPage,
  } = setters as any;
  const { totalPages, items, maxVal } = computed;

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 16, height: "100%", minHeight: 0 }}>
      <div style={{ display: "flex", gap: 8, flexWrap: "wrap", flexShrink: 0 }}>
        <input
          value={memoryQuery}
          onChange={(e) => setMemoryQuery(e.target.value)}
          placeholder="Search memories (text or agent)..."
          style={{
            flex: 1,
            minWidth: 200,
            background: "rgba(255,255,255,0.12)",
            border: "1px solid rgba(255,255,255,0.3)",
            borderRadius: 8,
            padding: "6px 10px",
            color: "#fff",
            fontSize: 12,
          }}
        />
        {memoryQuery && (
          <button
            onClick={() => setMemoryQuery("")}
            style={{
              background: "rgba(255,255,255,0.15)",
              border: "1px solid rgba(255,255,255,0.4)",
              color: "#fff",
              fontSize: 11,
              padding: "6px 10px",
              borderRadius: 8,
              cursor: "pointer",
            }}
          >
            Clear
          </button>
        )}
        <div style={{ display: "flex", gap: 4 }}>
          {(["timestamp", "importance", "happiness"] as const).map((sm) => {
            const active = sortMode === sm;
            return (
              <button
                key={sm}
                onClick={() => setSortMode(sm)}
                style={{
                  background: active
                    ? "rgba(255,255,255,0.28)"
                    : "rgba(255,255,255,0.12)",
                  border: "1px solid rgba(255,255,255,0.4)",
                  color: "#fff",
                  padding: "6px 8px",
                  fontSize: 11,
                  borderRadius: 8,
                  cursor: "pointer",
                  fontWeight: 600,
                }}
              >
                {sm === "timestamp"
                  ? "Time"
                  : sm === "importance"
                    ? "Importance"
                    : "Happiness"}
              </button>
            );
          })}
          <button
            onClick={() =>
              setSortOrder((o: "asc" | "desc") =>
                o === "desc" ? "asc" : "desc",
              )
            }
            style={{
              background: "rgba(255,255,255,0.12)",
              border: "1px solid rgba(255,255,255,0.4)",
              color: "#fff",
              padding: "6px 8px",
              fontSize: 11,
              borderRadius: 8,
              cursor: "pointer",
            }}
          >
            {sortOrder === "desc" ? "↓" : "↑"}
          </button>
        </div>
        <select
          value={involvedFilter}
          onChange={(e) => setInvolvedFilter(e.target.value)}
          style={{
            background: "rgba(255,255,255,0.12)",
            color: "#fff",
            border: "1px solid rgba(255,255,255,0.4)",
            borderRadius: 8,
            padding: "6px 8px",
            fontSize: 11,
          }}
        >
          <option value="">All People</option>
          {distinctInvolved.map((n: string) => (
            <option key={n} value={n}>
              {n}
            </option>
          ))}
        </select>
        <div style={{ display: "flex", gap: 4 }}>
          {(["all", "short", "long"] as const).map((mode) => {
            const active = memoryViewMode === mode;
            return (
              <button
                key={mode}
                onClick={() => setMemoryViewMode(mode)}
                style={{
                  background: active
                    ? "rgba(255,255,255,0.25)"
                    : "rgba(255,255,255,0.1)",
                  border: "1px solid rgba(255,255,255,0.4)",
                  color: "#fff",
                  padding: "6px 10px",
                  fontSize: 11,
                  borderRadius: 8,
                  cursor: "pointer",
                  fontWeight: 600,
                }}
              >
                {mode}
              </button>
            );
          })}
        </div>
        <select
          value={pageSize}
          onChange={(e) =>
            setPageSize(
              e.target.value === "all" ? "all" : Number(e.target.value),
            )
          }
          style={{
            background: "rgba(255,255,255,0.12)",
            color: "#fff",
            border: "1px solid rgba(255,255,255,0.4)",
            borderRadius: 8,
            padding: "6px 8px",
            fontSize: 11,
          }}
        >
          {["5", "10", "20", "50", "100", "all"].map((ps) => (
            <option key={ps} value={ps}>
              {ps === "all" ? "All" : ps}
            </option>
          ))}
        </select>
        <button
          onClick={() => setShowDebug((v: boolean) => !v)}
          style={{
            background: showDebug
              ? "rgba(255,180,120,0.35)"
              : "rgba(255,255,255,0.12)",
            border: "1px solid rgba(255,255,255,0.4)",
            color: "#fff",
            padding: "6px 10px",
            fontSize: 11,
            borderRadius: 8,
            cursor: "pointer",
            fontWeight: 600,
          }}
        >
          Debug
        </button>
      </div>
      {showDebug && etagDebug && (
        <div
          style={{
            background: "rgba(255,255,255,0.08)",
            border: "1px solid rgba(255,255,255,0.2)",
            padding: 10,
            borderRadius: 10,
            fontSize: 10,
            maxHeight: 140,
            overflow: "auto",
            whiteSpace: "pre",
          }}
        >
          {JSON.stringify(etagDebug, null, 2)}
        </div>
      )}
      {remoteLoading && (
        <div style={{ fontSize: 11, opacity: 0.5, flexShrink: 0 }}>Loading memories...</div>
      )}
      <div style={{ display: "flex", flexDirection: "column", gap: 10, flex: 1, overflowY: "auto", minHeight: 0 }}>
        {items.map((m, i) => {
          const importance = m.importance ?? 0;
          const happiness = m.happiness ?? 0;
          const widthPct = maxVal
            ? Math.max(4, Math.min(100, (importance / maxVal) * 100))
            : 4;
          const solidColor = happinessColor(happiness);
          return (
            <div
              key={i}
              style={{
                background: "rgba(255,255,255,0.07)",
                border: "1px solid rgba(255,255,255,0.18)",
                borderRadius: 12,
                padding: "10px 12px",
                display: "flex",
                flexDirection: "column",
                gap: 6,
              }}
            >
              <div
                style={{
                  display: "flex",
                  justifyContent: "space-between",
                  fontSize: 11,
                  opacity: 0.75,
                }}
              >
                <span>{new Date(m.timestamp).toLocaleString()}</span>
                <span style={{ opacity: 0.6 }}>
                  {memoryViewMode === "all" ? m.__origin || "" : memoryViewMode}
                </span>
              </div>
              <div style={{ fontSize: 12, lineHeight: 1.45 }}>{m.details}</div>
              {m.involved_agents?.length ? (
                <div style={{ fontSize: 11, opacity: 0.65 }}>
                  Agents: {m.involved_agents.join(", ")}
                </div>
              ) : null}
              <div
                style={{ display: "flex", gap: 10, fontSize: 10, opacity: 0.6 }}
              >
                <span>Imp {importance.toFixed(2)}</span>
                <span>Hap {happiness.toFixed(2)}</span>
              </div>
              <div
                style={{
                  height: 6,
                  borderRadius: 3,
                  background: "rgba(255,255,255,0.12)",
                  overflow: "hidden",
                  position: "relative",
                }}
              >
                <div
                  style={{
                    position: "absolute",
                    left: 0,
                    top: 0,
                    bottom: 0,
                    width: `${widthPct}%`,
                    background: solidColor,
                  }}
                />
              </div>
            </div>
          );
        })}
        {!remoteLoading && !items.length && (
          <div style={{ fontSize: 11, opacity: 0.45 }}>No memory records.</div>
        )}
      </div>
      {pageSize !== "all" && (
        <div
          style={{
            display: "flex",
            justifyContent: "space-between",
            alignItems: "center",
            gap: 12,
            flexShrink: 0,
          }}
        >
          <div style={{ fontSize: 11, opacity: 0.6 }}>
            Page {memoryPage}/{totalPages} • Total {remoteTotal}
          </div>
          <div style={{ display: "flex", gap: 6 }}>
            <button
              disabled={memoryPage <= 1}
              onClick={() => setMemoryPage((p: number) => Math.max(1, p - 1))}
              style={{
                background: "rgba(255,255,255,0.12)",
                border: "1px solid rgba(255,255,255,0.4)",
                color: "#fff",
                padding: "6px 10px",
                fontSize: 11,
                borderRadius: 8,
                cursor: memoryPage <= 1 ? "not-allowed" : "pointer",
                opacity: memoryPage <= 1 ? 0.4 : 1,
              }}
            >
              Prev
            </button>
            <button
              disabled={memoryPage >= totalPages}
              onClick={() =>
                setMemoryPage((p: number) => Math.min(totalPages, p + 1))
              }
              style={{
                background: "rgba(255,255,255,0.12)",
                border: "1px solid rgba(255,255,255,0.4)",
                color: "#fff",
                padding: "6px 10px",
                fontSize: 11,
                borderRadius: 8,
                cursor: memoryPage >= totalPages ? "not-allowed" : "pointer",
                opacity: memoryPage >= totalPages ? 0.4 : 1,
              }}
            >
              Next
            </button>
          </div>
        </div>
      )}
    </div>
  );
};
