// Facility marker types (objects from backend)

export interface FacilityMarker {
  name: string;
  x: number;
  y: number;
  rotation: number; // 0 (N), 1 (E), 2 (S), 3 (W) - 90 degree increments
  occupied: boolean;
  colour: string; // hex color string e.g. "#1a7f1a" (derived from RGB 0.0-1.0 in backend)

  // New fields from facility definitions
  displayName?: string;
  dimension?: [number, number]; // [width, height] in grid units
  center?: [number, number]; // [x, y] offset for rotation pivot
  allowedCategory?: string[]; // area categories where this facility can be placed
  category?: string;
}
