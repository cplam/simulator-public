import React, { useState, useMemo } from "react";

interface RelationshipTabProps {
  relationships?: Record<string, any>;
  loading: boolean;
  onOpenWeb?: () => void;
  onRefresh?: () => void;
}

export const RelationshipTab: React.FC<RelationshipTabProps> = ({
  relationships,
  loading,
  onOpenWeb,
  onRefresh,
}) => {
  const [relSortOrder, setRelSortOrder] = useState<"asc" | "desc">("desc");
  const [relSortMode, setRelSortMode] = useState<"name" | "score">("score");

  const entries = useMemo(() => {
    const rels = relationships ? Object.entries(relationships) : [];
    return rels.sort((a, b) => {
      if (relSortMode === "name") {
        const an = a[0].localeCompare(b[0]);
        return relSortOrder === "asc" ? an : -an;
      }
      const av = a[1]?.relationship_score ?? 0;
      const bv = b[1]?.relationship_score ?? 0;
      if (av === bv) return 0;
      return relSortOrder === "asc" ? av - bv : bv - av;
    });
  }, [relationships, relSortMode, relSortOrder]);

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 14, height: "100%", minHeight: 0 }}>
      <div
        style={{
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          gap: 10,
          flexShrink: 0,
        }}
      >
        <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
          <div style={{ fontSize: 14, fontWeight: 600 }}>
            Relationships{" "}
            <span style={{ fontSize: 11, opacity: 0.55 }}>
              ({entries.length})
            </span>
          </div>
          <button
            onClick={onOpenWeb}
            title="Open Relationship Web"
            style={{
              background: "rgba(255,255,255,0.12)",
              border: "1px solid rgba(255,255,255,0.35)",
              color: "#fff",
              padding: "6px 10px",
              fontSize: 11,
              borderRadius: 8,
              cursor: "pointer",
              fontWeight: 600,
              letterSpacing: 0.5,
            }}
          >
            Open Web
          </button>
          <button
            onClick={onRefresh}
            title="Refresh relationships"
            disabled={loading}
            style={{
              background: loading ? "rgba(255,255,255,0.05)" : "rgba(255,255,255,0.12)",
              border: "1px solid rgba(255,255,255,0.35)",
              color: loading ? "rgba(255,255,255,0.4)" : "#fff",
              padding: "6px 10px",
              fontSize: 11,
              borderRadius: 8,
              cursor: loading ? "not-allowed" : "pointer",
              fontWeight: 600,
              letterSpacing: 0.5,
            }}
          >
            {loading ? "⟳" : "↻"} Refresh
          </button>
        </div>
        <div style={{ display: "flex", gap: 6 }}>
          <select
            value={relSortMode}
            onChange={(e) => setRelSortMode(e.target.value as any)}
            style={{
              background: "rgba(255,255,255,0.12)",
              color: "#fff",
              border: "1px solid rgba(255,255,255,0.35)",
              borderRadius: 8,
              padding: "4px 8px",
              fontSize: 11,
            }}
          >
            <option value="score">Score</option>
            <option value="name">Name</option>
          </select>
          <button
            onClick={() =>
              setRelSortOrder((o) => (o === "desc" ? "asc" : "desc"))
            }
            style={{
              background: "rgba(255,255,255,0.12)",
              border: "1px solid rgba(255,255,255,0.35)",
              color: "#fff",
              padding: "4px 8px",
              fontSize: 11,
              borderRadius: 8,
              cursor: "pointer",
            }}
          >
            {relSortOrder === "desc" ? "↓" : "↑"}
          </button>
        </div>
      </div>
      <div style={{ display: "flex", flexDirection: "column", gap: 10, flex: 1, overflowY: "auto", minHeight: 0 }}>
        {entries.map(([name, info]) => {
          const score = info?.relationship_score ?? 0;
          const type = info?.relationship_type || "-";
          const collective = info?.["collective memory description"];
          return (
            <div
              key={name}
              style={{
                background: "rgba(255,255,255,0.07)",
                border: "1px solid rgba(255,255,255,0.15)",
                borderRadius: 10,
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
                  alignItems: "center",
                }}
              >
                <div style={{ fontSize: 13, fontWeight: 600 }}>{name}</div>
                <div style={{ fontSize: 11, opacity: 0.65 }}>
                  Score: {score.toFixed(2)}
                </div>
              </div>
              <div style={{ fontSize: 11, opacity: 0.75 }}>{type}</div>
              {info?.information && (
                <div style={{ fontSize: 12, lineHeight: 1.4 }}>
                  {info.information}
                </div>
              )}
              {collective && (
                <div
                  style={{ fontSize: 11, opacity: 0.8, fontStyle: "italic" }}
                >
                  Collective: {collective}
                </div>
              )}
            </div>
          );
        })}
        {!entries.length && !loading && (
          <div style={{ fontSize: 11, opacity: 0.4 }}>
            No relationship data.
          </div>
        )}
      </div>
      {loading && (
        <div style={{ fontSize: 11, opacity: 0.45 }}>
          Loading relationships...
        </div>
      )}
    </div>
  );
};
