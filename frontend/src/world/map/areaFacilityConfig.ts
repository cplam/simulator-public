// Centralized area & facility classification logic
// This module provides dynamic detection of area types from tile/facility names
// based on configuration loaded from the backend.

import type {
  MapConfig,
  AreaTypeConfig,
  FacilityDefinition,
} from "../../types/mapConfig";

// Legacy AreaType enum for backward compatibility
// Will be dynamically extended based on loaded config
export enum AreaType {
  House = "house",
  School = "school",
  Cafe = "cafe",
  GroceryStore = "supermarket",
  Park = "park",
  Road = "road",
  Unknown = "unknown",
}

export interface AreaFacilityInfo {
  area: string; // area type key from config
  areaDisplayName: string; // display name for UI
  facility: string | null; // facility name or null if just area
  facilityDisplayName: string | null;
}

// Module-level config cache
let cachedConfig: MapConfig | null = null;

/**
 * Set the map configuration for area/facility detection.
 * Should be called when the config is loaded from the backend.
 */
export function setMapConfig(config: MapConfig): void {
  cachedConfig = config;
}

/**
 * Get the current map configuration.
 */
export function getMapConfig(): MapConfig | null {
  return cachedConfig;
}

/**
 * Get all available area types from the loaded config.
 */
export function getAvailableAreaTypes(): string[] {
  if (!cachedConfig) return Object.values(AreaType);
  return Object.keys(cachedConfig.areaTypes);
}

/**
 * Get area type configuration by key.
 */
export function getAreaTypeConfig(
  areaType: string,
): AreaTypeConfig | undefined {
  return cachedConfig?.areaTypes[areaType];
}

/**
 * Get facility definition by name.
 */
export function getFacilityDefinition(
  facilityName: string,
): FacilityDefinition | undefined {
  return cachedConfig?.facilityDefinitions[facilityName];
}

/**
 * Check if a facility can be placed in a specific area type.
 */
export function canFacilityBePlacedInArea(
  facilityName: string,
  areaType: string,
): boolean {
  const facilityDef = getFacilityDefinition(facilityName);
  if (!facilityDef) return false;
  return facilityDef.allowedCategory.includes(areaType);
}

/**
 * Get all facilities that can be placed in a specific area type.
 */
export function getFacilitiesForArea(areaType: string): string[] {
  if (!cachedConfig) return [];
  return Object.entries(cachedConfig.facilityDefinitions)
    .filter(([_, def]) => def.allowedCategory.includes(areaType))
    .map(([name]) => name);
}

/**
 * Detect area type from an area type key (from palette).
 * Returns the display name and related info.
 */
export function detectAreaFromType(
  areaTypeKey?: string | null,
): AreaFacilityInfo {
  if (!areaTypeKey) {
    return {
      area: AreaType.Unknown,
      areaDisplayName: "Unknown",
      facility: null,
      facilityDisplayName: null,
    };
  }

  const areaConfig = cachedConfig?.areaTypes[areaTypeKey];

  return {
    area: areaTypeKey,
    areaDisplayName: areaConfig?.displayName || areaTypeKey,
    facility: null,
    facilityDisplayName: null,
  };
}

/**
 * Detect area type and facility from a tile/area name string.
 * Uses pattern matching against known facility patterns.
 * This is a legacy function for backward compatibility.
 *
 * @deprecated Use detectAreaFromType with areaType from palette instead
 */
export function detectAreaFacility(name?: string | null): AreaFacilityInfo {
  if (!name) {
    return {
      area: AreaType.Unknown,
      areaDisplayName: "Unknown",
      facility: null,
      facilityDisplayName: null,
    };
  }

  // If we have config, try to match against known area types
  if (cachedConfig) {
    for (const [areaKey, areaConfig] of Object.entries(
      cachedConfig.areaTypes,
    )) {
      // Check if name contains the display name or key
      if (
        name.toLowerCase().includes(areaKey.toLowerCase()) ||
        name.toLowerCase().includes(areaConfig.displayName.toLowerCase())
      ) {
        return {
          area: areaKey,
          areaDisplayName: areaConfig.displayName,
          facility: null,
          facilityDisplayName: null,
        };
      }
    }

    // Try to match against facility names
    for (const [facilityKey, facilityDef] of Object.entries(
      cachedConfig.facilityDefinitions,
    )) {
      if (
        name.toLowerCase().includes(facilityKey.toLowerCase()) ||
        name.toLowerCase().includes(facilityDef.displayName.toLowerCase())
      ) {
        // Get the first allowed area for this facility
        const primaryArea = facilityDef.allowedCategory[0] || AreaType.Unknown;
        const areaConfig = cachedConfig.areaTypes[primaryArea];
        return {
          area: primaryArea,
          areaDisplayName: areaConfig?.displayName || primaryArea,
          facility: facilityKey,
          facilityDisplayName: facilityDef.displayName,
        };
      }
    }
  }

  // Fallback: legacy pattern matching for backward compatibility
  return legacyPatternMatch(name);
}

/**
 * Legacy pattern matching for backward compatibility when config is not loaded.
 */
function legacyPatternMatch(name: string): AreaFacilityInfo {
  const patterns: { test: RegExp; area: AreaType; facility: string | null }[] =
    [
      { test: /(2BR|1BR)\s*House/i, area: AreaType.House, facility: null },
      { test: /Bedroom/i, area: AreaType.House, facility: "Bedroom" },
      { test: /Bathroom/i, area: AreaType.House, facility: "Bathroom" },
      { test: /Dining/i, area: AreaType.House, facility: "Dining Area" },
      { test: /House|Apartment/i, area: AreaType.House, facility: null },
      { test: /Classroom/i, area: AreaType.School, facility: "Classroom" },
      { test: /Library/i, area: AreaType.School, facility: "Library" },
      { test: /School/i, area: AreaType.School, facility: null },
      { test: /Kitchen/i, area: AreaType.Cafe, facility: "Kitchen" },
      { test: /Table/i, area: AreaType.Cafe, facility: "Table" },
      { test: /Cafe/i, area: AreaType.Cafe, facility: null },
      { test: /Shelf/i, area: AreaType.GroceryStore, facility: "Shelf" },
      {
        test: /(Grocery|Store|Supermarket)/i,
        area: AreaType.GroceryStore,
        facility: null,
      },
      { test: /Bench/i, area: AreaType.Park, facility: "Bench" },
      { test: /Tree/i, area: AreaType.Park, facility: "Tree" },
      { test: /Slide/i, area: AreaType.Park, facility: "Slide" },
      { test: /Park/i, area: AreaType.Park, facility: null },
      { test: /Road|Path/i, area: AreaType.Road, facility: null },
    ];

  for (const p of patterns) {
    if (p.test.test(name)) {
      return {
        area: p.area,
        areaDisplayName: p.area.charAt(0).toUpperCase() + p.area.slice(1),
        facility: p.facility,
        facilityDisplayName: p.facility,
      };
    }
  }

  return {
    area: AreaType.Unknown,
    areaDisplayName: "Unknown",
    facility: null,
    facilityDisplayName: null,
  };
}

/* // Export for external meta uses (e.g., UI dropdowns)
export const ALL_AREAS: AreaType[] = [
  AreaType.House,
  AreaType.School,
  AreaType.Cafe,
  AreaType.GroceryStore,
  AreaType.Park,
  AreaType.Road,
  AreaType.Unknown,
]; */
