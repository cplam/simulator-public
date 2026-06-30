import { useState, useEffect, useRef, useCallback } from "react";
import { FacingDirection, calculateFacingDirection } from "../types/agent";

export interface MovementPathData {
  user_id: number;
  current_position: [number, number];
  movement_path: [number, number][];
  path_index: number;
  is_moving: boolean;
  target_position: [number, number] | null;
  progress: number;
  moving_speed?: number;
  server_time_ms?: number;
}

export interface SmoothMovementState {
  // Real position from backend
  current_position: [number, number];
  // Interpolated position for smooth rendering
  smoothPosition: [number, number];
  // Full path
  movement_path: [number, number][];
  path_index: number;
  is_moving: boolean;
  target_position: [number, number] | null;
  progress: number;
  // Facing direction for sprite animation
  facing: FacingDirection;
  // Predicted next position for continuous interpolation
  predictedNextPosition: [number, number] | null;
}

interface UseAgentMovementOptions {
  agentId: number;
  apiBase?: string;
  smoothDuration?: number; // milliseconds to interpolate between steps
  pollInterval?: number; // milliseconds between WebSocket updates
}

/**
 * Hook to manage agent movement with smooth interpolation between discrete path steps.
 * Connects to WebSocket endpoint for real-time updates.
 */
export function useAgentMovement({
  agentId,
  apiBase = "/api",
  smoothDuration = 300, // 300ms smooth transition between steps
  pollInterval = 100, // Poll every 100ms
}: UseAgentMovementOptions) {
  const [state, setState] = useState<SmoothMovementState>({
    current_position: [0, 0],
    smoothPosition: [0, 0],
    movement_path: [],
    path_index: 0,
    is_moving: false,
    target_position: null,
    progress: 0,
    facing: "south", // Default facing direction
    predictedNextPosition: null,
  });

  const wsRef = useRef<WebSocket | null>(null);
  const lastUpdateRef = useRef<number>(Date.now());
  const lastServerTimeRef = useRef<number>(0);
  const interpolationStartRef = useRef<{
    from: [number, number];
    to: [number, number];
    startTime: number;
    duration: number; // Dynamic duration based on moving speed
  } | null>(null);
  const movingSpeedRef = useRef<number>(1);
  const animationFrameRef = useRef<number | null>(null);

  // Cleanup WebSocket
  const closeWebSocket = useCallback(() => {
    if (wsRef.current) {
      wsRef.current.close();
      wsRef.current = null;
    }
  }, []);

  // Open WebSocket connection
  const openWebSocket = useCallback(() => {
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      return; // Already connected
    }

    try {
      const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
      const wsUrl = `${protocol}//${window.location.host}${apiBase}/agent/${agentId}/movement/ws`;
      wsRef.current = new WebSocket(wsUrl);

      wsRef.current.onopen = () => {
        console.log(`[Movement WS] Connected for agent ${agentId}`);
      };

      wsRef.current.onmessage = (event) => {
        try {
          const data: Partial<MovementPathData> = JSON.parse(event.data);
          
          if (!data.current_position || !data.is_moving !== undefined) {
            return;
          }

          // Store moving speed for dynamic interpolation
          if (data.moving_speed !== undefined) {
            movingSpeedRef.current = data.moving_speed;
          }

          setState((prevState) => {
            const newPosition = data.current_position as [number, number];
            const newPath = data.movement_path || [];
            const newPathIndex = data.path_index ?? 0;
            const isMoving = data.is_moving ?? false;
            
            // Calculate facing direction from movement delta
            const dx = newPosition[0] - prevState.current_position[0];
            const dy = newPosition[1] - prevState.current_position[1];
            const newFacing = (dx !== 0 || dy !== 0) 
              ? calculateFacingDirection(dx, dy) 
              : prevState.facing;

            // Predict next position for continuous interpolation
            let predictedNext: [number, number] | null = null;
            if (isMoving && newPath.length > 0 && newPathIndex < newPath.length - 1) {
              // Look ahead in the path
              const nextIdx = Math.min(newPathIndex + movingSpeedRef.current, newPath.length - 1);
              predictedNext = newPath[nextIdx] as [number, number];
            }

            const newState: SmoothMovementState = {
              current_position: newPosition,
              movement_path: newPath,
              path_index: newPathIndex,
              is_moving: isMoving,
              target_position: data.target_position ?? null,
              progress: data.progress ?? 0,
              smoothPosition: prevState.smoothPosition,
              facing: newFacing,
              predictedNextPosition: predictedNext,
            };

            // If position changed, start interpolation
            if (
              prevState.current_position[0] !== newState.current_position[0] ||
              prevState.current_position[1] !== newState.current_position[1]
            ) {
              // Use dynamic duration based on moving speed
              // For MOVING_SPEED=2, we want slightly faster interpolation
              const baseDuration = pollInterval * 0.8; // Use 80% of poll interval for smoother transitions
              const interpolationDuration = Math.max(baseDuration, 80);
              
              interpolationStartRef.current = {
                from: prevState.smoothPosition, // Start from current smooth position for continuity
                to: newState.current_position,
                startTime: Date.now(),
                duration: interpolationDuration,
              };
            }

            return newState;
          });

          lastUpdateRef.current = Date.now();
          if (data.server_time_ms !== undefined) {
            lastServerTimeRef.current = data.server_time_ms;
          }
        } catch (error) {
          console.error("[Movement WS] Failed to parse message:", error);
        }
      };

      wsRef.current.onerror = (error) => {
        console.error(`[Movement WS] Error for agent ${agentId}:`, error);
      };

      wsRef.current.onclose = () => {
        console.log(`[Movement WS] Disconnected for agent ${agentId}`);
        wsRef.current = null;
        // Attempt reconnect after delay
        setTimeout(() => openWebSocket(), 2000);
      };
    } catch (error) {
      console.error("[Movement WS] Failed to connect:", error);
    }
  }, [agentId, apiBase]);

  // Handle smooth interpolation using requestAnimationFrame
  const updateSmoothPosition = useCallback(() => {
    setState((prevState) => {
      const now = Date.now();
      
      // If we have an active interpolation
      if (interpolationStartRef.current) {
        const elapsed = now - interpolationStartRef.current.startTime;
        const duration = interpolationStartRef.current.duration;
        const progress = Math.min(elapsed / duration, 1);

        const from = interpolationStartRef.current.from;
        const to = interpolationStartRef.current.to;

        // Ease-out interpolation for smoother motion
        const easeProgress = 1 - Math.pow(1 - progress, 2);

        const smoothPosition: [number, number] = [
          from[0] + (to[0] - from[0]) * easeProgress,
          from[1] + (to[1] - from[1]) * easeProgress,
        ];

        // If interpolation complete
        if (progress >= 1) {
          interpolationStartRef.current = null;
          
          // If still moving and have predicted position, start next interpolation immediately
          if (prevState.is_moving && prevState.predictedNextPosition) {
            const [px, py] = prevState.predictedNextPosition;
            const [cx, cy] = prevState.current_position;
            
            // Only start predictive interpolation if predicted position is different
            if (px !== cx || py !== cy) {
              interpolationStartRef.current = {
                from: to, // Start from where we just finished
                to: prevState.predictedNextPosition,
                startTime: now,
                duration: 80, // Shorter duration for predictive movement
              };
            }
          }
          
          return { ...prevState, smoothPosition: to };
        }

        return { ...prevState, smoothPosition };
      }
      
      // No active interpolation - stay at current position
      return prevState;
    });

    animationFrameRef.current = requestAnimationFrame(updateSmoothPosition);
  }, []);

  // Initialize WebSocket on mount
  useEffect(() => {
    openWebSocket();
    updateSmoothPosition();

    return () => {
      closeWebSocket();
      if (animationFrameRef.current) {
        cancelAnimationFrame(animationFrameRef.current);
      }
    };
  }, [agentId, openWebSocket, closeWebSocket, updateSmoothPosition]);

  return state;
}

// Re-export camera tracking from dedicated module for backward compatibility
export {
  useCameraTracking,
  type CameraTrackingConfig,
  type CameraTrackingResult,
} from "./useCameraTracking";
