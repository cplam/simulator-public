import React from "react";
import {
  MAX_FILTER_DEPTH,
  smallBtnStyle,
  FORCE_PARAM_LIMITS,
} from "./constants";

interface ParameterPanelProps {
  showParams: boolean;
  setShowParams: React.Dispatch<React.SetStateAction<boolean>>;
  filterDepth: number;
  setFilterDepth: React.Dispatch<React.SetStateAction<number>>;
  filterAgentId: number | null;
  setFilterAgentId: React.Dispatch<React.SetStateAction<number | null>>;
  centerStrength: number;
  setCenterStrength: React.Dispatch<React.SetStateAction<number>>;
  repulsionStrength: number;
  setRepulsionStrength: React.Dispatch<React.SetStateAction<number>>;
  linkStrength: number;
  setLinkStrength: React.Dispatch<React.SetStateAction<number>>;
  linkDistance: number;
  setLinkDistance: React.Dispatch<React.SetStateAction<number>>;
  enableForces: boolean;
  setEnableForces: React.Dispatch<React.SetStateAction<boolean>>;
  tickVersion: number;
  simPaused?: boolean;
  slowMode?: boolean;
}

// Separated parameter (control) panel for easier maintenance.
export const ParameterPanel: React.FC<ParameterPanelProps> = ({
  showParams,
  setShowParams,
  filterDepth,
  setFilterDepth,
  filterAgentId,
  setFilterAgentId,
  centerStrength,
  setCenterStrength,
  repulsionStrength,
  setRepulsionStrength,
  linkStrength,
  setLinkStrength,
  linkDistance,
  setLinkDistance,
  enableForces,
  setEnableForces,
  tickVersion,
  simPaused,
  slowMode,
}) => {
  return (
    <div
      style={{
        width: showParams ? 210 : 30,
        transition: "width 180ms ease",
        borderRight: "1px solid rgba(255,255,255,0.08)",
        padding: showParams ? "10px 12px 14px 10px" : "8px 4px",
        fontSize: 12,
        display: "flex",
        flexDirection: "column",
        gap: showParams ? 14 : 6,
        overflow: "hidden",
      }}
    >
      <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
        <button
          onClick={() => setShowParams((v) => !v)}
          style={{ ...smallBtnStyle, padding: "2px 4px", width: 24 }}
          aria-label={showParams ? "Collapse parameters" : "Expand parameters"}
        >
          {showParams ? "◀" : "▶"}
        </button>
        {showParams && (
          <div style={{ fontWeight: 600, fontSize: 13, letterSpacing: 0.5 }}>
            Parameters
          </div>
        )}
      </div>
      {showParams && (
        <>
          <div>
            <div
              style={{
                display: "flex",
                alignItems: "center",
                justifyContent: "space-between",
                marginBottom: 6,
              }}
            >
              <span style={{ opacity: 0.85 }}>Depth</span>
              <span style={{ opacity: 0.4, fontSize: 11 }}>
                {filterAgentId != null ? "active" : "—"}
              </span>
            </div>
            <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
              <button
                style={{ ...smallBtnStyle, flex: "0 0 auto" }}
                onClick={() => setFilterDepth((d) => Math.max(1, d - 1))}
                disabled={filterDepth <= 1}
              >
                -
              </button>
              <div
                style={{
                  minWidth: 40,
                  textAlign: "center",
                  fontVariantNumeric: "tabular-nums",
                }}
              >
                {filterDepth}
              </div>
              <button
                style={{ ...smallBtnStyle, flex: "0 0 auto" }}
                onClick={() =>
                  setFilterDepth((d) => Math.min(MAX_FILTER_DEPTH, d + 1))
                }
                disabled={filterDepth >= MAX_FILTER_DEPTH}
              >
                +
              </button>
            </div>
            <div
              style={{
                marginTop: 6,
                fontSize: 11,
                lineHeight: 1.3,
                opacity: 0.6,
              }}
            >
              Shift+Click a node to set the filter root.
            </div>
          </div>
          <div>
            <div
              style={{
                fontWeight: 600,
                fontSize: 12,
                opacity: 0.85,
                marginBottom: 4,
              }}
            >
              Filter Status
            </div>
            {filterAgentId != null ? (
              <div style={{ fontSize: 11, lineHeight: 1.4 }}>
                Node #{filterAgentId} (depth {filterDepth})<br />
                <button
                  onClick={() => setFilterAgentId(null)}
                  style={{ ...smallBtnStyle, marginTop: 6 }}
                >
                  Show All
                </button>
              </div>
            ) : (
              <div style={{ fontSize: 11, opacity: 0.5 }}>None</div>
            )}
          </div>
          <div
            style={{
              borderTop: "1px solid rgba(255,255,255,0.08)",
              paddingTop: 10,
            }}
          >
            <div
              style={{
                fontWeight: 600,
                fontSize: 12,
                opacity: 0.85,
                marginBottom: 8,
              }}
            >
              Forces
            </div>
            <label
              style={{
                display: "flex",
                flexDirection: "column",
                gap: 4,
                marginBottom: 8,
              }}
            >
              <span
                style={{ display: "flex", justifyContent: "space-between" }}
              >
                <span style={{ opacity: 0.8 }}>Center Pull</span>
                <span style={{ opacity: 0.5 }}>
                  {centerStrength.toFixed(4)}
                </span>
              </span>
              <input
                type="range"
                min={FORCE_PARAM_LIMITS.center.min}
                max={FORCE_PARAM_LIMITS.center.max}
                step={FORCE_PARAM_LIMITS.center.step}
                value={centerStrength}
                onChange={(e) => setCenterStrength(parseFloat(e.target.value))}
              />
            </label>
            <label
              style={{
                display: "flex",
                flexDirection: "column",
                gap: 4,
                marginBottom: 8,
              }}
            >
              <span
                style={{ display: "flex", justifyContent: "space-between" }}
              >
                <span style={{ opacity: 0.8 }}>Repulsion</span>
                <span style={{ opacity: 0.5 }}>
                  {repulsionStrength.toFixed(0)}
                </span>
              </span>
              <input
                type="range"
                min={FORCE_PARAM_LIMITS.repulsion.min}
                max={FORCE_PARAM_LIMITS.repulsion.max}
                step={FORCE_PARAM_LIMITS.repulsion.step}
                value={repulsionStrength}
                onChange={(e) =>
                  setRepulsionStrength(parseFloat(e.target.value))
                }
              />
            </label>
            <label
              style={{
                display: "flex",
                flexDirection: "column",
                gap: 4,
                marginBottom: 8,
              }}
            >
              <span
                style={{ display: "flex", justifyContent: "space-between" }}
              >
                <span style={{ opacity: 0.8 }}>Link Strength</span>
                <span style={{ opacity: 0.5 }}>{linkStrength.toFixed(3)}</span>
              </span>
              <input
                type="range"
                min={FORCE_PARAM_LIMITS.linkStrength.min}
                max={FORCE_PARAM_LIMITS.linkStrength.max}
                step={FORCE_PARAM_LIMITS.linkStrength.step}
                value={linkStrength}
                onChange={(e) => setLinkStrength(parseFloat(e.target.value))}
              />
            </label>
            <label
              style={{
                display: "flex",
                flexDirection: "column",
                gap: 4,
                marginBottom: 8,
              }}
            >
              <span
                style={{ display: "flex", justifyContent: "space-between" }}
              >
                <span style={{ opacity: 0.8 }}>Link Distance</span>
                <span style={{ opacity: 0.5 }}>{linkDistance.toFixed(0)}</span>
              </span>
              <input
                type="range"
                min={FORCE_PARAM_LIMITS.linkDistance.min}
                max={FORCE_PARAM_LIMITS.linkDistance.max}
                step={FORCE_PARAM_LIMITS.linkDistance.step}
                value={linkDistance}
                onChange={(e) => setLinkDistance(parseFloat(e.target.value))}
              />
            </label>
            <div
              style={{
                display: "flex",
                alignItems: "center",
                gap: 6,
                marginBottom: 6,
              }}
            >
              <input
                id="forceToggle"
                type="checkbox"
                checked={enableForces}
                onChange={(e) => setEnableForces(e.target.checked)}
              />
              <label htmlFor="forceToggle" style={{ cursor: "pointer" }}>
                Enable Forces
              </label>
            </div>
          </div>
          <div
            style={{
              marginTop: "auto",
              fontSize: 10,
              opacity: 0.55,
              display: "flex",
              flexDirection: "column",
              gap: 2,
            }}
          >
            <span>ticks: {tickVersion}</span>
            {slowMode && !simPaused && (
              <span style={{ color: "#7fb0ff" }}>slow mode (idle)</span>
            )}
            {simPaused && (
              <span style={{ color: "#ffa940" }}>paused (idle)</span>
            )}
          </div>
        </>
      )}
    </div>
  );
};

export default ParameterPanel;
