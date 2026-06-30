// World/Map types - consolidated from types/world.ts and world/types.ts

// Tile world snapshot types
export type TileId = number;

export interface TilePaletteEntry {
  tileId: TileId;
  type: string; // area type key (e.g., "apartment")
  displayName?: string; // area display/name for UI
  color?: number | string; // allow hex string from backend
  walled?: boolean; // whether the tile blocks movement
  category?: string; // category key
  indoor?: boolean; // whether the area is indoor or outdoor
}

export interface TileWorldSnapshot {
  version: number;
  width: number;
  height: number;
  cellSize?: number;
  palette?: TilePaletteEntry[];
  tiles2D: TileId[][]; // [y][x]
  meta?: {
    facility?: unknown[];
    facilityDefinitions?: Record<string, unknown>;
    areaTypes?: Record<string, unknown>;
    name?: string;
    description?: string;
    [key: string]: unknown;
  };
}

export interface TileDiffCell {
  x: number;
  y: number;
  tileId: TileId;
}

export interface TileWorldDiff {
  version: number;
  cells: TileDiffCell[];
  paletteAppend?: TilePaletteEntry[];
  meta?: Record<string, unknown>;
}
