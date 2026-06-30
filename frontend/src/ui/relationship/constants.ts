// Shared constants and helpers for Relationship Web UI
// Extracted from RelationshipWebWindow.tsx for easier maintenance.

export function edgeColor(score: number | undefined) {
  if (typeof score !== "number" || Number.isNaN(score))
    return "rgba(180,180,180,0.55)";
  const clamped = Math.max(-1, Math.min(1, score));
  if (clamped === 0) return "rgba(180,180,180,0.65)";
  if (clamped > 0) {
    const t = clamped; // 0..1
    const r = Math.round(180 + (255 - 180) * t);
    const g = Math.round(180 + (215 - 180) * t);
    const b = Math.round(180 + (0 - 180) * t);
    return `rgba(${r},${g},${b},0.85)`;
  } else {
    const t = -clamped; // 0..1
    const r = Math.round(180 + (60 - 180) * t);
    const g = Math.round(180 + (120 - 180) * t);
    const b = Math.round(180 + (255 - 180) * t);
    return `rgba(${r},${g},${b},0.85)`;
  }
}

export function edgeWidth(score: number | undefined) {
  if (typeof score !== "number" || Number.isNaN(score)) return 1.1;
  return 1 + Math.abs(score) * 3; // map -1..1 -> 1..4 (abs)
}

export const btnStyle: React.CSSProperties = {
  background: "rgba(255,255,255,0.1)",
  border: "1px solid rgba(255,255,255,0.25)",
  color: "#fff",
  padding: "6px 12px",
  fontSize: 12,
  borderRadius: 6,
  cursor: "pointer",
  letterSpacing: 0.5,
  fontWeight: 500,
};

export const smallBtnStyle: React.CSSProperties = {
  ...btnStyle,
  padding: "2px 8px",
  fontSize: 11,
};

export const overlayMsg: React.CSSProperties = {
  position: "absolute",
  left: 0,
  top: 0,
  right: 0,
  bottom: 0,
  display: "flex",
  alignItems: "center",
  justifyContent: "center",
  fontSize: 14,
  fontWeight: 500,
  color: "rgba(255,255,255,0.85)",
  pointerEvents: "none",
};

export const DEFAULT_FILTER_DEPTH = 1; // show only direct neighbors by default
export const MAX_FILTER_DEPTH = 6; // arbitrary safety cap for UI control

// Camera focus behavior constants
export const FOCUS_ANIM_DURATION = 650; // ms
export const FOCUS_SCALE = 1.6; // fixed zoom level when focusing an agent

// Bidirectional edge rendering offset (px) – lateral shift to make lines parallel
export const BIDIRECTIONAL_OFFSET = 2;

// ---- Force simulation default parameters (對應使用者需求的四個參數) ----
// 節點集中強度 (pull towards center). Typical small value.
export const DEFAULT_CENTER_STRENGTH = 0.0025; // higher -> stronger pull to (0,0)
// 節點間的互斥強度 (repulsion / charge). Larger -> nodes push away harder.
export const DEFAULT_REPULSION_STRENGTH = 2600; // acts like k in k / dist^2
// 節點間的連結強度 (spring stiffness for existing edges).
export const DEFAULT_LINK_STRENGTH = 0.03; // higher -> edges enforce distance faster
// 連接線距離 (target spring length in force model)
export const DEFAULT_LINK_DISTANCE = 140; // px

// UI slider bounds (kept here for consistency)
export const FORCE_PARAM_LIMITS = {
  center: { min: 0.001, max: 0.02, step: 0.0005 },
  repulsion: { min: 500, max: 8000, step: 100 },
  linkStrength: { min: 0.001, max: 0.2, step: 0.005 },
  linkDistance: { min: 40, max: 400, step: 10 },
};
