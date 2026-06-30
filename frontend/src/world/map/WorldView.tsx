import React, { useEffect, useRef } from "react";
import { Application, Container, Graphics } from "pixi.js";
import type {
  TileWorldSnapshot,
  FacilityMarker,
  AgentRenderState,
} from "../../types";
import type { InspectorHoverInfo, DebugStats } from "../../ui/DebugPanel";
import {
  LOW_ZOOM_THRESHOLD,
  ULTRA_LOW_ZOOM_THRESHOLD,
} from "../../types/config";
import {
  CAMERA_ZOOM,
  TRACKING_ZOOM,
  clampViewport,
  setupCameraInteractions,
  screenToWorld,
  centerOnTile,
} from "../camera";
import { AgentRenderer } from "../agent";
import { renderVisionCones, clearVisionCones } from "../vision/VisionConeVisualizer";
import { Texture, Sprite } from 'pixi.js';
import { getAreaTexture, getAreaFallbackColor } from './textureConfig';
import mapConfig, { getIdToAreaTypeMap } from './mapConfigLoader';



export type WorldViewProps = {
  snapshot: TileWorldSnapshot;
  facilities?: FacilityMarker[];
  /** Agents to render on the map */
  agents?: AgentRenderState[];
  /** Full backend movement path for currently tracked agent */
  trackedMovementPath?: [number, number][] | null;
  /** Current backend position for currently tracked agent */
  trackedCurrentPosition?: [number, number] | null;
  /** Current backend path index for currently tracked agent */
  trackedPathIndex?: number | null;
  /** Final destination for currently tracked agent */
  trackedDestination?: [number, number] | null;
  /** Toggle "current to immediate target" tracking guide */
  showTrackingGuide?: boolean;
  /** Toggle path debug overlay */
  showPathGuide?: boolean;
  tileSize?: number;
  background?: number;
  showInspector?: boolean;
  /** Show agent name labels */
  showAgentLabels?: boolean;
  /** Called when an agent is clicked on the map */
  onAgentClick?: (agent: AgentRenderState) => void;
  /** ID of the agent being tracked (camera follows this agent) */
  trackingAgentId?: number | null;
  /** Whether camera is locked (no user pan/zoom allowed) */
  cameraLocked?: boolean;
  /** ID of agent to center on (one-time, no lock). Change value to trigger. */
  centerOnAgentId?: number | null;
  /** Called after centering is complete */
  onCenterComplete?: () => void;
  onInspectorOverlay?: (payload: {
    hoverInfo: InspectorHoverInfo | null;
    mousePos: { x: number; y: number } | null;
    canvasWidth?: number;
    canvasHeight?: number;
  }) => void;
  onStats?: (stats: DebugStats) => void;
  onReady?: () => void;
};

export default function WorldView({
  snapshot,
  facilities,
  agents,
  trackedMovementPath = null,
  trackedCurrentPosition = null,
  trackedPathIndex = null,
  trackedDestination = null,
  showTrackingGuide = true,
  showPathGuide = false,
  tileSize = 20,
  background = 0x000000,
  showInspector = false,
  showAgentLabels = false,
  onAgentClick,
  trackingAgentId = null,
  cameraLocked = false,
  centerOnAgentId = null,
  onCenterComplete,
  onInspectorOverlay,
  onStats,
  onReady,
}: WorldViewProps) {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const appRef = useRef<Application | null>(null);
  const worldRef = useRef<Container | null>(null);
  const agentRendererRef = useRef<AgentRenderer | null>(null);
  const trackingGuideRef = useRef<Graphics | null>(null);
  const pathDebugGuideRef = useRef<Graphics | null>(null);
  // Cache world logical dimensions for clamping
  const worldWidthRef = useRef<number>(0);
  const worldHeightRef = useRef<number>(0);
  const paletteRef = useRef<
    Record<
      number,
      {
        type?: string;
        displayName?: string;
        walled?: boolean;
        colorHex?: string;
        category?: string;
          indoor?: boolean;
      }
    >
  >({});
  const tiles2DRef = useRef<number[][]>([]);
  // Facility coordinate lookup: "x,y" -> facility info
  const facilityMapRef = useRef<
    Map<string, { name: string; category?: string }>
  >(new Map());

    // Vision cone visibility state
    const showVisionConesRef = useRef<boolean>(false);

  // Refs for dynamic props to avoid re-init
  const showInspectorRef = useRef(showInspector);
  const onInspectorOverlayRef = useRef(onInspectorOverlay);
  const onStatsRef = useRef(onStats);
  const agentsRef = useRef(agents);
  const onAgentClickRef = useRef(onAgentClick);
  const trackingAgentIdRef = useRef(trackingAgentId);
  const cameraLockedRef = useRef(cameraLocked);
  const trackedMovementPathRef = useRef(trackedMovementPath);
  const trackedCurrentPositionRef = useRef(trackedCurrentPosition);
  const trackedPathIndexRef = useRef(trackedPathIndex);
  const trackedDestinationRef = useRef(trackedDestination);
  const showTrackingGuideRef = useRef(showTrackingGuide);
  const showPathGuideRef = useRef(showPathGuide);

  useEffect(() => {
    showInspectorRef.current = showInspector;
    onInspectorOverlayRef.current = onInspectorOverlay;
    onStatsRef.current = onStats;
    agentsRef.current = agents;
    onAgentClickRef.current = onAgentClick;
    trackingAgentIdRef.current = trackingAgentId;
    cameraLockedRef.current = cameraLocked;
    trackedMovementPathRef.current = trackedMovementPath;
    trackedCurrentPositionRef.current = trackedCurrentPosition;
    trackedPathIndexRef.current = trackedPathIndex;
    trackedDestinationRef.current = trackedDestination;
    showTrackingGuideRef.current = showTrackingGuide;
    showPathGuideRef.current = showPathGuide;
  }, [
    showInspector,
    onInspectorOverlay,
    onStats,
    agents,
    onAgentClick,
    trackingAgentId,
    cameraLocked,
    trackedMovementPath,
    trackedCurrentPosition,
    trackedPathIndex,
    trackedDestination,
    showTrackingGuide,
    showPathGuide,
  ]);

  // One-time center on agent (without locking)
  useEffect(() => {
    if (centerOnAgentId == null || !worldRef.current || !agentsRef.current) return;
    
    const targetAgent = agentsRef.current.find((a) => a.id === centerOnAgentId);
    if (targetAgent) {
      const canvas = canvasRef.current;
      if (canvas) {
        const canvasW = canvas.clientWidth || 800;
        const canvasH = canvas.clientHeight || 600;
        // Center without changing zoom (pass undefined for zoom)
        centerOnTile(
          worldRef.current,
          targetAgent.smoothX,
          targetAgent.smoothY,
          tileSize,
          canvasW,
          canvasH,
          worldWidthRef.current,
          worldHeightRef.current,
          undefined, // Keep current zoom
        );
      }
    }
    
    // Notify completion
    onCenterComplete?.();
  }, [centerOnAgentId, tileSize, onCenterComplete]);

  // Build facility coordinate lookup map
  useEffect(() => {
    const map = new Map<string, { name: string; category?: string }>();
    if (facilities && Array.isArray(facilities)) {
      for (const f of facilities) {
        const key = `${f.x},${f.y}`;
        map.set(key, { name: f.name, category: f.category });
      }
    }
    facilityMapRef.current = map;
  }, [facilities]);

  useEffect(() => {
    let cancelled = false;

    async function init() {
      const canvas = canvasRef.current;
      if (!canvas || cancelled) return;

      const app = new Application();
      try {
        await app.init({
          canvas,
          background,
          antialias: false,
          resolution: window.devicePixelRatio || 1,
          width: canvas.clientWidth || 800,
          height: canvas.clientHeight || 600,
        });
      } catch (err) {
        console.error("Pixi App init failed", err);
        return;
      }

      if (cancelled) {
        app.destroy();
        return;
      }

      appRef.current = app;
      // Expose Pixi Application to global for inspector/devtools
      try {
        (window as any).__PIXI_APP__ = app;
      } catch {}

      // Setup stats ticker and agent updates
      let lastStatsTime = 0;
      let frameCount = 0;
      let lastFpsTime = performance.now();
      let currentFps = 0;

      app.ticker.add(() => {
        const now = performance.now();
        frameCount++;

        // Calculate FPS every 500ms
        if (now - lastFpsTime >= 500) {
          currentFps = Math.round((frameCount * 1000) / (now - lastFpsTime));
          frameCount = 0;
          lastFpsTime = now;
        }

        // Update stats every 250ms
        if (now - lastStatsTime > 250) {
          lastStatsTime = now;
          if (onStatsRef.current && worldRef.current) {
            const zoom = worldRef.current.scale.x;
            let mode: "Ultra" | "Low" | "Tiles" = "Tiles";
            if (zoom < ULTRA_LOW_ZOOM_THRESHOLD) mode = "Ultra";
            else if (zoom < LOW_ZOOM_THRESHOLD) mode = "Low";

            onStatsRef.current({
              fps: currentFps,
              zoom: zoom,
              mode: mode,
            });
          }
        }

        // Update agent renderer with current zoom and agents
        if (agentRendererRef.current && worldRef.current) {
          const zoom = worldRef.current.scale.x;
          agentRendererRef.current.setZoom(zoom);
          
          if (agentsRef.current && agentsRef.current.length > 0) {
            agentRendererRef.current.updateAgents(agentsRef.current);
            // Throttle vision cone rendering to reduce lag
            if (showVisionConesRef.current) {
              const worldAny = worldRef as any;
              if (!worldAny.lastVisionTime) worldAny.lastVisionTime = 0;
              const nowMs = now;
              if (nowMs - worldAny.lastVisionTime > 200) {
                renderVisionCones(
                  worldRef.current,
                  agentsRef.current,
                  tiles2DRef.current,
                  paletteRef.current,
                  tileSize,
                );
                worldAny.lastVisionTime = nowMs;
              }
            }
          }
        }

        const trackedAgent =
          trackingAgentIdRef.current != null
            ? agentsRef.current?.find((a) => a.id === trackingAgentIdRef.current) ?? null
            : null;
        const backendPosition: [number, number] | null =
          trackedCurrentPositionRef.current ??
          (trackedAgent ? ([trackedAgent.x, trackedAgent.y] as [number, number]) : null);

        const guideZoom = worldRef.current?.scale.x ?? 1;
        const sharedGuideStrokeWidth = Math.max(4 / guideZoom, 1.4);
        const guideYellow = 0xe9ff1a;
        const guideOutline = 0x1a1a12;

        const drawDottedLine = (
          g: Graphics,
          startX: number,
          startY: number,
          endX: number,
          endY: number,
          color: number,
          alpha: number,
        ) => {
          const dx = endX - startX;
          const dy = endY - startY;
          const len = Math.hypot(dx, dy);
          if (len < 0.0001) return;

          const dotSpacing = Math.max(sharedGuideStrokeWidth * 2.25, 3.5);
          const dotRadius = Math.max(sharedGuideStrokeWidth * 0.65, 1.3);
          const steps = Math.max(1, Math.floor(len / dotSpacing));

          for (let i = 0; i <= steps; i++) {
            const t = i / steps;
            const x = startX + dx * t;
            const y = startY + dy * t;
            g.circle(x, y, dotRadius);
            g.fill({ color, alpha });
          }
        };

        if (trackingGuideRef.current) {
          const guide = trackingGuideRef.current;
          guide.clear();

          if (showTrackingGuideRef.current && trackedAgent && backendPosition) {
            const currentX = (trackedAgent.smoothX + 0.5) * tileSize;
            const currentY = (trackedAgent.smoothY + 0.5) * tileSize;
            const targetX = (backendPosition[0] + 0.5) * tileSize;
            const targetY = (backendPosition[1] + 0.5) * tileSize;

            const hasDistance =
              Math.abs(targetX - currentX) > 0.1 ||
              Math.abs(targetY - currentY) > 0.1;

            const circleRadius = Math.max(tileSize * 0.28, 3);

            if (hasDistance) {
              drawDottedLine(guide, currentX, currentY, targetX, targetY, guideOutline, 0.4);
              drawDottedLine(guide, currentX, currentY, targetX, targetY, guideYellow, 0.97);
            }

            guide.circle(targetX, targetY, circleRadius);
            guide.stroke({ width: sharedGuideStrokeWidth + 1.4, color: guideOutline, alpha: 0.45 });
            guide.circle(targetX, targetY, circleRadius);
            guide.stroke({ width: sharedGuideStrokeWidth, color: guideYellow, alpha: 0.98 });
          }
        }

        if (pathDebugGuideRef.current) {
          const guide = pathDebugGuideRef.current;
          guide.clear();

          if (showPathGuideRef.current && trackingAgentIdRef.current != null) {
            const path = trackedMovementPathRef.current ?? [];
            const destination = trackedDestinationRef.current;
            const pathIndex = trackedPathIndexRef.current;

            const remainingPath = (() => {
              if (!backendPosition || path.length === 0) {
                return [] as [number, number][];
              }

              const startIndex =
                typeof pathIndex === "number" && pathIndex >= 0
                  ? Math.min(pathIndex, path.length - 1)
                  : 0;
              const sliced = path.slice(startIndex);
              if (sliced.length === 0) {
                return [backendPosition];
              }

              const [firstX, firstY] = sliced[0];
              if (firstX === backendPosition[0] && firstY === backendPosition[1]) {
                return sliced;
              }

              return [backendPosition, ...sliced];
            })();

            if (remainingPath.length >= 2) {
              for (let i = 1; i < remainingPath.length; i++) {
                const [prevX, prevY] = remainingPath[i - 1];
                const [px, py] = remainingPath[i];
                drawDottedLine(
                  guide,
                  (prevX + 0.5) * tileSize,
                  (prevY + 0.5) * tileSize,
                  (px + 0.5) * tileSize,
                  (py + 0.5) * tileSize,
                  guideOutline,
                  0.4,
                );
                drawDottedLine(
                  guide,
                  (prevX + 0.5) * tileSize,
                  (prevY + 0.5) * tileSize,
                  (px + 0.5) * tileSize,
                  (py + 0.5) * tileSize,
                  guideYellow,
                  0.97,
                );
              }
            }

            const circleTarget = destination ?? remainingPath[remainingPath.length - 1] ?? backendPosition;
            if (circleTarget) {
              const [dx, dy] = circleTarget;
              const cx = (dx + 0.5) * tileSize;
              const cy = (dy + 0.5) * tileSize;
              const circleRadius = Math.max(tileSize * 0.28, 3.5);
              const circleWidth = sharedGuideStrokeWidth;

              guide.circle(cx, cy, circleRadius);
              guide.stroke({ width: circleWidth + 1.4, color: guideOutline, alpha: 0.5 });

              guide.circle(cx, cy, circleRadius);
              guide.stroke({ width: circleWidth, color: guideYellow, alpha: 0.98 });
            }
          }
        }

        // Camera tracking: center on tracked agent
        if (cameraLockedRef.current && trackingAgentIdRef.current != null && worldRef.current && agentsRef.current) {
          const trackedAgent = agentsRef.current.find(
            (a) => a.id === trackingAgentIdRef.current
          );
          if (trackedAgent) {
            const canvas = canvasRef.current;
            if (canvas) {
              const canvasW = canvas.clientWidth || 800;
              const canvasH = canvas.clientHeight || 600;
              centerOnTile(
                worldRef.current,
                trackedAgent.smoothX,
                trackedAgent.smoothY,
                tileSize,
                canvasW,
                canvasH,
                worldWidthRef.current,
                worldHeightRef.current,
                TRACKING_ZOOM,
              );
            }
          }
        }
      });

      const world = new Container();
      worldRef.current = world;
      app.stage.addChild(world);

      const trackingGuide = new Graphics();
      trackingGuide.name = "trackingGuide";
      trackingGuide.zIndex = 901;
      trackingGuideRef.current = trackingGuide;
      world.addChild(trackingGuide);

      const pathDebugGuide = new Graphics();
      pathDebugGuide.name = "pathDebugGuide";
      pathDebugGuide.zIndex = 900;
      pathDebugGuideRef.current = pathDebugGuide;
      world.addChild(pathDebugGuide);

      try {
        await drawTiles(snapshot, world, tileSize, paletteRef, tiles2DRef);
      } catch (err) {
        console.error("drawTiles failed", err);
      }

      // Draw facilities on top of tiles
      try {
        if (facilities && facilities.length > 0) {
          await drawFacilities(facilities, world, tileSize);
        }
      } catch (err) {
        console.error("drawFacilities failed", err);
      }

      // Initialize agent renderer
      try {
        agentRendererRef.current = new AgentRenderer(world, {
          tileSize,
          spriteType: "cross",
          showLabels: showAgentLabels,
        });
        if (agentsRef.current && agentsRef.current.length > 0) {
          agentRendererRef.current.updateAgents(agentsRef.current);
    }
      } catch (err) {
        console.error("AgentRenderer init failed", err);
      }

      // Cache world size for interaction clamping
      worldWidthRef.current = snapshot.width * tileSize;
      worldHeightRef.current = snapshot.height * tileSize;

      const cleanupInteractions = setupCameraInteractions(canvas, world, {
        getCanvasSize: () => {
          const w = canvas.clientWidth || 800;
          const h = canvas.clientHeight || 600;
          return { w, h };
        },
        getWorldSize: () => ({
          w: worldWidthRef.current,
          h: worldHeightRef.current,
        }),
        minZoom: CAMERA_ZOOM.MIN,
        maxZoom: CAMERA_ZOOM.MAX,
        isLocked: () => cameraLockedRef.current,
        onHover: (sx, sy) => {
          if (showInspectorRef.current) {
            emitInspector(
              canvas,
              world,
              paletteRef.current,
              tiles2DRef.current,
              facilityMapRef.current,
              tileSize,
              onInspectorOverlayRef.current,
              sx,
              sy,
              agentsRef.current,
            );
          }
        },
        onClick: (sx, sy) => {
          // Check if click is on an agent
          if (!onAgentClickRef.current || !agentsRef.current) return;
          
          const [worldX, worldY] = screenToWorld(sx, sy, world);
          const tileX = Math.floor(worldX / tileSize);
          const tileY = Math.floor(worldY / tileSize);
          
          // Find agent at clicked tile (use smooth position for better accuracy)
          const clickedAgent = agentsRef.current.find((agent) => {
            const agentTileX = Math.floor(agent.smoothX);
            const agentTileY = Math.floor(agent.smoothY);
            return agentTileX === tileX && agentTileY === tileY;
          });
          
          if (clickedAgent) {
            onAgentClickRef.current(clickedAgent);
          }
        },
      });

      const onResize = () => {
        if (!appRef.current || cancelled) return;
        const w = canvas.clientWidth || 800;
        const h = canvas.clientHeight || 600;
        appRef.current.renderer.resize(w, h);
        // Re-clamp after resize to avoid showing background
        const world = worldRef.current;
        if (world)
          clampViewport(
            world,
            w,
            h,
            worldWidthRef.current,
            worldHeightRef.current,
          );
      };
      window.addEventListener("resize", onResize);

      // Vision cone toggle: Shift+V (global handler)
      const onKeyDown = (e: KeyboardEvent) => {
        if (e.shiftKey && (e.key === 'V' || e.key === 'v')) {
          e.preventDefault();
          const world = worldRef.current;
          const agents = agentsRef.current;
          if (world && agents && agents.length > 0) {
            showVisionConesRef.current = !showVisionConesRef.current;
            if (showVisionConesRef.current) {
              renderVisionCones(
                world,
                agents,
                tiles2DRef.current,
                paletteRef.current,
                tileSize,
              );
            } else {
              clearVisionCones(world);
            }
          }
        }
      };
      window.addEventListener("keydown", onKeyDown);

      onReady?.();

      return () => {
        window.removeEventListener("resize", onResize);
        window.removeEventListener("keydown", onKeyDown);
        cleanupInteractions();
      };
    }

    init();

    return () => {
      cancelled = true;
      // Cleanup agent renderer
      if (agentRendererRef.current) {
        agentRendererRef.current.destroy();
        agentRendererRef.current = null;
      }
      if (trackingGuideRef.current) {
        trackingGuideRef.current.destroy();
        trackingGuideRef.current = null;
      }
      if (pathDebugGuideRef.current) {
        pathDebugGuideRef.current.destroy();
        pathDebugGuideRef.current = null;
      }
      const app = appRef.current;
      if (app) {
        app.destroy();
        appRef.current = null;
      }
      worldRef.current = null;
    };
  }, [snapshot, facilities, tileSize, background, onReady]); // Added facilities to deps for re-render

  return (
    <div style={{ width: "100%", height: "100%", position: "relative" }}>
      <canvas
        ref={canvasRef}
        style={{ width: "100%", height: "100%", display: "block" }}
      />
    </div>
  );
}


import { Assets } from 'pixi.js';

// 提取成獨立的函數
function getTileTexturePath(
  x: number,
  y: number,
  absId: number,
  areaType: string,
  tiles2D: number[][],
  width: number,
  height: number,
  basePath: string,
  tileVariants: number,
  isOriented: boolean,
): string {
  let fullpath = basePath;

  if(isOriented && absId !== 1000) { // Only apply orientation logic to non-bridge tiles, and non-park tiles (since park has its own logic)
    let down_id = Math.abs(tiles2D[y+1]?.[x] ?? 1);
    let left_id = Math.abs(tiles2D[y]?.[x-1] ?? 1);
    let right_id = Math.abs(tiles2D[y]?.[x+1] ?? 1);
    let up_id = Math.abs(tiles2D[y-1]?.[x] ?? 1);
    let upleft_id = Math.abs(tiles2D[y-1]?.[x-1] ?? 1);
    let upright_id = Math.abs(tiles2D[y-1]?.[x+1] ?? 1);
    let downleft_id = Math.abs(tiles2D[y+1]?.[x-1] ?? 1);
    let downright_id = Math.abs(tiles2D[y+1]?.[x+1] ?? 1);

    if (absId === 1) {
      // Special handling for grass: treat neighboring road as grass for grass case
      down_id = down_id === 0 ? 1 : down_id;
      left_id = left_id === 0 ? 1 : left_id;
      right_id = right_id === 0 ? 1 : right_id;
      up_id = up_id === 0 ? 1 : up_id;
      upleft_id = upleft_id === 0 ? 1 : upleft_id;
      upright_id = upright_id === 0 ? 1 : upright_id;
      downleft_id = downleft_id === 0 ? 1 : downleft_id;
      downright_id = downright_id === 0 ? 1 : downright_id;
    }

    if(tiles2D[y][x] < 0){ // indoor case, use center tile for simplicity
      fullpath += "center/";
    }
    else if(y === 0){ // first row
      if(x === 0){
        fullpath += "top_left_corner/";
      }
      else if(x === width - 1){
        fullpath += "top_right_corner/";
      }
      else if(left_id !== absId && right_id === absId && down_id === absId){
        fullpath += "top_left_corner/";
      }
      else if(left_id === absId && right_id !== absId && down_id === absId){
        fullpath += "top_right_corner/";
      }
      else{
        fullpath += "top_edge/";
      }
    }
    else if(y === height - 1){ // last row
      if(x === 0){
        fullpath += "bottom_left_corner/";
      }
      else if(x === width - 1){
        fullpath += "bottom_right_corner/";
      }
      else if(left_id !== absId && right_id === absId && up_id === absId){
        fullpath += "bottom_left_corner/";
      }
      else if(left_id === absId && right_id !== absId && up_id === absId){
        fullpath += "bottom_right_corner/";
      }
      else{
        fullpath += "bottom_edge/";
      }
    }
    else if(x === 0){ // first column
      if(up_id !== absId && down_id === absId && right_id === absId){
        fullpath += "top_left_corner/";
      }
      else if(up_id === absId && down_id !== absId && right_id === absId){
        fullpath += "bottom_left_corner/";
      }
      else{
        fullpath += "left_edge/";
      }
    }
    else if(x === width - 1){ // last column
      if(up_id !== absId && down_id === absId && left_id === absId){
        fullpath += "top_right_corner/";
      }
      else if(up_id === absId && down_id !== absId && left_id === absId){
        fullpath += "bottom_right_corner/";
      }
      else{
        fullpath += "right_edge/";
      }
    }
    else if(up_id !== absId && left_id !== absId) {
      fullpath += "top_left_corner/";
    }
    else if(up_id !== absId && right_id !== absId) {
      fullpath += "top_right_corner/";
    }
    else if(down_id !== absId && left_id !== absId) {
      fullpath += "bottom_left_corner/";
    }
    else if(down_id !== absId && right_id !== absId) {
      fullpath += "bottom_right_corner/";
    }
    else if(down_id !== absId) {
      fullpath += "bottom_edge/";
    }
    else if(up_id !== absId) {
      fullpath += "top_edge/";
    }
    else if(right_id !== absId) {
      fullpath += "right_edge/";
    }
    else if(left_id !== absId) {
      fullpath += "left_edge/";
    }
    // Reflect angle cases, this only reaches after all edge and corner cases are excluded and detected as center
    else if(up_id === absId && left_id === absId && upleft_id !== absId) {
      fullpath += "reflected_top_left_corner/";
    }
    else if(up_id === absId && right_id === absId && upright_id !== absId) {
      fullpath += "reflected_top_right_corner/";
    }
    else if(down_id === absId && left_id === absId && downleft_id !== absId) {
      fullpath += "reflected_bottom_left_corner/";
    }
    else if(down_id === absId && right_id === absId && downright_id !== absId) {
      fullpath += "reflected_bottom_right_corner/";
    }

    else { // center case
      fullpath += "center/";
    }
    

    fullpath += (Math.floor(Math.random() * tileVariants)).toString();
  }


  else if(areaType === "bridge") { // bridge case
    if (tiles2D[y-1][x] === 2){
      fullpath += "top";
    }
    else if (tiles2D[y+1][x] === 2){
      fullpath += "bottom";
    }
    else if (tiles2D[y][x-1] === 2){
      fullpath += "left";
    }
    else if (tiles2D[y][x+1] === 2){
      fullpath += "right";
    }
    else {
      let pathSuffix = "horizontal";
      for(let i = 1;; i++) {
        if (tiles2D[y]?.[x+i] === 2) {
          pathSuffix = "vertical";
          break;
        }
        else if (tiles2D[y]?.[x+i] !== 1000) {
          break;
        }
      }
      fullpath += pathSuffix;
      // console.log(`Bridge tile at (${x},${y}) with path suffix "${fullpath}"`);
    }
  }

  return fullpath + ".png";
}

async function drawTiles(
  snapshot: TileWorldSnapshot,
  world: Container,
  tileSize: number,
  paletteRef: React.MutableRefObject<
    Record<
      number,
      {
        type?: string;
        displayName?: string;
        walled?: boolean;
        colorHex?: string;
        category?: string;
        areaType?: string;
        indoor?: boolean;
      }
    >
  >,
  tiles2DRef: React.MutableRefObject<number[][]>,
) {
  
  const { width, height, tiles2D, palette } = snapshot;

  // Cache tiles2D for inspector
  tiles2DRef.current = tiles2D;

  // Build palette map
  const paletteMap: Record<
    number,
    {
      type?: string;
      displayName?: string;
      walled?: boolean;
      colorHex?: string;
      category?: string;
      indoor?: boolean;
    }
  > = {};
  if (Array.isArray(palette)) {
    for (const entry of palette) {
      const id = entry.tileId;
      let colorHex: string | undefined;
      const rawColor = entry.color;
      if (typeof rawColor === "string") {
        colorHex = rawColor.startsWith("#") ? rawColor : `#${rawColor}`;
      } else if (typeof rawColor === "number") {
        colorHex = `#${rawColor.toString(16).padStart(6, "0")}`;
      }
      paletteMap[id] = {
        type:
          typeof entry.type === "string"
            ? entry.type
            : String(entry.type ?? id),
        displayName: entry.displayName,
        walled: entry.walled,
        colorHex,
        category: entry.category,
        indoor: entry.indoor,
      };
    }
  }
  paletteRef.current = paletteMap;

  // Build reverse lookup: ID -> area type for texture loading
  const idToAreaTypeMap: Record<number, string> = {};
  for (const [idStr, entry] of Object.entries(paletteMap)) {
    const id = Number(idStr);
    if (entry.type) {
      idToAreaTypeMap[id] = entry.type;
    }
  }

  const textureContainer = new Container();
  textureContainer.name = "textureContainer";
  textureContainer.zIndex = 1;

  const fallbackContainer = new Container();
  fallbackContainer.name = "fallbackContainer";
  fallbackContainer.zIndex = 0;

  const doorContainer = new Container();
  doorContainer.name = "doorContainer";
  doorContainer.zIndex = 100;

  world.addChildAt(textureContainer, 0);
  world.addChildAt(fallbackContainer, 1);
  world.addChildAt(doorContainer, 2);

  // 第一步：收集所有需要的紋理和它們的映射關係
  const texturePaths = new Set<string>();
  const textureConfigs: Record<string, string> = {};
  const areaTypeToPathMap: Record<string, string> = {}; // areaType -> fullpath

  for (let i = 0; i <= 2; i++) {
    texturePaths.add(`/assets/textures/tiles/0_road/bottom_edge/${i}.png`);
    texturePaths.add(`/assets/textures/tiles/0_road/bottom_left_corner/${i}.png`);
    texturePaths.add(`/assets/textures/tiles/0_road/bottom_right_corner/${i}.png`);
    texturePaths.add(`/assets/textures/tiles/0_road/center/${i}.png`);
    texturePaths.add(`/assets/textures/tiles/0_road/left_edge/${i}.png`);
    texturePaths.add(`/assets/textures/tiles/0_road/reflected_bottom_left_corner/${i}.png`);
    texturePaths.add(`/assets/textures/tiles/0_road/reflected_bottom_right_corner/${i}.png`);
    texturePaths.add(`/assets/textures/tiles/0_road/reflected_top_left_corner/${i}.png`);
    texturePaths.add(`/assets/textures/tiles/0_road/reflected_top_right_corner/${i}.png`);
    texturePaths.add(`/assets/textures/tiles/0_road/right_edge/${i}.png`);
    texturePaths.add(`/assets/textures/tiles/0_road/top_edge/${i}.png`);
    texturePaths.add(`/assets/textures/tiles/0_road/top_left_corner/${i}.png`);
    texturePaths.add(`/assets/textures/tiles/0_road/top_right_corner/${i}.png`);
  }



  
  for (let y = 0; y < height; y++) {
    const row = tiles2D[y];
    if (!row) continue;
    for (let x = 0; x < width; x++) {
      const id = row[x] ?? 0;
      const absId = Math.abs(id);
      const areaType = idToAreaTypeMap[absId];
      
      if (areaType) {
        const textureConfig = getAreaTexture(areaType);
        if (textureConfig?.source) {
          const tileVariants_number = textureConfig.tileVariants || 0;
          const basePath = "/assets/textures/" + textureConfig.source;
          const is_oriented = textureConfig.isOriented || false;
          const fullpath = getTileTexturePath(x, y, absId, areaType, tiles2D, width, height, basePath, tileVariants_number, is_oriented);

          // 記錄映射關係
          areaTypeToPathMap[areaType + "_" + x + "_" + y] = fullpath; // Make unique per tile
          
          texturePaths.add(fullpath);
          const alias = `texture_${absId}_${areaType}_${x}_${y}`; // Include coordinates in alias
          textureConfigs[fullpath + "_" + x + "_" + y] = alias; // Make textureConfigs key unique per tile
        }
      }
      if(id < 0) {
        if (!paletteMap[Math.abs(id)].indoor === true){
          // console.log(`Found indoor tile at (${x},${y}) with areaType "${areaType}" and indoor ${paletteMap[Math.abs(id)].indoor}`);
          // Also add door texture for indoor tiles
          let doorTexturePath = "/assets/textures/door/";
          if(Math.abs(tiles2D[y-1][x]) === absId && Math.abs(tiles2D[y+1][x]) === absId) {
            doorTexturePath += "top";
          }
          else if(Math.abs(tiles2D[y+1][x]) !== absId && Math.abs(tiles2D[y-1][x]) === absId) {
            doorTexturePath += "bottom";
          }
          else if(Math.abs(tiles2D[y][x-1]) !== absId && Math.abs(tiles2D[y][x+1]) === absId) {
            doorTexturePath += "left";
          }
          else if(Math.abs(tiles2D[y][x+1]) !== absId && Math.abs(tiles2D[y][x-1]) === absId) {
            doorTexturePath += "right";
          }
          doorTexturePath += ".png";
          texturePaths.add(doorTexturePath);
          textureConfigs[doorTexturePath] = "door_texture";
        }
      }
    }
  }
  
  // 第二步：嘗試加載所有紋理，記錄成功和失敗的
  const textureCache: Record<string, Texture> = {};
  const failedTextures: Set<string> = new Set();

  
  // 逐個加載紋理
  const loadPromises = Array.from(texturePaths).map(async (fullpath) => {
    try {
      const texture = await Assets.load(fullpath);
      // Store texture by its actual path, not by alias
      textureCache[fullpath] = texture;
      // console.log(`Successfully loaded texture: ${fullpath}`);
      return { success: true, path: fullpath };
    } catch (error: any) {
      // console.warn(`Failed to load texture: ${fullpath}`, error);
      failedTextures.add(fullpath);
      return { success: false, path: fullpath, error };
    }
  });
  
  // 等待所有加載完成
  await Promise.allSettled(loadPromises);
  
  // 第三步：渲染圖塊
  let textureCount = 0;
  let fallbackCount = 0;
  
  for (let y = 0; y < height; y++) {
    const row = tiles2D[y];
    if (!row) continue;
    for (let x = 0; x < width; x++) {
      const id = row[x] ?? 0;
      const absId = Math.abs(id);
      const paletteEntry = paletteRef.current[id];
      
      let areaType = idToAreaTypeMap[absId];
      if (!areaType && paletteEntry?.type && !isNaN(Number(paletteEntry.type))) {
        areaType = idToAreaTypeMap[Number(paletteEntry.type)];
      }
      if (!areaType) {
        areaType = paletteEntry?.type || String(absId);
      }

      // 嘗試渲染紋理
      let textureRendered = false;

      if (areaType) {
        const textureConfig = getAreaTexture(areaType);
        // if(id === 0){
        //   console.log(`Rendering tile at (${x},${y}) with ID 0, areaType "${areaType}". This should use the default texture if available.`);
        //   console.log(`Texture config for areaType "${areaType}":`, textureConfig);
        // }
        
        if (textureConfig?.source) {
          const basePath = "/assets/textures/" + textureConfig.source;
          const tileVariants_number = textureConfig.tileVariants || 0;
          const is_oriented = textureConfig.isOriented || false;
          const fullpath = getTileTexturePath(x, y, absId, areaType, tiles2D, width, height, basePath, tileVariants_number, is_oriented);

          // console.log(`Rendering tile at (${x},${y}) with areaType "${areaType}" using texture path: ${fullpath}`);
          // if (id === 0) {
          //   console.log(`[DEBUG] Reflected corner at (${x},${y})`);
          //   console.log(`  Fullpath: ${fullpath}`);
          //   console.log(`  In textureCache? ${!!textureCache[fullpath]}`);
          //   console.log(`  In failedTextures? ${failedTextures.has(fullpath)}`);
            
          //   // 打印所有类似的路径，看看是否有其他 variant 加载成功
          //   const baseWithoutVariant = fullpath.substring(0, fullpath.lastIndexOf('/') + 1);
          //   console.log(`  Checking variants in ${baseWithoutVariant}:`);
          //   for (let i = 0; i < tileVariants_number; i++) {
          //     const testPath = `${baseWithoutVariant}${i}.png`;
          //     console.log(`    ${testPath}: ${!!textureCache[testPath] ? '✅ loaded' : '❌ not loaded'}`);
          //   }
          // }

          // Check if this texture failed to load
          if (failedTextures.has(fullpath)) {
            const fallbackColor = paletteEntry?.colorHex 
              ? parseInt(paletteEntry.colorHex.slice(1), 16) >>> 0
              : getAreaFallbackColor(areaType || "unknown");
            
            const graphics = new Graphics();
            graphics.rect(x * tileSize, y * tileSize, tileSize, tileSize)
              .fill(fallbackColor);
            fallbackContainer.addChild(graphics);
            fallbackCount++;
            continue;
          }
          
          // Get texture directly by path
          const texture = textureCache[fullpath];

          if (texture) {
            const sprite = new Sprite(texture);
            sprite.width = tileSize;
            sprite.height = tileSize;
            sprite.x = x * tileSize;
            sprite.y = y * tileSize;
            textureContainer.addChild(sprite);
            textureRendered = true;
            textureCount++;
          }
        }
        if (id < 0) {
          // console.log(`Rendering door for indoor tile  at (${x},${y}) with areaType "${areaType}" and indoor ${paletteMap[absId]?.indoor}`);
          if (paletteMap[Math.abs(id)].indoor === true) {
            let doorTexturePath = "/assets/textures/door/";
            if(Math.abs(tiles2D[y-1][x]) !== absId && Math.abs(tiles2D[y+1][x]) === absId) {
              doorTexturePath += "top";
            }
            else if(Math.abs(tiles2D[y+1][x]) !== absId && Math.abs(tiles2D[y-1][x]) === absId) {
              doorTexturePath += "bottom";
            }
            else if(Math.abs(tiles2D[y][x-1]) !== absId && Math.abs(tiles2D[y][x+1]) === absId) {
              doorTexturePath += "left";
            }
            else if(Math.abs(tiles2D[y][x+1]) !== absId && Math.abs(tiles2D[y][x-1]) === absId) {
              doorTexturePath += "right";
            }
            doorTexturePath += ".png";
            const doorTexture = textureCache[doorTexturePath];
            const doorSprite = new Sprite(doorTexture);
            doorSprite.width = tileSize;
            doorSprite.height = tileSize;
            doorSprite.x = x * tileSize;
            doorSprite.y = y * tileSize;
            doorContainer.addChild(doorSprite);
            
        }
        }
      }

      // 如果紋理渲染失敗
      if (!textureRendered) {
        // console.warn(`No texture for tile at (${x},${y}) with areaType "${areaType}". Using fallback color.`);
        // console.warn(`The path "${areaTypeToPathMap[areaType + "_" + x + "_" + y]}" was attempted for this tile.`);

        const fallbackColor = paletteEntry?.colorHex 
          ? parseInt(paletteEntry.colorHex.slice(1), 16) >>> 0
          : getAreaFallbackColor(areaType || "unknown");
        
        const graphics = new Graphics();
        graphics.rect(x * tileSize, y * tileSize, tileSize, tileSize)
          .fill(fallbackColor);
        fallbackContainer.addChild(graphics);
        fallbackCount++;
      }
    }
  }
}

/**
 * Draw facilities on top of the tile map using their colour as fallback.
 * Each facility is rendered as a colored rectangle at its grid position.
 * Handles dimension and rotation of facilities.
 */


import { loadFacilityTextures } from './textureConfig';



async function drawFacilities(
  facilities: FacilityMarker[],
  world: Container,
  tileSize: number,
) {
  // console.log("drawFacilities: Starting to draw", facilities.length, "facilities");
  // console.log("Tile size:", tileSize);
  
  const facilityContainer = new Container();
  facilityContainer.name = "facilityContainer";

  const fallbackContainer = new Graphics();
  fallbackContainer.name = "facilityFallbackContainer";

  facilityContainer.zIndex = 100;
  fallbackContainer.zIndex = 99;
  world.addChild(facilityContainer);
  world.addChild(fallbackContainer);

  // 收集所有唯一的设施类型
  const uniqueFacilityNames = [...new Set(facilities.map(f => f.name))];
  // console.log("Loading textures for facilities:", uniqueFacilityNames);

  // 批量加载所有需要的设施纹理
  const textureCache = await loadFacilityTextures(uniqueFacilityNames);
  
  // 渲染所有设施
  for (const f of facilities) {
    const texture_sets = textureCache[f.name];
    // console.log("Loading texture_sets: ", texture_sets.length, "for facility:", f.name);
    const texture = texture_sets[Math.min(f.rotation % texture_sets.length)]; // Get texture based on rotation, with fallback to last texture in set

    // Get dimension and center, with defaults
    const dimension = f.dimension ?? [1, 1];
    const center = f.center ?? [0, 0];
    const rotation = f.rotation ?? 0;
    
    // 原始尺寸
    const originalWidth = dimension[0];
    const originalHeight = dimension[1];
    
    // 如果有纹理，使用纹理渲染
    if (texture) {
      // 创建容器来放置所有精灵
      const container = new Container();
      container.name = `facility_container_${f.name}_${f.x}_${f.y}`;
      
      // 如果设施尺寸是1x1，在每个格子中心显示完整图片
      const size = tileSize * 0.9;
      if (originalWidth === 1 && originalHeight === 1) {
        // 1x1设施：在网格中心放一张图片
        const sprite = new Sprite(texture);
        
        sprite.width = size;
        sprite.height = texture.height / texture.width * size; // Maintain aspect ratio
        
        // 计算格子中心像素坐标
        const pixelX = f.x * tileSize + tileSize/2;
        const pixelY = f.y * tileSize + tileSize/2;
        
        // 设置精灵位置（在格子中心）
        sprite.x = pixelX;
        sprite.y = pixelY;
        
        // 锚点设置为精灵中心
        sprite.anchor.set(0.5);
        
        // 按rotation旋转图片
        // sprite.rotation = rotation * (Math.PI / 2);
        
        // console.log(`  1x1: grid (${f.x},${f.y}) -> pixel center (${pixelX},${pixelY})`);
        
        sprite.name = `facility_${f.name}_${f.x}_${f.y}`;
        (sprite as any).facilityData = f;
        container.addChild(sprite);
      } 
      // 如果设施尺寸大于1x1，多个格子共同显示一张图片
      else {
        
        // 计算设施的左上角网格坐标
        const topLeftGridX = f.x - center[0];
        const topLeftGridY = f.y - center[1];
        
        // 计算设施的右下角网格坐标
        const bottomRightGridX = topLeftGridX + originalWidth - 1;
        const bottomRightGridY = topLeftGridY + originalHeight - 1;
        
        // console.log(`  Grid bounds: (${topLeftGridX},${topLeftGridY}) to (${bottomRightGridX},${bottomRightGridY})`);
        
        // 创建一个精灵覆盖整个设施区域
        const sprite = new Sprite(texture);
        
        // 计算设施区域的像素尺寸
        let facilityPixelWidth: number;
        let facilityPixelHeight: number;
        if (rotation % 2 === 0) {
          // For 0° or 180°, use width to determine aspect ratio
          facilityPixelWidth = originalWidth * size;
          facilityPixelHeight = texture.height / texture.width * facilityPixelWidth;
        }
        else {
          // For 90° or 270°, use height to determine aspect ratio
          facilityPixelWidth = originalHeight * size;
          facilityPixelHeight = texture.height / texture.width * facilityPixelWidth;
        }
        
        
        // 设置精灵尺寸为整个设施区域
        sprite.width = facilityPixelWidth;
        sprite.height = facilityPixelHeight;
        
        // 计算设施区域的中心像素坐标
        // 注意：这里的中心是设施几何中心，不是网格中心
        let facilityCenterPixelX = (topLeftGridX + originalWidth/2) * tileSize;
        let facilityCenterPixelY = (topLeftGridY + originalHeight/2) * tileSize;
        
        // console.log(`  Facility pixel size: ${facilityPixelWidth}x${facilityPixelHeight}`);
        // console.log(`  Facility center pixel: (${facilityCenterPixelX},${facilityCenterPixelY})`);

        let x_offset = facilityCenterPixelX - f.x * tileSize;
        let y_offset = facilityCenterPixelY - f.y * tileSize;

        // console.log(`  Initial offsets: x_offset=${x_offset}, y_offset=${y_offset}`);

        switch(rotation){
          case 0:
            // No offset needed
            break;
          case 1:
            facilityCenterPixelX -= x_offset / 2;
            facilityCenterPixelY -= y_offset;
            break;
          case 2:
            facilityCenterPixelX -= x_offset;
            break;
          case 3:
            facilityCenterPixelX -= x_offset / 2;
            facilityCenterPixelY += y_offset;
            break;
        }
        
        // 设置精灵位置（设施几何中心）
        sprite.x = facilityCenterPixelX;
        sprite.y = facilityCenterPixelY;
        // console.log(`  Sprite position set to facility center at (${sprite.x}, ${sprite.y})`);
        
        // 锚点设置为精灵中心
        sprite.anchor.set(0.5);
        
        // 按rotation旋转整个图片
        // sprite.rotation = rotation * (Math.PI / 2);
        
        sprite.name = `facility_${f.name}_${f.x}_${f.y}`;
        (sprite as any).facilityData = f;
        container.addChild(sprite);
        
      }
      
      // 容器位置就是(0,0)
      container.x = 0;
      container.y = 0;
      
      (container as any).facilityData = f;
      facilityContainer.addChild(container);
      
    } 
    // 如果没有纹理，使用后备颜色绘制
    else {
      // Convert hex colour string to number
      let colorNum = 0x808080;
      if (f.colour && typeof f.colour === "string") {
      const hex = f.colour.startsWith("#") ? f.colour.slice(1) : f.colour;
      colorNum = parseInt(hex, 16) >>> 0;
    }

    // Get dimension and center, with defaults
    const dimension = f.dimension ?? [1, 1];
    const center = f.center ?? [0, 0];
    const rotation = f.rotation ?? 0;

    // Calculate actual width and height after rotation
    // rotation: 0 (N), 1 (E/90°), 2 (S/180°), 3 (W/270°)
    let width = dimension[0];
    let height = dimension[1];

    // For 90° or 270° rotation, swap width and height
    if (rotation === 1 || rotation === 3) {
      [width, height] = [height, width];
    }

    // Calculate the top-left corner position considering rotation around center
    // The facility's (x, y) is the position of the center point after rotation
    let offsetX = 0;
    let offsetY = 0;

    // Calculate offset based on rotation
    // For each rotation, we need to figure out where the top-left corner ends up
    switch (rotation) {
      case 0: // No rotation
        offsetX = -center[0];
        offsetY = -center[1];
        break;
      case 1: // 90° clockwise: original (cx, cy) -> (cy, -cx)
        offsetX = -center[1];
        offsetY = -(dimension[0] - 1 - center[0]);
        break;
      case 2: // 180°: original (cx, cy) -> (-cx, -cy)
        offsetX = -(dimension[0] - 1 - center[0]);
        offsetY = -(dimension[1] - 1 - center[1]);
        break;
      case 3: // 270° clockwise: original (cx, cy) -> (-cy, cx)
        offsetX = -(dimension[1] - 1 - center[1]);
        offsetY = -center[0];
        break;
    }

    const drawX = (f.x + offsetX) * tileSize;
    const drawY = (f.y + offsetY) * tileSize;
    const drawWidth = width * tileSize;
    const drawHeight = height * tileSize;


    // Draw facility with a small inset to differentiate from tiles
    const inset = tileSize * 0.1;
    fallbackContainer.rect(
      drawX + inset,
      drawY + inset,
      drawWidth - inset * 2,
      drawHeight - inset * 2,
    ).fill(colorNum);
  }
  }
  
}

function emitInspector(
  canvas: HTMLCanvasElement,
  world: Container,
  paletteMap: Record<
    number,
    {
      type?: string;
      displayName?: string;
      walled?: boolean;
      colorHex?: string;
      category?: string;
      indoor?: boolean;
    }
  >,
  tiles2D: number[][],
  facilityMap: Map<string, { name: string; category?: string }>,
  tileSize: number,
  onInspectorOverlay: WorldViewProps["onInspectorOverlay"] | undefined,
  sx: number,
  sy: number,
  agents?: AgentRenderState[] | null,
) {
  if (!onInspectorOverlay) return;

  // Safety check for tiles2D
  if (!tiles2D || tiles2D.length === 0) {
    onInspectorOverlay({
      hoverInfo: null,
      mousePos: null,
      canvasWidth: canvas.clientWidth || 800,
      canvasHeight: canvas.clientHeight || 600,
    });
    return;
  }

  const scale = world.scale.x;
  const worldX = (sx - world.x) / scale;
  const worldY = (sy - world.y) / scale;
  const cellX = Math.floor(worldX / tileSize);
  const cellY = Math.floor(worldY / tileSize);

  let hoverInfo: InspectorHoverInfo | null = null;
  // Lookup tileId from tiles2D and get properties from palette
  if (
    cellY >= 0 &&
    cellY < tiles2D.length &&
    cellX >= 0 &&
    cellX < (tiles2D[cellY]?.length ?? 0)
  ) {
    const tileId = tiles2D[cellY][cellX];
    const props = paletteMap[tileId] ?? paletteMap[Math.abs(tileId)]; // Handle negative IDs
    const colorHex = props?.colorHex ?? "#333333";
    const colorInt = parseInt(colorHex.slice(1), 16) >>> 0;
    // Derive indoor fallback from backend config if not present in palette
    let indoorFlag: boolean | undefined = props?.indoor;
    if (typeof indoorFlag !== "boolean") {
      try {
        const idToAreaType = getIdToAreaTypeMap();
        const areaType = idToAreaType[Math.abs(tileId)];
        indoorFlag = areaType ? mapConfig.area_types[areaType]?.indoor : undefined;
      } catch {}
    }
    // Look up facility at this coordinate
    const facilityKey = `${cellX},${cellY}`;
    const facilityInfo = facilityMap.get(facilityKey);
    const facilityName = facilityInfo?.name ?? "";
    const facilityCategory = facilityInfo?.category;
    hoverInfo = {
      cellX,
      cellY,
      tileX: cellX,
      tileY: cellY,
      id: Math.abs(tileId),
      type: props?.type ?? "",
      name: props?.displayName ?? "",
      color: colorInt,
      facility: facilityName,
      category: facilityCategory ?? props?.category,
      facilityCategory: facilityCategory,
      walled: props?.walled ?? false,
      indoor: indoorFlag,
    };

    // Check if there's an agent on this tile
    if (agents && agents.length > 0) {
      const agentOnTile = agents.find(
        (a) => Math.floor(a.smoothX) === cellX && Math.floor(a.smoothY) === cellY
      );
      if (agentOnTile) {
        (hoverInfo as any).agent = {
          id: agentOnTile.id,
          name: agentOnTile.name,
          age: agentOnTile.age,
          action_state: agentOnTile.action_state,
        };
      }
    }
  } else {
    // Out of bounds - provide fallback
    hoverInfo = {
      cellX,
      cellY,
      tileX: cellX,
      tileY: cellY,
      id: undefined,
      type: "out-of-bounds",
      name: "",
      color: 0x000000,
      facility: "",
      category: undefined,
      facilityCategory: undefined,
      walled: false,
    };
  }

  onInspectorOverlay({
    hoverInfo,
    mousePos: { x: sx, y: sy },
    canvasWidth: canvas.clientWidth || 800,
    canvasHeight: canvas.clientHeight || 600,
  });
}
