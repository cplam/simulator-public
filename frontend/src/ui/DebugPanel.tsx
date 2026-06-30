import React, { forwardRef, useImperativeHandle, useState } from "react";
import type { DayCycleState } from "../hooks/useWorldStatus";
import { AreaType } from "../world/map/areaFacilityConfig";

export interface InspectorHoverInfo {
  cellX: number;
  cellY: number;
  tileX: number;
  tileY: number;
  id?: number;
  type: string;
  name?: string;
  color: number;
  facility: string;
  // Category information
  category?: string; // area category or facility category if on facility
  facilityCategory?: string; // facility-specific category when hovering a facility
  walled?: boolean;
  indoor?: boolean; // Whether the area is indoor (true) or outdoor (false)
  // Optional agent overlay info (merged by CanvasCamera when hovering an agent)
  agent?: {
    id: number;
    name: string;
    age: number;
    action_state: string;
  } | null;
}

export interface DebugStats {
  fps: number;
  zoom: number;
  mode: "Ultra" | "Low" | "Tiles";
}

interface DebugPanelProps {
  stats: DebugStats | null;
  showInspector: boolean;
  onToggleInspector: () => void;
  // Inspector related (optional when used outside canvas camera)
  hoverInfo?: InspectorHoverInfo | null;
  mousePos?: { x: number; y: number } | null;
  canvasWidth?: number;
  canvasHeight?: number;
  topOffset?: number;
  dayCycle?: DayCycleState | null;
  // Hide stats panel but keep inspector overlay visible
  hideStatsPanel?: boolean;
  // (world time / advance removed per new requirement)
}

export interface DebugPanelHandle {
  updateOverlay: (
    snapshot: {
      hoverInfo: InspectorHoverInfo | null;
      mousePos: { x: number; y: number } | null;
      canvasWidth?: number;
      canvasHeight?: number;
    } | null,
  ) => void;
}

export const DebugPanel = forwardRef<DebugPanelHandle, DebugPanelProps>(
  (
    {
      stats,
      showInspector,
      onToggleInspector,
      hoverInfo,
      mousePos,
      canvasWidth,
      canvasHeight,
      topOffset = 8,
      dayCycle,
      hideStatsPanel = false,
    },
    ref,
  ) => {
    const [overlay, setOverlay] = useState<{
      hoverInfo: InspectorHoverInfo | null;
      mousePos: { x: number; y: number } | null;
      canvasWidth?: number;
      canvasHeight?: number;
    } | null>(null);

    useImperativeHandle(ref, () => ({
      updateOverlay: (snap) => setOverlay(snap),
    }));

    const activeHoverInfo = overlay?.hoverInfo ?? hoverInfo;
    const activeMousePos = overlay?.mousePos ?? mousePos;
    const activeCanvasW = overlay?.canvasWidth ?? canvasWidth;
    const activeCanvasH = overlay?.canvasHeight ?? canvasHeight;

    const phaseLabel = dayCycle?.phase
      ? dayCycle.phase.replace(/_/g, " ").toUpperCase()
      : "--";
    const sunriseLabel = dayCycle?.sunrise_local ?? "--";
    const sunsetLabel = dayCycle?.sunset_local ?? "--";
    // Compute inspector panel placement
    let inspectorPanel: React.ReactNode = null;
    if (
      showInspector &&
      activeHoverInfo &&
      activeMousePos &&
      activeCanvasW &&
      activeCanvasH
    ) {
      const offset = 14;
      let left = activeMousePos.x + offset;
      let top = activeMousePos.y + offset;
      const panelW = 200;
      // Dynamic height: base height + extra for agent section if present
      const agentInfo = (activeHoverInfo as any)
        .agent as InspectorHoverInfo["agent"];
      const basePanelH = 190;
      const agentSectionH = agentInfo ? 90 : 0; // Extra height for agent info
      const panelH = basePanelH + agentSectionH;
      
      // Adjust position to keep panel within canvas bounds
      if (left + panelW > activeCanvasW) left = activeCanvasW - panelW - 4;
      if (top + panelH > activeCanvasH) {
        // Try placing above the cursor if not enough space below
        const topAbove = activeMousePos.y - panelH - offset;
        if (topAbove >= 0) {
          top = topAbove;
        } else {
          // If neither above nor below fits well, clamp to bottom
          top = Math.max(4, activeCanvasH - panelH - 4);
        }
      }
      const colorHex = `#${activeHoverInfo.color.toString(16).padStart(6, "0")}`;
      const idLabel = activeHoverInfo.id ?? "--";
      const typeLabel = activeHoverInfo.type || AreaType.Unknown;
      const nameLabel = activeHoverInfo.name || "—";
      const categoryValue =
        activeHoverInfo.facility && activeHoverInfo.facilityCategory
          ? activeHoverInfo.facilityCategory
          : activeHoverInfo.category || "—";
      const walledLabel =
        typeof activeHoverInfo.walled === "boolean"
          ? activeHoverInfo.walled
            ? "true"
            : "false"
          : "—";
      inspectorPanel = (
        <div
          style={{
            position: "absolute",
            left,
            top,
            width: panelW,
            background: "rgba(0,0,0,0.55)",
            color: "#fff",
            fontFamily: "monospace",
            fontSize: 12,
            padding: "8px 10px",
            borderRadius: 6,
            pointerEvents: "none",
            boxShadow: "0 2px 4px rgba(0,0,0,0.35)",
            backdropFilter: "blur(2px)",
            zIndex: 11,
          }}
        >
          <div style={{ fontWeight: 600, marginBottom: 4 }}>
            debug inspector
          </div>
          <KV
            label="Cell"
            value={`(${activeHoverInfo.cellX}, ${activeHoverInfo.cellY})`}
          />
          <KV
            label="Tile"
            value={`(${activeHoverInfo.tileX}, ${activeHoverInfo.tileY})`}
          />

          <KV
            label="Color"
            value={
              <span
                style={{ display: "inline-flex", alignItems: "center", gap: 6 }}
              >
                <span style={{ fontFamily: "monospace" }}>{colorHex}</span>
                <span
                  style={{
                    width: 14,
                    height: 14,
                    background: colorHex,
                    border: "1px solid #fff",
                    borderRadius: 2,
                    display: "inline-block",
                    flexShrink: 0,
                  }}
                />
              </span>
            }
          />
          <KV label="ID" value={idLabel} />
          <KV label="Type" value={typeLabel} allowWrap />
          <KV label="Name" value={nameLabel} allowWrap />
          <KV label="Facility" value={activeHoverInfo.facility || "—"} />
          <KV label="Category" value={categoryValue} />
          <KV label="Walled" value={walledLabel} />
            <KV 
              label="Indoor" 
              value={
                typeof activeHoverInfo.indoor === "boolean"
                  ? activeHoverInfo.indoor ? "Yes" : "No"
                  : "—"
              } 
            />
          {/* 只有有 agent 時才顯示 agent info，並用灰線分隔 */}
          {agentInfo ? (
            <>
              <div
                style={{
                  margin: "10px 0 8px",
                  height: 1,
                  background: "#888",
                  opacity: 0.35,
                }}
              />
              <div
                style={{
                  fontWeight: 600,
                  marginBottom: 4,
                  fontSize: 11,
                  letterSpacing: 0.5,
                  opacity: 0.9,
                }}
              >
                Agent
              </div>
              <KV label="ID" value={agentInfo.id} />
              <KV label="Name" value={agentInfo.name} />
              <KV label="Age" value={agentInfo.age} />
              <KV label="State" value={agentInfo.action_state || "—"} />
            </>
          ) : null}
        </div>
      );
    }

    return (
      <>
        {!hideStatsPanel && (
          <div
            style={{
              position: "absolute",
              top: topOffset,
              left: 8,
              background: "rgba(0,0,0,0.55)",
              color: "#fff",
              fontFamily: "monospace",
              fontSize: 12,
              padding: "8px 10px 10px",
              borderRadius: 6,
              lineHeight: 1.4,
              pointerEvents: "auto",
              boxShadow: "0 2px 4px rgba(0,0,0,0.4)",
              display: "flex",
              flexDirection: "column",
              gap: 4,
              minWidth: 160,
              zIndex: 10,
            }}
          >
            <div style={rowStyle}>
              <span>FPS</span>
              <span>{stats ? stats.fps : "-"}</span>
            </div>
            <div style={rowStyle}>
              <span>Zoom</span>
              <span>{stats ? stats.zoom.toFixed(3) : "-"}</span>
            </div>
            <div style={rowStyle}>
              <span>LoD Mode</span>
              <span>{stats ? stats.mode : "-"}</span>
            </div>
            <button
              onClick={onToggleInspector}
              style={{
                marginTop: 4,
                background: showInspector ? "#27ae60" : "#555",
                color: "#fff",
                border: "none",
                borderRadius: 4,
                padding: "4px 6px",
                cursor: "pointer",
                fontSize: 12,
              }}
            >
              Debug Inspector: {showInspector ? "ON" : "OFF"}
            </button>
            <div
              style={{
                marginTop: 8,
                padding: "6px 8px 8px",
                background: "rgba(255,255,255,0.08)",
                borderRadius: 4,
                display: "flex",
                flexDirection: "column",
                gap: 4,
              }}
            >
              <div
                style={{
                  fontSize: 11,
                  letterSpacing: 0.4,
                  fontWeight: 600,
                  opacity: 0.78,
                }}
              >
                Day Cycle
              </div>
              <KV label="Phase" value={phaseLabel} />
              <KV label="Sunrise" value={sunriseLabel} />
              <KV label="Sunset" value={sunsetLabel} />
            </div>
          </div>
        )}
        {inspectorPanel}
      </>
    );
  },
);

const rowStyle: React.CSSProperties = {
  display: "flex",
  justifyContent: "space-between",
};
const kvLabelStyle: React.CSSProperties = {
  fontWeight: 500,
  opacity: 0.85,
  minWidth: 58,
};

const KV: React.FC<{
  label: string;
  value: React.ReactNode;
  allowWrap?: boolean;
}> = ({ label, value, allowWrap = false }) => (
  <div style={{ display: "flex", fontSize: 12, marginBottom: 2 }}>
    <span style={kvLabelStyle}>{label}</span>
    <span
      style={{
        flex: 1,
        textAlign: "right",
        overflow: allowWrap ? "visible" : "hidden",
        textOverflow: allowWrap ? "clip" : "ellipsis",
        whiteSpace: allowWrap ? "normal" : "nowrap",
        marginLeft: 8,
        wordBreak: allowWrap ? "break-word" : "normal",
      }}
    >
      {value}
    </span>
  </div>
);
