import { useCallback } from "react";

/**
 * Configuration for camera tracking with boundary awareness.
 */
export interface CameraTrackingConfig {
  viewportWidth: number;
  viewportHeight: number;
  tileSize: number;
  mapWidth: number;
  mapHeight: number;
  centerPadding?: number; // Padding threshold before prioritizing boundary (0.0-1.0)
}

/**
 * Return type for useCameraTracking hook.
 */
export interface CameraTrackingResult {
  calculateCameraPosition: (agentPosition: [number, number]) => [number, number];
  isNearBoundary: (agentPosition: [number, number]) => boolean;
}

/**
 * Hook for camera tracking with boundary awareness.
 * Keeps agent centered in viewport unless near boundaries.
 */
export function useCameraTracking(config: CameraTrackingConfig): CameraTrackingResult {
  const {
    viewportWidth,
    viewportHeight,
    tileSize,
    mapWidth,
    mapHeight,
    centerPadding = 0.2,
  } = config;

  const calculateCameraPosition = useCallback(
    (agentPosition: [number, number]): [number, number] => {
      const agentPixelX = agentPosition[0] * tileSize;
      const agentPixelY = agentPosition[1] * tileSize;

      // Ideal center position
      let cameraX = agentPixelX - viewportWidth / 2;
      let cameraY = agentPixelY - viewportHeight / 2;

      // Map boundaries in pixels
      const maxCameraX = mapWidth * tileSize - viewportWidth;
      const maxCameraY = mapHeight * tileSize - viewportHeight;

      // Apply boundary clamping
      cameraX = Math.max(0, Math.min(cameraX, maxCameraX));
      cameraY = Math.max(0, Math.min(cameraY, maxCameraY));

      return [cameraX, cameraY];
    },
    [viewportWidth, viewportHeight, tileSize, mapWidth, mapHeight],
  );

  const isNearBoundary = useCallback(
    (agentPosition: [number, number]): boolean => {
      const boundaryX = (viewportWidth / tileSize) * centerPadding;
      const boundaryY = (viewportHeight / tileSize) * centerPadding;

      const distFromLeftEdge = agentPosition[0];
      const distFromRightEdge = mapWidth - agentPosition[0];
      const distFromTopEdge = agentPosition[1];
      const distFromBottomEdge = mapHeight - agentPosition[1];

      return (
        distFromLeftEdge < boundaryX ||
        distFromRightEdge < boundaryX ||
        distFromTopEdge < boundaryY ||
        distFromBottomEdge < boundaryY
      );
    },
    [viewportWidth, viewportHeight, tileSize, mapWidth, mapHeight, centerPadding],
  );

  return { calculateCameraPosition, isNearBoundary };
}
