import mapConfigData from '../../../../backend/database/map_config.json';

export interface AreaTypeConfig {
  id: number;
  display_name: string;
  colour: [number, number, number];
  walled: boolean;
  category: string;
  indoor?: boolean;
}

export interface FacilityDefinition {
  display_name: string;
  colour: [number, number, number];
  dimension: [number, number];
  center: [number, number];
  allowed_category: string[];
  category: string;
}

export interface MapConfig {
  version: number;
  description: string;
  area_types: Record<string, AreaTypeConfig>;
  facility_definitions: Record<string, FacilityDefinition>;
  categories: Record<string, { display_name: string }>;
}

// 类型断言确保导入的数据符合我们的接口
const mapConfig = mapConfigData as MapConfig;

export default mapConfig;

// 辅助函数：从 ID 获取 area type
export function getAreaTypeById(id: number): string | undefined {
  for (const [areaType, config] of Object.entries(mapConfig.area_types)) {
    if (config.id === Math.abs(id)) {
      return areaType;
    }
  }
  return undefined;
}

// 辅助函数：生成 ID 到 area type 的映射
export function getIdToAreaTypeMap(): Record<number, string> {
  const idMap: Record<number, string> = {};
  
  for (const [areaType, config] of Object.entries(mapConfig.area_types)) {
    const id = config.id;
    idMap[Math.abs(id)] = areaType;
    // 为负值也创建映射（用于入口点）
    // idMap[-id] = areaType;
  }
  
  return idMap;
}

// 获取所有 area types
export function getAreaTypes(): Record<string, AreaTypeConfig> {
  return mapConfig.area_types;
}

// 获取所有 facility definitions
export function getFacilityDefinitions(): Record<string, FacilityDefinition> {
  return mapConfig.facility_definitions;
}