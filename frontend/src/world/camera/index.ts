/**
 * Camera module - utilities and hooks for camera control in the world view.
 */

export {
  CAMERA_ZOOM,
  TRACKING_ZOOM,
  calculateEffectiveMinZoom,
  clampZoom,
  clampViewport,
  setupCameraInteractions,
  screenToWorld,
  worldToScreen,
  worldToTile,
  screenToTile,
  centerOnTile,
  type CameraInteractionOptions,
} from "./cameraUtils";
