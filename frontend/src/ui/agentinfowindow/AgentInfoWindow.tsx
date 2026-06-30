import React, { useEffect, useState, useRef } from "react";
// 子分頁元件
import { InformationTab } from "./InformationTab.tsx";
import { PlanTab } from "./PlanTab.tsx";
import { MemoryStreamTab } from "./MemoryStreamTab.tsx";
import { RelationshipTab } from "./RelationshipTab.tsx";
import { InterviewTab } from "./InterviewTab.tsx";
import { ConversationsTab } from "./ConversationsTab.tsx";
import { AgentInfoData } from "./types.ts";

// AgentInfoData 型別已移至 types.ts

interface AgentInfoWindowProps {
  agent: AgentInfoData | null;
  open: boolean;
  onClose: () => void;
  onReturn: () => void; // 回到列表
  onCenter?: (agent: AgentInfoData) => void; // 置中
  onToggleTrack?: (agent: AgentInfoData) => void; // 切換追蹤
  trackingId?: number | null; // 目前追蹤中 id
  onPrevAgent?: (currentId: number) => void; // 前一個 (循環)
  onNextAgent?: (currentId: number) => void; // 下一個 (循環)
  apiBase?: string; // 後端 base URL
  onOpenRelationshipWeb?: (agentId: number) => void;
}

export const AgentInfoWindow: React.FC<AgentInfoWindowProps> = ({
  agent,
  open,
  onClose,
  onReturn,
  onCenter,
  onToggleTrack,
  trackingId,
  onPrevAgent,
  onNextAgent,
  apiBase = "",
  onOpenRelationshipWeb,
}) => {
  const [activeTab, setActiveTab] = useState<
    "info" | "plan" | "memory" | "relationship" | "interview" | "conversations"
  >("info");
  // Profile 快取 (保持原行為)
  const profileCacheRef = useRef<Map<number, any>>(
    (window as any).__AGENT_PROFILE_CACHE__ || new Map(),
  );
  if (!(window as any).__AGENT_PROFILE_CACHE__)
    (window as any).__AGENT_PROFILE_CACHE__ = profileCacheRef.current;
  const [fullProfile, setFullProfile] = useState<Partial<AgentInfoData> | null>(
    null,
  );
  const [loadingProfile, setLoadingProfile] = useState(false);

  // Listen for external forced tab change (e.g., open from relationship web)
  useEffect(() => {
    if (!open) return;
    const h = (e: any) => {
      const tab = e?.detail?.tab;
      if (
        tab &&
        ["info", "plan", "memory", "relationship", "interview", "conversations"].includes(tab)
      ) {
        setActiveTab(tab);
      }
    };
    window.addEventListener("agent-info-force-tab", h as any);
    return () => window.removeEventListener("agent-info-force-tab", h as any);
  }, [open]);

  // Listen for conversation_ended events to auto-refresh relationships
  useEffect(() => {
    if (!open || !agent?.name) return;
    
    const refreshAgentRelationships = () => {
      console.debug("[AgentInfoWindow] Refreshing relationships for", agent.name);
      // Delay slightly to allow backend to finish updating
      setTimeout(() => {
        // Clear cache for this agent and re-fetch
        const cache = profileCacheRef.current;
        const cached = cache.get(agent.id);
        if (cached) {
          cache.delete(agent.id);
        }
        // Trigger re-fetch by updating state
        setFullProfile(null);
        setLoadingProfile(true);
        fetch(`${apiBase}/agent/${agent.id}`)
          .then((r) => r.ok ? r.json() : null)
          .then((js) => {
            const data = js?.data;
            if (data) {
              const prof = {
                personality: data.personality,
                identity: data.identity,
                hobbies: data.hobbies,
                habits: data.habits,
                goals: data.goals,
                current_position: data.current_position,
                current_venue: data.current_venue,
                relationships: data.relationships,
                memory_stream: data.memory_stream,
              };
              cache.set(agent.id, prof);
              setFullProfile(prof);
            }
          })
          .catch(() => {})
          .finally(() => setLoadingProfile(false));
      }, 2000); // Wait 2s for backend LLM relationship update to complete
    };

    const shouldRefreshForAgent = (detail: {
      participants?: string[];
      updates?: Record<string, { target?: string }>;
    } | undefined) => {
      if (!detail) return false;
      if (detail.participants?.includes(agent.name)) return true;

      const updates = detail.updates || {};
      return Object.entries(updates).some(([sourceName, update]) => {
        return sourceName === agent.name || update?.target === agent.name;
      });
    };
    
    const handleConversationEnded = (e: CustomEvent) => {
      const { participants } = e.detail || {};
      // If current agent was a participant, their relationships may have updated
      if (participants?.includes(agent.name)) {
        console.debug("[AgentInfoWindow] Conversation ended for", agent.name, "- will refresh relationships");
        refreshAgentRelationships();
      }
    };
    
    const handleRelationshipUpdated = (e: CustomEvent) => {
      const detail = e.detail || {};
      // Refresh whenever this agent is involved in the update payload.
      // Some backend events only include one side of the relationship update,
      // so checking participants alone is more reliable than requiring a direct
      // updates[agent.name] entry.
      if (shouldRefreshForAgent(detail)) {
        console.debug("[AgentInfoWindow] Relationship updated for", agent.name, "- refreshing");
        refreshAgentRelationships();
      }
    };
    
    window.addEventListener("conversation_ended", handleConversationEnded as EventListener);
    window.addEventListener("relationship_updated", handleRelationshipUpdated as EventListener);
    return () => {
      window.removeEventListener("conversation_ended", handleConversationEnded as EventListener);
      window.removeEventListener("relationship_updated", handleRelationshipUpdated as EventListener);
    };
  }, [open, agent?.name, agent?.id, apiBase]);

  // Memory / Relationship 狀態已拆分到子元件
  // 載入 / 快取 profile
  useEffect(() => {
    let cancelled = false;
    if (!open || !agent?.id) {
      setFullProfile(null);
      return;
    }
    const cache = profileCacheRef.current;
    const cached = cache.get(agent.id);
    if (cached) {
      setFullProfile(cached);
      // 即使有快取, 若缺少關鍵欄位(例如 personality 或 identity) 再嘗試補抓 (避免之前不完整快取鎖住 UI)
      const mustKeys = [
        "personality",
        "identity",
        "hobbies",
        "habits",
        "goals",
        "current_position",
        "current_venue",
      ];
      const missing = mustKeys.filter(
        (k) =>
          (cached as any)[k] === undefined ||
          (k === "personality" &&
            Array.isArray((cached as any)[k]) &&
            (cached as any)[k].length === 0),
      );
      if (!missing.length) return; // 快取足夠
      // 進一步向後端批次抓補齊
      (async () => {
        try {
          const r = await fetch(`${apiBase}/agent/${agent.id}`);
          if (!r.ok) return;
          const js = await r.json();
          if (cancelled) return;
          const data = js?.data;
          if (data) {
            const merged = {
              ...(cached || {}),
              personality: data.personality,
              identity: data.identity,
              hobbies: data.hobbies,
              habits: data.habits,
              goals: data.goals,
              current_position: data.current_position,
              current_venue: data.current_venue,
              relationships: data.relationships,
              memory_stream: data.memory_stream,
            };
            cache.set(agent.id, merged);
            setFullProfile(merged);
            console.debug(
              "[AgentInfoWindow] Fallback merged profile (cache missing fields)",
              merged,
            );
          }
        } catch {}
      })();
      return;
    }
    setLoadingProfile(true);
    const core = [
      "personality",
      "identity",
      "hobbies",
      "habits",
      "goals",
      "current_position",
      "current_venue",
      "relationships",
      "memory_stream",
    ];
    fetch(`${apiBase}/agent/batch?ids=${agent.id}&fields=${core.join(",")}`)
      .then((r) => (r.ok ? r.json() : null))
      .then((batch) => {
        if (cancelled) return null;
        const entry = batch?.data?.agents?.[0];
        if (entry?.fields) {
          const f = entry.fields;
          const prof = {
            personality: f.personality,
            identity: f.identity,
            hobbies: f.hobbies,
            habits: f.habits,
            goals: f.goals,
            current_position: f.current_position,
            current_venue: f.current_venue,
            relationships: f.relationships,
            memory_stream: f.memory_stream,
          };
          cache.set(agent.id, prof);
          setFullProfile(prof);
          return prof;
        }
        return null;
      })
      .then((prefetched) => {
        if (cancelled) return;
        if (prefetched) {
          const need: string[] = [];
          if (!prefetched.personality) need.push("personality");
          if (!prefetched.identity) need.push("identity");
          if (!prefetched.hobbies) need.push("hobbies");
          if (!prefetched.habits) need.push("habits");
          if (!prefetched.goals) need.push("goals");
          if (need.length) {
            (async () => {
              for (const f of need) {
                try {
                  const r = await fetch(`${apiBase}/agent/${agent.id}/${f}`);
                  const j = await r.json();
                  const v = j?.data?.value;
                  if (v) {
                    setFullProfile((prev) => {
                      const merged = { ...(prev || {}), [f]: v };
                      cache.set(agent.id, merged);
                      return merged;
                    });
                  }
                } catch {}
              }
            })();
          }
        } else {
          // fallback 單 profile
          fetch(`${apiBase}/agent/${agent.id}`)
            .then((r) => r.json())
            .then((js) => {
              if (cancelled) return;
              const data = js?.data;
              if (data) {
                const prof = {
                  personality: data.personality,
                  identity: data.identity,
                  hobbies: data.hobbies,
                  habits: data.habits,
                  goals: data.goals,
                  current_position: data.current_position,
                  current_venue: data.current_venue,
                  relationships: data.relationships,
                  memory_stream: data.memory_stream,
                };
                cache.set(agent.id, prof);
                setFullProfile(prof);
              }
            })
            .catch(() => {});
        }
      })
      .catch(() => {})
      .finally(() => setLoadingProfile(false));
    return () => {
      cancelled = true;
    };
  }, [open, agent?.id, apiBase]);

  // Refresh relationships function - clears cache and re-fetches
  const refreshRelationships = async () => {
    if (!agent?.id) return;
    setLoadingProfile(true);
    try {
      const r = await fetch(`${apiBase}/agent/${agent.id}`);
      if (r.ok) {
        const js = await r.json();
        const data = js?.data;
        if (data) {
          const cache = profileCacheRef.current;
          const merged = {
            ...(fullProfile || {}),
            relationships: data.relationships,
          };
          cache.set(agent.id, merged);
          setFullProfile(merged);
          console.debug("[AgentInfoWindow] Relationships refreshed", data.relationships);
        }
      }
    } catch (e) {
      console.error("[AgentInfoWindow] Failed to refresh relationships:", e);
    } finally {
      setLoadingProfile(false);
    }
  };

  // 鍵盤左右切換 prev / next
  useEffect(() => {
    if (!open || !agent) return;
    const h = (e: KeyboardEvent) => {
      if (["ArrowLeft", "ArrowRight"].includes(e.key)) {
        // 避免在輸入框觸發
        const tag = (e.target as HTMLElement)?.tagName;
        if (tag === "INPUT" || tag === "TEXTAREA") return;
        if (e.key === "ArrowLeft") onPrevAgent?.(agent.id);
        else onNextAgent?.(agent.id);
      }
    };
    window.addEventListener("keydown", h);
    return () => window.removeEventListener("keydown", h);
  }, [open, agent, onPrevAgent, onNextAgent]);

  if (!open || !agent) return null;

  const tabs: { key: typeof activeTab; label: string }[] = [
    { key: "info", label: "Information" },
    { key: "plan", label: "Plan" },
    { key: "memory", label: "Memory Stream" },
    { key: "relationship", label: "Relationship" },
    { key: "conversations", label: "Conversations" },
    { key: "interview", label: "Interview" },
  ];

  let content: React.ReactNode;
  // (moved earlier)

  if (activeTab === "info") {
    content = (
      <InformationTab
        agent={agent}
        fullProfile={fullProfile}
        loadingProfile={loadingProfile}
      />
    );
  } else if (activeTab === "plan") {
    content = <PlanTab agent={agent} apiBase={apiBase} />;
  } else if (activeTab === "memory") {
    content = (
      <MemoryStreamTab
        agentId={agent.id}
        apiBase={apiBase}
        active={activeTab === "memory"}
        fullProfile={fullProfile}
        setFullProfile={setFullProfile}
      />
    );
  } else if (activeTab === "relationship") {
    content = (
      <RelationshipTab
        relationships={(fullProfile as any)?.relationships}
        loading={loadingProfile && !fullProfile}
        onOpenWeb={() => agent && onOpenRelationshipWeb?.(agent.id)}
        onRefresh={refreshRelationships}
      />
    );
  } else if (activeTab === "conversations") {
    content = <ConversationsTab agent={agent} apiBase={apiBase} />;
  } else if (activeTab === "interview") {
    content = <InterviewTab agent={agent} />;
  }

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
          background: "rgba(0,0,0,0.25)",
          backdropFilter: "blur(2px)",
          zIndex: 230,
        }}
      />
      <div
        style={{
          position: "absolute",
          left: "50%",
          top: "50%",
          transform: "translate(-50%, -50%)",
          width: 560,
          height: 640,
          maxWidth: "90vw",
          maxHeight: "88vh",
          background: "rgba(20,28,46,0.88)",
          border: "2px solid rgba(255,255,255,0.35)",
          borderRadius: 26,
          padding: "18px 22px 24px",
          boxShadow: "0 12px 34px rgba(0,0,0,0.55)",
          backdropFilter: "blur(6px)",
          color: "#f4f9ff",
          fontFamily: "system-ui, sans-serif",
          zIndex: 231,
          display: "flex",
          flexDirection: "column",
          overflow: "hidden",
        }}
      >
        {/* Header row with back / tools / close */}
        <div
          style={{
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
            marginBottom: 12,
            flexShrink: 0,
            gap: 10,
          }}
        >
          <button
            onClick={onReturn}
            title="Return to list"
            style={{
              width: 38,
              height: 38,
              background: "rgba(255,255,255,0.10)",
              border: "1px solid rgba(255,255,255,0.45)",
              borderRadius: 12,
              cursor: "pointer",
              position: "relative",
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
              padding: 0,
            }}
          >
            <svg
              width="18"
              height="18"
              viewBox="0 0 18 18"
              fill="none"
              xmlns="http://www.w3.org/2000/svg"
            >
              <path
                d="M10.5 4L6 9l4.5 5"
                stroke="white"
                strokeWidth="2"
                strokeLinecap="round"
                strokeLinejoin="round"
              />
              <path
                d="M6.5 9H14"
                stroke="white"
                strokeWidth="2"
                strokeLinecap="round"
              />
            </svg>
          </button>
          {/* Middle tool buttons */}
          <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
            <button
              onClick={() => agent && onCenter?.(agent)}
              title="Center camera"
              style={{
                minWidth: 46,
                height: 38,
                padding: "0 10px",
                background: "rgba(255,255,255,0.10)",
                border: "1px solid rgba(255,255,255,0.45)",
                borderRadius: 12,
                cursor: "pointer",
                color: "#fff",
                fontSize: 12,
                fontWeight: 600,
                letterSpacing: 0.5,
              }}
            >
              Center
            </button>
            <button
              onClick={() => agent && onToggleTrack?.(agent)}
              title={
                trackingId === agent?.id ? "Stop tracking" : "Track this agent"
              }
              style={{
                minWidth: 46,
                height: 38,
                padding: "0 10px",
                background:
                  trackingId === agent?.id
                    ? "rgba(99,255,180,0.25)"
                    : "rgba(255,255,255,0.10)",
                border: "1px solid rgba(255,255,255,0.55)",
                borderRadius: 12,
                cursor: "pointer",
                color: "#fff",
                fontSize: 12,
                fontWeight: 600,
                letterSpacing: 0.5,
              }}
            >
              {trackingId === agent?.id ? "Tracking" : "Track"}
            </button>
            <button
              onClick={() => agent && onPrevAgent?.(agent.id)}
              title="Previous agent (loop)"
              style={{
                width: 38,
                height: 38,
                background: "rgba(255,255,255,0.10)",
                border: "1px solid rgba(255,255,255,0.45)",
                borderRadius: 12,
                cursor: "pointer",
                color: "#fff",
                fontSize: 16,
                fontWeight: 600,
              }}
            >
              &lt;
            </button>
            <button
              onClick={() => agent && onNextAgent?.(agent.id)}
              title="Next agent (loop)"
              style={{
                width: 38,
                height: 38,
                background: "rgba(255,255,255,0.10)",
                border: "1px solid rgba(255,255,255,0.45)",
                borderRadius: 12,
                cursor: "pointer",
                color: "#fff",
                fontSize: 16,
                fontWeight: 600,
              }}
            >
              &gt;
            </button>
          </div>
          <button
            onClick={onClose}
            title="Close"
            style={{
              width: 38,
              height: 38,
              background: "rgba(255,255,255,0.10)",
              border: "1px solid rgba(255,255,255,0.45)",
              borderRadius: 12,
              cursor: "pointer",
              fontSize: 20,
              fontWeight: 600,
              color: "#fff",
              lineHeight: "32px",
            }}
          >
            ✕
          </button>
        </div>
        {/* Simple tab buttons */}
        <div style={{ display: "flex", gap: 6, marginBottom: 12 }}>
          {tabs.map((t) => (
            <button
              key={t.key}
              onClick={() => setActiveTab(t.key)}
              style={{
                background:
                  activeTab === t.key
                    ? "rgba(255,255,255,0.25)"
                    : "rgba(255,255,255,0.08)",
                border: "1px solid rgba(255,255,255,0.4)",
                color: "#fff",
                padding: "8px 12px",
                cursor: "pointer",
                borderRadius: 10,
                fontSize: 11,
                fontWeight: 600,
                letterSpacing: 0.5,
              }}
            >
              {t.label}
            </button>
          ))}
        </div>
        <div style={{ display: "flex", flex: 1, minHeight: 0, gap: 16 }}>
          <div style={{ flex: 1, display: "flex", flexDirection: "column", minHeight: 0, overflow: "hidden" }}>{content}</div>
          <div
            style={{
              width: 170,
              flexShrink: 0,
              display: "flex",
              flexDirection: "column",
              alignItems: "center",
              gap: 8,
            }}
          >
            <div
              style={{
                width: "100%",
                aspectRatio: "3/4",
                background: "linear-gradient(135deg,#4a5568,#6b7280)",
                borderRadius: 16,
                display: "flex",
                alignItems: "center",
                justifyContent: "center",
                overflow: "hidden",
              }}
            >
              <img
                src={`/assets/textures/agents/${agent.name}/${agent.name}_front.png`}
                alt={agent.name}
                style={{
                  width: "100%",
                  height: "100%",
                  objectFit: "contain",
                  imageRendering: "pixelated",
                }}
              />
            </div>
            <div style={{ fontSize: 13, fontWeight: 600, textAlign: "center" }}>
              {agent.name}
            </div>
          </div>
        </div>
      </div>
    </>
  );
};
