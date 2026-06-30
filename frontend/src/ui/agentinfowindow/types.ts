// 共用型別：AgentInfoData
export interface AgentInfoData {
  id: number;
  name: string;
  age?: number;
  action_state?: string;
  x?: number;
  y?: number;
  // 延伸欄位 (lazy loaded)
  personality?: string[];
  identity?: string;
  hobbies?: string[];
  habits?: string[];
  goals?: string[];
  current_position?: [number, number];
  current_venue?: string | { area: string; facility: string };
}
