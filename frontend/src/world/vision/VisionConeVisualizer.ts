import { Graphics, Container } from "pixi.js";
import type { AgentRenderState } from "../../types";
import mapConfig, { getIdToAreaTypeMap } from "../map/mapConfigLoader";

/**
 * Vision Cone Visualization
 * Renders the visible area for each agent as a semi-transparent grey overlay
 */

const VISION_CONE_COLOR = 0xcccccc; // Light grey
const VISION_CONE_ALPHA = 0.35; // Slightly transparent
const VISION_RADIUS = 10; // Default agent vision radius (units/tiles)

export interface VisionConeVisualizerOptions {
  visionRadius?: number;
  color?: number;
  alpha?: number;
}

export class VisionConeVisualizer {
  private visionConeLayer: Container | null = null;
  private options: Required<VisionConeVisualizerOptions>;

  constructor(options: VisionConeVisualizerOptions = {}) {
    this.options = {
      visionRadius: options.visionRadius ?? VISION_RADIUS,
      color: options.color ?? VISION_CONE_COLOR,
      alpha: options.alpha ?? VISION_CONE_ALPHA,
    };
  }

  /**
   * Create or get the vision cone layer
   */
  private getOrCreateLayer(world: Container): Container {
    if (!this.visionConeLayer) {
      this.visionConeLayer = new Container();
      this.visionConeLayer.name = "visionConeLayer";
      this.visionConeLayer.zIndex = 5; // Above tiles and facilities, below agents
      // Find the right position to insert
      const worldChildren = world.children;
      let insertIndex = worldChildren.length;
      for (let i = 0; i < worldChildren.length; i++) {
        if (worldChildren[i].zIndex > 5) {
          insertIndex = i;
          break;
        }
      }
      world.addChildAt(this.visionConeLayer, insertIndex);
    }
    return this.visionConeLayer;
  }

  /**
   * Render vision cones for all agents
   */
  render(
    world: Container,
    agents: AgentRenderState[],
    tileSize: number,
  ): void {
    const layer = this.getOrCreateLayer(world);
    layer.removeChildren(); // Clear previous vision cones

    for (const agent of agents) {
      const circle = new Graphics();
      // Draw circle: center at agent position, radius = visionRadius
      circle.circle(
        agent.smoothX * tileSize,
        agent.smoothY * tileSize,
        this.options.visionRadius * tileSize,
      );
      circle.fill({
        color: this.options.color,
        alpha: this.options.alpha,
      });
      circle.name = `visionCone_${agent.id}`;
      layer.addChild(circle);

      // Optional: Add circle outline for clarity
      circle.stroke({
        color: this.options.color,
        width: 1,
        alpha: this.options.alpha * 1.5,
      });
    }
  }

  /**
   * Toggle visibility of vision cones
   */
  setVisible(visible: boolean): void {
    if (this.visionConeLayer) {
      this.visionConeLayer.visible = visible;
    }
  }

  /**
   * Check if vision cones are visible
   */
  isVisible(): boolean {
    return this.visionConeLayer?.visible ?? false;
  }

  /**
   * Destroy the visualizer and clean up resources
   */
  destroy(): void {
    if (this.visionConeLayer) {
      this.visionConeLayer.destroy({ children: true });
      this.visionConeLayer = null;
    }
  }
}

/**
 * Render vision cones as filled circular areas
 * More accurate for showing what agents can see
 */
export function renderVisionCones(
  world: Container,
  agents: AgentRenderState[],
  tiles2D: number[][],
  paletteMap: Record<number, { indoor?: boolean; type?: string }>,
  tileSize: number,
  visionRadius: number = VISION_RADIUS,
  color: number = VISION_CONE_COLOR,
  alpha: number = VISION_CONE_ALPHA,
): void {
  // Find or create vision cone layer
  let layer = world.children.find(
    (c) => (c as any).name === "visionConeLayer",
  ) as Container | undefined;

  if (!layer) {
    layer = new Container();
    layer.name = "visionConeLayer";
    layer.zIndex = 5;
    world.addChildAt(layer, 0);
  }

  // Clear previous vision cones
  layer.removeChildren();

  const idToAreaType = getIdToAreaTypeMap();

  const getIndoor = (tileId: number): boolean => {
    const absId = Math.abs(tileId);
    const paletteEntry = paletteMap[absId];
    if (paletteEntry && typeof paletteEntry.indoor === "boolean") {
      return paletteEntry.indoor;
    }
    const areaType = idToAreaType[absId];
    const cfg = areaType ? mapConfig.area_types[areaType] : undefined;
    return cfg?.indoor === true;
  };

  const canTraverse = (fromId: number, toId: number): boolean => {
    const fromSign = fromId >= 0;
    const toSign = toId >= 0;
    if (fromSign !== toSign) return true; // entry passage
    const fromAbs = Math.abs(fromId);
    const toAbs = Math.abs(toId);
    if (fromAbs === toAbs) return true; // same area
    const fromIndoor = getIndoor(fromId);
    if (fromIndoor) return false; // indoor → different id blocks
    const toIndoor = getIndoor(toId);
    return !toIndoor; // outdoor → block only when target is indoor
  };

  const hasLineOfSight = (sx: number, sy: number, ex: number, ey: number): boolean => {
    const width = tiles2D[0]?.length ?? 0;
    const height = tiles2D.length;
    let x0 = sx, y0 = sy, x1 = ex, y1 = ey;
    let dx = Math.abs(x1 - x0);
    let dy = Math.abs(y1 - y0);
    let sxStep = x0 < x1 ? 1 : -1;
    let syStep = y0 < y1 ? 1 : -1;
    let x = x0, y = y0;
    let prevId = tiles2D[y0]?.[x0] ?? 0;
    if (dx > dy) {
      let err = dx / 2;
      while (x !== x1) {
        x += sxStep;
        err -= dy;
        if (err < 0) { y += syStep; err += dx; }
        if (x < 0 || y < 0 || x >= width || y >= height) return false;
        const curId = tiles2D[y]?.[x] ?? 0;
        if (!canTraverse(prevId, curId)) return false;
        prevId = curId;
      }
    } else {
      let err = dy / 2;
      while (y !== y1) {
        y += syStep;
        err -= dx;
        if (err < 0) { x += sxStep; err += dy; }
        if (x < 0 || y < 0 || x >= width || y >= height) return false;
        const curId = tiles2D[y]?.[x] ?? 0;
        if (!canTraverse(prevId, curId)) return false;
        prevId = curId;
      }
    }
    return true;
  };

  // Batch-draw visible tiles into a single Graphics for performance
  const batch = new Graphics();
  for (const agent of agents) {
    const ax = Math.floor(agent.smoothX);
    const ay = Math.floor(agent.smoothY);
    const r = visionRadius;
    const minY = Math.max(0, ay - r);
    const maxY = Math.min(tiles2D.length - 1, ay + r);
    for (let y = minY; y <= maxY; y++) {
      const row = tiles2D[y];
      if (!row) continue;
      const minX = Math.max(0, ax - r);
      const maxX = Math.min(row.length - 1, ax + r);
      for (let x = minX; x <= maxX; x++) {
        const dx = x - ax, dy = y - ay;
        const dist = Math.sqrt(dx * dx + dy * dy);
        if (dist > r) continue;
        if (!hasLineOfSight(ax, ay, x, y)) continue;
        batch.rect(x * tileSize, y * tileSize, tileSize, tileSize);
      }
    }
  }
  batch.fill({ color, alpha });
  batch.name = `visionConeBatch`;
  layer.addChild(batch);
}

/**
 * Clear all vision cones from the world
 */
export function clearVisionCones(world: Container): void {
  const layer = world.children.find(
    (c) => (c as any).name === "visionConeLayer",
  ) as Container | undefined;

  if (layer) {
    layer.removeChildren();
  }
}

/**
 * Toggle vision cone visibility
 */
export function toggleVisionCones(
  world: Container,
  show: boolean,
): boolean {
  const layer = world.children.find(
    (c) => (c as any).name === "visionConeLayer",
  ) as Container | undefined;

  if (layer) {
    layer.visible = show;
    return show;
  }

  return false;
}

/**
 * Get current vision cone visibility state
 */
export function getVisionConesVisible(world: Container): boolean {
  const layer = world.children.find(
    (c) => (c as any).name === "visionConeLayer",
  ) as Container | undefined;

  return layer?.visible ?? false;
}
