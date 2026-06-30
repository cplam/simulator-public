import React from "react";

interface TopActionBarProps {
  top: number;
  buttonSize: number;
  buttonGap: number;
  onOpenSettings: () => void;
  onOpenAgents: () => void;
  onOpenRelationship: () => void;
  onOpenConversations: () => void;
  onOpenSaveLoad: () => void;
  pauseUpdating: boolean;
}

export const TopActionBar: React.FC<TopActionBarProps> = ({
  top,
  buttonSize,
  buttonGap,
  onOpenSettings,
  onOpenAgents,
  onOpenRelationship,
  onOpenConversations,
  onOpenSaveLoad,
  pauseUpdating,
}) => {
  const baseButton: React.CSSProperties = {
    width: buttonSize,
    height: buttonSize,
    borderRadius: 10,
    display: "flex",
    flexDirection: "column",
    alignItems: "center",
    justifyContent: "center",
    boxShadow: "0 2px 6px rgba(0,0,0,0.35)",
    border: "2px solid #ffffff",
    cursor: "pointer",
    background: "#03045e",
    color: "#ffffff",
    fontWeight: 700,
    letterSpacing: 0.6,
    textTransform: "uppercase",
    padding: 0,
  };

  return (
    <div
      style={{
        position: "absolute",
        top,
        left: 12,
        display: "flex",
        gap: buttonGap,
        zIndex: 8,
      }}
    >
      <button
        type="button"
        style={{
          ...baseButton,
          background: "#1b263b",
          borderColor: "#ffffff",
        }}
        onClick={onOpenSettings}
        aria-label="Open settings"
        title="Settings"
      >
        <div style={{ position: "relative", width: 38, height: 38 }}>
          <div
            style={{
              position: "absolute",
              left: "50%",
              top: "50%",
              width: 18,
              height: 18,
              borderRadius: "50%",
              border: "3px solid #fff",
              transform: "translate(-50%, -50%)",
            }}
          />
          {[0, 60, 120].map((angle) => (
            <div
              key={angle}
              style={{
                position: "absolute",
                left: "50%",
                top: "50%",
                width: 28,
                height: 4,
                background: "#fff",
                borderRadius: 2,
                transform: `translate(-50%, -50%) rotate(${angle}deg)`,
              }}
            />
          ))}
        </div>
      </button>

      <button
        type="button"
        style={{
          ...baseButton,
          background: "#03045e",
          borderColor: "#ffffff",
        }}
        onClick={onOpenAgents}
        aria-label="Open agents list"
        title="Agents"
      >
        <div style={{ position: "relative", width: 42, height: 42 }}>
          <div
            style={{
              position: "absolute",
              left: "50%",
              top: -5,
              transform: "translateX(-50%)",
              width: 22,
              height: 22,
              background: "#fff",
              borderRadius: "50%",
            }}
          />
          <div
            style={{
              position: "absolute",
              left: "50%",
              bottom: 0,
              transform: "translateX(-50%)",
              width: 34,
              height: 20,
              background: "#fff",
              borderRadius: "50% / 60% 60% 10% 10%",
            }}
          />
        </div>
      </button>

      <button
        type="button"
        style={{
          ...baseButton,
          background: "#03045e",
          borderColor: "#ffffff",
        }}
        onClick={onOpenRelationship}
        aria-label="Open relationship web"
        title="Relationship Web"
      >
        <svg width="52" height="52" viewBox="0 0 200 200" fill="none">
          {/* Double-line edges (triangle) */}
          {/* Top ↔ Bottom-left */}
          <line x1="100" y1="38" x2="38" y2="162" stroke="#fff" strokeWidth="3" />
          <line x1="106" y1="40" x2="44" y2="164" stroke="#fff" strokeWidth="3" />
          {/* Top ↔ Bottom-right */}
          <line x1="100" y1="38" x2="162" y2="162" stroke="#fff" strokeWidth="3" />
          <line x1="94" y1="40" x2="156" y2="164" stroke="#fff" strokeWidth="3" />
          {/* Bottom-left ↔ Bottom-right */}
          <line x1="42" y1="168" x2="158" y2="168" stroke="#fff" strokeWidth="3" />
          <line x1="42" y1="174" x2="158" y2="174" stroke="#fff" strokeWidth="3" />
          {/* Agent nodes (head circle + body arc) */}
          {[[100, 26], [34, 170], [166, 170]].map(([cx, cy], i) => (
            <g key={i}>
              <circle cx={cx} cy={cy - 8} r="12" fill="#fff" />
              <ellipse cx={cx} cy={cy + 12} rx="18" ry="11" fill="#fff" />
            </g>
          ))}
        </svg>
      </button>

      <button
        type="button"
        style={{
          ...baseButton,
          background: "#03045e",
          borderColor: "#ffffff",
        }}
        onClick={onOpenConversations}
        aria-label="Open conversations"
        title="Conversations"
      >
        <div style={{ position: "relative", width: 42, height: 42 }}>
          {/* Chat bubble icon */}
          <div
            style={{
              position: "absolute",
              left: 4,
              top: 4,
              width: 22,
              height: 16,
              background: "#fff",
              borderRadius: "10px 10px 10px 2px",
            }}
          />
          <div
            style={{
              position: "absolute",
              right: 4,
              bottom: 8,
              width: 22,
              height: 16,
              background: "#fff",
              borderRadius: "10px 10px 2px 10px",
            }}
          />
          {/* Message lines */}
          <div
            style={{
              position: "absolute",
              left: 8,
              top: 9,
              width: 10,
              height: 2,
              background: "#03045e",
              borderRadius: 1,
            }}
          />
          <div
            style={{
              position: "absolute",
              left: 8,
              top: 14,
              width: 6,
              height: 2,
              background: "#03045e",
              borderRadius: 1,
            }}
          />
        </div>
      </button>

      {/* Save / Load button */}
      <button
        type="button"
        style={{
          ...baseButton,
          background: "#0a3d2e",
          borderColor: "#34d399",
        }}
        onClick={onOpenSaveLoad}
        aria-label="Open save / load"
        title="Save / Load"
      >
        <div style={{ position: "relative", width: 42, height: 42 }}>
          {/* Floppy-disk icon (square body) */}
          <div
            style={{
              position: "absolute",
              left: 6,
              top: 6,
              width: 30,
              height: 30,
              background: "#34d399",
              borderRadius: 4,
            }}
          />
          {/* Top label strip */}
          <div
            style={{
              position: "absolute",
              left: 12,
              top: 6,
              width: 14,
              height: 10,
              background: "#0a3d2e",
              borderRadius: "0 0 2px 2px",
            }}
          />
          {/* Bottom read window */}
          <div
            style={{
              position: "absolute",
              left: 9,
              bottom: 9,
              width: 24,
              height: 10,
              background: "#0a3d2e",
              borderRadius: 3,
            }}
          />
          {/* Shine dot on label */}
          <div
            style={{
              position: "absolute",
              left: 22,
              top: 8,
              width: 3,
              height: 6,
              background: "rgba(255,255,255,0.5)",
              borderRadius: 1,
            }}
          />
        </div>
      </button>
    </div>
  );
};

export default TopActionBar;
