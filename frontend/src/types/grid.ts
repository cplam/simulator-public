// Grid cell types

export enum CellType {
  EMPTY = 0,
  PATH = 1,
  FACILITY = 2,
  OBSTACLE = 3,
}

export interface GridCell {
  wwwtype: CellType;
  color: number;
  properties?: {
    name?: string;
    capacity?: number;
    facilityType?: string;
    [key: string]: any;
  };
}

export type GridData = GridCell[][];
