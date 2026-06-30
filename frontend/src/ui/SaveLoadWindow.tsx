/**
 * SaveLoadWindow
 *
 * Modal window for saving and loading simulation snapshots.
 * - Top half: Save panel (optional name + description input)
 * - Bottom half: Scrollable list of existing snapshots with Load / Delete buttons
 */
import React, { useCallback, useEffect, useState } from "react";

// ── Types ────────────────────────────────────────────────────────────────────

export interface SnapshotMeta {
  name: string;
  description: string;
  created_at: string;
  sim_time: string;
  agent_count?: number;
  conversation_count?: number;
}

interface SaveLoadWindowProps {
  open: boolean;
  apiBase: string;
  onClose: () => void;
  /** Called after a successful load so parent can refresh world state. */
  onLoaded?: () => void;
}

// ── Styles ───────────────────────────────────────────────────────────────────

const overlayStyle: React.CSSProperties = {
  position: "absolute",
  inset: 0,
  background: "rgba(5, 10, 20, 0.50)",
  backdropFilter: "blur(2px)",
  zIndex: 130,
};

const cardStyle: React.CSSProperties = {
  position: "absolute",
  left: "50%",
  top: "50%",
  transform: "translate(-50%, -50%)",
  width: "min(520px, 90vw)",
  maxHeight: "min(680px, 88vh)",
  background: "rgba(15, 23, 42, 0.95)",
  color: "#ecf2ff",
  borderRadius: 16,
  padding: "22px 26px 24px",
  boxShadow: "0 18px 46px rgba(0,0,0,0.6)",
  backdropFilter: "blur(6px)",
  border: "1px solid rgba(148,163,184,0.35)",
  zIndex: 131,
  fontFamily: "system-ui, -apple-system, BlinkMacSystemFont, sans-serif",
  display: "flex",
  flexDirection: "column",
  gap: 16,
  overflow: "hidden",
};

const sectionStyle: React.CSSProperties = {
  display: "flex",
  flexDirection: "column",
  gap: 10,
  padding: "14px 16px",
  borderRadius: 12,
  background: "rgba(30,41,59,0.72)",
  border: "1px solid rgba(148,163,184,0.25)",
};

const inputStyle: React.CSSProperties = {
  background: "rgba(255,255,255,0.07)",
  border: "1px solid rgba(148,163,184,0.35)",
  borderRadius: 8,
  color: "#ecf2ff",
  fontSize: 13,
  padding: "7px 11px",
  outline: "none",
  width: "100%",
  boxSizing: "border-box",
};

const btnBase: React.CSSProperties = {
  border: "none",
  borderRadius: 9,
  cursor: "pointer",
  fontSize: 13,
  fontWeight: 600,
  padding: "7px 16px",
  transition: "opacity 0.15s",
};

const saveBtn: React.CSSProperties = {
  ...btnBase,
  background: "linear-gradient(135deg, #34d399, #059669)",
  color: "#fff",
  boxShadow: "0 6px 16px rgba(52,211,153,0.35)",
};

const loadBtn: React.CSSProperties = {
  ...btnBase,
  background: "linear-gradient(135deg, #60a5fa, #818cf8)",
  color: "#fff",
  fontSize: 12,
  padding: "5px 12px",
};

const delBtn: React.CSSProperties = {
  ...btnBase,
  background: "rgba(248,113,113,0.2)",
  color: "#fca5a5",
  border: "1px solid rgba(248,113,113,0.4)",
  fontSize: 12,
  padding: "5px 10px",
};

const snapshotRowStyle: React.CSSProperties = {
  display: "flex",
  alignItems: "flex-start",
  gap: 10,
  padding: "10px 12px",
  borderRadius: 10,
  background: "rgba(255,255,255,0.04)",
  border: "1px solid rgba(148,163,184,0.18)",
};

// ── Component ────────────────────────────────────────────────────────────────

export const SaveLoadWindow: React.FC<SaveLoadWindowProps> = ({
  open,
  apiBase,
  onClose,
  onLoaded,
}) => {
  const [snapshots, setSnapshots] = useState<SnapshotMeta[]>([]);
  const [loadingList, setLoadingList] = useState(false);
  const [saveName, setSaveName] = useState("");
  const [saveDesc, setSaveDesc] = useState("");
  const [saving, setSaving] = useState(false);
  const [statusMsg, setStatusMsg] = useState<{ text: string; ok: boolean } | null>(null);
  const [loadingName, setLoadingName] = useState<string | null>(null);
  const [deletingName, setDeletingName] = useState<string | null>(null);
  const [filterText, setFilterText] = useState("");
  type SortKey = "date" | "name" | "simtime";
  type SortDir = "asc" | "desc";
  const [sortKey, setSortKey] = useState<SortKey>("date");
  const [sortDir, setSortDir] = useState<SortDir>("desc");

  // ── Fetch snapshot list ────────────────────────────────────────────────
  const fetchList = useCallback(() => {
    setLoadingList(true);
    fetch(`${apiBase}/saveload/list`)
      .then((r) => r.json())
      .then((js) => {
        if (Array.isArray(js?.data)) setSnapshots(js.data);
      })
      .catch(() => {})
      .finally(() => setLoadingList(false));
  }, [apiBase]);

  useEffect(() => {
    if (open) {
      fetchList();
      setStatusMsg(null);
    }
  }, [open, fetchList]);

  // ── Save ──────────────────────────────────────────────────────────────
  const handleSave = () => {
    setSaving(true);
    setStatusMsg(null);
    fetch(`${apiBase}/saveload/save`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        name: saveName.trim() || undefined,
        description: saveDesc.trim(),
        overwrite: false,
      }),
    })
      .then((r) => r.json())
      .then((js) => {
        if (js.http_status === 200) {
          setStatusMsg({ text: `Saved "${js.data.name}" successfully.`, ok: true });
          setSaveName("");
          setSaveDesc("");
          fetchList();
        } else if (js.http_status === 409) {
          // Offer overwrite
          const overwriteConfirmed = window.confirm(
            `Snapshot "${saveName.trim()}" already exists. Overwrite?`,
          );
          if (overwriteConfirmed) {
            fetch(`${apiBase}/saveload/save`, {
              method: "POST",
              headers: { "Content-Type": "application/json" },
              body: JSON.stringify({
                name: saveName.trim(),
                description: saveDesc.trim(),
                overwrite: true,
              }),
            })
              .then((r2) => r2.json())
              .then((js2) => {
                if (js2.http_status === 200) {
                  setStatusMsg({ text: `Overwritten "${js2.data.name}" successfully.`, ok: true });
                  setSaveName("");
                  setSaveDesc("");
                  fetchList();
                } else {
                  setStatusMsg({ text: js2.data?.error ?? "Save failed.", ok: false });
                }
              })
              .catch(() => setStatusMsg({ text: "Network error.", ok: false }))
              .finally(() => setSaving(false));
            return;
          }
        } else {
          setStatusMsg({ text: js.data?.error ?? "Save failed.", ok: false });
        }
      })
      .catch(() => setStatusMsg({ text: "Network error.", ok: false }))
      .finally(() => setSaving(false));
  };

  // ── Load ──────────────────────────────────────────────────────────────
  const handleLoad = (name: string) => {
    if (!window.confirm(`Restore snapshot "${name}"? Unsaved progress will be lost.`)) return;
    setLoadingName(name);
    setStatusMsg(null);
    fetch(`${apiBase}/saveload/load`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name }),
    })
      .then((r) => r.json())
      .then((js) => {
        if (js.http_status === 200) {
          setStatusMsg({ text: `Loaded "${name}" — sim time: ${js.data.sim_time}`, ok: true });
          window.dispatchEvent(
            new CustomEvent("snapshot-loaded", {
              detail: {
                name,
                sim_time: js?.data?.sim_time ?? null,
              },
            }),
          );
          onLoaded?.();
        } else {
          setStatusMsg({ text: js.data?.error ?? "Load failed.", ok: false });
        }
      })
      .catch(() => setStatusMsg({ text: "Network error.", ok: false }))
      .finally(() => setLoadingName(null));
  };

  // ── Delete ────────────────────────────────────────────────────────────
  const handleDelete = (name: string) => {
    if (!window.confirm(`Delete snapshot "${name}"? This cannot be undone.`)) return;
    setDeletingName(name);
    setStatusMsg(null);
    fetch(`${apiBase}/saveload/${encodeURIComponent(name)}`, { method: "DELETE" })
      .then((r) => r.json())
      .then((js) => {
        if (js.http_status === 200) {
          setStatusMsg({ text: `Deleted "${name}".`, ok: true });
          fetchList();
        } else {
          setStatusMsg({ text: js.data?.error ?? "Delete failed.", ok: false });
        }
      })
      .catch(() => setStatusMsg({ text: "Network error.", ok: false }))
      .finally(() => setDeletingName(null));
  };

  if (!open) return null;

  // ── Sort + filter ────────────────────────────────────────────────────
  const handleSortClick = (key: SortKey) => {
    if (sortKey === key) {
      setSortDir((d) => (d === "asc" ? "desc" : "asc"));
    } else {
      setSortKey(key);
      setSortDir("desc");
    }
  };

  const lowerFilter = filterText.toLowerCase();
  const displayedSnapshots = [...snapshots]
    .filter((s) =>
      !lowerFilter ||
      s.name.toLowerCase().includes(lowerFilter) ||
      s.description.toLowerCase().includes(lowerFilter)
    )
    .sort((a, b) => {
      let cmp = 0;
      if (sortKey === "name") {
        cmp = a.name.localeCompare(b.name);
      } else if (sortKey === "simtime") {
        cmp = (a.sim_time || "").localeCompare(b.sim_time || "");
      } else {
        // date – default from API is newest first
        cmp = (a.created_at || "").localeCompare(b.created_at || "");
      }
      return sortDir === "asc" ? cmp : -cmp;
    });

  return (
    <>
      <div style={overlayStyle} onClick={onClose} />
      <div style={cardStyle} onClick={(e) => e.stopPropagation()}>
        {/* Header */}
        <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between" }}>
          <span style={{ fontWeight: 700, fontSize: 18 }}>Save / Load</span>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close"
            style={{
              background: "rgba(255,255,255,0.12)",
              border: "1px solid rgba(255,255,255,0.3)",
              color: "#ecf2ff",
              cursor: "pointer",
              borderRadius: 8,
              width: 32,
              height: 32,
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
              fontSize: 16,
            }}
          >
            ✕
          </button>
        </div>

        {/* Status banner */}
        {statusMsg && (
          <div
            style={{
              padding: "9px 14px",
              borderRadius: 9,
              fontSize: 13,
              background: statusMsg.ok
                ? "rgba(52,211,153,0.15)"
                : "rgba(248,113,113,0.15)",
              border: `1px solid ${statusMsg.ok ? "rgba(52,211,153,0.4)" : "rgba(248,113,113,0.4)"}`,
              color: statusMsg.ok ? "#6ee7b7" : "#fca5a5",
            }}
          >
            {statusMsg.text}
          </div>
        )}

        {/* Save Section */}
        <div style={sectionStyle}>
          <div style={{ fontWeight: 600, fontSize: 13.5 }}>Save current state</div>
          <input
            type="text"
            placeholder="Snapshot name (optional — auto-generated if blank)"
            value={saveName}
            onChange={(e) => setSaveName(e.target.value)}
            style={inputStyle}
            maxLength={64}
          />
          <input
            type="text"
            placeholder="Description (optional)"
            value={saveDesc}
            onChange={(e) => setSaveDesc(e.target.value)}
            style={inputStyle}
            maxLength={200}
          />
          <button
            type="button"
            style={{ ...saveBtn, opacity: saving ? 0.6 : 1 }}
            disabled={saving}
            onClick={handleSave}
          >
            {saving ? "Saving…" : "💾  Save Snapshot"}
          </button>
        </div>

        <div
          style={{
            ...sectionStyle,
            flex: 1,
            overflow: "hidden",
            display: "flex",
            flexDirection: "column",
            minHeight: 0,
          }}
        >
          {/* List header */}
          <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between" }}>
            <span style={{ fontWeight: 600, fontSize: 13.5 }}>
              Saved snapshots {snapshots.length > 0 && <span style={{ opacity: 0.55, fontWeight: 400 }}>({displayedSnapshots.length}/{snapshots.length})</span>}
            </span>
            <button
              type="button"
              onClick={fetchList}
              style={{
                ...btnBase,
                background: "rgba(255,255,255,0.08)",
                color: "#94a3b8",
                border: "1px solid rgba(148,163,184,0.3)",
                fontSize: 12,
                padding: "4px 10px",
              }}
            >
              {loadingList ? "…" : "Refresh"}
            </button>
          </div>

          {/* Search filter */}
          <input
            type="text"
            placeholder="Filter by name or description…"
            value={filterText}
            onChange={(e) => setFilterText(e.target.value)}
            style={{ ...inputStyle, fontSize: 12 }}
          />

          {/* Sort bar */}
          {snapshots.length > 1 && (
            <div style={{ display: "flex", gap: 6, alignItems: "center" }}>
              <span style={{ fontSize: 11, opacity: 0.5, marginRight: 2 }}>Sort:</span>
              {(["date", "name", "simtime"] as const).map((key) => {
                const labels: Record<string, string> = { date: "Date", name: "Name", simtime: "Sim Time" };
                const active = sortKey === key;
                return (
                  <button
                    key={key}
                    type="button"
                    onClick={() => handleSortClick(key)}
                    style={{
                      ...btnBase,
                      fontSize: 11,
                      padding: "3px 9px",
                      background: active ? "rgba(96,165,250,0.25)" : "rgba(255,255,255,0.06)",
                      color: active ? "#93c5fd" : "#94a3b8",
                      border: active ? "1px solid rgba(96,165,250,0.5)" : "1px solid rgba(148,163,184,0.2)",
                    }}
                  >
                    {labels[key]} {active ? (sortDir === "desc" ? "↓" : "↑") : ""}
                  </button>
                );
              })}
            </div>
          )}

          {/* List – scrollable */}
          <div style={{ overflowY: "auto", display: "flex", flexDirection: "column", gap: 8, flex: 1, minHeight: 0, paddingRight: 2 }}>
            {displayedSnapshots.length === 0 && !loadingList && (
              <div style={{ fontSize: 13, opacity: 0.55, textAlign: "center", marginTop: 16 }}>
                {snapshots.length === 0 ? "No snapshots yet. Save one above." : "No snapshots match the filter."}
              </div>
            )}
            {displayedSnapshots.map((snap) => (
              <div key={snap.name} style={snapshotRowStyle}>
                {/* Info */}
                <div style={{ flex: 1, minWidth: 0 }}>
                  <div style={{ fontWeight: 600, fontSize: 13, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
                    {snap.name}
                  </div>
                  {snap.description && (
                    <div style={{ fontSize: 12, opacity: 0.7, marginTop: 2, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
                      {snap.description}
                    </div>
                  )}
                  <div style={{ fontSize: 11, opacity: 0.55, marginTop: 4, display: "flex", gap: 12, flexWrap: "wrap" }}>
                    <span>🕐 {snap.sim_time || "—"}</span>
                    <span>📅 {snap.created_at || "—"}</span>
                    {snap.agent_count != null && <span>👥 {snap.agent_count} agents</span>}
                    {snap.conversation_count != null && <span>💬 {snap.conversation_count} convs</span>}
                  </div>
                </div>
                {/* Actions */}
                <div style={{ display: "flex", flexDirection: "column", gap: 6, flexShrink: 0 }}>
                  <button
                    type="button"
                    style={{ ...loadBtn, opacity: loadingName === snap.name ? 0.6 : 1 }}
                    disabled={loadingName === snap.name}
                    onClick={() => handleLoad(snap.name)}
                  >
                    {loadingName === snap.name ? "Loading…" : "Load"}
                  </button>
                  <button
                    type="button"
                    style={{ ...delBtn, opacity: deletingName === snap.name ? 0.6 : 1 }}
                    disabled={deletingName === snap.name}
                    onClick={() => handleDelete(snap.name)}
                  >
                    {deletingName === snap.name ? "…" : "Delete"}
                  </button>
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </>
  );
};

export default SaveLoadWindow;
