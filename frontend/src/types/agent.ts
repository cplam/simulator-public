// Agent marker types (for rendering on map)

/**
 * Facing direction for agents.
 * Used for sprite animation direction.
 * Values represent cardinal directions.
 */
export type FacingDirection = "north" | "south" | "east" | "west";

/**
 * Agent marker data for rendering on the map.
 */
export interface AgentMarker {
  id: number;
  name: string;
  age: number;
  x: number;
  y: number;
  action_state: string;
  /** Emoji icon representing the current action (e.g. 💬, 🏃) */
  action_icon: string;
  color: string;
  /** Facing direction for sprite animation (optional, defaults to "south") */
  facing?: FacingDirection;
}

/**
 * Extended agent render state with smooth position interpolation.
 * Used by the agent renderer for smooth movement display.
 */
export interface AgentRenderState extends AgentMarker {
  /** Interpolated X position for smooth rendering */
  smoothX: number;
  /** Interpolated Y position for smooth rendering */
  smoothY: number;
  /** Whether the agent is currently moving */
  isMoving: boolean;
  /** Facing direction derived from movement */
  facing: FacingDirection;
}

/**
 * Calculate facing direction from movement delta.
 * @param dx - Delta X (positive = east, negative = west)
 * @param dy - Delta Y (positive = south, negative = north)
 * @returns The facing direction based on the larger delta
 */
export function calculateFacingDirection(dx: number, dy: number): FacingDirection {
  // If not moving, keep current facing (default south)
  if (dx === 0 && dy === 0) {
    return "south";
  }
  
  // Determine primary direction based on larger delta
  if (Math.abs(dx) >= Math.abs(dy)) {
    return dx > 0 ? "east" : "west";
  } else {
    return dy > 0 ? "south" : "north";
  }
}
