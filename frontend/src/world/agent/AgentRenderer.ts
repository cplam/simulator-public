import { Container, Graphics, Text, TextStyle, Sprite, Assets, Texture } from "pixi.js";
import type { AgentRenderState, FacingDirection } from "../../types/agent";
import {
  AGENT_COLORS,
  AGENT_MARKER_BASE_SIZE,
  AGENT_MARKER_ROTATE_DEG,
  AGENT_MARKER_STROKE_SCALE,
  AGENT_STATE_SIZE_OVERRIDE,
  BUBBLE_BG_COLOR,
  BUBBLE_BG_ALPHA,
  BUBBLE_TEXT_COLOR,
  BUBBLE_FONT_SIZE,
  BUBBLE_PADDING_X,
  BUBBLE_PADDING_Y,
  BUBBLE_CORNER_RADIUS,
  BUBBLE_OFFSET_Y,
  BUBBLE_POINTER_SIZE,
  BUBBLE_HIDDEN_STATES,
  AGENT_REFERENCE_ZOOM,
} from "./agentConfig";

/** Agents that have per-direction texture assets under /assets/textures/agents/{name}/ */
const TEXTURED_AGENTS = ["Ada", "Bob", "Calvin", "Daniel", "Eric", "Fiona", "George", "Helen", "Ian", "Julia"];

/** Number of animation frames per direction */
const ANIM_FRAME_COUNT = 6;
/** Milliseconds per animation frame */
const ANIM_FRAME_DURATION = 120;

/** Map FacingDirection → texture direction name */
const FACING_TO_DIR: Record<FacingDirection, string> = {
  south: "front",
  north: "back",
  east: "right",
  west: "left",
};

/**
 * Sprite render type - extensible for future sprite animations.
 */
export type AgentSpriteType = "cross" | "sprite";

/**
 * Options for creating an agent renderer.
 */
export interface AgentRendererOptions {
  /** Tile size in pixels */
  tileSize: number;
  /** Type of sprite to render (default: "cross") */
  spriteType?: AgentSpriteType;
  /** Whether to show agent name labels */
  showLabels?: boolean;
  /** Base size multiplier */
  sizeMultiplier?: number;
}

/**
 * Agent visual representation data for the renderer.
 */
export interface AgentVisual {
  id: number;
  container: Container;
  graphics: Graphics;
  sprite?: Sprite;
  label?: Text;
  /** Activity bubble container (background + text + pointer) */
  bubble?: Container;
  bubbleText?: Text;
  bubbleBg?: Graphics;
  lastFacing: FacingDirection;
  /** Agent name used to look up per-agent textures */
  agentName?: string;
  /** Current animation frame index (0-based) */
  animFrame: number;
  /** Timestamp (ms) when current frame started */
  lastFrameTime: number;
}

/**
 * AgentRenderer manages the visual representation of agents in the Pixi.js world.
 * Supports per-agent directional sprite textures with walk-cycle animation,
 * falling back to cross markers for agents without textures.
 */
export class AgentRenderer {
  private world: Container;
  private agentContainer: Container;
  private bubbleContainer: Container;
  private agents: Map<number, AgentVisual> = new Map();
  private options: Required<AgentRendererOptions>;
  /** Per-agent loaded textures: agentName → textureKey → Texture */
  private agentTextures: Map<string, Map<string, Texture>> = new Map();
  /** Agents whose textures are currently being loaded */
  private texturesLoading: Set<string> = new Set();

  constructor(world: Container, options: AgentRendererOptions) {
    this.world = world;
    this.options = {
      tileSize: options.tileSize,
      spriteType: options.spriteType ?? "cross",
      showLabels: options.showLabels ?? false,
      sizeMultiplier: options.sizeMultiplier ?? 1,
    };

    // Create a container for all agents (renders on top of tiles)
    this.agentContainer = new Container();
    this.agentContainer.label = "AgentContainer";

    this.agentContainer.zIndex = 1000;

    // Create a separate container for activity bubbles (renders above agents)
    this.bubbleContainer = new Container();
    this.bubbleContainer.label = "BubbleContainer";
    this.bubbleContainer.zIndex = 1001;

    if (world.sortableChildren !== undefined) {
      world.sortableChildren = true;
    }
    this.world.addChild(this.agentContainer);
    this.world.addChild(this.bubbleContainer);
    this.world.sortChildren();

    // Preload textures for all known textured agents
    for (const name of TEXTURED_AGENTS) {
      this.loadAgentTextures(name);
    }
  }

  /**
   * Build the asset path for a given agent texture.
   */
  private static texturePath(agentName: string, dir: string, frame?: number): string {
    if (frame !== undefined) {
      return `/assets/textures/agents/${agentName}/animation_${dir}/${agentName}_${dir}_${frame}.png`;
    }
    return `/assets/textures/agents/${agentName}/${agentName}_${dir}.png`;
  }

  /**
   * Load all directional + animation textures for one agent.
   */
  private async loadAgentTextures(agentName: string): Promise<void> {
    if (this.agentTextures.has(agentName) || this.texturesLoading.has(agentName)) return;
    this.texturesLoading.add(agentName);

    const dirs = ["front", "back", "left", "right"] as const;
    const map = new Map<string, Texture>();

    try {
      // Load static directional sprites
      for (const dir of dirs) {
        const path = AgentRenderer.texturePath(agentName, dir);
        const tex = await Assets.load(path);
        map.set(dir, tex);
      }
      // Load animation frames
      for (const dir of dirs) {
        for (let f = 1; f <= ANIM_FRAME_COUNT; f++) {
          const path = AgentRenderer.texturePath(agentName, dir, f);
          const tex = await Assets.load(path);
          map.set(`${dir}_${f}`, tex);
        }
      }

      this.agentTextures.set(agentName, map);

      // Refresh sprites for any agents already rendered with this name
      for (const visual of this.agents.values()) {
        if (visual.agentName === agentName) {
          this.ensureSprite(visual);
        }
      }
    } catch (err) {
      console.warn(`[AgentRenderer] Failed to load textures for ${agentName}:`, err);
    } finally {
      this.texturesLoading.delete(agentName);
    }
  }

  /**
   * Get the correct texture for an agent given its state.
   */
  private getAgentTexture(agentName: string, facing: FacingDirection, isMoving: boolean, animFrame: number): Texture | null {
    const texMap = this.agentTextures.get(agentName);
    if (!texMap) return null;

    const dir = FACING_TO_DIR[facing];
    if (isMoving) {
      const frameIdx = (animFrame % ANIM_FRAME_COUNT) + 1;
      return texMap.get(`${dir}_${frameIdx}`) ?? texMap.get(dir) ?? null;
    }
    return texMap.get(dir) ?? null;
  }

  /**
   * Ensure an agent visual has a sprite created (using per-agent texture).
   */
  private ensureSprite(visual: AgentVisual): void {
    if (!visual.agentName) return;
    const texMap = this.agentTextures.get(visual.agentName);
    if (!texMap) return;

    if (!visual.sprite) {
      const tex = texMap.get("front");
      if (!tex) return;
      const sprite = new Sprite(tex);
      // Anchor at bottom-center so the sprite stands on the tile
      sprite.anchor.set(0.5, 0.75);
      visual.sprite = sprite;
      visual.container.addChildAt(sprite, 0);
    }
    visual.graphics.visible = false;
  }

  /**
   * Update the current zoom level (retained for API compatibility; no longer affects agent size).
   */
  setZoom(_zoom: number): void {
    // Agent size is now fixed at AGENT_REFERENCE_ZOOM; zoom parameter ignored.
  }

  /**
   * Get color for an agent based on their action state.
   */
  private getAgentColor(actionState: string): number {
    const stateKey = actionState.toLowerCase();
    const colorHex = AGENT_COLORS[stateKey] ?? AGENT_COLORS.default ?? "#ffeb3b";
    return parseInt(colorHex.replace("#", ""), 16);
  }

  /**
   * Get size for an agent based on their action state.
   */
  private getAgentSize(actionState: string): number {
    const stateKey = actionState.toLowerCase();
    const baseSize = AGENT_STATE_SIZE_OVERRIDE[stateKey] ?? AGENT_MARKER_BASE_SIZE;
    return baseSize * this.options.sizeMultiplier;
  }

  /**
   * Create or get an agent visual.
   */
  private getOrCreateAgent(id: number, agentName?: string): AgentVisual {
    let visual = this.agents.get(id);
    if (!visual) {
      const container = new Container();
      container.label = `Agent_${id}`;
      
      const graphics = new Graphics();
      container.addChild(graphics);

      let label: Text | undefined;
      if (this.options.showLabels) {
        const style = new TextStyle({
          fontSize: 10,
          fill: 0xffffff,
          fontFamily: "Arial",
          dropShadow: {
            color: 0x000000,
            blur: 2,
            distance: 1,
          },
        });
        label = new Text({ text: "", style });
        label.anchor.set(0.5, 1.2);
        container.addChild(label);
      }

      // ── Activity bubble ──
      const bubble = new Container();
      bubble.label = `Bubble_${id}`;
      bubble.visible = false; // hidden until we have a non-idle state

      const bubbleBg = new Graphics();
      bubble.addChild(bubbleBg);

      const bubbleTextStyle = new TextStyle({
        fontSize: BUBBLE_FONT_SIZE,
        fill: BUBBLE_TEXT_COLOR,
        fontFamily: "'Segoe UI', Arial, sans-serif",
        fontWeight: "bold",
        letterSpacing: 0.5,
      });
      const bubbleText = new Text({ text: "", style: bubbleTextStyle });
      bubbleText.anchor.set(0.5, 0.5);
      bubble.addChild(bubbleText);

      this.bubbleContainer.addChild(bubble);

      visual = {
        id,
        container,
        graphics,
        sprite: undefined,
        label,
        bubble,
        bubbleText,
        bubbleBg,
        lastFacing: "south",
        agentName,
        animFrame: 0,
        lastFrameTime: performance.now(),
      };

      // Try to create sprite if per-agent textures are loaded
      this.ensureSprite(visual);

      this.agents.set(id, visual);
      this.agentContainer.addChild(container);
    }
    return visual;
  }

  /**
   * Remove an agent visual.
   */
  private removeAgent(id: number): void {
    const visual = this.agents.get(id);
    if (visual) {
      if (visual.bubble) {
        this.bubbleContainer.removeChild(visual.bubble);
        visual.bubble.destroy({ children: true });
      }
      this.agentContainer.removeChild(visual.container);
      visual.container.destroy({ children: true });
      this.agents.delete(id);
    }
  }

  /**
   * Draw a cross marker for an agent.
   * The cross is rotated 45 degrees to form an X shape.
   */
  private drawCross(
    graphics: Graphics,
    size: number,
    color: number,
    _facing: FacingDirection,
  ): void {
    graphics.clear();

    const half = size / 2;
    const strokeWidth = AGENT_MARKER_STROKE_SCALE / AGENT_REFERENCE_ZOOM;
    const rotationRad = (AGENT_MARKER_ROTATE_DEG * Math.PI) / 180;

    // Apply rotation for the cross shape
    graphics.rotation = rotationRad;

    // Draw the cross
    graphics.moveTo(-half, 0);
    graphics.lineTo(half, 0);
    graphics.moveTo(0, -half);
    graphics.lineTo(0, half);
    graphics.stroke({ width: strokeWidth, color, alpha: 0.95 });

    // Future: Add facing indicator
    // For now, we store facing direction but don't visually indicate it
    // When sprites are implemented, facing will determine which sprite frame to show
  }

  /**
   * Draw a sprite for an agent (placeholder for future implementation).
   * Currently draws a cross with a direction indicator.
   */
  private drawSprite(
    graphics: Graphics,
    size: number,
    color: number,
    facing: FacingDirection,
  ): void {
    // Placeholder: For now, draw a cross with direction indicator
    graphics.clear();

    const half = size / 2;
    const strokeWidth = AGENT_MARKER_STROKE_SCALE / AGENT_REFERENCE_ZOOM;

    // Draw main body as cross
    graphics.moveTo(-half, 0);
    graphics.lineTo(half, 0);
    graphics.moveTo(0, -half);
    graphics.lineTo(0, half);
    graphics.stroke({ width: strokeWidth, color, alpha: 0.95 });

    // Draw facing direction indicator (small triangle)
    const indicatorSize = size / 4;
    const indicatorOffset = half + indicatorSize;
    
    graphics.beginFill(color, 0.8);
    switch (facing) {
      case "north":
        graphics.moveTo(0, -indicatorOffset);
        graphics.lineTo(-indicatorSize / 2, -indicatorOffset + indicatorSize);
        graphics.lineTo(indicatorSize / 2, -indicatorOffset + indicatorSize);
        break;
      case "south":
        graphics.moveTo(0, indicatorOffset);
        graphics.lineTo(-indicatorSize / 2, indicatorOffset - indicatorSize);
        graphics.lineTo(indicatorSize / 2, indicatorOffset - indicatorSize);
        break;
      case "east":
        graphics.moveTo(indicatorOffset, 0);
        graphics.lineTo(indicatorOffset - indicatorSize, -indicatorSize / 2);
        graphics.lineTo(indicatorOffset - indicatorSize, indicatorSize / 2);
        break;
      case "west":
        graphics.moveTo(-indicatorOffset, 0);
        graphics.lineTo(-indicatorOffset + indicatorSize, -indicatorSize / 2);
        graphics.lineTo(-indicatorOffset + indicatorSize, indicatorSize / 2);
        break;
    }
    graphics.closePath();
    graphics.endFill();
  }

  /**
   * Update a single agent's visual representation.
   */
  updateAgent(agent: AgentRenderState): void {
    const visual = this.getOrCreateAgent(agent.id, agent.name);
    const { tileSize } = this.options;

    // Lazily trigger texture loading if we see a new textured agent name
    if (agent.name && TEXTURED_AGENTS.includes(agent.name) && !visual.agentName) {
      visual.agentName = agent.name;
      this.loadAgentTextures(agent.name);
      this.ensureSprite(visual);
    }

    // Position at smooth coordinates (center of tile)
    const pixelX = (agent.smoothX + 0.5) * tileSize;
    const pixelY = (agent.smoothY + 0.5) * tileSize;
    visual.container.position.set(pixelX, pixelY);

    // Advance animation frame if moving
    const now = performance.now();
    if (agent.isMoving) {
      if (now - visual.lastFrameTime >= ANIM_FRAME_DURATION) {
        visual.animFrame = (visual.animFrame + 1) % ANIM_FRAME_COUNT;
        visual.lastFrameTime = now;
      }
    } else {
      visual.animFrame = 0;
      visual.lastFrameTime = now;
    }

    // Try to use per-agent directional texture
    const agentTex = visual.agentName
      ? this.getAgentTexture(visual.agentName, agent.facing, agent.isMoving, visual.animFrame)
      : null;

    if (visual.sprite && agentTex) {
      // Update sprite texture to match direction & animation
      visual.sprite.texture = agentTex;
      // Scale: sprite is 16×32, we want it to fit roughly one tile width
      const targetWidth = tileSize * 0.8;
      const scale = targetWidth / agentTex.width;
      visual.sprite.scale.set(scale, scale);
      visual.sprite.visible = true;
      visual.graphics.visible = false;
    } else {
      // Fallback: cross marker for agents without textures
      visual.graphics.visible = true;
      if (visual.sprite) visual.sprite.visible = false;

      const color = this.getAgentColor(agent.action_state);
      const size = this.getAgentSize(agent.action_state) / AGENT_REFERENCE_ZOOM;
      if (this.options.spriteType === "sprite") {
        this.drawSprite(visual.graphics, size, color, agent.facing);
      } else {
        this.drawCross(visual.graphics, size, color, agent.facing);
      }
    }

    // Update label if enabled
    if (visual.label) {
      visual.label.text = agent.name;
      visual.label.scale.set(1 / AGENT_REFERENCE_ZOOM);
    }

    // ── Update activity bubble ──
    this.updateBubble(visual, agent.action_state, agent.action_icon);

    visual.lastFacing = agent.facing;
  }

  /**
   * Capitalise the first letter of a string.
   */
  private capitalise(s: string): string {
    return s.length === 0 ? s : s.charAt(0).toUpperCase() + s.slice(1);
  }

  /**
   * Redraw the activity bubble for a single agent.
   * Shows the action_icon emoji when available, otherwise falls back to capitalised state text.
   */
  private updateBubble(visual: AgentVisual, actionState: string, actionIcon?: string): void {
    const { bubble, bubbleText, bubbleBg } = visual;
    if (!bubble || !bubbleText || !bubbleBg) return;

    const state = actionState.toLowerCase().trim();

    // Hide for idle / empty / not-applicable states
    if (BUBBLE_HIDDEN_STATES.includes(state)) {
      bubble.visible = false;
      return;
    }

    // Show & set text — prefer icon emoji over long text
    bubble.visible = true;
    const displayText = actionIcon && actionIcon.trim() ? actionIcon.trim() : this.capitalise(state);
    if (bubbleText.text !== displayText) {
      bubbleText.text = displayText;
    }

    // Measure text bounds
    const tw = bubbleText.width;
    const th = bubbleText.height;

    const padX = BUBBLE_PADDING_X;
    const padY = BUBBLE_PADDING_Y;
    const boxW = tw + padX * 2;
    const boxH = th + padY * 2;

    // Redraw background
    bubbleBg.clear();

    // Rounded rectangle centred horizontally, sitting above pointer
    bubbleBg.roundRect(-boxW / 2, -boxH, boxW, boxH, BUBBLE_CORNER_RADIUS);
    bubbleBg.fill({ color: BUBBLE_BG_COLOR, alpha: BUBBLE_BG_ALPHA });

    // Small downward-pointing triangle (pointer / tail)
    const ps = BUBBLE_POINTER_SIZE;
    bubbleBg.moveTo(-ps, 0);
    bubbleBg.lineTo(ps, 0);
    bubbleBg.lineTo(0, ps);
    bubbleBg.closePath();
    bubbleBg.fill({ color: BUBBLE_BG_COLOR, alpha: BUBBLE_BG_ALPHA });

    // Position text centred inside the box
    bubbleText.position.set(0, -boxH / 2);

    // Position the whole bubble above agent in world coordinates, zoom-compensated
    const scale = 1 / AGENT_REFERENCE_ZOOM;
    bubble.scale.set(scale, scale);
    const agentPos = visual.container.position;
    bubble.position.set(agentPos.x, agentPos.y + BUBBLE_OFFSET_Y / AGENT_REFERENCE_ZOOM);
  }

  /**
   * Update multiple agents at once.
   * Removes agents that are no longer in the list.
   */
  updateAgents(agents: AgentRenderState[]): void {
    const currentIds = new Set(agents.map((a) => a.id));

    // Remove agents that are no longer present
    for (const [id] of this.agents) {
      if (!currentIds.has(id)) {
        this.removeAgent(id);
      }
    }

    // Update all current agents
    for (const agent of agents) {
      this.updateAgent(agent);
    }
  }

  /**
   * Clear all agent visuals.
   */
  clear(): void {
    for (const [id] of this.agents) {
      this.removeAgent(id);
    }
    this.agents.clear();
  }

  /**
   * Destroy the renderer and clean up resources.
   */
  destroy(): void {
    this.clear();
    this.world.removeChild(this.agentContainer);
    this.agentContainer.destroy({ children: true });
    this.world.removeChild(this.bubbleContainer);
    this.bubbleContainer.destroy({ children: true });
  }

  /**
   * Get the number of agents currently being rendered.
   */
  get agentCount(): number {
    return this.agents.size;
  }

  /**
   * Check if an agent is being rendered.
   */
  hasAgent(id: number): boolean {
    return this.agents.has(id);
  }
}
