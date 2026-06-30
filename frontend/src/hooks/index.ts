/**
 * Hooks module - custom React hooks for the simulator frontend.
 */

export {
  useAgentMovement,
  type MovementPathData,
  type SmoothMovementState,
} from "./useAgentMovement";

export {
  useAgentsRenderer,
  type UseAgentsRendererOptions,
} from "./useAgentsRenderer";

export {
  useCameraTracking,
  type CameraTrackingConfig,
  type CameraTrackingResult,
} from "./useCameraTracking";

export { useSettingsControls } from "./useSettingsControls";

export { useWorldStatus } from "./useWorldStatus";
