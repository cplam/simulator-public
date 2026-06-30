import React, { useState, useEffect, useMemo } from "react";

export interface AgentSummary {
  user_id: number;
  name: string;
  age?: number;
  action_state?: string;
}

interface AgentsListWindowProps {
  apiBase: string;
  onClose: () => void;
  onSelectAgent: (agent: AgentSummary) => void;
  /** 最近點擊紀錄 (agent id -> timestamp ms) */
  recencyMap: Record<number, number>;
  /** 是否顯示 (父元件用條件渲染亦可) */
  open: boolean;
}

/**
 * AgentsListWindow
 * - 自行輪詢 agent summary API
 * - 支援搜尋
 * - 依據最近點擊時間排序 (最新在前)
 * - 若尚未被點擊過，排在已點擊過的後面，並以名稱排序做次序
 */
export const AgentsListWindow: React.FC<AgentsListWindowProps> = ({
  apiBase,
  onClose,
  onSelectAgent,
  recencyMap,
  open,
}) => {
  const [agents, setAgents] = useState<AgentSummary[]>([]);
  const [query, setQuery] = useState("");
  const [sortMode, setSortMode] = useState<"recent" | "name">("recent"); // 預設使用最近點擊
  const [reverse, setReverse] = useState(false); // 反向排序切換

  useEffect(() => {
    if (!open) return;
    let cancelled = false;
    let timer: any;
    const load = () => {
      fetch(`${apiBase}/agent/`)
        .then((r) => r.json())
        .then((js) => {
          if (cancelled) return;
          const list = Array.isArray(js?.data) ? js.data : [];
          setAgents(list);
        })
        .catch(() => {});
    };
    load();
    timer = setInterval(load, 10000);
    return () => {
      cancelled = true;
      clearInterval(timer);
    };
  }, [apiBase, open]);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    let list = agents;
    if (q) list = list.filter((a) => a.name?.toLowerCase().includes(q));
    if (sortMode === "recent") {
      // 分離已點擊 vs 未點擊
      const clicked: AgentSummary[] = [];
      const notClicked: AgentSummary[] = [];
      for (const a of list) {
        if (recencyMap[a.user_id]) clicked.push(a);
        else notClicked.push(a);
      }
      clicked.sort((a, b) => recencyMap[b.user_id] - recencyMap[a.user_id]);
      notClicked.sort((a, b) => a.name.localeCompare(b.name));
      let merged = [...clicked, ...notClicked];
      if (reverse) merged = [...merged].reverse();
      return merged;
    } else {
      // name
      const arr = [...list].sort((a, b) => a.name.localeCompare(b.name));
      if (reverse) arr.reverse();
      return arr;
    }
  }, [agents, query, recencyMap, sortMode, reverse]);

  if (!open) return null;

  return (
    <>
      <div
        onClick={onClose}
        style={{
          position: "absolute",
          left: 0,
          top: 0,
          width: "100%",
          height: "100%",
          background: "rgba(0,0,0,0.2)",
          backdropFilter: "blur(2px)",
          zIndex: 119,
        }}
      />
      <div
        style={{
          position: "absolute",
          left: "50%",
          top: "50%",
          transform: "translate(-50%, -50%)",
          width: "70%",
          maxWidth: 960,
          background: "rgba(15,25,40,0.85)",
          border: "2px solid rgba(255,255,255,0.4)",
          borderRadius: 16,
          padding: "16px 20px 26px",
          boxShadow: "0 8px 24px rgba(0,0,0,0.55)",
          backdropFilter: "blur(4px)",
          color: "#f5faff",
          fontFamily: "system-ui, sans-serif",
          zIndex: 120,
        }}
        onClick={(e) => e.stopPropagation()}
      >
        <button
          onClick={onClose}
          style={{
            position: "absolute",
            top: 8,
            right: 10,
            width: 28,
            height: 28,
            background: "rgba(255,255,255,0.15)",
            border: "1px solid rgba(255,255,255,0.5)",
            color: "#fff",
            borderRadius: 6,
            cursor: "pointer",
            fontSize: 16,
            lineHeight: "24px",
            fontWeight: 600,
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
          }}
        >
          ✕
        </button>
        <div
          style={{
            display: "flex",
            alignItems: "center",
            gap: 12,
            marginBottom: 14,
            paddingTop: 6,
          }}
        >
          <input
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search agent..."
            style={{
              flex: 1,
              background: "rgba(255,255,255,0.12)",
              border: "1px solid rgba(255,255,255,0.35)",
              borderRadius: 8,
              padding: "8px 10px",
              color: "#fff",
              fontSize: 14,
            }}
          />
          <div style={{ display: "flex", gap: 8 }}>
            <button
              onClick={() => setSortMode("recent")}
              style={{
                background:
                  sortMode === "recent"
                    ? "rgba(255,255,255,0.28)"
                    : "rgba(255,255,255,0.12)",
                border: "1px solid rgba(255,255,255,0.45)",
                color: "#fff",
                padding: "6px 12px",
                borderRadius: 8,
                cursor: "pointer",
                fontSize: 12,
                fontWeight: 600,
                letterSpacing: 0.5,
                minWidth: 70,
              }}
            >
              Recent
            </button>
            <button
              onClick={() => setSortMode("name")}
              style={{
                background:
                  sortMode === "name"
                    ? "rgba(255,255,255,0.28)"
                    : "rgba(255,255,255,0.12)",
                border: "1px solid rgba(255,255,255,0.45)",
                color: "#fff",
                padding: "6px 12px",
                borderRadius: 8,
                cursor: "pointer",
                fontSize: 12,
                fontWeight: 600,
                letterSpacing: 0.5,
                minWidth: 70,
              }}
            >
              By Name
            </button>
            <button
              onClick={() => setReverse((r) => !r)}
              title="Reverse order"
              style={{
                background: reverse
                  ? "rgba(255,255,255,0.28)"
                  : "rgba(255,255,255,0.12)",
                border: "1px solid rgba(255,255,255,0.45)",
                color: "#fff",
                padding: "6px 10px",
                borderRadius: 8,
                cursor: "pointer",
                fontSize: 12,
                fontWeight: 600,
                letterSpacing: 0.5,
                minWidth: 36,
              }}
            >
              {reverse ? "↓" : "↑"}
            </button>
          </div>
        </div>
        <div
          style={{
            display: "grid",
            gridTemplateColumns: "repeat(auto-fill,minmax(140px,1fr))",
            gap: 18,
            maxHeight: "60vh",
            overflowY: "auto",
            paddingRight: 4,
          }}
        >
          {filtered.map((a) => {
            const isRecent = !!recencyMap[a.user_id];
            return (
              <div
                key={a.user_id}
                onClick={() => {
                  onSelectAgent(a);
                }}
                style={{
                  background: isRecent
                    ? "rgba(255,255,255,0.12)"
                    : "rgba(255,255,255,0.05)",
                  border: "1px solid rgba(255,255,255,0.18)",
                  borderRadius: 12,
                  padding: "10px 10px 12px",
                  display: "flex",
                  flexDirection: "column",
                  alignItems: "center",
                  gap: 8,
                  cursor: "pointer",
                  transition:
                    "background 160ms, transform 160ms, border-color 160ms",
                }}
                onMouseEnter={(e) => {
                  (e.currentTarget as HTMLDivElement).style.background =
                    "rgba(255,255,255,0.18)";
                  (e.currentTarget as HTMLDivElement).style.borderColor =
                    "rgba(255,255,255,0.32)";
                }}
                onMouseLeave={(e) => {
                  (e.currentTarget as HTMLDivElement).style.background =
                    isRecent
                      ? "rgba(255,255,255,0.12)"
                      : "rgba(255,255,255,0.05)";
                  (e.currentTarget as HTMLDivElement).style.borderColor =
                    "rgba(255,255,255,0.18)";
                }}
              >
                <div
                  style={{
                    width: "100%",
                    aspectRatio: "4/3",
                    background: "linear-gradient(135deg,#555,#777)",
                    borderRadius: 8,
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "center",
                    overflow: "hidden",
                  }}
                >
                  <img
                    src={`/assets/textures/agents/${a.name}/${a.name}_front.png`}
                    alt={a.name}
                    style={{
                      width: "100%",
                      height: "100%",
                      objectFit: "contain",
                      imageRendering: "pixelated",
                    }}
                  />
                </div>
                <div
                  style={{
                    textAlign: "center",
                    fontSize: 13,
                    fontWeight: 600,
                    color: "#fff",
                    lineHeight: 1.2,
                  }}
                >
                  {a.name}
                </div>
                <div style={{ fontSize: 11, opacity: 0.75 }}>
                  {a.action_state || "idle"}
                </div>
                {/* 移除明顯的 recency 標籤，保留背景微差異即可 */}
              </div>
            );
          })}
          {!filtered.length && (
            <div
              style={{
                gridColumn: "1 / -1",
                textAlign: "center",
                padding: "40px 0",
                opacity: 0.6,
              }}
            >
              No agents found.
            </div>
          )}
        </div>
      </div>
    </>
  );
};
