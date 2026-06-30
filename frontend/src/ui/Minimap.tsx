import React, { useRef, useEffect, useCallback, useState } from "react";
import type { TileWorldSnapshot, AgentRenderState } from "../types";
import mapConfig from "../../../backend/database/map_config.json";

export interface MinimapProps {
  width?: number;
  height?: number;
  worldSnapshot: TileWorldSnapshot;
  tileSize: number;
  camera: { x: number; y: number; zoom: number; canvasWidth: number; canvasHeight: number };
  agents?: AgentRenderState[];
  onRecenter: (tileX: number, tileY: number) => void;
  style?: React.CSSProperties;
}

const DEFAULT_W = 220;
const DEFAULT_H = 140;

function buildColorLookup(): Map<number, [number, number, number]> {
  const lookup = new Map<number, [number, number, number]>();
  const areaTypes = (mapConfig as any).area_types as Record<
    string,
    { id: number; colour: [number, number, number] }
  >;
  for (const config of Object.values(areaTypes)) {
    lookup.set(config.id, config.colour);
  }
  return lookup;
}

const COLOR_LOOKUP = buildColorLookup();

export const Minimap: React.FC<MinimapProps> = ({
  width = DEFAULT_W,
  height = DEFAULT_H,
  worldSnapshot,
  tileSize,
  camera,
  agents = [],
  onRecenter,
  style,
}) => {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const tileImageRef = useRef<ImageData | null>(null);
  const draggingRef = useRef(false);
  const [hovering, setHovering] = useState(false);

  const gridW = worldSnapshot.width;
  const gridH = worldSnapshot.height;
  const worldPxW = gridW * tileSize;
  const worldPxH = gridH * tileSize;

  const computeFit = useCallback(() => {
    const padding = 8;
    const scale = Math.min(
      (width - padding) / worldPxW,
      (height - padding) / worldPxH,
    );
    const displayW = worldPxW * scale;
    const displayH = worldPxH * scale;
    const offsetX = (width - displayW) / 2;
    const offsetY = (height - displayH) / 2;
    return { scale, displayW, displayH, offsetX, offsetY };
  }, [width, height, worldPxW, worldPxH]);

  // Pre-render tiles into ImageData (only when snapshot changes)
  useEffect(() => {
    const tiles2D = worldSnapshot.tiles2D;
    if (!tiles2D || !tiles2D.length) return;
    const imgData = new ImageData(gridW, gridH);
    const data = imgData.data;
    for (let y = 0; y < gridH; y++) {
      const row = tiles2D[y];
      if (!row) continue;
      for (let x = 0; x < gridW; x++) {
        const id = Math.abs(row[x] ?? 0);
        const color = COLOR_LOOKUP.get(id);
        const idx = (y * gridW + x) * 4;
        if (color) {
          data[idx] = Math.round(color[0] * 255);
          data[idx + 1] = Math.round(color[1] * 255);
          data[idx + 2] = Math.round(color[2] * 255);
        } else {
          data[idx] = 15;
          data[idx + 1] = 37;
          data[idx + 2] = 51;
        }
        data[idx + 3] = 255;
      }
    }
    tileImageRef.current = imgData;
  }, [worldSnapshot, gridW, gridH]);

  const draw = useCallback(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    const { scale, displayW, displayH, offsetX, offsetY } = computeFit();

    ctx.setTransform(1, 0, 0, 1, 0, 0);
    ctx.clearRect(0, 0, width, height);
    ctx.fillStyle = "#0f2533";
    ctx.fillRect(0, 0, width, height);
    ctx.imageSmoothingEnabled = false;

    // Draw tiles
    const tileImage = tileImageRef.current;
    if (tileImage) {
      const tmpCanvas = document.createElement("canvas");
      tmpCanvas.width = gridW;
      tmpCanvas.height = gridH;
      const tmpCtx = tmpCanvas.getContext("2d");
      if (tmpCtx) {
        tmpCtx.putImageData(tileImage, 0, 0);
        ctx.drawImage(tmpCanvas, 0, 0, gridW, gridH, offsetX, offsetY, displayW, displayH);
      }
    }

    // Draw agents as dots
    if (agents.length) {
      const dotRadius = Math.max(2, 3 / (worldPxW * scale) * displayW);
      for (const a of agents) {
        const px = offsetX + (a.smoothX * tileSize) * scale;
        const py = offsetY + (a.smoothY * tileSize) * scale;
        ctx.beginPath();
        ctx.fillStyle = "#ffce3d";
        ctx.arc(px, py, dotRadius, 0, Math.PI * 2);
        ctx.fill();
      }
    }

    // World border
    ctx.globalAlpha = 0.85;
    ctx.strokeStyle = "#ffffff";
    ctx.lineWidth = 1;
    ctx.strokeRect(offsetX, offsetY, displayW, displayH);
    ctx.globalAlpha = 1;

    // Viewport rectangle
    const viewWorldX = -camera.x / camera.zoom;
    const viewWorldY = -camera.y / camera.zoom;
    const viewWorldW = camera.canvasWidth / camera.zoom;
    const viewWorldH = camera.canvasHeight / camera.zoom;
    const rx = offsetX + Math.max(0, viewWorldX) * scale;
    const ry = offsetY + Math.max(0, viewWorldY) * scale;
    const rw = Math.min(viewWorldW, worldPxW) * scale;
    const rh = Math.min(viewWorldH, worldPxH) * scale;
    ctx.strokeStyle = "#ffffff";
    ctx.lineWidth = 2;
    ctx.globalAlpha = 0.95;
    ctx.strokeRect(rx, ry, rw, rh);
    ctx.globalAlpha = 1;

    if (hovering) {
      ctx.fillStyle = "rgba(255,255,255,0.06)";
      ctx.fillRect(offsetX, offsetY, displayW, displayH);
    }
  }, [camera, agents, computeFit, worldPxW, worldPxH, tileSize, gridW, gridH, width, height, hovering]);

  useEffect(() => {
    draw();
  }, [draw]);

  const mouseToTile = useCallback(
    (e: React.MouseEvent): { tileX: number; tileY: number } | null => {
      const rect = canvasRef.current?.getBoundingClientRect();
      if (!rect) return null;
      const mx = e.clientX - rect.left;
      const my = e.clientY - rect.top;
      const { scale, offsetX, offsetY } = computeFit();
      const worldX = (mx - offsetX) / scale;
      const worldY = (my - offsetY) / scale;
      const tileX = worldX / tileSize;
      const tileY = worldY / tileSize;
      if (tileX < 0 || tileX >= gridW || tileY < 0 || tileY >= gridH) return null;
      return { tileX, tileY };
    },
    [computeFit, tileSize, gridW, gridH],
  );

  const handleRecenter = useCallback(
    (e: React.MouseEvent) => {
      const tile = mouseToTile(e);
      if (tile) onRecenter(tile.tileX, tile.tileY);
    },
    [mouseToTile, onRecenter],
  );

  const handleMouseDown = useCallback(
    (e: React.MouseEvent) => {
      draggingRef.current = true;
      handleRecenter(e);
    },
    [handleRecenter],
  );

  const handleMouseMove = useCallback(
    (e: React.MouseEvent) => {
      if (draggingRef.current) handleRecenter(e);
    },
    [handleRecenter],
  );

  const handleMouseUp = useCallback(() => {
    draggingRef.current = false;
  }, []);

  const handleLeave = useCallback(() => {
    draggingRef.current = false;
    setHovering(false);
  }, []);

  return (
    <div
      style={{
        position: "absolute",
        bottom: 12,
        left: 12,
        width,
        height,
        background: "rgba(8,25,35,0.85)",
        border: "1px solid #1b4255",
        borderRadius: 8,
        boxShadow: "0 2px 6px rgba(0,0,0,0.4)",
        backdropFilter: "blur(2px)",
        zIndex: 100,
        ...style,
      }}
    >
      <canvas
        ref={canvasRef}
        width={width}
        height={height}
        onMouseDown={handleMouseDown}
        onMouseMove={handleMouseMove}
        onMouseUp={handleMouseUp}
        onMouseLeave={handleLeave}
        onClick={handleRecenter}
        onPointerEnter={() => setHovering(true)}
        onPointerLeave={() => setHovering(false)}
        style={{
          width: "100%",
          height: "100%",
          cursor: "pointer",
          display: "block",
          borderRadius: 8,
        }}
      />
    </div>
  );
};
