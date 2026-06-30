/**
 * Texture configuration for map rendering.
 * All texture/source related definitions are managed here in the frontend,
 * separated from the backend map configuration.
 *
 * This allows the backend to focus on game logic (areas, facilities, rules)
 * while the frontend handles visual representation independently.
 */
import { Assets, Texture } from 'pixi.js';

// Area type texture definitions
export interface AreaTextureConfig {
  source?: string; // texture file path (relative to assets)
  fallbackColor?: string; // hex color to use if texture not available
  tileVariants?: number; // number of variant textures for randomization
}

// Facility texture definitions
export interface FacilityTextureConfig {
  source?: string; // texture file path
  fallbackColor?: string; // hex color fallback
  animated?: boolean; // whether the facility has animation frames
  frameCount?: number; // number of animation frames
}

// Texture configuration registry
export const areaTextures: Record<string, AreaTextureConfig> = {
  road: {
    source: "tiles/0_road/",
    fallbackColor: "#bfbfbf",
    tileVariants: 3,
    isOriented: true, // roads have directional variants
  },
  grass: {
    source: "tiles/1_grass/",
    fallbackColor: "#80cc80",
    tileVariants: 2,
    isOriented: true,
  },
  water:{
    source: "tiles/2_water/water",
    fallbackColor: "#3399ff",
    tileVariants: 1,
    isOriented: false,
  },
  beach: {
    source: "tiles/3_beach/",
    fallbackColor: "#ffcc99",
    tileVariants: 1,
    isOriented: true,
  },
  apartment: {
    source: "tiles/100_apartment/",
    fallbackColor: "#ffa500",
    tileVariants: 1,
    isOriented: true,
  },
  school: {
    source: "tiles/200_school/",
    fallbackColor: "#8080ff",
    tileVariants: 1,
    isOriented: true,
  },
  supermarket: {
    source: "tiles/300_supermarket/",
    fallbackColor: "#ff8080",
    tileVariants: 1,
    isOriented: true,
  },
  park: {
    source: "tiles/400_park/",
    fallbackColor: "#1ab31a",
    tileVariants: 1,
    isOriented: true,
  },
  basketball_court: {
    source: "tiles/500_basketball_court/court_main",
    fallbackColor: "#e6994d",
    tileVariants: 1,
    isOriented: false,
  },
  sports_center: {
    source: "tiles/600_sports_center/",
    fallbackColor: "#4d99ff",
    tileVariants: 1,
    isOriented: true,
  },
  cafe: {
    source: "tiles/700_cafe/",
    fallbackColor: "#cc9966",
    tileVariants: 1,
    isOriented: true,
  },
  library: {
    source: "tiles/800_library/",
    fallbackColor: "#6666cc",
    tileVariants: 1,
    isOriented: true,
  },
  black_decoration_block: {
    source: "tiles/black_decoration_block/",
    fallbackColor: "#000000",
    tileVariants: 1,
    isOriented: false,
  },
  pink_decoration_block: {
    source: "tiles/pink_decoration_block/",
    fallbackColor: "#ff66cc",
    tileVariants: 1,
    isOriented: false,
  },
  yellow_decoration_block: {
    source: "tiles/yellow_decoration_block/",
    fallbackColor: "#ffff66",
    tileVariants: 1,
    isOriented: false,
  },
  bridge: {
    source: "tiles/1000_bridge/",
    fallbackColor: "#907a2bff",
    tileVariants: 1,
    isOriented: true,
  },
  student_dormitory: {
    source: "tiles/1100_student_dormitory/",
    fallbackColor: "#9999ff",
    tileVariants: 1,
    isOriented: true,
  },
  teacher_dormitory: {
    source: "tiles/1200_teacher_dormitory/",
    fallbackColor: "#9999ff",
    tileVariants: 1,
    isOriented: true,
  },
  student_dormitory_band_room: {
    source: "tiles/1300_student_dormitory_band_room/",
    fallbackColor: "#9999ff",
    tileVariants: 1,
    isOriented: true,
   },
  karaoke_room: {
    source: "tiles/1400_karaoke_room/",
    fallbackColor: "#9999ff",
    tileVariants: 1,
    isOriented: true,
   },
};

export const facilityTextures: Record<string, FacilityTextureConfig> = {
  tree: {
    source: "facilities/park_tree.png",
    fallbackColor: "#1a801a",
  },
  lily_pad: {
    source: "facilities/lily_pad.png",
    fallbackColor: "#339966",
  },
  flower_red: {
    source: "facilities/flower_red.png",
    fallbackColor: "#ff66b2",
  },
  flower_pink: {
    source: "facilities/flower_pink.png",
    fallbackColor: "#ff99cc",
  },
  flower_yellow: {
    source: "facilities/flower_yellow.png",
    fallbackColor: "#ffff66",
  },
  flower_white: {
    source: "facilities/flower_white.png",
    fallbackColor: "#ffffff",
  },
  flower_black: {
    source: "facilities/flower_black.png",
    fallbackColor: "#666666",
  },
  bench: {
    source: "facilities/bench.png",
    fallbackColor: "#996633",
  },
  slide: {
    source: "facilities/slide.png",
    fallbackColor: "#e63333",
  },
  bed: {
    source: "facilities/house_bed.png",
    fallbackColor: "#ccccff",
  },
  sofa: {
    source: "facilities/sofa.png",
    fallbackColor: "#804d33",
  },
  dining_table: {
    source: "facilities/dining_table.png",
    fallbackColor: "#b3804d",
  },
  desk: {
    source: "facilities/desk.png",
    fallbackColor: "#998066",
  },
  bookshelf: {
    source: "facilities/bookshelf.png",
    fallbackColor: "#80664d",
  },
  shelf: {
    source: "facilities/shelf.png",
    fallbackColor: "#b3b3b3",
  },
  counter: {
    source: "facilities/counter.png",
    fallbackColor: "#999999",
  },
  table: {
    source: "facilities/table.png",
    fallbackColor: "#b3804d",
  },
  chair: {
    source: "facilities/chair.png",
    fallbackColor: "#80664d",
  },
  blackboard: {
    source: "facilities/blackboard.png",
    fallbackColor: "#334d33",
  },
  basketball_hoop: {
    source: "facilities/basketball_hoop.png",
    fallbackColor: "#ff8000",
  },
  treadmill: {
    source: "facilities/treadmill.png",
    fallbackColor: "#666666",
  },
  tennis_table: {
    source: "facilities/tennis_table.png",
    fallbackColor: "#1a801a",
  },
  swimming_pool: {
    source: "facilities/swimming_pool.png",
    fallbackColor: "#339966",
  },
  mini_swimming_pool: {
    source: "facilities/mini_swimming_pool.png",
    fallbackColor: "#339966",
  },
  squash_court: {
    source: "facilities/squash_court.png",
    fallbackColor: "#ff66b2",
  },
  music_room: {
    source: "facilities/music_room.png",
    fallbackColor: "#9999ff",
   },
   beach_umbrella: {
     source: "facilities/beach_umbrella.png",
     fallbackColor: "#ffcc00",
   },
   beach_volleyball_net: {
     source: "facilities/beach_volleyball_net.png",
     fallbackColor: "#cccccc",
   },
   piano: {
     source: "facilities/piano.png",
     fallbackColor: "#6666cc",
   },
   guitar: {
     source: "facilities/guitar.png",
     fallbackColor: "#996633",
   },
   microphone: {
     source: "facilities/microphone.png",
     fallbackColor: "#cccccc",
   },
   cello: {
     source: "facilities/cello.png",
     fallbackColor: "#996633",
   },
   harp: {
     source: "facilities/harp.png",
     fallbackColor: "#6666cc",
   },
   electric_guitar: {
     source: "facilities/electric_guitar.png",
     fallbackColor: "#996633",
   },
   drum_set: {
     source: "facilities/drum_set.png",
     fallbackColor: "#cccccc",
   },
   cycling_machine: {
     source: "facilities/cycling_machine.png",
     fallbackColor: "#666666",
   },
   dumbbell_desk: {
     source: "facilities/dumbbell_desk.png",
     fallbackColor: "#996633",
   },
   computer: {
     source: "facilities/computer.png",
     fallbackColor: "#cccccc",
   },
   pool_table: {
     source: "facilities/pool_table.png",
     fallbackColor: "#669966",
   },
};

/**
 * Get the texture configuration for an area type.
 * @param areaType - The area type key (e.g., "road", "park")
 * @returns The texture configuration or undefined if not found
 */
export function getAreaTexture(
  areaType: string,
): AreaTextureConfig | undefined {
  return areaTextures[areaType];
}

/**
 * Get the texture configuration for a facility.
 * @param facilityName - The facility name (e.g., "tree", "bed")
 * @returns The texture configuration or undefined if not found
 */
export function getFacilityTexture(
  facilityName: string,
): FacilityTextureConfig | undefined {
  return facilityTextures[facilityName];
}

/**
 * Get the fallback color for an area type.
 * Falls back to a default grey if no configuration found.
 */
export function getAreaFallbackColor(areaType: string): string {
  return areaTextures[areaType]?.fallbackColor ?? "#808080";
}

/**
 * Get the fallback color for a facility.
 * Falls back to a default grey if no configuration found.
 */

async function getFacilityDirectories(): Promise<string[]> {
  // For Vite - dynamically import texture files
  // This example assumes you have a specific folder structure
  const textureModules = import.meta.glob('/public/assets/textures/facilities/*.{png,jpg,jpeg}', {
    eager: false,
    import: 'default'
  });
  
  // Extract directory names from the paths
  const directories = new Set<string>();

  console.log("Found facility texture files:", Object.keys(textureModules));
  
  for (const path in textureModules) {
    // Extract file name
    // Example: '/src/assets/textures/facility/example.png' -> 'example'
    const match = path.match(/\/([^\/]+)\.(?:png|jpg|jpeg)$/);
    if (match && match[1]) {
      directories.add(match[1]);
    }
  }
  
  return Array.from(directories);
}

export function getFacilityFallbackColor(facilityName: string): string {
  return facilityTextures[facilityName]?.fallbackColor ?? "#808080";
}

export async function loadFacilityTexture(facilityName: string): Promise<Texture | null> {
  // Old Single rotation fallback
  const textureConfig = getFacilityTexture(facilityName);
  // if (!textureConfig?.source) {
  //   console.warn(`No texture source defined for facility: ${facilityName}`);
  //   return null;
  // }
  
  const fullpath = "/assets/textures/" + (textureConfig?.source || `facilities/${facilityName}.png`);
  
  try {
    const texture = await Assets.load(fullpath);
    // console.log(`✓ Loaded facility texture: ${facilityName} from ${fullpath}`);
    return texture;
  } catch (error) {
    // console.error(`✗ Failed to load facility texture ${facilityName}:`, error);
    return null;
  }
}

export async function loadFacilityTextures(
  facilityNames: string[]
): Promise<Record<string, Texture[]>> {
  const textureCache: Record<string, Texture[]> = {};
  
  // New: 4 Textures for 4 rotations (0, 90, 180, 270 degrees)
  const directories = await getFacilityDirectories();
  console.log("Available facility texture variants:", directories);
  for (const name of facilityNames) {
    textureCache[name] = []; // Initialize array for this facility
    var hasRotation: boolean = false;
    for (let i = 0; i < 4; i++) {
      const variant = `${name}_${i}`;
      if (directories.includes(variant)) {
        hasRotation = true;
        break;
      }
    }
    if (!hasRotation) {
      // Fallback to single texture if rotation variants are not found
      const singleTexture = await loadFacilityTexture(name);
      if (singleTexture) {
        textureCache[name][0] = singleTexture;
      }
    }
    else {
      // Load all 4 rotation variants      const rotationTextures: Texture[] = [];
      for (let i = 0; i < 4; i++) {
        const variantName = `${name}_${i}`;
        const texture = await loadFacilityTexture(variantName);
        if (texture) {
          if (!textureCache[name]) {
            textureCache[name] = [];
          }
          textureCache[name][i] = texture; // Store in correct rotation index
        }
      }
    }
  }

  return textureCache;

  const loadPromises = facilityNames.map(async (name) => {
    const texture = await loadFacilityTexture(name);
    if (texture) {
      textureCache[name][0] = texture;
    }
  });
  
  await Promise.allSettled(loadPromises);
  return textureCache;
}
