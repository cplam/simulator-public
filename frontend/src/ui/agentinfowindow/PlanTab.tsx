import React, { useEffect, useState } from "react";
import { AgentInfoData } from "./types.ts";

export const PlanTab: React.FC<{ agent: AgentInfoData; apiBase?: string }> = ({ agent, apiBase = "" }) => {
  const [loading, setLoading] = useState(false);
  const [data, setData] = useState<any>(null);
  const agentId = agent.id;

  useEffect(() => {
    let cancelled = false;
    const fetchField = async (field: string) => {
      setLoading(true);
      try {
        const r = await fetch(`${apiBase}/agent/${agentId}/${field}`);
        const js = await r.json();
        if (cancelled) return;
        const value = js?.data?.value;
        setData(value ?? null);
      } catch {
        if (!cancelled) setData(null);
      } finally {
        if (!cancelled) setLoading(false);
      }
    };
    if (!agentId) return;
    fetchField("todo");
    return () => {
      cancelled = true;
    };
  }, [agentId, apiBase]);

  const renderTodoList = (items: any) => {
    // Handle string type (new format)
    if (typeof items === "string") {
      if (!items.trim()) {
        return <div style={{ opacity: 0.6 }}>—</div>;
      }
      return (
        <div style={{ fontSize: 13, lineHeight: 1.6, whiteSpace: "pre-wrap", wordBreak: "break-word" }}>
          {items}
        </div>
      );
    }

    // Handle array type (legacy format, if any)
    if (Array.isArray(items)) {
      if (items.length === 0) {
        return <div style={{ opacity: 0.6 }}>—</div>;
      }
      return (
        <ul style={{ margin: 0, paddingLeft: 16 }}>
          {items.map((it: any, i: number) => (
            <li key={i} style={{ marginBottom: 4 }}>
              {typeof it === "string" ? it : it?.name ?? JSON.stringify(it)}
            </li>
          ))}
        </ul>
      );
    }

    // Handle object type (legacy format, if any)
    if (items && typeof items === "object") {
      return (
        <ul style={{ margin: 0, paddingLeft: 16 }}>
          {Object.keys(items).map((k) => (
            <li key={k} style={{ marginBottom: 4 }}>
              {k}: {String((items as any)[k])}
            </li>
          ))}
        </ul>
      );
    }

    return <div style={{ opacity: 0.6 }}>—</div>;
  };

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
      <div style={{ fontSize: 12, opacity: 0.7 }}>Agent {agentId} — Todo List</div>
      <div style={{ fontSize: 13, opacity: 0.85 }}>
        {loading ? <div style={{ opacity: 0.6 }}>Loading...</div> : renderTodoList(data)}
      </div>
    </div>
  );
};
