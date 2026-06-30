import React, { useState } from "react";

interface SettingsWindowProps {
  open: boolean;
  showDebugPanel: boolean;
  onToggleDebugPanel: () => void;
  showNotifications: boolean;
  onToggleNotifications: () => void;
  showTrackingGuide: boolean;
  onToggleTrackingGuide: () => void;
  showPathGuide: boolean;
  onTogglePathGuide: () => void;
  onClose: () => void;
}

const overlayStyle: React.CSSProperties = {
  position: "absolute",
  left: 0,
  top: 0,
  width: "100%",
  height: "100%",
  background: "rgba(5, 10, 20, 0.45)",
  backdropFilter: "blur(2px)",
  zIndex: 130,
};

const cardStyle: React.CSSProperties = {
  position: "absolute",
  left: "50%",
  top: "50%",
  transform: "translate(-50%, -50%)",
  width: "min(420px, 84vw)",
  background: "rgba(15, 23, 42, 0.94)",
  color: "#ecf2ff",
  borderRadius: 16,
  padding: "22px 26px 26px",
  boxShadow: "0 18px 46px rgba(0, 0, 0, 0.55)",
  backdropFilter: "blur(6px)",
  border: "1px solid rgba(148, 163, 184, 0.35)",
  zIndex: 131,
  fontFamily: "system-ui, -apple-system, BlinkMacSystemFont, sans-serif",
  maxHeight: "86vh",
  overflowY: "auto",
};

const sectionStyle: React.CSSProperties = {
  display: "flex",
  flexDirection: "column",
  gap: 12,
  marginTop: 18,
  padding: "16px 18px",
  borderRadius: 12,
  background: "rgba(30, 41, 59, 0.72)",
  border: "1px solid rgba(148, 163, 184, 0.25)",
};

const actionButtonStyle: React.CSSProperties = {
  alignSelf: "flex-start",
  background: "linear-gradient(135deg, #60a5fa, #818cf8)",
  border: "1px solid rgba(148, 163, 184, 0.45)",
  color: "#f8fafc",
  fontSize: 13,
  fontWeight: 600,
  cursor: "pointer",
  borderRadius: 10,
  padding: "8px 16px",
  transition: "transform 0.15s ease, box-shadow 0.15s ease",
  boxShadow: "0 8px 18px rgba(96, 165, 250, 0.35)",
};

const hintStyle: React.CSSProperties = {
  fontSize: 12,
  opacity: 0.7,
  marginTop: 12,
  lineHeight: 1.5,
};

const shortcutRowStyle: React.CSSProperties = {
  display: "flex",
  justifyContent: "space-between",
  alignItems: "center",
  padding: "6px 0",
  borderBottom: "1px solid rgba(148, 163, 184, 0.15)",
};

const shortcutKeyStyle: React.CSSProperties = {
  background: "rgba(255, 255, 255, 0.12)",
  border: "1px solid rgba(148, 163, 184, 0.35)",
  borderRadius: 6,
  padding: "4px 10px",
  fontSize: 12,
  fontFamily: "monospace",
  fontWeight: 600,
  letterSpacing: 0.5,
};

const tabBarStyle: React.CSSProperties = {
  display: "flex",
  gap: 8,
  marginTop: 6,
  marginBottom: 14,
  position: "sticky",
  top: 0,
  paddingTop: 2,
  paddingBottom: 8,
  background: "rgba(15, 23, 42, 0.98)",
  backdropFilter: "blur(6px)",
  zIndex: 2,
};

const tabButtonBaseStyle: React.CSSProperties = {
  flex: 1,
  borderRadius: 10,
  border: "1px solid rgba(148, 163, 184, 0.35)",
  padding: "8px 10px",
  cursor: "pointer",
  fontSize: 12.5,
  fontWeight: 700,
  letterSpacing: 0.35,
  color: "#e2e8f0",
  background: "rgba(255,255,255,0.08)",
};

type SettingsTab = "tracking" | "debug" | "general";

export const SettingsWindow: React.FC<SettingsWindowProps> = ({
  open,
  showDebugPanel,
  onToggleDebugPanel,
  showNotifications,
  onToggleNotifications,
  showTrackingGuide,
  onToggleTrackingGuide,
  showPathGuide,
  onTogglePathGuide,
  onClose,
}) => {
  const [activeTab, setActiveTab] = useState<SettingsTab>("tracking");

  if (!open) return null;

  const tabButtonStyle = (tab: SettingsTab, accent: string): React.CSSProperties => ({
    ...tabButtonBaseStyle,
    background:
      activeTab === tab
        ? accent
        : tabButtonBaseStyle.background,
    boxShadow:
      activeTab === tab
        ? "0 8px 18px rgba(0, 0, 0, 0.22)"
        : "none",
  });

  return (
    <>
      <div style={overlayStyle} onClick={onClose} />
      <div style={cardStyle} onClick={(event) => event.stopPropagation()}>
        <div
          style={{
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
            marginBottom: 12,
            letterSpacing: 0.4,
          }}
        >
          <span style={{ fontWeight: 600, fontSize: 18 }}>Settings</span>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close settings"
            style={{
              background: "rgba(255,255,255,0.12)",
              border: "1px solid rgba(255,255,255,0.35)",
              color: "#ecf2ff",
              fontSize: 16,
              cursor: "pointer",
              lineHeight: 1,
              borderRadius: 8,
              width: 32,
              height: 32,
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
            }}
          >
            ✕
          </button>
        </div>
        <div style={{ fontSize: 13, opacity: 0.75 }}>
          Personalize debug visibility for the current session.
        </div>
        <div style={tabBarStyle}>
          <button
            type="button"
            onClick={() => setActiveTab("tracking")}
            style={tabButtonStyle("tracking", "linear-gradient(135deg, #0ea5e9, #2563eb)")}
          >
            Tracking
          </button>
          <button
            type="button"
            onClick={() => setActiveTab("debug")}
            style={tabButtonStyle("debug", "linear-gradient(135deg, #fb7185, #f97316)")}
          >
            Debug
          </button>
          <button
            type="button"
            onClick={() => setActiveTab("general")}
            style={tabButtonStyle("general", "linear-gradient(135deg, #334155, #64748b)")}
          >
            General
          </button>
        </div>

        {activeTab === "tracking" && (
          <>
            <div style={sectionStyle}>
              <div>
                <div style={{ fontWeight: 600, fontSize: 13.5 }}>
                  Tracking yellow guide
                </div>
                <div style={{ fontSize: 12, opacity: 0.75, marginTop: 4 }}>
                  Show the yellow dotted line and circle while tracking a moving agent.
                </div>
              </div>
              <button
                type="button"
                aria-pressed={showTrackingGuide}
                onClick={onToggleTrackingGuide}
                style={{
                  ...actionButtonStyle,
                  background: showTrackingGuide
                    ? "linear-gradient(135deg, #facc15, #eab308)"
                    : actionButtonStyle.background,
                  boxShadow: showTrackingGuide
                    ? "0 8px 18px rgba(234, 179, 8, 0.35)"
                    : actionButtonStyle.boxShadow,
                }}
              >
                {showTrackingGuide ? "Hide yellow guide" : "Show yellow guide"}
              </button>
            </div>

            <div style={sectionStyle}>
              <div>
                <div style={{ fontWeight: 600, fontSize: 13.5 }}>
                  Tracking path debug
                </div>
                <div style={{ fontSize: 12, opacity: 0.75, marginTop: 4 }}>
                  Draw backend pathfinding route as a yellow dotted line and mark
                  destination with a bold yellow circle.
                </div>
              </div>
              <button
                type="button"
                aria-pressed={showPathGuide}
                onClick={onTogglePathGuide}
                style={{
                  ...actionButtonStyle,
                  background: showPathGuide
                    ? "linear-gradient(135deg, #fde047, #facc15)"
                    : actionButtonStyle.background,
                  boxShadow: showPathGuide
                    ? "0 8px 18px rgba(234, 179, 8, 0.35)"
                    : actionButtonStyle.boxShadow,
                }}
              >
                {showPathGuide ? "Hide path debug" : "Show path debug"}
              </button>
            </div>
          </>
        )}

        {activeTab === "debug" && (
          <>
            <div style={sectionStyle}>
              <div>
                <div style={{ fontWeight: 600, fontSize: 13.5 }}>
                  Debug utilities panel
                </div>
                <div style={{ fontSize: 12, opacity: 0.75, marginTop: 4 }}>
                  Toggle the on-canvas FPS readout, level-of-detail mode, and hover
                  inspector overlay for a cleaner viewport.
                </div>
              </div>
              <button
                type="button"
                aria-pressed={showDebugPanel}
                onClick={onToggleDebugPanel}
                style={{
                  ...actionButtonStyle,
                  background: showDebugPanel
                    ? "linear-gradient(135deg, #fb7185, #f97316)"
                    : actionButtonStyle.background,
                  boxShadow: showDebugPanel
                    ? "0 8px 18px rgba(249, 115, 22, 0.35)"
                    : actionButtonStyle.boxShadow,
                }}
              >
                {showDebugPanel ? "Hide debug panel" : "Show debug panel"}
              </button>
              <div style={{ fontSize: 11.5, opacity: 0.68, lineHeight: 1.5 }}>
                When hidden, the debug panel disappears and the hover inspector is
                suppressed until you bring it back.
              </div>
            </div>

            <div style={sectionStyle}>
              <div>
                <div style={{ fontWeight: 600, fontSize: 13.5 }}>
                  Keyboard shortcuts
                </div>
                <div style={{ fontSize: 12, opacity: 0.75, marginTop: 4 }}>
                  Quick access keys for common actions.
                </div>
              </div>
              <div style={{ marginTop: 8 }}>
                <div style={shortcutRowStyle}>
                  <span style={{ fontSize: 12.5 }}>Toggle fullscreen mode</span>
                  <span style={shortcutKeyStyle}>Shift + F</span>
                </div>
                <div style={{ ...shortcutRowStyle, borderBottom: "none" }}>
                  <span style={{ fontSize: 12.5 }}>Unlock camera tracking</span>
                  <span style={shortcutKeyStyle}>Shift + Arrow</span>
                </div>
              </div>
            </div>
          </>
        )}

        {activeTab === "general" && (
          <>
            <div style={sectionStyle}>
              <div>
                <div style={{ fontWeight: 600, fontSize: 13.5 }}>
                  Toast notifications
                </div>
                <div style={{ fontSize: 12, opacity: 0.75, marginTop: 4 }}>
                  Show pop-up notifications for new messages and relationship
                  updates. When enabled, toasts appear for 7 seconds and can be
                  swiped right to dismiss.
                </div>
              </div>
              <button
                type="button"
                aria-pressed={showNotifications}
                onClick={onToggleNotifications}
                style={{
                  ...actionButtonStyle,
                  background: showNotifications
                    ? "linear-gradient(135deg, #fb7185, #f97316)"
                    : actionButtonStyle.background,
                  boxShadow: showNotifications
                    ? "0 8px 18px rgba(249, 115, 22, 0.35)"
                    : actionButtonStyle.boxShadow,
                }}
              >
                {showNotifications ? "Disable notifications" : "Enable notifications"}
              </button>
              <div style={{ fontSize: 11.5, opacity: 0.68, lineHeight: 1.5 }}>
                {showNotifications
                  ? "Notifications are on — toasts will slide in at the bottom-right."
                  : "Notifications are off — no pop-ups will appear."}
              </div>
            </div>

            
          </>
        )}

        <p style={hintStyle}>
          Settings reset on refresh. Use this panel to declutter the viewport or
          bring back diagnostics without reloading the simulator.
        </p>
      </div>
    </>
  );
};

export default SettingsWindow;
