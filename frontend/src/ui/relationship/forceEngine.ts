// Force (physics) engine extracted from RelationshipWebWindow for reuse & cleanliness.
// Provides a single applyForces function operating on mutable position & velocity maps.

import { VELOCITY_DAMPING } from "./simulationConstants";

export interface Vec2 {
  x: number;
  y: number;
}
export interface Velocity {
  vx: number;
  vy: number;
}

export interface ForceParams {
  centerStrength: number;
  repulsionStrength: number;
  linkStrength: number;
  linkDistance: number;
  enableForces: boolean;
}

export interface NodeLike {
  user_id: number;
}
export interface EdgeLike {
  source: number | NodeLike;
  target: number | NodeLike;
}

export interface ForceContext {
  positions: Record<number, Vec2>; // mutated in-place
  velocities: Record<number, Velocity>; // mutated in-place
}

function getId(ref: number | NodeLike): number {
  if (typeof ref === "number") return ref;
  return (ref as NodeLike).user_id;
}

/**
 * Apply one physics integration step.
 * - Mutates ctx.positions & ctx.velocities in-place.
 * - O(N^2) repulsion intended for small/medium graphs.
 */
export function applyForces(
  ctx: ForceContext,
  nodes: NodeLike[],
  edges: EdgeLike[],
  params: ForceParams,
  dt: number,
) {
  if (!params.enableForces || !nodes.length) return;
  const { positions: pos, velocities: vel } = ctx;
  const { repulsionStrength, linkStrength, linkDistance, centerStrength } =
    params;

  // Ensure velocity records
  for (let i = 0; i < nodes.length; i++) {
    const id = nodes[i].user_id;
    if (!vel[id]) vel[id] = { vx: 0, vy: 0 };
    if (!pos[id]) pos[id] = { x: 0, y: 0 }; // fallback safety
  }

  // Repulsion (simple O(N^2))
  for (let i = 0; i < nodes.length; i++) {
    const a = nodes[i];
    const pa = pos[a.user_id];
    if (!pa) continue;
    for (let j = i + 1; j < nodes.length; j++) {
      const b = nodes[j];
      const pb = pos[b.user_id];
      if (!pb) continue;
      let dx = pb.x - pa.x;
      let dy = pb.y - pa.y;
      let dist2 = dx * dx + dy * dy;
      if (dist2 < 0.01) {
        dx = (Math.random() - 0.5) * 0.01;
        dy = (Math.random() - 0.5) * 0.01;
        dist2 = dx * dx + dy * dy;
      }
      const dist = Math.sqrt(dist2);
      const forceMag = repulsionStrength / dist2; // k / r^2
      const fx = (forceMag * dx) / dist;
      const fy = (forceMag * dy) / dist;
      vel[a.user_id].vx -= fx;
      vel[a.user_id].vy -= fy;
      vel[b.user_id].vx += fx;
      vel[b.user_id].vy += fy;
    }
  }

  // Spring forces (treat directed edges as undirected for physics)
  for (let i = 0; i < edges.length; i++) {
    const e = edges[i];
    const sId = getId(e.source);
    const tId = getId(e.target);
    const ps = pos[sId];
    const pt = pos[tId];
    if (!ps || !pt) continue;
    const dx = pt.x - ps.x;
    const dy = pt.y - ps.y;
    const dist = Math.sqrt(dx * dx + dy * dy) || 0.0001;
    const diff = dist - linkDistance; // stretched if positive
    const force = linkStrength * diff;
    const fx = (force * dx) / dist;
    const fy = (force * dy) / dist;
    vel[sId].vx += fx;
    vel[sId].vy += fy;
    vel[tId].vx -= fx;
    vel[tId].vy -= fy;
  }

  // Center pull
  if (centerStrength > 0) {
    for (let i = 0; i < nodes.length; i++) {
      const id = nodes[i].user_id;
      const p = pos[id];
      if (!p) continue;
      vel[id].vx += -p.x * centerStrength;
      vel[id].vy += -p.y * centerStrength;
    }
  }

  // Integrate + damping
  for (let i = 0; i < nodes.length; i++) {
    const id = nodes[i].user_id;
    const v = vel[id];
    const p = pos[id];
    if (!v || !p) continue;
    p.x += v.vx * dt;
    p.y += v.vy * dt;
    v.vx *= VELOCITY_DAMPING;
    v.vy *= VELOCITY_DAMPING;
  }
}
