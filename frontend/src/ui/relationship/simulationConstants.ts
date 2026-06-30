// Centralized simulation / idle tuning constants for Relationship Web
// Adjust here rather than scattering magic numbers across components.

// After this much time (ms) of low average velocity, enter slow mode (throttled updates)
export const IDLE_SOFT_THRESHOLD_MS = 2000; // 2s

// After this much time (ms) of sustained low velocity, fully pause simulation
export const IDLE_HARD_THRESHOLD_MS = 6000; // 6s

// Average velocity (px/sec) below which we treat the system as "low motion"
export const IDLE_SPEED_THRESHOLD = 2; // px/sec

// Interval (ms) between physics steps while in slow mode
export const SLOW_MODE_INTERVAL_MS = 500; // 0.5s

// Velocity damping factor applied each integration step
export const VELOCITY_DAMPING = 0.9; // 0..1, lower -> stronger damping

export interface IdleConfigOverrides {
  softMs?: number;
  hardMs?: number;
  speedThreshold?: number;
  slowIntervalMs?: number;
}

export function resolveIdleConfig(o: IdleConfigOverrides = {}) {
  return {
    softMs: o.softMs ?? IDLE_SOFT_THRESHOLD_MS,
    hardMs: o.hardMs ?? IDLE_HARD_THRESHOLD_MS,
    speedThreshold: o.speedThreshold ?? IDLE_SPEED_THRESHOLD,
    slowIntervalMs: o.slowIntervalMs ?? SLOW_MODE_INTERVAL_MS,
  };
}
