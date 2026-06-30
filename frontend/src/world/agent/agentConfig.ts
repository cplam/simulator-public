// Agent visual configuration (color mapping + shape parameters)
// Rename from previous agentColorConfig. Extend as needed.

export interface AgentColorMap {
  [state: string]: string;
}

export const AGENT_COLORS: AgentColorMap = {
  default: "#ffeb3b", // brighter default for visibility
  idle: "#ffeb3b",
  sleeping: "#9e9e9e",
  talking: "#43aa58",
  moving: "#1e90ff",
  activity: "#a06b1b",
  "not applicable": "#ffeb3b",
};

// Cross (marker) general settings
export const AGENT_MARKER_BASE_SIZE = 12; // logical size (pixel length of each arm at zoom=1)
export const AGENT_MARKER_ROTATE_DEG = 45; // rotate cross to diamond
export const AGENT_HOVER_RADIUS_CELLS = 3; // how far (in cell units) a hover can be to still pick agent

// Reference zoom level at which agent size is calibrated.
// Agents will always render at this world-space size regardless of actual zoom.
export const AGENT_REFERENCE_ZOOM = 1.275;

// Stroke width scaling factor (multiplied by 1/zoom)
export const AGENT_MARKER_STROKE_SCALE = 5.0;

// If later want per-state size override:
export const AGENT_STATE_SIZE_OVERRIDE: { [state: string]: number } = {
  // e.g. moving: 14
};

// ── Activity bubble settings ──
export const BUBBLE_BG_COLOR = 0xffffff;
export const BUBBLE_BG_ALPHA = 0.8;
export const BUBBLE_TEXT_COLOR = 0x1a1a2e;
export const BUBBLE_FONT_SIZE = 22;
export const BUBBLE_PADDING_X = 3;
export const BUBBLE_PADDING_Y = 1;
export const BUBBLE_CORNER_RADIUS = 6;
export const BUBBLE_OFFSET_Y = -25; // pixels above agent centre (before zoom-compensation)
export const BUBBLE_POINTER_SIZE = 4; // small downward triangle
/** States for which the bubble is hidden (lowercase). */
export const BUBBLE_HIDDEN_STATES: string[] = ["idle", "", "not applicable"];
