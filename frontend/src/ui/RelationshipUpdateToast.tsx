import React, { useEffect, useState } from "react";
import type { ConversationWSRelationshipUpdatedEvent } from "../types/conversation";

interface RelationshipUpdateToastProps {
  event: ConversationWSRelationshipUpdatedEvent | null;
  duration?: number; // Auto-dismiss duration in ms
  enabled?: boolean; // Whether toast notifications are enabled
}

export const RelationshipUpdateToast: React.FC<RelationshipUpdateToastProps> = ({
  event,
  duration = 7000,
  enabled = true,
}) => {
  const [visible, setVisible] = useState(false);
  const [currentEvent, setCurrentEvent] = useState<ConversationWSRelationshipUpdatedEvent | null>(null);
  const [fadeOut, setFadeOut] = useState(false);
  const [dragX, setDragX] = useState(0);
  const [dragging, setDragging] = useState(false);
  const dragStartX = React.useRef(0);

  const dismiss = React.useCallback(() => {
    setFadeOut(true);
    setTimeout(() => {
      setVisible(false);
      setCurrentEvent(null);
      setFadeOut(false);
      setDragX(0);
    }, 300);
  }, []);

  useEffect(() => {
    if (event && enabled) {
      // Replace current toast with new one
      setCurrentEvent(event);
      setVisible(true);
      setFadeOut(false);
      setDragX(0);

      // Auto-dismiss timer
      const fadeTimer = setTimeout(() => {
        setFadeOut(true);
      }, duration - 300); // Start fade 300ms before hide

      const hideTimer = setTimeout(() => {
        setVisible(false);
        setCurrentEvent(null);
        setFadeOut(false);
        setDragX(0);
      }, duration);

      return () => {
        clearTimeout(fadeTimer);
        clearTimeout(hideTimer);
      };
    }
  }, [event, duration, enabled]);

  // Hide immediately when notifications get disabled
  useEffect(() => {
    if (!enabled && visible) {
      setVisible(false);
      setCurrentEvent(null);
      setFadeOut(false);
      setDragX(0);
    }
  }, [enabled]);

  // Swipe-right handlers
  const handlePointerDown = (e: React.PointerEvent) => {
    setDragging(true);
    dragStartX.current = e.clientX;
    (e.target as HTMLElement).setPointerCapture(e.pointerId);
  };

  const handlePointerMove = (e: React.PointerEvent) => {
    if (!dragging) return;
    const delta = e.clientX - dragStartX.current;
    setDragX(Math.max(0, delta));
  };

  const handlePointerUp = () => {
    setDragging(false);
    if (dragX > 80) {
      dismiss();
    } else {
      setDragX(0);
    }
  };

  if (!visible || !currentEvent) return null;

  const { updates, participants, source, activity, location } = currentEvent.data;
  
  const isJointActivity = source === "joint_activity";
  
  // Separate new relationships from existing relationship updates
  const newRelationships = Object.entries(updates).filter(
    ([, info]) => typeof info === 'object' && info?.updated && info?.is_new
  );
  
  const existingUpdates = Object.entries(updates).filter(
    ([, info]) => typeof info === 'object' && info?.updated && !info?.is_new && info.old_score != null && info.new_score != null
  );
  
  if (newRelationships.length === 0 && existingUpdates.length === 0) return null;
  
  const hasNewRelationships = newRelationships.length > 0;
  const hasExistingUpdates = existingUpdates.length > 0;

  // Determine header text based on source
  const getHeaderText = () => {
    if (isJointActivity) {
      return hasNewRelationships ? "Met During Activity" : "Bonded Over Activity";
    }
    if (hasNewRelationships && hasExistingUpdates) {
      return "New Relationship & Update";
    }
    return hasNewRelationships ? "New Relationship" : "Relationship Updated";
  };

  return (
    <div
      onPointerDown={handlePointerDown}
      onPointerMove={handlePointerMove}
      onPointerUp={handlePointerUp}
      onPointerCancel={handlePointerUp}
      style={{
        position: "fixed",
        bottom: 140, // Higher position to avoid overlapping with new message toast
        right: 20,
        zIndex: 9999,
        maxWidth: 360,
        background: "rgba(20, 28, 46, 0.95)",
        border: "1px solid rgba(251, 191, 36, 0.4)",
        borderRadius: 12,
        padding: "12px 16px",
        boxShadow: "0 8px 24px rgba(0, 0, 0, 0.4)",
        backdropFilter: "blur(8px)",
        fontFamily: "system-ui, sans-serif",
        color: "#f4f9ff",
        opacity: fadeOut ? 0 : Math.max(0, 1 - dragX / 160),
        transform: fadeOut
          ? "translateX(20px)"
          : `translateX(${dragX}px)`,
        transition: dragging
          ? "opacity 0.05s ease"
          : "opacity 0.3s ease, transform 0.3s ease",
        animation: dragX === 0 && !fadeOut ? "slideInRelationship 0.3s ease" : "none",
        cursor: dragging ? "grabbing" : "default",
        touchAction: "none",
        userSelect: "none",
      }}
    >
      <style>
        {`
          @keyframes slideInRelationship {
            from {
              opacity: 0;
              transform: translateX(20px);
            }
            to {
              opacity: 1;
              transform: translateX(0);
            }
          }
        `}
      </style>
      <div
        style={{
          display: "flex",
          alignItems: "center",
          gap: 8,
          marginBottom: 8,
        }}
      >
        <span style={{ fontSize: 16 }}>{isJointActivity ? "🎯" : hasNewRelationships ? "✨" : "🤝"}</span>
        <span
          style={{
            fontWeight: 600,
            fontSize: 13,
            color: hasNewRelationships ? "#4ade80" : "#fbbf24",
          }}
        >
          {getHeaderText()}
        </span>
      </div>
      {isJointActivity && activity && (
        <div
          style={{
            fontSize: 11,
            color: "rgba(255,255,255,0.6)",
            marginBottom: 4,
            fontStyle: "italic",
          }}
        >
          📍 {activity}{location ? ` @ ${location}` : ""}
        </div>
      )}
      <div
        style={{
          fontSize: 11,
          color: "rgba(255,255,255,0.7)",
          marginBottom: 6,
        }}
      >
        {participants.join(" & ")}
      </div>
      <div
        style={{
          display: "flex",
          flexDirection: "column",
          gap: 4,
          fontSize: 11,
        }}
      >
        {/* New relationships */}
        {newRelationships.map(([name, info]) => (
          <div
            key={name}
            style={{
              display: "flex",
              justifyContent: "space-between",
              alignItems: "center",
              padding: "4px 8px",
              background: "rgba(74, 222, 128, 0.15)",
              border: "1px solid rgba(74, 222, 128, 0.3)",
              borderRadius: 4,
            }}
          >
            <span style={{ color: "rgba(255,255,255,0.9)" }}>
              {name} → {info.target}
            </span>
            <span style={{ color: "#4ade80", fontWeight: 600 }}>
              NEW {info.new_score != null ? `(${info.new_score.toFixed(2)})` : ""}
            </span>
          </div>
        ))}
        {/* Existing relationship updates */}
        {existingUpdates.map(([name, info]) => (
          <div
            key={name}
            style={{
              display: "flex",
              justifyContent: "space-between",
              alignItems: "center",
              padding: "4px 8px",
              background: "rgba(255,255,255,0.05)",
              borderRadius: 4,
            }}
          >
            <span style={{ color: "rgba(255,255,255,0.9)" }}>
              {name} → {info.target}
            </span>
            <span style={{ color: getScoreColor(info.old_score, info.new_score) }}>
              {info.old_score != null ? info.old_score.toFixed(2) : "?"} → {info.new_score != null ? info.new_score.toFixed(2) : "?"}
            </span>
          </div>
        ))}
      </div>
    </div>
  );
};

// Helper to color the score change (green if improved, red if decreased)
function getScoreColor(oldScore: number | null | undefined, newScore: number | null | undefined): string {
  if (oldScore == null || newScore == null) return "rgba(255,255,255,0.7)";
  if (newScore > oldScore) return "#4ade80"; // Green for improvement
  if (newScore < oldScore) return "#f87171"; // Red for decrease
  return "rgba(255,255,255,0.7)"; // Neutral if same
}
