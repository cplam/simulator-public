// Centralized type exports
// Import from here instead of individual files

// Grid types
export { CellType, type GridCell, type GridData } from "./grid";

// Agent types
export {
  type AgentMarker,
  type AgentRenderState,
  type FacingDirection,
  calculateFacingDirection,
} from "./agent";

// Facility types
export { type FacilityMarker } from "./facility";

// World/Map types
export {
  type TileId,
  type TilePaletteEntry,
  type TileWorldSnapshot,
  type TileDiffCell,
  type TileWorldDiff,
} from "./world";

// Map config types
export {
  type MapConfig,
  type AreaTypeConfig,
  type FacilityDefinition,
  EMPTY_MAP_CONFIG,
} from "./mapConfig";

// Config constants
export {
  CHUNK_CELLS,
  LOD_BLOCK_CELLS,
  ULTRA_BLOCK_CELLS,
  LOW_ZOOM_THRESHOLD,
  ULTRA_LOW_ZOOM_THRESHOLD,
  LOW_BLEND_RANGE,
  ULTRA_BLEND_RANGE,
  MIN_ZOOM_FLOOR,
  MIN_PIXEL_MAP_SIZE,
  MIN_RELATIVE_FIT,
  MAX_ZOOM,
  LOCKED_TRACK_ZOOM,
  BG_COLOR,
} from "./config";
