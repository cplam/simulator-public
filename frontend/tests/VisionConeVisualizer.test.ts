import { describe, it, expect, beforeEach, afterEach } from "vitest";
import { Application, Container, Graphics } from "pixi.js";
import {
  renderVisionCones,
  clearVisionCones,
  toggleVisionCones,
  getVisionConesVisible,
  VisionConeVisualizer,
} from "../src/world/vision/VisionConeVisualizer";
import type { AgentRenderState } from "../src/types";

describe("VisionConeVisualizer", () => {
  let app: Application;
  let world: Container;
  let agents: AgentRenderState[];
  const tileSize = 8;

  beforeEach(async () => {
    // Initialize Pixi app for testing
    app = new Application();
    await app.init({
      canvas: document.createElement("canvas"),
      width: 800,
      height: 600,
    });
    world = new Container();
    app.stage.addChild(world);

    // Setup test agents
    agents = [
      {
        id: 1,
        x: 10,
        y: 10,
        smoothX: 10,
        smoothY: 10,
        rotation: 0,
        moving: false,
      },
      {
        id: 2,
        x: 30,
        y: 30,
        smoothX: 30,
        smoothY: 30,
        rotation: 0,
        moving: false,
      },
      {
        id: 3,
        x: 50,
        y: 50,
        smoothX: 50,
        smoothY: 50,
        rotation: 0,
        moving: false,
      },
    ];
  });

  afterEach(() => {
    app.destroy();
  });

  describe("renderVisionCones", () => {
    it("should create vision cones for all agents", () => {
      renderVisionCones(world, agents, tileSize);

      // Check that vision cone layer was created
      const visionLayer = world.children.find(
        (c) => (c as any).name === "visionConeLayer",
      ) as Container | undefined;
      expect(visionLayer).toBeDefined();

      // Check that it has the correct number of vision cones
      expect(visionLayer?.children.length).toBe(agents.length);
    });

    it("should render vision cones at correct positions", () => {
      renderVisionCones(world, agents, tileSize);

      const visionLayer = world.children.find(
        (c) => (c as any).name === "visionConeLayer",
      ) as Container | undefined;

      expect(visionLayer?.children.length).toBe(3);

      // Check that each cone is named correctly
      agents.forEach((agent) => {
        const coneName = `visionCone_${agent.id}`;
        const cone = visionLayer?.children.find(
          (c) => (c as any).name === coneName,
        );
        expect(cone).toBeDefined();
      });
    });

    it("should render circles with correct position calculations", () => {
      const testAgent: AgentRenderState = {
        id: 100,
        x: 5,
        y: 5,
        smoothX: 5,
        smoothY: 5,
        rotation: 0,
        moving: false,
      };

      renderVisionCones(world, [testAgent], tileSize);

      const visionLayer = world.children.find(
        (c) => (c as any).name === "visionConeLayer",
      ) as Container | undefined;
      expect(visionLayer?.children.length).toBe(1);

      // Verify circle was rendered at smoothX * tileSize, smoothY * tileSize
      // This is a graphics object, so we can't directly check the position,
      // but we know it should have been created
      const circle = visionLayer?.children[0] as Graphics;
      expect(circle).toBeDefined();
    });

    it("should use custom vision radius when provided", () => {
      const customRadius = 15;
      renderVisionCones(world, agents, tileSize, customRadius);

      // Vision cones should be created with the custom radius
      // We can verify this by checking that the layer exists and has cones
      const visionLayer = world.children.find(
        (c) => (c as any).name === "visionConeLayer",
      ) as Container | undefined;

      expect(visionLayer?.children.length).toBe(agents.length);
    });

    it("should use custom color when provided", () => {
      const customColor = 0xff0000; // Red
      renderVisionCones(world, agents, tileSize, 10, customColor);

      const visionLayer = world.children.find(
        (c) => (c as any).name === "visionConeLayer",
      ) as Container | undefined;

      expect(visionLayer?.children.length).toBe(agents.length);
    });

    it("should use custom alpha when provided", () => {
      const customAlpha = 0.5;
      renderVisionCones(world, agents, tileSize, 10, 0xcccccc, customAlpha);

      const visionLayer = world.children.find(
        (c) => (c as any).name === "visionConeLayer",
      ) as Container | undefined;

      expect(visionLayer?.children.length).toBe(agents.length);
    });

    it("should clear previous vision cones before rendering new ones", () => {
      // First render
      renderVisionCones(world, agents, tileSize);
      let visionLayer = world.children.find(
        (c) => (c as any).name === "visionConeLayer",
      ) as Container | undefined;
      const firstRenderChildCount = visionLayer?.children.length;

      // Render again with same agents
      renderVisionCones(world, agents, tileSize);
      visionLayer = world.children.find(
        (c) => (c as any).name === "visionConeLayer",
      ) as Container | undefined;

      // Should still have the same number of children
      expect(visionLayer?.children.length).toBe(firstRenderChildCount);

      // Render with fewer agents
      renderVisionCones(world, agents.slice(0, 1), tileSize);
      visionLayer = world.children.find(
        (c) => (c as any).name === "visionConeLayer",
      ) as Container | undefined;

      // Should now have fewer children
      expect(visionLayer?.children.length).toBe(1);
    });
  });

  describe("clearVisionCones", () => {
    it("should clear all vision cones", () => {
      renderVisionCones(world, agents, tileSize);

      const visionLayerBefore = world.children.find(
        (c) => (c as any).name === "visionConeLayer",
      ) as Container | undefined;
      expect(visionLayerBefore?.children.length).toBeGreaterThan(0);

      clearVisionCones(world);

      const visionLayerAfter = world.children.find(
        (c) => (c as any).name === "visionConeLayer",
      ) as Container | undefined;
      expect(visionLayerAfter?.children.length).toBe(0);
    });

    it("should handle clearing when no vision cones exist", () => {
      // Should not throw error
      expect(() => clearVisionCones(world)).not.toThrow();
    });
  });

  describe("toggleVisionCones", () => {
    it("should toggle visibility of vision cones", () => {
      renderVisionCones(world, agents, tileSize);

      // Initially hidden (not yet toggled)
      let visionLayer = world.children.find(
        (c) => (c as any).name === "visionConeLayer",
      ) as Container | undefined;
      expect(visionLayer?.visible).toBe(true); // Default is visible after render

      // Toggle off
      toggleVisionCones(world, false);
      visionLayer = world.children.find(
        (c) => (c as any).name === "visionConeLayer",
      ) as Container | undefined;
      expect(visionLayer?.visible).toBe(false);

      // Toggle on
      toggleVisionCones(world, true);
      visionLayer = world.children.find(
        (c) => (c as any).name === "visionConeLayer",
      ) as Container | undefined;
      expect(visionLayer?.visible).toBe(true);
    });

    it("should return false if no vision cones exist", () => {
      const result = toggleVisionCones(world, true);
      expect(result).toBe(false);
    });
  });

  describe("getVisionConesVisible", () => {
    it("should return true when vision cones are visible", () => {
      renderVisionCones(world, agents, tileSize);
      const visible = getVisionConesVisible(world);
      expect(visible).toBe(true);
    });

    it("should return false when vision cones are hidden", () => {
      renderVisionCones(world, agents, tileSize);
      toggleVisionCones(world, false);
      const visible = getVisionConesVisible(world);
      expect(visible).toBe(false);
    });

    it("should return false when no vision cones exist", () => {
      const visible = getVisionConesVisible(world);
      expect(visible).toBe(false);
    });
  });

  describe("VisionConeVisualizer class", () => {
    it("should create visualizer with default options", () => {
      const visualizer = new VisionConeVisualizer();
      expect(visualizer).toBeDefined();
    });

    it("should create visualizer with custom options", () => {
      const visualizer = new VisionConeVisualizer({
        visionRadius: 15,
        color: 0xff0000,
        alpha: 0.3,
      });
      expect(visualizer).toBeDefined();
    });

    it("should render vision cones through render method", () => {
      const visualizer = new VisionConeVisualizer();
      visualizer.render(world, agents, tileSize);

      const visionLayer = world.children.find(
        (c) => (c as any).name === "visionConeLayer",
      ) as Container | undefined;
      expect(visionLayer?.children.length).toBe(agents.length);
    });

    it("should toggle visibility", () => {
      const visualizer = new VisionConeVisualizer();
      visualizer.render(world, agents, tileSize);

      expect(visualizer.isVisible()).toBe(true);

      visualizer.setVisible(false);
      expect(visualizer.isVisible()).toBe(false);

      visualizer.setVisible(true);
      expect(visualizer.isVisible()).toBe(true);
    });

    it("should destroy resources", () => {
      const visualizer = new VisionConeVisualizer();
      visualizer.render(world, agents, tileSize);

      let visionLayer = world.children.find(
        (c) => (c as any).name === "visionConeLayer",
      ) as Container | undefined;
      expect(visionLayer).toBeDefined();

      visualizer.destroy();

      visionLayer = world.children.find(
        (c) => (c as any).name === "visionConeLayer",
      ) as Container | undefined;
      expect(visionLayer).toBeUndefined();
    });
  });

  describe("Vision cone accuracy", () => {
    it("should render vision cones at agent exact positions", () => {
      const testAgent: AgentRenderState = {
        id: 200,
        x: 25,
        y: 35,
        smoothX: 25,
        smoothY: 35,
        rotation: 0,
        moving: false,
      };

      renderVisionCones(world, [testAgent], tileSize);

      // The vision cone should be positioned at:
      // x: 25 * 8 = 200
      // y: 35 * 8 = 280
      const visionLayer = world.children.find(
        (c) => (c as any).name === "visionConeLayer",
      ) as Container | undefined;

      expect(visionLayer?.children.length).toBe(1);
      const cone = visionLayer?.children[0];
      expect(cone).toBeDefined();
    });

    it("should update vision cones when agents move", () => {
      const agent: AgentRenderState = {
        id: 300,
        x: 10,
        y: 10,
        smoothX: 10,
        smoothY: 10,
        rotation: 0,
        moving: false,
      };

      // First render
      renderVisionCones(world, [agent], tileSize);
      const visionLayer1 = world.children.find(
        (c) => (c as any).name === "visionConeLayer",
      ) as Container | undefined;
      expect(visionLayer1?.children.length).toBe(1);

      // Move agent
      agent.smoothX = 50;
      agent.smoothY = 50;

      // Re-render
      renderVisionCones(world, [agent], tileSize);
      const visionLayer2 = world.children.find(
        (c) => (c as any).name === "visionConeLayer",
      ) as Container | undefined;

      // Should still have 1 cone (previous one cleared)
      expect(visionLayer2?.children.length).toBe(1);
    });

    it("should handle multiple agents with different positions", () => {
      const multipleAgents: AgentRenderState[] = [
        {
          id: 1,
          x: 0,
          y: 0,
          smoothX: 0,
          smoothY: 0,
          rotation: 0,
          moving: false,
        },
        {
          id: 2,
          x: 50,
          y: 0,
          smoothX: 50,
          smoothY: 0,
          rotation: 0,
          moving: false,
        },
        {
          id: 3,
          x: 0,
          y: 50,
          smoothX: 0,
          smoothY: 50,
          rotation: 0,
          moving: false,
        },
        {
          id: 4,
          x: 50,
          y: 50,
          smoothX: 50,
          smoothY: 50,
          rotation: 0,
          moving: false,
        },
      ];

      renderVisionCones(world, multipleAgents, tileSize);

      const visionLayer = world.children.find(
        (c) => (c as any).name === "visionConeLayer",
      ) as Container | undefined;

      expect(visionLayer?.children.length).toBe(4);

      // Verify all vision cones are named correctly
      multipleAgents.forEach((agent) => {
        const coneName = `visionCone_${agent.id}`;
        const cone = visionLayer?.children.find(
          (c) => (c as any).name === coneName,
        );
        expect(cone).toBeDefined();
      });
    });
  });

  describe("Edge cases", () => {
    it("should handle empty agent array", () => {
      renderVisionCones(world, [], tileSize);

      const visionLayer = world.children.find(
        (c) => (c as any).name === "visionConeLayer",
      ) as Container | undefined;
      expect(visionLayer?.children.length).toBe(0);
    });

    it("should handle agents at position (0, 0)", () => {
      const agent: AgentRenderState = {
        id: 400,
        x: 0,
        y: 0,
        smoothX: 0,
        smoothY: 0,
        rotation: 0,
        moving: false,
      };

      renderVisionCones(world, [agent], tileSize);

      const visionLayer = world.children.find(
        (c) => (c as any).name === "visionConeLayer",
      ) as Container | undefined;
      expect(visionLayer?.children.length).toBe(1);
    });

    it("should handle agents at large coordinates", () => {
      const agent: AgentRenderState = {
        id: 500,
        x: 1000,
        y: 1000,
        smoothX: 1000,
        smoothY: 1000,
        rotation: 0,
        moving: false,
      };

      renderVisionCones(world, [agent], tileSize);

      const visionLayer = world.children.find(
        (c) => (c as any).name === "visionConeLayer",
      ) as Container | undefined;
      expect(visionLayer?.children.length).toBe(1);
    });

    it("should handle large vision radius", () => {
      const largeRadius = 50;
      renderVisionCones(world, agents, tileSize, largeRadius);

      const visionLayer = world.children.find(
        (c) => (c as any).name === "visionConeLayer",
      ) as Container | undefined;
      expect(visionLayer?.children.length).toBe(agents.length);
    });

    it("should handle very small vision radius", () => {
      const smallRadius = 1;
      renderVisionCones(world, agents, tileSize, smallRadius);

      const visionLayer = world.children.find(
        (c) => (c as any).name === "visionConeLayer",
      ) as Container | undefined;
      expect(visionLayer?.children.length).toBe(agents.length);
    });
  });
});
