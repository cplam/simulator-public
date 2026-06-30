import React, { useEffect, useState, useCallback, useRef } from "react";
// d3-force removed; using custom incremental layout
import {
  edgeColor,
  edgeWidth,
  btnStyle,
  overlayMsg,
  DEFAULT_FILTER_DEPTH,
  MAX_FILTER_DEPTH,
  FOCUS_ANIM_DURATION,
  FOCUS_SCALE,
  BIDIRECTIONAL_OFFSET,
  DEFAULT_CENTER_STRENGTH,
  DEFAULT_REPULSION_STRENGTH,
  DEFAULT_LINK_STRENGTH,
  DEFAULT_LINK_DISTANCE,
} from "./constants";
import { applyForces } from "./forceEngine";
import {
  IDLE_SOFT_THRESHOLD_MS,
  IDLE_HARD_THRESHOLD_MS,
  IDLE_SPEED_THRESHOLD,
  SLOW_MODE_INTERVAL_MS,
} from "./simulationConstants";
import ParameterPanel from "./ParameterPanel";
import { radialDegreeLayerLayout } from "./relationshipLayout";

interface AgentSummaryLite {
  user_id: number;
  name: string;
}

interface RelationshipEdgeRaw {
  source: number; // user_id
  target: number; // user_id
  score?: number; // -1..1
  type?: string;
}

interface RelationshipEdgeSim extends RelationshipEdgeRaw {
  // d3 force layout will mutate these with link force
}

interface RelationshipWebWindowProps {
  open: boolean;
  onClose: () => void;
  apiBase: string;
  focusAgentId?: number | null; // optional initial focus when opening
}

interface GraphData {
  nodes: AgentSummaryLite[];
  edges: RelationshipEdgeSim[];
}

// (edgeColor, edgeWidth moved to constants.ts)

export const RelationshipWebWindow: React.FC<RelationshipWebWindowProps> = ({
  open,
  onClose,
  apiBase,
  focusAgentId,
}) => {
  const [graph, setGraph] = useState<GraphData>({ nodes: [], edges: [] });
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [hoverNode, setHoverNode] = useState<number | null>(null);
  const [focusedNodeId, setFocusedNodeId] = useState<number | null>(null); // persistent highlight
  const [filterAgentId, setFilterAgentId] = useState<number | null>(null);
  const [filterDepth, setFilterDepth] = useState<number>(DEFAULT_FILTER_DEPTH); // BFS depth limit
  const [showParams, setShowParams] = useState<boolean>(true);
  // ---- Force simulation parameters ----
  const [centerStrength, setCenterStrength] = useState<number>(
    DEFAULT_CENTER_STRENGTH,
  ); // center pull strength
  const [repulsionStrength, setRepulsionStrength] = useState<number>(
    DEFAULT_REPULSION_STRENGTH,
  ); // node repulsion strength
  const [linkStrength, setLinkStrength] = useState<number>(
    DEFAULT_LINK_STRENGTH,
  ); // spring (edge) stiffness
  const [linkDistance, setLinkDistance] = useState<number>(
    DEFAULT_LINK_DISTANCE,
  ); // target edge length
  const [enableForces, setEnableForces] = useState<boolean>(true);
  // search bar state
  const [searchTerm, setSearchTerm] = useState("");
  const [showSuggestions, setShowSuggestions] = useState(false);
  const [highlightIndex, setHighlightIndex] = useState(-1);
  // (multi-select removed) Only single node filter maintained

  // viewport state
  const [scale, setScale] = useState(1);
  const [offset, setOffset] = useState({ x: 0, y: 0 });
  const targetOffsetRef = useRef<{ x: number; y: number } | null>(null);
  const animFrameRef = useRef<number | null>(null);
  const animStartRef = useRef<number>(0);
  const containerRef = useRef<HTMLDivElement | null>(null);
  const isPanningRef = useRef(false);
  const panStartRef = useRef({ x: 0, y: 0 });
  const panOriginRef = useRef({ x: 0, y: 0 });
  const draggingNodeIdRef = useRef<number | null>(null);

  // Node positions (no force simulation now)
  const nodePosRef = useRef<Record<number, { x: number; y: number }>>({});
  const finalLayoutRef = useRef<Record<number, { x: number; y: number }>>({}); // target layout positions
  const orderRef = useRef<number[]>([]); // order of appearance (same as layered order)
  const progressRef = useRef<Record<number, number>>({}); // 0..1 per node animation progress
  const layoutAnimFrameRef = useRef<number | null>(null);
  const [tickVersion, setTickVersion] = useState(0); // trigger re-render
  const [simPaused, setSimPaused] = useState(false); // hard pause after long idle
  const [slowMode, setSlowMode] = useState(false); // reduced update frequency during soft idle
  const simPausedRef = useRef(false);
  const slowModeRef = useRef(false);
  const lastInteractionRef = useRef<number>(performance.now());
  const prevNodeCountRef = useRef(0);

  const NODE_APPEAR_DELAY = 70; // ms between node starts
  const NODE_APPEAR_DURATION = 520; // ms each node animation duration

  const cancelLayoutAnimation = () => {
    if (layoutAnimFrameRef.current) {
      cancelAnimationFrame(layoutAnimFrameRef.current);
      layoutAnimFrameRef.current = null;
    }
  };

  const startLayoutAnimation = useCallback(() => {
    cancelLayoutAnimation();
    const center = { x: 0, y: 0 };
    // 初始化所有節點位置於中心，進度 0
    Object.keys(finalLayoutRef.current).forEach((k) => {
      const id = Number(k);
      nodePosRef.current[id] = { ...center };
      progressRef.current[id] = 0;
    });
    setTickVersion((v) => v + 1);
    const start = performance.now();
    const ordered = orderRef.current;
    const easeOutCubic = (t: number) => 1 - Math.pow(1 - t, 3);
    const step = (now: number) => {
      let allDone = true;
      for (let i = 0; i < ordered.length; i++) {
        const id = ordered[i];
        const nodeStart = start + i * NODE_APPEAR_DELAY;
        const raw = (now - nodeStart) / NODE_APPEAR_DURATION;
        const p = Math.min(1, Math.max(0, raw));
        if (p < 1) allDone = false;
        const eased = easeOutCubic(p);
        progressRef.current[id] = p;
        const target = finalLayoutRef.current[id];
        if (target) {
          nodePosRef.current[id] = {
            x: center.x + (target.x - center.x) * eased,
            y: center.y + (target.y - center.y) * eased,
          };
        }
      }
      setTickVersion((v) => v + 1);
      if (!allDone) {
        layoutAnimFrameRef.current = requestAnimationFrame(step);
      } else {
        layoutAnimFrameRef.current = null;
      }
    };
    layoutAnimFrameRef.current = requestAnimationFrame(step);
  }, []);

  const recomputeLayout = useCallback(
    (animate: boolean) => {
      cancelLayoutAnimation();
      if (!graph.nodes.length) {
        nodePosRef.current = {};
        finalLayoutRef.current = {};
        orderRef.current = [];
        setTickVersion((v) => v + 1);
        return;
      }
      // 取得度數分層佈局
      const positions = radialDegreeLayerLayout(graph.nodes, graph.edges, {
        baseRadius: 90,
        layerGap: 150,
        minArcLen: 95,
        centerSingleFirst: true,
      });
      finalLayoutRef.current = positions;
      // 依照半徑分層順序建立顯示次序（以距離中心半徑排序，其次 user_id）
      orderRef.current = Object.keys(positions)
        .map((k) => ({
          id: Number(k),
          r: Math.hypot(positions[Number(k)].x, positions[Number(k)].y),
        }))
        .sort((a, b) => a.r - b.r || a.id - b.id)
        .map((o) => o.id);
      if (!animate) {
        nodePosRef.current = { ...positions };
        Object.keys(positions).forEach((k) => {
          progressRef.current[Number(k)] = 1;
        });
        setTickVersion((v) => v + 1);
      } else {
        startLayoutAnimation();
      }
    },
    [graph.nodes, graph.edges, startLayoutAnimation],
  );

  // ---------------- Force Simulation Loop ----------------
  // We run a lightweight custom physics integrator on top of (or after) initial radial layout.
  // Positions stored in nodePosRef; velocities maintained separately.
  const velocitiesRef = useRef<Record<number, { vx: number; vy: number }>>({});
  const simFrameRef = useRef<number | null>(null);
  const lastSimTimeRef = useRef<number | null>(null);

  const stepForces = useCallback(
    (dt: number) => {
      if (layoutAnimFrameRef.current) return;
      if (!enableForces) return;
      applyForces(
        { positions: nodePosRef.current, velocities: velocitiesRef.current },
        graph.nodes,
        graph.edges as any,
        {
          centerStrength,
          repulsionStrength,
          linkStrength,
          linkDistance,
          enableForces,
        },
        dt,
      );
    },
    [
      graph.nodes,
      graph.edges,
      centerStrength,
      repulsionStrength,
      linkStrength,
      linkDistance,
      enableForces,
    ],
  );

  const runSimulation = useCallback(() => {
    if (simFrameRef.current) cancelAnimationFrame(simFrameRef.current);
    const SLOW_INTERVAL = SLOW_MODE_INTERVAL_MS;
    let lastSlowStep = performance.now();
    const loop = (ts: number) => {
      if (simPausedRef.current) return; // fully paused
      if (lastSimTimeRef.current == null) lastSimTimeRef.current = ts;
      const dtMs = ts - lastSimTimeRef.current;
      lastSimTimeRef.current = ts;
      const idleElapsed = ts - lastInteractionRef.current;
      const needStep =
        !slowModeRef.current || ts - lastSlowStep >= SLOW_INTERVAL;
      if (enableForces && needStep) {
        const dt = Math.min(60, dtMs) / 1000;
        stepForces(dt);
        lastSlowStep = ts;
        if (!layoutAnimFrameRef.current) {
          // compute average speed
          let sum = 0;
          let c = 0;
          const vel = velocitiesRef.current;
          graph.nodes.forEach((n) => {
            const v = vel[n.user_id];
            if (v) {
              sum += Math.hypot(v.vx, v.vy);
              c++;
            }
          });
          const avg = c ? sum / c : 0;
          if (
            idleElapsed > IDLE_SOFT_THRESHOLD_MS &&
            avg < IDLE_SPEED_THRESHOLD &&
            !slowModeRef.current
          ) {
            slowModeRef.current = true;
            setSlowMode(true);
          }
          if (
            idleElapsed > IDLE_HARD_THRESHOLD_MS &&
            avg < IDLE_SPEED_THRESHOLD
          ) {
            simPausedRef.current = true;
            setSimPaused(true);
            return; // stop scheduling
          }
          if (avg >= IDLE_SPEED_THRESHOLD) {
            // motion => treat as interaction
            lastInteractionRef.current = ts;
            if (slowModeRef.current) {
              slowModeRef.current = false;
              setSlowMode(false);
            }
          }
        }
      }
      setTickVersion((v) => v + 1);
      simFrameRef.current = requestAnimationFrame(loop);
    };
    simFrameRef.current = requestAnimationFrame(loop);
  }, [stepForces, enableForces, graph.nodes]);

  // start/stop simulation when parameters or enable toggle changes
  useEffect(() => {
    runSimulation();
    return () => {
      if (simFrameRef.current) cancelAnimationFrame(simFrameRef.current);
    };
  }, [runSimulation]);

  // Re-seed velocities when layout recomputed (to avoid drift from old positions)
  useEffect(() => {
    velocitiesRef.current = {};
  }, [graph.nodes]);

  // Animate entrance when graph goes from empty to populated
  useEffect(() => {
    if (prevNodeCountRef.current === 0 && graph.nodes.length > 0) {
      recomputeLayout(true);
    }
    prevNodeCountRef.current = graph.nodes.length;
  }, [graph.nodes.length, recomputeLayout]);

  const wakeSimulation = useCallback(() => {
    lastInteractionRef.current = performance.now();
    if (simPausedRef.current || slowModeRef.current) {
      simPausedRef.current = false;
      setSimPaused(false);
      slowModeRef.current = false;
      setSlowMode(false);
      lastSimTimeRef.current = null; // reset baseline
      runSimulation();
    }
  }, [runSimulation]);

  // Wake on parameter or filter changes
  useEffect(() => {
    wakeSimulation();
  }, [
    centerStrength,
    repulsionStrength,
    linkStrength,
    linkDistance,
    enableForces,
    filterAgentId,
    filterDepth,
    wakeSimulation,
  ]);

  const resetView = useCallback(
    (animate: boolean = false) => {
      setScale(1);
      setOffset({ x: 0, y: 0 });
      setFilterAgentId(null);
      recomputeLayout(animate);
      // 保證重置也會喚醒模擬（若已 idle 暫停）
      if (typeof wakeSimulation === "function") wakeSimulation();
    },
    [recomputeLayout, wakeSimulation],
  );

  // Fetch graph data when open
  useEffect(() => {
    if (!open) return;
    let cancelled = false;
    setLoading(true);
    setError(null);
    (async () => {
      try {
        const aggUrl = `${apiBase}/agent/relationships/all`;
        let agentsArr: any[] = [];
        try {
          const aggResp = await fetch(aggUrl, {
            headers: { Accept: "application/json" },
          });
          const ctype = aggResp.headers.get("content-type") || "";
          if (!aggResp.ok) {
            const text = await aggResp.text();
            throw new Error(
              `Aggregate endpoint ${aggResp.status} ${aggResp.statusText}: ${text.slice(0, 140)}`,
            );
          }
          if (!ctype.includes("application/json")) {
            const text = await aggResp.text();
            throw new Error(
              `Aggregate endpoint returned non-JSON (${ctype || "unknown"}): ${text.slice(0, 140)}`,
            );
          }
          const aggJson = await aggResp.json();
          agentsArr = Array.isArray(aggJson?.data?.agents)
            ? aggJson.data.agents
            : [];
        } catch (aggErr: any) {
          // Fallback: build via per-agent calls (slower) so UI still works
          console.warn(
            "[RelationshipWeb] aggregate fetch failed, attempting fallback. Reason:",
            aggErr?.message,
          );
          try {
            const listResp = await fetch(`${apiBase}/agent/`);
            const listJson = await listResp.json().catch(() => ({}));
            const baseList: any[] = Array.isArray(listJson?.data)
              ? listJson.data
              : [];
            const perAgents: any[] = [];
            // Limit concurrency to avoid flooding backend
            const concurrency = 5;
            let idx = 0;
            async function worker() {
              while (idx < baseList.length) {
                const my = idx++;
                const ag = baseList[my];
                if (!ag || typeof ag.user_id !== "number") continue;
                try {
                  const r = await fetch(
                    `${apiBase}/agent/${ag.user_id}/relationships`,
                  );
                  const js = await r.json().catch(() => ({}));
                  const value =
                    js?.data?.value ??
                    js?.data?.fields?.relationships ??
                    js?.data?.value?.relationships;
                  perAgents.push({
                    user_id: ag.user_id,
                    name: ag.name,
                    relationships: value || {},
                  });
                } catch {}
              }
            }
            const workers = Array.from(
              { length: Math.min(concurrency, baseList.length) },
              () => worker(),
            );
            await Promise.all(workers);
            agentsArr = perAgents;
            if (!agentsArr.length) throw aggErr; // rethrow original if still empty (will surface as full error)
            // If fallback succeeded we do NOT set overlay error; only log.
            console.warn(
              "[RelationshipWeb] fallback relationship build succeeded; aggregate endpoint still failing.",
            );
          } catch (fallbackErr: any) {
            throw aggErr; // keep original aggregate error for clarity
          }
        }

        const nodes: AgentSummaryLite[] = agentsArr.map((a: any) => ({
          user_id: a.user_id,
          name: a.name,
        }));
        const nameToId = new Map(nodes.map((n) => [n.name, n.user_id]));
        const edges: RelationshipEdgeRaw[] = [];
        agentsArr.forEach((a: any) => {
          const rels = a.relationships || {};
          Object.entries<any>(rels).forEach(([targetName, rel]) => {
            const targetId = nameToId.get(targetName);
            if (!targetId || targetId === a.user_id) return;
            edges.push({
              source: a.user_id,
              target: targetId,
              score:
                typeof rel?.relationship_score === "number"
                  ? rel.relationship_score
                  : undefined,
              type:
                typeof rel?.relationship_type === "string"
                  ? rel.relationship_type
                  : undefined,
            });
          });
        });
        if (!cancelled) setGraph({ nodes, edges });
      } catch (e: any) {
        if (!cancelled) {
          const msg = e?.message || "Failed to load relationship web";
          setError(
            msg.includes("Unexpected token")
              ? `Aggregate endpoint not returning JSON (maybe 404 / server not restarted). Raw: ${msg}`
              : msg,
          );
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [open, apiBase]);

  // Reset view when reopened (also re-layout)
  useEffect(() => {
    if (open) {
      resetView(false); // 開窗時不做動畫，只是初始化
    }
  }, [open, resetView]);

  // External focus (center on node) event listener
  useEffect(() => {
    if (!open) return;
    const handler = (e: any) => {
      const id = e?.detail?.user_id;
      if (!id) return;
      // attempt focus after layout ticks
      let tries = 0;
      const attempt = () => {
        const p = nodePosRef.current[id];
        if (p) {
          setFocusedNodeId(id);
          // smooth animation towards target offset
          // target scale is fixed
          const startScale = scale;
          const targetScale = FOCUS_SCALE;
          const current = { ...offset };
          const target = { x: -p.x * targetScale, y: -p.y * targetScale };
          targetOffsetRef.current = target;
          if (animFrameRef.current) cancelAnimationFrame(animFrameRef.current);
          animStartRef.current = performance.now();
          const duration = FOCUS_ANIM_DURATION; // ms
          const easeOutCubic = (t: number) => 1 - Math.pow(1 - t, 3);
          const step = (now: number) => {
            const t = Math.min(1, (now - animStartRef.current) / duration);
            const k = easeOutCubic(t);
            setOffset({
              x: current.x + (target.x - current.x) * k,
              y: current.y + (target.y - current.y) * k,
            });
            setScale(startScale + (targetScale - startScale) * k);
            if (t < 1) {
              animFrameRef.current = requestAnimationFrame(step);
            } else {
              animFrameRef.current = null;
            }
          };
          animFrameRef.current = requestAnimationFrame(step);
          return;
        }
        if (tries < 20) {
          tries++;
          setTimeout(attempt, 120);
        }
      };
      attempt();
    };
    window.addEventListener("relationship-web-focus-agent", handler as any);
    return () =>
      window.removeEventListener(
        "relationship-web-focus-agent",
        handler as any,
      );
  }, [open, scale, offset]);

  // Initial focusAgentId
  useEffect(() => {
    if (open && focusAgentId) {
      const evt = new CustomEvent("relationship-web-focus-agent", {
        detail: { user_id: focusAgentId },
      });
      window.dispatchEvent(evt);
    }
  }, [open, focusAgentId]);

  // Wheel zoom
  const onWheel = useCallback(
    (e: React.WheelEvent) => {
      e.preventDefault();
      const rect = containerRef.current?.getBoundingClientRect();
      if (!rect) return;
      const mouseX = e.clientX - rect.left - rect.width / 2 - offset.x;
      const mouseY = e.clientY - rect.top - rect.height / 2 - offset.y;
      const delta = e.deltaY < 0 ? 1.1 : 0.9;
      const newScale = Math.min(4, Math.max(0.25, scale * delta));
      // Adjust offset so zoom centers around mouse
      const factor = newScale / scale - 1;
      setOffset((o) => ({
        x: o.x - mouseX * factor,
        y: o.y - mouseY * factor,
      }));
      setScale(newScale);
      wakeSimulation();
    },
    [scale, offset, wakeSimulation],
  );

  // Pan handlers
  const onPointerDown = useCallback(
    (e: React.PointerEvent) => {
      if (e.button !== 0) return;
      isPanningRef.current = true;
      panStartRef.current = { x: e.clientX, y: e.clientY };
      panOriginRef.current = { ...offset };
      wakeSimulation();
    },
    [offset, wakeSimulation],
  );
  const onPointerMove = useCallback((e: React.PointerEvent) => {
    if (!isPanningRef.current) return;
    const dx = e.clientX - panStartRef.current.x;
    const dy = e.clientY - panStartRef.current.y;
    setOffset({
      x: panOriginRef.current.x + dx,
      y: panOriginRef.current.y + dy,
    });
  }, []);
  const endPan = useCallback(() => {
    isPanningRef.current = false;
  }, []);

  useEffect(() => {
    if (!open) return;
    const onUp = () => {
      isPanningRef.current = false;
      draggingNodeIdRef.current = null;
    };
    const onMove = (e: PointerEvent) => {
      if (draggingNodeIdRef.current != null) {
        const rect = containerRef.current?.getBoundingClientRect();
        if (!rect) return;
        const gx = (e.clientX - rect.left - rect.width / 2 - offset.x) / scale;
        const gy = (e.clientY - rect.top - rect.height / 2 - offset.y) / scale;
        const id = draggingNodeIdRef.current;
        nodePosRef.current[id] = { x: gx, y: gy };
        setTickVersion((v) => v + 1);
        wakeSimulation();
      }
    };
    window.addEventListener("pointerup", onUp);
    window.addEventListener("pointerleave", onUp);
    window.addEventListener("pointermove", onMove);
    return () => {
      window.removeEventListener("pointerup", onUp);
      window.removeEventListener("pointerleave", onUp);
      window.removeEventListener("pointermove", onMove);
    };
  }, [open, offset, scale]);

  if (!open) return null;

  // Recompute layout whenever node list changes (unless during drag)
  useEffect(() => {
    if (open) recomputeLayout(false);
  }, [open, graph.nodes, recomputeLayout]);

  // For hover highlight logic
  const neighborSet = new Set<number>();
  if (hoverNode != null) {
    graph.edges.forEach((e) => {
      if (e.source === hoverNode) neighborSet.add(e.target as number);
      else if (e.target === hoverNode) neighborSet.add(e.source as number);
    });
  }

  // Map from id to pos (force simulation mutated objects live in graph.nodes?)
  // We used internal objects; to keep simple we search in window simulation? Instead we mutated temporary arrays.
  // For the simple approach, we don't store separate; we read positions from a ref of simulation nodes when drawing.
  // Here we reconstruct a map using (any as any) casting; since we created a new object for simulation, graph.nodes objects weren't mutated.
  // For correctness we will keep the latest node positions in a ref updated by simulation via closure.

  // (Simulation code removed)

  const positions = nodePosRef.current;

  const handleNodeAction = (id: number, shift: boolean, dbl: boolean) => {
    // Any single click (no double) clears focused highlight from search
    if (!dbl) {
      if (focusedNodeId != null) setFocusedNodeId(null);
      if (shift) {
        setFilterAgentId((curr) => {
          if (curr === id) {
            return null; // turning off filter keeps current depth value
          }
          return id; // keep depth
        });
      }
      wakeSimulation();
      return; // do not propagate to double-click logic
    }
    // Double click always opens info (relationship tab)
    if (dbl) {
      const evt = new CustomEvent("relationship-web-node-click", {
        detail: { user_id: id, tab: "relationship" },
      });
      window.dispatchEvent(evt);
      wakeSimulation();
      return;
    }
  };
  const handleNodeDragStart = (id: number) => {
    draggingNodeIdRef.current = id;
    isPanningRef.current = false;
    wakeSimulation();
  };

  // Filtering logic with depth (BFS over undirected edges)
  let filteredEdges = graph.edges;
  let filteredNodes = graph.nodes;
  if (filterAgentId != null) {
    const maxDepth = Math.max(1, Math.min(MAX_FILTER_DEPTH, filterDepth));
    const queue: Array<{ id: number; depth: number }> = [
      { id: filterAgentId, depth: 0 },
    ];
    const visited = new Set<number>([filterAgentId]);
    const adjacency = new Map<number, Set<number>>();
    const getEndpoints = (e: any): [number, number] => {
      const s =
        typeof e.source === "object" ? (e.source as any).user_id : e.source;
      const t =
        typeof e.target === "object" ? (e.target as any).user_id : e.target;
      return [s as number, t as number];
    };
    graph.edges.forEach((e) => {
      const [s, t] = getEndpoints(e);
      if (!adjacency.has(s)) adjacency.set(s, new Set());
      if (!adjacency.has(t)) adjacency.set(t, new Set());
      adjacency.get(s)!.add(t);
      adjacency.get(t)!.add(s); // treat as undirected for distance purposes
    });
    while (queue.length) {
      const { id, depth } = queue.shift()!;
      if (depth >= maxDepth) continue;
      const neigh = adjacency.get(id);
      if (!neigh) continue;
      neigh.forEach((nn) => {
        if (!visited.has(nn)) {
          visited.add(nn);
          queue.push({ id: nn, depth: depth + 1 });
        }
      });
    }
    filteredNodes = graph.nodes.filter((n) => visited.has(n.user_id));
    filteredEdges = graph.edges.filter((e) => {
      const [s, t] = getEndpoints(e);
      return visited.has(s) && visited.has(t);
    });
  }

  return (
    <div
      onClick={onClose}
      style={{
        position: "fixed",
        left: 0,
        top: 0,
        width: "100vw",
        height: "100vh",
        background: "rgba(0,0,0,0.45)",
        zIndex: 150,
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        backdropFilter: "blur(2px)",
      }}
    >
      <div
        onClick={(e) => e.stopPropagation()}
        style={{
          width: "70%",
          height: "72%",
          minWidth: 900,
          minHeight: 520,
          background: "#0d1520",
          border: "1px solid rgba(255,255,255,0.15)",
          borderRadius: 14,
          boxShadow: "0 4px 18px rgba(0,0,0,0.4)",
          display: "flex",
          flexDirection: "column",
          fontFamily: "system-ui, sans-serif",
          color: "#d9e8f7",
          position: "relative",
        }}
      >
        <div
          style={{
            padding: "10px 14px",
            display: "flex",
            alignItems: "center",
            gap: 12,
            borderBottom: "1px solid rgba(255,255,255,0.08)",
          }}
        >
          <div style={{ fontWeight: 600, letterSpacing: 0.5, fontSize: 15 }}>
            Relationship Web
          </div>
          {/* Search Bar */}
          <div style={{ position: "relative", width: 260 }}>
            <input
              type="text"
              placeholder="Search agent..."
              value={searchTerm}
              onChange={(e) => {
                setSearchTerm(e.target.value);
                setShowSuggestions(true);
                setHighlightIndex(-1);
              }}
              onFocus={() => {
                if (searchTerm) setShowSuggestions(true);
              }}
              onBlur={() => {
                // small timeout to allow click
                setTimeout(() => setShowSuggestions(false), 160);
              }}
              onKeyDown={(e) => {
                if (!showSuggestions) return;
                const suggestions = graph.nodes
                  .filter(
                    (n) =>
                      searchTerm &&
                      n.name.toLowerCase().includes(searchTerm.toLowerCase()),
                  )
                  .slice(0, 5);
                if (e.key === "ArrowDown") {
                  e.preventDefault();
                  setHighlightIndex((i) =>
                    suggestions.length ? (i + 1) % suggestions.length : -1,
                  );
                } else if (e.key === "ArrowUp") {
                  e.preventDefault();
                  setHighlightIndex((i) =>
                    suggestions.length
                      ? (i - 1 + suggestions.length) % suggestions.length
                      : -1,
                  );
                } else if (e.key === "Enter") {
                  if (highlightIndex >= 0 && suggestions[highlightIndex]) {
                    const ag = suggestions[highlightIndex];
                    const evt = new CustomEvent(
                      "relationship-web-focus-agent",
                      { detail: { user_id: ag.user_id } },
                    );
                    window.dispatchEvent(evt);
                    setSearchTerm(ag.name);
                    setShowSuggestions(false);
                  }
                } else if (e.key === "Escape") {
                  setShowSuggestions(false);
                }
              }}
              style={{
                width: "100%",
                padding: "6px 8px",
                borderRadius: 8,
                border: "1px solid rgba(255,255,255,0.25)",
                background: "#0b1d30",
                color: "#d9e8f7",
                fontSize: 12,
                outline: "none",
              }}
            />
            {showSuggestions && searchTerm && (
              <div
                style={{
                  position: "absolute",
                  top: "100%",
                  left: 0,
                  right: 0,
                  background: "#0d1520",
                  border: "1px solid rgba(255,255,255,0.15)",
                  borderRadius: 8,
                  marginTop: 4,
                  zIndex: 10,
                  boxShadow: "0 4px 12px rgba(0,0,0,0.4)",
                }}
              >
                {graph.nodes
                  .filter((n) =>
                    n.name.toLowerCase().includes(searchTerm.toLowerCase()),
                  )
                  .slice(0, 5)
                  .map((n, idx) => (
                    <div
                      key={n.user_id}
                      onMouseDown={(e) => {
                        // use onMouseDown so it fires before blur
                        e.preventDefault();
                        const evt = new CustomEvent(
                          "relationship-web-focus-agent",
                          { detail: { user_id: n.user_id } },
                        );
                        window.dispatchEvent(evt);
                        setSearchTerm(n.name);
                        setShowSuggestions(false);
                      }}
                      onMouseEnter={() => setHighlightIndex(idx)}
                      style={{
                        padding: "6px 8px",
                        fontSize: 12,
                        cursor: "pointer",
                        background:
                          highlightIndex === idx
                            ? "rgba(80,140,255,0.35)"
                            : "transparent",
                        display: "flex",
                        alignItems: "center",
                        justifyContent: "space-between",
                      }}
                    >
                      <span
                        style={{
                          whiteSpace: "nowrap",
                          overflow: "hidden",
                          textOverflow: "ellipsis",
                          maxWidth: 190,
                        }}
                      >
                        {n.name}
                      </span>
                      <span style={{ opacity: 0.4, fontSize: 10 }}>
                        #{n.user_id}
                      </span>
                    </div>
                  ))}
              </div>
            )}
          </div>
          <div style={{ marginLeft: "auto", display: "flex", gap: 8 }}>
            <button onClick={() => resetView(true)} style={btnStyle}>
              Reset
            </button>
            <button onClick={onClose} style={btnStyle}>
              Close
            </button>
          </div>
        </div>
        <div
          style={{
            flex: 1,
            position: "relative",
            display: "flex",
            minHeight: 0,
          }}
        >
          <ParameterPanel
            showParams={showParams}
            setShowParams={setShowParams}
            filterDepth={filterDepth}
            setFilterDepth={setFilterDepth}
            filterAgentId={filterAgentId}
            setFilterAgentId={setFilterAgentId}
            centerStrength={centerStrength}
            setCenterStrength={setCenterStrength}
            repulsionStrength={repulsionStrength}
            setRepulsionStrength={setRepulsionStrength}
            linkStrength={linkStrength}
            setLinkStrength={setLinkStrength}
            linkDistance={linkDistance}
            setLinkDistance={setLinkDistance}
            enableForces={enableForces}
            setEnableForces={setEnableForces}
            tickVersion={tickVersion}
            simPaused={simPaused}
            slowMode={slowMode}
          />
          {/* Graph Area */}
          <div style={{ flex: 1, position: "relative" }}>
            {loading && <div style={overlayMsg}>Loading relationships...</div>}
            {error && !loading && <div style={overlayMsg}>Error: {error}</div>}
            {!loading && !error && graph.nodes.length === 0 && (
              <div style={overlayMsg}>No agents.</div>
            )}
            {!loading &&
              !error &&
              graph.nodes.length > 0 &&
              graph.edges.length === 0 && (
                <div style={overlayMsg}>No relationships yet.</div>
              )}
            <div
              ref={containerRef}
              onWheel={onWheel}
              onPointerDown={onPointerDown}
              onPointerMove={onPointerMove}
              onPointerUp={endPan}
              style={{
                width: "100%",
                height: "100%",
                overflow: "hidden",
                cursor: isPanningRef.current ? "grabbing" : "grab",
              }}
            >
              <svg width="100%" height="100%" style={{ userSelect: "none" }}>
                <g
                  transform={`translate(${(containerRef.current?.clientWidth || 0) / 2 + offset.x}, ${(containerRef.current?.clientHeight || 0) / 2 + offset.y}) scale(${scale})`}
                >
                  {/* Edges: new bidirectional mechanic.
                    For any reciprocal pair (A,B) with A<B we define theta as the perpendicular vector
                    to the center line from A->B: theta = rotate90CCW(normalized(A->B)).
                    The edge whose source is the larger id node (B->A) is shifted +x along theta for BOTH endpoints.
                    The edge whose source is the smaller id node (A->B) is shifted -x along theta for BOTH endpoints.
                    Single-direction edges are unshifted. */}
                  {(() => {
                    const reciprocalKey = (a: number, b: number) =>
                      a < b ? `${a}-${b}` : `${b}-${a}`;
                    const dirSet = new Set<string>();
                    const reciprocalSet = new Set<string>();
                    // pass 1: record directions
                    filteredEdges.forEach((e) => {
                      const s = e.source as number;
                      const t = e.target as number;
                      dirSet.add(`${s}->${t}`);
                    });
                    // pass 2: detect reciprocal pairs
                    filteredEdges.forEach((e) => {
                      const s = e.source as number;
                      const t = e.target as number;
                      if (dirSet.has(`${t}->${s}`))
                        reciprocalSet.add(reciprocalKey(s, t));
                    });
                    // Precompute perpendicular offset vector per pair using positions of current layout
                    const pairOffset = new Map<
                      string,
                      { ox: number; oy: number }
                    >();
                    reciprocalSet.forEach((key) => {
                      const [aStr, bStr] = key.split("-");
                      const a = Number(aStr);
                      const b = Number(bStr);
                      const pA = positions[a];
                      const pB = positions[b];
                      if (!pA || !pB) return;
                      const dx = pB.x - pA.x;
                      const dy = pB.y - pA.y;
                      const len = Math.sqrt(dx * dx + dy * dy) || 1;
                      const ux = dx / len;
                      const uy = dy / len;
                      // theta = perpendicular (rotate CCW)
                      const tx = -uy;
                      const ty = ux;
                      pairOffset.set(key, {
                        ox: tx * BIDIRECTIONAL_OFFSET,
                        oy: ty * BIDIRECTIONAL_OFFSET,
                      });
                    });

                    return filteredEdges.map((e, idx) => {
                      const s = e.source as number;
                      const t = e.target as number;
                      const pS = positions[s];
                      const pT = positions[t];
                      if (!pS || !pT) return null;
                      const key = reciprocalKey(s, t);
                      const isReciprocal = pairOffset.has(key);
                      let startX = pS.x,
                        startY = pS.y,
                        endX = pT.x,
                        endY = pT.y;
                      if (isReciprocal) {
                        const { ox, oy } = pairOffset.get(key)!;
                        // larger-id source edge = +theta; smaller-id source edge = -theta
                        const sign = s > t ? 1 : -1;
                        startX += ox * sign;
                        startY += oy * sign;
                        endX += ox * sign;
                        endY += oy * sign;
                      }
                      // Directional unit vector AFTER shift for arrowhead
                      const dx = endX - startX;
                      const dy = endY - startY;
                      const len = Math.sqrt(dx * dx + dy * dy) || 1;
                      const ux = dx / len;
                      const uy = dy / len;
                      const arrowLen = 12;
                      const arrowW = 6;
                      const tipX = endX;
                      const tipY = endY;
                      const baseX = tipX - ux * arrowLen;
                      const baseY = tipY - uy * arrowLen;
                      const leftX = baseX - uy * (arrowW / 2);
                      const leftY = baseY + ux * (arrowW / 2);
                      const rightX = baseX + uy * (arrowW / 2);
                      const rightY = baseY - ux * (arrowW / 2);
                      const highlighted =
                        (hoverNode != null &&
                          (s === hoverNode || t === hoverNode)) ||
                        (focusedNodeId != null &&
                          (s === focusedNodeId || t === focusedNodeId));
                      const col = highlighted ? "#ffffff" : edgeColor(e.score);
                      const w = highlighted
                        ? edgeWidth(e.score) + 1
                        : edgeWidth(e.score);
                      return (
                        <g key={idx}>
                          <line
                            x1={startX}
                            y1={startY}
                            x2={endX}
                            y2={endY}
                            stroke={col}
                            strokeWidth={w}
                            strokeLinecap="round"
                            strokeOpacity={0.95}
                          />
                          <polygon
                            points={`${tipX},${tipY} ${leftX},${leftY} ${rightX},${rightY}`}
                            fill={col}
                            opacity={0.95}
                          />
                        </g>
                      );
                    });
                  })()}
                  {/* Nodes */}
                  {filteredNodes.map((n) => {
                    const p = positions[n.user_id];
                    if (!p) return null;
                    const isHover =
                      hoverNode === n.user_id || focusedNodeId === n.user_id;
                    const isNeighbor = neighborSet.has(n.user_id);
                    return (
                      <g
                        key={n.user_id}
                        transform={`translate(${p.x}, ${p.y})`}
                        style={{ cursor: "pointer" }}
                        onClick={(ev) => {
                          if (ev.button === 0)
                            handleNodeAction(n.user_id, ev.shiftKey, false);
                        }}
                        onDoubleClick={(ev) => {
                          if (ev.button === 0)
                            handleNodeAction(n.user_id, ev.shiftKey, true);
                        }}
                        onPointerDown={(ev) => {
                          if (ev.button === 0) {
                            ev.stopPropagation();
                            handleNodeDragStart(n.user_id);
                          }
                        }}
                      >
                        <circle
                          r={isHover ? 11.5 : 8.5}
                          fill={
                            focusedNodeId === n.user_id
                              ? "#fff"
                              : isHover
                                ? "#ffffff"
                                : isNeighbor
                                  ? "#6eb6ff"
                                  : "#4ba3ff"
                          }
                          stroke={
                            focusedNodeId === n.user_id
                              ? "#ffd860"
                              : isHover
                                ? "#fff"
                                : "rgba(255,255,255,0.45)"
                          }
                          strokeWidth={
                            focusedNodeId === n.user_id
                              ? 3
                              : isHover
                                ? 2.2
                                : 1.2
                          }
                          style={{ transition: "all 120ms ease" }}
                          onMouseEnter={() => setHoverNode(n.user_id)}
                          onMouseLeave={() =>
                            setHoverNode((cur) =>
                              cur === n.user_id ? null : cur,
                            )
                          }
                        />
                        <text
                          x={0}
                          y={18}
                          textAnchor="middle"
                          fontSize={11}
                          fill={
                            focusedNodeId === n.user_id
                              ? "#ffd860"
                              : isHover
                                ? "#fff"
                                : "rgba(255,255,255,0.8)"
                          }
                          style={{
                            pointerEvents: "none",
                            fontFamily: "system-ui, sans-serif",
                          }}
                        >
                          {n.name}
                        </text>
                      </g>
                    );
                  })}
                </g>
              </svg>
            </div>
            {/* Legend Overlay (bottom-right) */}
            <div
              style={{
                position: "absolute",
                right: 10,
                bottom: 10,
                background: "rgba(0,0,0,0.38)",
                padding: "8px 10px",
                border: "1px solid rgba(255,255,255,0.18)",
                borderRadius: 10,
                fontSize: 11,
                lineHeight: 1.3,
                pointerEvents: "none",
                backdropFilter: "blur(2px)",
              }}
            >
              <div style={{ opacity: 0.85 }}>Wheel: Zoom</div>
              <div style={{ opacity: 0.85 }}>Drag BG: Pan</div>
              <div style={{ opacity: 0.85 }}>Drag Node: Pin</div>
              <div style={{ opacity: 0.85 }}>Shift+Click: Filter</div>
              <div style={{ opacity: 0.85 }}>Double Click: Info</div>
              {filterAgentId != null && (
                <div style={{ marginTop: 4, opacity: 0.75 }}>
                  Filtered #{filterAgentId} d={filterDepth}
                </div>
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
export default RelationshipWebWindow;
