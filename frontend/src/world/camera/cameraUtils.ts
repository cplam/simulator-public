import type { Container } from "pixi.js";
import { LOCKED_TRACK_ZOOM } from "../../types/config";

/**
 * Zoom constraints for the camera system.
 */
export const CAMERA_ZOOM = {
  MIN: 0.2,
  MAX: 30.0,
} as const;

/**
 * Calculates the effective minimum zoom level that ensures the world covers the canvas.
 * @param canvasWidth - Width of the canvas
 * @param canvasHeight - Height of the canvas
 * @param worldWidth - Width of the world in pixels
 * @param worldHeight - Height of the world in pixels
 * @param hardMinZoom - Hard minimum zoom limit
 * @returns The effective minimum zoom level
 */
export function calculateEffectiveMinZoom(
  canvasWidth: number,
  canvasHeight: number,
  worldWidth: number,
  worldHeight: number,
  hardMinZoom: number = CAMERA_ZOOM.MIN,
): number {
  const fitZoom = Math.max(canvasWidth / worldWidth, canvasHeight / worldHeight);
  return Math.max(hardMinZoom, fitZoom);
}

/**
 * Clamps a zoom value within the allowed range.
 * @param zoom - The zoom value to clamp
 * @param minZoom - Minimum allowed zoom
 * @param maxZoom - Maximum allowed zoom
 * @returns The clamped zoom value
 */
export function clampZoom(
  zoom: number,
  minZoom: number = CAMERA_ZOOM.MIN,
  maxZoom: number = CAMERA_ZOOM.MAX,
): number {
  return Math.max(minZoom, Math.min(maxZoom, zoom));
}

/**
 * Ensures the world container stays within the canvas viewport.
 * Prevents black background from being exposed during panning.
 * @param world - The Pixi Container representing the world
 * @param canvasWidth - Width of the canvas
 * @param canvasHeight - Height of the canvas
 * @param worldWidth - Logical width of the world in pixels
 * @param worldHeight - Logical height of the world in pixels
 */
export function clampViewport(
  world: Container,
  canvasWidth: number,
  canvasHeight: number,
  worldWidth: number,
  worldHeight: number,
): void {
  const scale = world.scale.x;
  const viewW = worldWidth * scale;
  const viewH = worldHeight * scale;

  let minX: number, maxX: number, minY: number, maxY: number;

  // Horizontal clamping
  if (viewW >= canvasWidth) {
    // World wider than canvas: prevent edges from showing black
    minX = canvasWidth - viewW; // left limit (most negative)
    maxX = 0; // right limit (most positive)
  } else {
    // World narrower than canvas: center it
    const centerX = (canvasWidth - viewW) / 2;
    minX = maxX = centerX;
  }

  // Vertical clamping
  if (viewH >= canvasHeight) {
    // World taller than canvas: prevent edges from showing black
    minY = canvasHeight - viewH;
    maxY = 0;
  } else {
    // World shorter than canvas: center it
    const centerY = (canvasHeight - viewH) / 2;
    minY = maxY = centerY;
  }

  // Apply clamp
  if (world.x < minX) world.x = minX;
  if (world.x > maxX) world.x = maxX;
  if (world.y < minY) world.y = minY;
  if (world.y > maxY) world.y = maxY;
}

/**
 * Options for setting up camera interactions.
 */
export interface CameraInteractionOptions {
  getCanvasSize: () => { w: number; h: number };
  getWorldSize: () => { w: number; h: number };
  minZoom: number;
  maxZoom: number;
  onHover?: (screenX: number, screenY: number) => void;
  /** Called when canvas is clicked (not dragged). Screen coordinates are passed. */
  onClick?: (screenX: number, screenY: number) => void;
  /** Whether camera interactions (pan/zoom) are locked */
  isLocked?: () => boolean;
}

/**
 * Sets up camera interaction handlers for panning, zooming, and hover events.
 * @param canvas - The canvas element
 * @param world - The Pixi Container representing the world
 * @param opts - Interaction options
 * @returns Cleanup function to remove event listeners
 */
export function setupCameraInteractions(
  canvas: HTMLCanvasElement,
  world: Container,
  opts: CameraInteractionOptions,
): () => void {
  // Wheel zoom handler
  const onWheel = (e: WheelEvent) => {
    e.preventDefault();
    // Skip if camera is locked
    if (opts.isLocked?.()) return;
    
    const delta = Math.sign(e.deltaY);
    const factor = delta > 0 ? 0.9 : 1.1;
    const oldScale = world.scale.x;
    let newScale = oldScale * factor;

    // Calculate dynamic minZoom to cover the canvas
    const { w: canvasW, h: canvasH } = opts.getCanvasSize();
    const { w: worldW, h: worldH } = opts.getWorldSize();
    
    const effectiveMinZoom = calculateEffectiveMinZoom(
      canvasW,
      canvasH,
      worldW,
      worldH,
      opts.minZoom,
    );

    // Clamp zoom range
    newScale = clampZoom(newScale, effectiveMinZoom, opts.maxZoom);

    const rect = canvas.getBoundingClientRect();
    const cx = e.clientX - rect.left;
    const cy = e.clientY - rect.top;

    const wx = (cx - world.x) / oldScale;
    const wy = (cy - world.y) / oldScale;

    world.scale.set(newScale);
    world.x = cx - wx * newScale;
    world.y = cy - wy * newScale;

    // Clamp to avoid seeing outside the map
    clampViewport(world, canvasW, canvasH, worldW, worldH);
  };
  canvas.addEventListener("wheel", onWheel, { passive: false });

  // Drag panning
  let dragging = false;
  let lastX = 0;
  let lastY = 0;
  let hasMoved = false; // Track if mouse moved during drag (to distinguish click vs drag)
  let mouseDownX = 0;
  let mouseDownY = 0;
  const CLICK_THRESHOLD = 5; // Pixels of movement tolerance for click detection

  const onMouseDown = (e: MouseEvent) => {
    dragging = true;
    lastX = e.clientX;
    lastY = e.clientY;
    mouseDownX = e.clientX;
    mouseDownY = e.clientY;
    hasMoved = false;
  };
  canvas.addEventListener("mousedown", onMouseDown);

  const onWindowMouseMove = (e: MouseEvent) => {
    if (!dragging) return;
    const dx = e.clientX - lastX;
    const dy = e.clientY - lastY;
    
    // Track total movement from mousedown position
    const totalMoveX = Math.abs(e.clientX - mouseDownX);
    const totalMoveY = Math.abs(e.clientY - mouseDownY);
    if (totalMoveX > CLICK_THRESHOLD || totalMoveY > CLICK_THRESHOLD) {
      hasMoved = true;
    }
    
    // Skip panning if camera is locked
    if (opts.isLocked?.()) {
      lastX = e.clientX;
      lastY = e.clientY;
      return;
    }
    
    world.x += dx;
    world.y += dy;
    const { w: canvasW, h: canvasH } = opts.getCanvasSize();
    const { w: worldW, h: worldH } = opts.getWorldSize();
    clampViewport(world, canvasW, canvasH, worldW, worldH);
    lastX = e.clientX;
    lastY = e.clientY;
  };
  window.addEventListener("mousemove", onWindowMouseMove);

  const onWindowMouseUp = (e: MouseEvent) => {
    if (dragging && !hasMoved && opts.onClick) {
      // It was a click, not a drag
      const rect = canvas.getBoundingClientRect();
      const sx = e.clientX - rect.left;
      const sy = e.clientY - rect.top;
      opts.onClick(sx, sy);
    }
    dragging = false;
    hasMoved = false;
  };
  window.addEventListener("mouseup", onWindowMouseUp);

  // Hover inspector - Throttled
  let lastHoverTime = 0;
  const onCanvasMouseMove = (e: MouseEvent) => {
    if (!opts.onHover) return;
    const now = performance.now();
    if (now - lastHoverTime < 40) return; // Limit to ~25fps
    lastHoverTime = now;

    const rect = canvas.getBoundingClientRect();
    const sx = e.clientX - rect.left;
    const sy = e.clientY - rect.top;
    opts.onHover(sx, sy);
  };
  canvas.addEventListener("mousemove", onCanvasMouseMove);

  // Cleanup function
  return () => {
    canvas.removeEventListener("wheel", onWheel);
    canvas.removeEventListener("mousedown", onMouseDown);
    window.removeEventListener("mousemove", onWindowMouseMove);
    window.removeEventListener("mouseup", onWindowMouseUp);
    canvas.removeEventListener("mousemove", onCanvasMouseMove);
  };
}

/**
 * Converts screen coordinates to world coordinates.
 * @param screenX - Screen X coordinate
 * @param screenY - Screen Y coordinate
 * @param world - The Pixi Container representing the world
 * @returns World coordinates [x, y]
 */
export function screenToWorld(
  screenX: number,
  screenY: number,
  world: Container,
): [number, number] {
  const scale = world.scale.x;
  const worldX = (screenX - world.x) / scale;
  const worldY = (screenY - world.y) / scale;
  return [worldX, worldY];
}

/**
 * Converts world coordinates to screen coordinates.
 * @param worldX - World X coordinate
 * @param worldY - World Y coordinate
 * @param world - The Pixi Container representing the world
 * @returns Screen coordinates [x, y]
 */
export function worldToScreen(
  worldX: number,
  worldY: number,
  world: Container,
): [number, number] {
  const scale = world.scale.x;
  const screenX = worldX * scale + world.x;
  const screenY = worldY * scale + world.y;
  return [screenX, screenY];
}

/**
 * Converts world coordinates to tile/cell coordinates.
 * @param worldX - World X coordinate
 * @param worldY - World Y coordinate
 * @param tileSize - Size of a tile in pixels
 * @returns Tile coordinates [cellX, cellY]
 */
export function worldToTile(
  worldX: number,
  worldY: number,
  tileSize: number,
): [number, number] {
  const cellX = Math.floor(worldX / tileSize);
  const cellY = Math.floor(worldY / tileSize);
  return [cellX, cellY];
}

/**
 * Converts screen coordinates directly to tile/cell coordinates.
 * @param screenX - Screen X coordinate
 * @param screenY - Screen Y coordinate
 * @param world - The Pixi Container representing the world
 * @param tileSize - Size of a tile in pixels
 * @returns Tile coordinates [cellX, cellY]
 */
export function screenToTile(
  screenX: number,
  screenY: number,
  world: Container,
  tileSize: number,
): [number, number] {
  const [worldX, worldY] = screenToWorld(screenX, screenY, world);
  return worldToTile(worldX, worldY, tileSize);
}

/**
 * Zoom level used when tracking an agent.
 */
export const TRACKING_ZOOM = LOCKED_TRACK_ZOOM;

/**
 * Centers the camera on a tile position.
 * @param world - The Pixi Container representing the world
 * @param tileX - Tile X coordinate
 * @param tileY - Tile Y coordinate
 * @param tileSize - Size of a tile in pixels
 * @param canvasWidth - Canvas width in pixels
 * @param canvasHeight - Canvas height in pixels
 * @param worldWidth - World width in pixels
 * @param worldHeight - World height in pixels
 * @param zoom - Optional zoom level (if provided, sets zoom; otherwise keeps current)
 */
export function centerOnTile(
  world: Container,
  tileX: number,
  tileY: number,
  tileSize: number,
  canvasWidth: number,
  canvasHeight: number,
  worldWidth: number,
  worldHeight: number,
  zoom?: number,
): void {
  // Set zoom if provided
  if (zoom !== undefined) {
    world.scale.set(zoom);
  }
  
  const scale = world.scale.x;
  // Center of the tile in world coordinates
  const worldX = (tileX + 0.5) * tileSize;
  const worldY = (tileY + 0.5) * tileSize;
  
  // Position world so that the tile is centered on canvas
  world.x = canvasWidth / 2 - worldX * scale;
  world.y = canvasHeight / 2 - worldY * scale;
  
  // Apply clamping to stay within bounds
  clampViewport(world, canvasWidth, canvasHeight, worldWidth, worldHeight);
}
