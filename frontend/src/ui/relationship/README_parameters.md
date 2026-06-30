## Relationship Web Parameters & Forces

This document explains every adjustable parameter or notable constant used in the Relationship Web visualization. It also describes how each parameter contributes to the custom force / layout behavior.

### Overview
The visualization renders agents as nodes and their relationships as directed edges (with arrowheads). An initial deterministic radial / layered layout (`radialDegreeLayerLayout`) provides consistent starting positions; an optional lightweight physics integrator then refines node positions with four tunable force parameters:

1. Center Pull (centerStrength)
2. Repulsion (repulsionStrength)
3. Link Strength (linkStrength)
4. Link Distance (linkDistance)

You can temporarily filter the subgraph using a depth‑limited breadth‑first search (BFS) from a chosen node (Shift+Click). A camera focus animation (from search or external events) smoothly zooms and pans to a target node.

---
### Parameter Reference

#### 1. Depth (filterDepth)
- Type: integer (UI bounded 1 .. MAX_FILTER_DEPTH)
- Default: `1`
- Meaning: Maximum BFS radius (in hops) from the currently selected filter node. Only nodes within this distance and edges whose endpoints both fall inside the visited set remain visible.
- How to set: Shift+Click a node to activate filtering (that node becomes the root); use the +/- buttons to change depth. Click "Show All" to clear.
- Performance Note: Depth filtering trims both node and edge arrays before rendering. Small / moderate graphs are handled synchronously.

#### 2. Center Pull (centerStrength)
- Default: `0.0025`
- Slider Range: `0.001` – `0.02`
- Force Contribution: Adds a velocity component that pulls each node toward the origin (0,0):
  $$ F_c = -k_c * p $$
  where `p` is the position vector and `k_c = centerStrength`.
- Higher values tighten the cluster around the center; too high can cause oscillation or collapse into a tight ball (damped by velocity decay).

#### 3. Repulsion (repulsionStrength)
- Default: `2600`
- Slider Range: `500` – `8000`
- Force Contribution: Pairwise inverse‑square force for every unordered node pair:
  \[ F_r = k_r * \frac{\hat{d}}{||d||^2} \]
  where `d = p_j - p_i` and `k_r = repulsionStrength`.
- Prevents overlap and maintains spacing. Large graphs (N^2) would eventually need spatial partitioning (e.g., quadtree); current implementation assumes modest node counts.

#### 4. Link Strength (linkStrength)
- Default: `0.03`
- Slider Range: `0.001` – `0.2`
- Force Contribution: Spring (Hooke) force per directed edge treated as an undirected spring pair:
  $$ F_s = k_s * (||d|| - L) * \hat{d} $$
  where `k_s = linkStrength`, `L = linkDistance`.
- Higher values make edges act more rigidly and nodes settle faster near the target length; very high values may create jitter if damping is insufficient.

#### 5. Link Distance (linkDistance)
- Default: `140` (px)
- Slider Range: `40` – `400`
- Force Contribution: Sets the natural (rest) length `L` of springs (see above). Larger values expand the graph.

#### 6. Enable Forces (enableForces)
- Type: boolean
- When unchecked, the simulation loop still runs but skips force application, freezing positions (except for manual dragging). Re‑enabling resumes integration with existing velocities (which may have largely decayed).

#### 7. Tick Counter (tickVersion)
- Internal render invalidation counter. Each simulation step (or layout animation frame) increments this to trigger a React re-render of SVG elements. Displayed at the bottom of the panel purely for debugging.

---
### Additional Constants / Behaviors

| Constant | Purpose |
|----------|---------|
| `DEFAULT_FILTER_DEPTH` | Initial BFS depth when a filter node is first chosen. |
| `MAX_FILTER_DEPTH` | UI safety cap for BFS depth (prevents large accidental expansions). |
| `FOCUS_ANIM_DURATION` | Duration (ms) of smooth pan/zoom when focusing a node via search or external event. |
| `FOCUS_SCALE` | Target zoom level during focus animation. |
| `BIDIRECTIONAL_OFFSET` | Lateral perpendicular shift (px) applied to each line of a reciprocal edge pair so parallel arrows do not overlap. |
| `NODE_APPEAR_DELAY` | (In component) Stagger time (ms) between starting animations of successive nodes on layout entrance. |
| `NODE_APPEAR_DURATION` | Duration (ms) of each node's entrance easing from center to radial position. |
| `damping` | Velocity decay factor applied each integration step (currently 0.9). |

---
### Related Files

To fully understand how these parameters are used, refer to the following source files:

| File | Description |
|------|-------------|
| `RelationshipWebPanel.tsx` | Main React component containing UI controls, force sliders, and simulation loop. |
| `RelationshipWebCanvas.tsx` | SVG rendering logic for nodes, edges, and arrowheads. |
| `useRelationshipWebStore.ts` | Zustand store holding simulation state, node positions, and filter state. |
| `radialDegreeLayerLayout.ts` | Initial deterministic layout algorithm placing nodes in concentric rings by degree. |
| `types.ts` | TypeScript interfaces for `RelationshipNode`, `RelationshipEdge`, etc. |

---
### Force Integration Details
- Time Step: Each requestAnimationFrame computes `dt` in seconds, capped at 60 ms to avoid large jumps.
- Integration: Simple explicit Euler update of positions: `p += v * dt` followed by velocity damping.
- Order of Operations per frame (if forces enabled):
  1. Initialize missing velocity entries.
  2. Compute pairwise repulsion (O(N^2)).
  3. Compute spring (link) forces for all edges.
  4. Apply center pull.
  5. Integrate & damp velocities.

Potential Future Improvements:
- Adaptive or user-selectable damping.
- Barnes–Hut or grid partitioning for repulsion (reduces O(N^2)).
- Energy threshold auto-pausing simulation when near equilibrium.
- Per-edge weighting using relationship score (e.g., stronger relationship -> shorter or stiffer spring).

---
### Filtering Algorithm (BFS Recap)
When a filter root is set (Shift+Click), perform BFS treating the directed graph as undirected for distance purposes. Only nodes with `depth <= filterDepth` and edges whose both endpoints are in the visited set are displayed. Depth changes recompute the filtered node/edge lists on-the-fly; no persistent mutation of the master graph occurs.

---
### Bidirectional Edge Rendering
For any pair of reciprocal edges (A→B, B→A), a perpendicular unit vector to the line AB is computed. Each direction is shifted by `±BIDIRECTIONAL_OFFSET` along that perpendicular based on source id ordering to produce clean parallel arrows.

---
### Contributing / Extending
1. Add New Force: Create additional sliders and extend the `stepForces` function (e.g., angular / radial ordering, collision radius, or score-weighted attraction).
2. Score-Based Springs: Map relationship `score` to either `linkDistance` (shorter for strong positive) or `linkStrength` (stiffer for stronger magnitude). Cache per-edge parameters to avoid recomputing each frame.
3. Stabilization Toggle: Add an auto-stop mechanism when average velocity magnitude < ε.
4. Export Layout: Provide a button to serialize current node positions to JSON for reuse / deterministic snapshots.

Please keep UI label text and parameter documentation in sync when adding or renaming controls.

---
### Quick Glossary
- Position (p): Node coordinates in simulation space (origin at canvas center).
- Velocity (v): Accumulated motion vector updated each frame by summed forces.
- Spring Rest Length (L): Target distance between linked nodes.
- Damping: Multiplicative decay factor applied to velocity to dissipate energy.

---
### Contact / Ownership
For architectural questions or large changes, coordinate with the frontend visualization maintainer(s). Update this file when modifying parameter semantics.
