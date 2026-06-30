// Incremental layout algorithm for the relationship web.
// Procedure:
// 1. Sort agents by ascending user_id.
// 2. Place the first (smallest id) at origin (0,0).
// 3. For the k-th agent (k >= 2, 1-based), compute centroid of already placed (k-1) nodes.
// 4. Place new node at: centroid + (unitFactor * (k-1)) * randomUnitDirection.
//    (k-1 equals number of existing nodes.)
// 5. Return a map user_id -> {x,y}.
// This matches requested mechanic: "draw smallest id first then next based on center + random vector length unit_factor * k".

import { EdgeLike, NodeLike } from "./forceEngine";

export interface LayoutAgentLike {
  user_id: number;
  name: string;
}
export interface Position {
  x: number;
  y: number;
}

// Simple optional seeded RNG (LCG). If seed omitted, uses Math.random.
function makeRng(seed?: number) {
  if (seed == null) return () => Math.random();
  let s = seed >>> 0;
  return () => {
    s = (1664525 * s + 1013904223) >>> 0; // Numerical Recipes LCG
    return (s & 0xffffffff) / 0x100000000;
  };
}

export function incrementalCenterRandomLayout(
  agents: LayoutAgentLike[],
  unitFactor = 70,
  seed?: number,
): Record<number, Position> {
  const pos: Record<number, Position> = {};
  if (!agents.length) return pos;
  const rng = makeRng(seed);
  // Sort ascending by id
  const sorted = [...agents].sort((a, b) => a.user_id - b.user_id);
  pos[sorted[0].user_id] = { x: 0, y: 0 };
  for (let i = 1; i < sorted.length; i++) {
    // i = number of already placed nodes
    let cx = 0,
      cy = 0;
    for (let j = 0; j < i; j++) {
      const p = pos[sorted[j].user_id];
      cx += p.x;
      cy += p.y;
    }
    cx /= i;
    cy /= i;
    const theta = rng() * Math.PI * 2;
    const radius = unitFactor * i; // i equals k (existing count)
    pos[sorted[i].user_id] = {
      x: cx + radius * Math.cos(theta),
      y: cy + radius * Math.sin(theta),
    };
  }
  return pos;
}

// Variant preserving a subset of pinned nodes (by user_id) while recomputing others.
export function incrementalLayoutWithPinned(
  agents: LayoutAgentLike[],
  pinned: Record<number, Position>,
  unitFactor = 70,
  seed?: number,
): Record<number, Position> {
  const rng = makeRng(seed);
  const result: Record<number, Position> = {};
  const sorted = [...agents].sort((a, b) => a.user_id - b.user_id);
  for (let i = 0; i < sorted.length; i++) {
    const ag = sorted[i];
    if (pinned[ag.user_id]) {
      // keep pinned position
      result[ag.user_id] = { ...pinned[ag.user_id] };
      continue;
    }
    if (i === 0) {
      result[ag.user_id] = { x: 0, y: 0 };
      continue;
    }
    let cx = 0,
      cy = 0;
    for (let j = 0; j < i; j++) {
      const p = result[sorted[j].user_id];
      cx += p.x;
      cy += p.y;
    }
    cx /= i;
    cy /= i;
    const theta = rng() * Math.PI * 2;
    const radius = unitFactor * i;
    result[ag.user_id] = {
      x: cx + radius * Math.cos(theta),
      y: cy + radius * Math.sin(theta),
    };
  }
  return result;
}

// -------------------------------------------
// Radial layered layout sorted by degree
// 1. Compute (undirected) degree for each agent (unique neighbors ignoring direction)
// 2. Sort agents by descending degree, then ascending user_id (stable ranking)
// 3. Pack nodes into concentric layers. Each layer has a radius = baseRadius + layerGap * layerIndex.
// 4. Capacity of each layer is based on circumference / minArcLen, so spacing along arc is >= minArcLen.
// 5. Nodes in a layer are placed evenly spaced; single-node first layer is centered.
// Parameters allow tuning spacing.
export interface RadialDegreeLayoutOptions {
  baseRadius?: number; // radius of first non-center layer (if first layer has >1 nodes)
  layerGap?: number; // radial gap between layers
  minArcLen?: number; // minimum arc length spacing along circumference
  centerSingleFirst?: boolean; // if true and only 1 node in first layer, place at (0,0)
  maxLayerRadius?: number; // optional clamp to avoid extreme spread
}

const getNodeId = (ref: number | NodeLike): number =>
  typeof ref === "number" ? ref : ref.user_id;

export function radialDegreeLayerLayout(
  agents: LayoutAgentLike[],
  edges: EdgeLike[],
  opts: RadialDegreeLayoutOptions = {},
): Record<number, Position> {
  const {
    baseRadius = 90,
    layerGap = 140,
    minArcLen = 85,
    centerSingleFirst = true,
    maxLayerRadius,
  } = opts;
  const out: Record<number, Position> = {};
  if (!agents.length) return out;

  // Build undirected adjacency set for degree
  const adj = new Map<number, Set<number>>();
  const ensure = (id: number) => {
    if (!adj.has(id)) adj.set(id, new Set());
    return adj.get(id)!;
  };
  edges.forEach((edge) => {
    const s = getNodeId(edge.source);
    const t = getNodeId(edge.target);
    if (s === t) return;
    ensure(s).add(t);
    ensure(t).add(s);
  });
  // Degree map
  const degree = new Map<number, number>();
  agents.forEach((a) => degree.set(a.user_id, adj.get(a.user_id)?.size || 0));
  // Sort by degree desc then id asc
  const sorted = [...agents].sort((a, b) => {
    const da = degree.get(a.user_id)!;
    const db = degree.get(b.user_id)!;
    if (db !== da) return db - da;
    return a.user_id - b.user_id;
  });

  let idx = 0;
  let layer = 0;
  while (idx < sorted.length) {
    const radius = layer === 0 ? baseRadius : baseRadius + layerGap * layer;
    const effectiveRadius = maxLayerRadius
      ? Math.min(radius, maxLayerRadius)
      : radius;
    // capacity based on circumference
    const capacity = Math.max(
      1,
      Math.floor(
        (2 * Math.PI * Math.max(effectiveRadius, 1)) / Math.max(minArcLen, 1),
      ),
    );
    const remaining = sorted.length - idx;
    const count = Math.min(capacity, remaining);
    if (count === 1 && layer === 0 && centerSingleFirst) {
      const ag = sorted[idx];
      out[ag.user_id] = { x: 0, y: 0 };
      idx += 1;
      layer += 1;
      continue;
    }
    const angleStep = (2 * Math.PI) / count;
    // small rotation per layer to reduce edge overlap
    const startAngle = (layer * Math.PI) / 7; // arbitrary rotation offset
    for (let i = 0; i < count; i++) {
      const ag = sorted[idx + i];
      const theta = startAngle + i * angleStep;
      out[ag.user_id] = {
        x: effectiveRadius * Math.cos(theta),
        y: effectiveRadius * Math.sin(theta),
      };
    }
    idx += count;
    layer += 1;
  }
  return out;
}
