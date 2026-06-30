import { useState, useEffect, useRef, useCallback } from "react";
import type { AgentRenderState, FacingDirection } from "../types/agent";
import { calculateFacingDirection } from "../types/agent";
import { AGENT_COLORS } from "../world/agent/agentConfig";

/**
 * Options for the useAgentsRenderer hook.
 */
export interface UseAgentsRendererOptions {
  /** API base URL */
  apiBase?: string;
  /** Polling interval for agent list (ms) */
  pollIntervalMs?: number;
  /** Duration for smooth position interpolation (ms) */
  smoothDuration?: number;
  /** Whether to enable position interpolation */
  enableSmoothing?: boolean;
}

/**
 * Internal state for tracking an agent's interpolation.
 */
interface AgentInterpolationState {
  id: number;
  /** Current smooth visual position */
  smooth: [number, number];
  /** Target position from backend */
  target: [number, number];
  facing: FacingDirection;
  actionState: string;
  actionIcon: string;
  name: string;
  age: number;
  color: string;
}

/**
 * Hook that manages rendering state for all agents.
 * Polls the backend for agent positions and provides smooth interpolation.
 */
export function useAgentsRenderer({
  apiBase = "/api",
  pollIntervalMs = 500,
  smoothDuration = 300,
  enableSmoothing = true,
}: UseAgentsRendererOptions = {}) {
  const [agents, setAgents] = useState<AgentRenderState[]>([]);
  const interpolationRef = useRef<Map<number, AgentInterpolationState>>(new Map());
  const animationFrameRef = useRef<number | null>(null);
  const lastFrameTimeRef = useRef<number>(Date.now());

  /**
   * Fetch all agents and their positions from the backend.
   */
  const fetchAgents = useCallback(async () => {
    try {
      const resp = await fetch(`${apiBase}/agent/render-state`);
      if (!resp.ok) return;
      const json = await resp.json();
      const list = json?.data || [];
      if (!Array.isArray(list)) return;

      const results = list
        .map((ag: any) => {
          const pos = ag?.current_position;
          if (!Array.isArray(pos) || pos.length < 2) return null;

          const [cx, cy] = pos.map((n: any) => parseInt(n, 10));
          if (isNaN(cx) || isNaN(cy) || cx < 0 || cy < 0) return null;

          const stateRaw = (ag.action_state || "").toString().toLowerCase();
          const color = AGENT_COLORS[stateRaw] || AGENT_COLORS.default || "#ffeb3b";

          return {
            id: ag.user_id,
            name: ag.name,
            age: ag.age ?? 0,
            x: cx,
            y: cy,
            actionState: stateRaw,
            actionIcon: (ag.action_icon || "").toString(),
            color,
          };
        })
        .filter(Boolean);

      // Update interpolation state
      for (const agent of results) {
        if (!agent) continue;
        
        const existing = interpolationRef.current.get(agent.id);
        const newPos: [number, number] = [agent.x, agent.y];
        
        if (existing) {
          // Check if position changed
          if (existing.target[0] !== newPos[0] || existing.target[1] !== newPos[1]) {
            const dx = newPos[0] - existing.target[0];
            const dy = newPos[1] - existing.target[1];
            const facing = calculateFacingDirection(dx, dy);
            existing.target = newPos;
            existing.facing = facing;
          }
          // Always update metadata
          existing.actionState = agent.actionState;
          existing.actionIcon = agent.actionIcon;
          existing.name = agent.name;
          existing.age = agent.age;
          existing.color = agent.color;
        } else {
          // New agent — snap to position immediately
          interpolationRef.current.set(agent.id, {
            id: agent.id,
            smooth: [agent.x, agent.y],
            target: newPos,
            facing: "south",
            actionState: agent.actionState,
            actionIcon: agent.actionIcon,
            name: agent.name,
            age: agent.age,
            color: agent.color,
          });
        }
      }

      // Remove agents that no longer exist
      const currentIds = new Set(results.filter(Boolean).map((a) => a!.id));
      for (const [id] of interpolationRef.current) {
        if (!currentIds.has(id)) {
          interpolationRef.current.delete(id);
        }
      }
    } catch (error) {
      console.error("[AgentsRenderer] Failed to fetch agents:", error);
    }
  }, [apiBase]);

  /**
   * Update smooth positions using exponential damping ("chase" model).
   * Each frame, the visual position moves a fraction of the remaining
   * distance toward the target, producing continuous glide with no hard edges.
   */
  const updateSmoothPositions = useCallback(() => {
    const now = Date.now();
    const dt = Math.min(now - lastFrameTimeRef.current, 50); // cap to avoid jumps on tab-restore
    lastFrameTimeRef.current = now;

    // Damping factor: fraction of gap closed per ms.
    // Higher = snappier, lower = silkier. 0.008 ≈ 120 ms half-life.
    const lerpSpeed = enableSmoothing ? 0.008 : 1;
    const factor = 1 - Math.exp(-lerpSpeed * dt); // frame-rate independent
    const SNAP_THRESHOLD = 0.005; // snap when within this many tiles

    const newAgents: AgentRenderState[] = [];

    for (const [, state] of interpolationRef.current) {
      let smoothX: number;
      let smoothY: number;
      let isMoving = false;

      const dx = state.target[0] - state.smooth[0];
      const dy = state.target[1] - state.smooth[1];
      const dist = Math.abs(dx) + Math.abs(dy);

      if (dist > SNAP_THRESHOLD) {
        isMoving = true;
        smoothX = state.smooth[0] + dx * factor;
        smoothY = state.smooth[1] + dy * factor;
        state.smooth[0] = smoothX;
        state.smooth[1] = smoothY;
      } else {
        smoothX = state.target[0];
        smoothY = state.target[1];
        state.smooth[0] = smoothX;
        state.smooth[1] = smoothY;
      }

      newAgents.push({
        id: state.id,
        name: state.name,
        age: state.age,
        x: state.target[0],
        y: state.target[1],
        action_state: state.actionState,
        action_icon: state.actionIcon,
        color: state.color,
        smoothX,
        smoothY,
        isMoving,
        facing: state.facing,
      });
    }

    setAgents(newAgents);
    animationFrameRef.current = requestAnimationFrame(updateSmoothPositions);
  }, [enableSmoothing]);

  // Start polling and animation loop
  useEffect(() => {
    let cancelled = false;

    // Initial fetch
    fetchAgents();

    // Start polling
    const pollTimer = setInterval(() => {
      if (!cancelled) {
        fetchAgents();
      }
    }, pollIntervalMs);

    // Start animation loop
    updateSmoothPositions();

    return () => {
      cancelled = true;
      clearInterval(pollTimer);
      if (animationFrameRef.current) {
        cancelAnimationFrame(animationFrameRef.current);
      }
    };
  }, [fetchAgents, pollIntervalMs, updateSmoothPositions]);

  return {
    /** Current render state for all agents */
    agents,
    /** Force a refresh of agent data */
    refresh: fetchAgents,
    /** Number of agents being tracked */
    count: agents.length,
  };
}
