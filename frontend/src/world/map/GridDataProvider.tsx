import { useEffect } from "react";
import type {
  TileWorldSnapshot,
  GridCell,
  FacilityMarker,
  MapConfig,
} from "../../types";
import { setMapConfig, getMapConfig } from "./areaFacilityConfig";

interface GridDataProviderProps {
  apiBase: string;
  cellSize: number;
  onGridReady: (grid: GridCell[][]) => void;
  onSnapshot?: (snapshot: TileWorldSnapshot) => void;
  onFacilitiesReady?: (facilities: FacilityMarker[]) => void;
  onLoadStatus?: (info: {
    source: "backend" | "error";
    message?: string;
    metadata?: Record<string, unknown>;
  }) => void;
}

export const GridDataProvider: React.FC<GridDataProviderProps> = ({
  apiBase,
  cellSize,
  onGridReady,
  onSnapshot,
  onFacilitiesReady,
  onLoadStatus,
}) => {
  useEffect(() => {
    let cancelled = false;
    const controller = new AbortController();

    const handleError = (reason?: string) => {
      if (cancelled) return;
      onLoadStatus?.({
        source: "error",
        message: reason || "Failed to load world map from backend",
      });
    };

    const handleBackendSuccess = (snapshot: TileWorldSnapshot) => {
      try {
        // Set map config from snapshot meta if available
        if (snapshot.meta?.facilityDefinitions || snapshot.meta?.areaTypes) {
          const config: MapConfig = {
            version: 1,
            areaTypes: (snapshot.meta.areaTypes as Record<string, any>) || {},
            facilityDefinitions:
              (snapshot.meta.facilityDefinitions as Record<string, any>) || {},
          };
          setMapConfig(config);
        }

        // Adapt tile snapshot into GridCell[][] for existing canvas camera
        const grid: GridCell[][] = new Array(snapshot.height);
        const mapConfig = getMapConfig();
        for (let y = 0; y < snapshot.height; y++) {
          const row: GridCell[] = new Array(snapshot.width);
          for (let x = 0; x < snapshot.width; x++) {
            const tileId = snapshot.tiles2D[y][x] ?? 0;
            const entry = snapshot.palette?.find((p) => p.tileId === tileId);
            let areaType = entry?.type;
            if (!areaType && mapConfig?.areaTypes) {
            for (const [typeKey, typeConfig] of Object.entries(mapConfig.areaTypes)) {
                if (typeConfig.id === Math.abs(tileId)) { // Use absolute value
                  areaType = typeKey;
                  break;
                }
              }
            }


            const color = entry?.color ?? 0x3c8d2f;
            row[x] = {
              type: tileId,
              color,
              properties: {
                id: tileId,
                name: String(entry?.displayName ?? entry?.type ?? ""),
                type: areaType ?? "",
                category: entry?.category ?? "",
                walled: entry?.walled ?? false,
              },
            } as GridCell;
          }
          grid[y] = row;
        }
        if (cancelled) return;

        // Extract facility data from snapshot
        if (onFacilitiesReady && snapshot.meta?.facility) {
          const facilities = snapshot.meta.facility as FacilityMarker[];
          onFacilitiesReady(facilities);
        }

        const snapshotAny: any = snapshot;
        const mapName: string | undefined =
          typeof snapshotAny?.meta?.name === "string"
            ? snapshotAny.meta.name
            : typeof snapshotAny?.map_name === "string"
              ? snapshotAny.map_name
              : undefined;
        const autosaveFlag: boolean | undefined =
          typeof snapshotAny?.meta?.autosave === "boolean"
            ? snapshotAny.meta.autosave
            : undefined;
        onLoadStatus?.({
          source: "backend",
          metadata: {
            width: snapshot.width,
            height: snapshot.height,
            version: snapshot.version,
            cellSize: snapshot.cellSize,
            updated_at: snapshotAny?.updated_at,
            map_name: mapName,
            autosave: autosaveFlag,
          },
        });
        onSnapshot?.(snapshot);
        onGridReady(grid);
      } catch (error) {
        const message = error instanceof Error ? error.message : String(error);
        handleError(message);
      }
    };

    const load = async () => {
      try {
        const response = await fetch(
          `${apiBase}/worldstatus/world-map?full=true`,
          {
            signal: controller.signal,
          },
        );
        if (!response.ok) {
          throw new Error(`HTTP ${response.status}`);
        }
        const payload = await response.json();
        const data = payload?.data;
        // Expect new tile-based payload
        let snapshot: TileWorldSnapshot | undefined;
        if (data?.world && Array.isArray(data.world?.tiles2D)) {
          snapshot = data.world as TileWorldSnapshot;
        } else if (Array.isArray(data?.tiles2D)) {
          snapshot = {
            version: Number(data.version) || 1,
            width: Number(data.width) || 0,
            height: Number(data.height) || 0,
            cellSize: Number(data.cellSize) || cellSize,
            tiles2D: data.tiles2D as number[][],
            palette: Array.isArray(data.palette) ? data.palette : undefined,
            meta: typeof data.meta === "object" ? data.meta : undefined,
          };
        }
        if (!snapshot) {
          throw new Error("Invalid world map payload (tiles2D missing)");
        }
        handleBackendSuccess(snapshot);
      } catch (error) {
        if ((error as { name?: string })?.name === "AbortError" || cancelled) {
          return;
        }
        const message = error instanceof Error ? error.message : String(error);
        handleError(message);
      }
    };

    load();

    return () => {
      cancelled = true;
      controller.abort();
    };
  }, [
    apiBase,
    cellSize,
    onGridReady,
    onLoadStatus,
    onSnapshot,
    onFacilitiesReady,
  ]);

  return null;
};