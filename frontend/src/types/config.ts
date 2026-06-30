// Camera / rendering configuration constants

export const CHUNK_CELLS = 64; // cells per tile (edge length)
export const LOD_BLOCK_CELLS = 2; // first-level low-res overview block size (cells)
export const ULTRA_BLOCK_CELLS = 4; // second-level ultra-low-res block size (cells)

export const LOW_ZOOM_THRESHOLD = 0.65; // low-res -> tiles transition point
export const ULTRA_LOW_ZOOM_THRESHOLD = 0.35; // ultra-low -> low-res transition point
export const LOW_BLEND_RANGE = 0.0; // blend range between low-res and tiles
export const ULTRA_BLEND_RANGE = 0.0; // blend range between ultra-low and low-res

export const MIN_ZOOM_FLOOR = 0.15;
export const MIN_PIXEL_MAP_SIZE = 300;
export const MIN_RELATIVE_FIT = 1.0;
export const MAX_ZOOM = 2.0;

// Fixed zoom level when tracking an agent
export const LOCKED_TRACK_ZOOM = 2.0;

// Default UI/debug settings (developer-controlled)
export const DEFAULT_SHOW_INSPECTOR = false;
export const DEFAULT_SHOW_DEBUG_PANEL = true;
export const DEFAULT_SHOW_NOTIFICATIONS = true;
export const DEFAULT_SHOW_TRACKING_GUIDE = true;
export const DEFAULT_SHOW_PATH_GUIDE = true;

// Background color for canvas clear / LOD pre-blend
export const BG_COLOR = { r: 0x10, g: 0x99, b: 0xbb };
