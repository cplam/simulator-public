import { describe, it, expect } from 'vitest';
import worldMap from '../../../../backend/database/world_map.json';
import mapConfig, { getIdToAreaTypeMap } from '../world/map/mapConfigLoader';

// Utility mirroring emitInspector indoor derivation
function deriveIndoor(tileId: number): boolean | undefined {
  const idToAreaType = getIdToAreaTypeMap();
  const absId = Math.abs(tileId);
  const areaType = idToAreaType[absId];
  const cfg = areaType ? mapConfig.area_types[areaType] : undefined;
  const indoor = cfg?.indoor;
  return typeof indoor === 'boolean' ? indoor : undefined;
}

describe('Inspector indoor/outdoor presence across all tiles', () => {
  it('every tile should resolve to a boolean indoor flag (no null/undefined)', () => {
    const grids: number[][] = (worldMap as any).grids;
    expect(Array.isArray(grids)).toBe(true);
    let missingCount = 0;
    for (let y = 0; y < grids.length; y++) {
      const row = grids[y];
      for (let x = 0; x < row.length; x++) {
        const tileId = row[x];
        const indoor = deriveIndoor(tileId);
        if (typeof indoor !== 'boolean') missingCount++;
      }
    }
    expect(missingCount).toBe(0);
  });

  it('known area types have expected indoor values', () => {
    const cfg = mapConfig.area_types;
    expect(cfg['park'].indoor).toBe(false);
    expect(cfg['apartment'].indoor).toBe(true);
    expect(cfg['bridge'].indoor).toBe(false);
  });
});
