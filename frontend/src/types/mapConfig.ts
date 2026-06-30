// Map configuration types - mirrors backend map_config.json structure

export interface AreaTypeConfig {
  id?: number; // unique tile ID for this area type
  displayName: string;
  colour: string; // hex color
  walled: boolean;
  category: string;
}

export interface FacilityDefinition {
  displayName: string;
  colour: string; // hex color
  dimension: [number, number]; // [width, height] - REQUIRED
  center: [number, number]; // [x, y] offset - REQUIRED
  allowedCategory: string[];
  category: string;
}

export interface MapConfig {
  version: number;
  areaTypes: Record<string, AreaTypeConfig>;
  facilityDefinitions: Record<string, FacilityDefinition>;
  categories?: Record<string, { displayName: string }>;
}

// Default empty config
export const EMPTY_MAP_CONFIG: MapConfig = {
  version: 0,
  areaTypes: {},
  facilityDefinitions: {},
  categories: {},
};
