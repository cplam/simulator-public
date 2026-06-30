import React, { useEffect, useState } from "react";
import type { ConversationWSNewMessageEvent } from "../types/conversation";

interface ConversationToastProps {
  event: ConversationWSNewMessageEvent | null;
  duration?: number; // Auto-dismiss duration in ms
  onClick?: (conversationId: number) => void; // Callback when toast is clicked
  enabled?: boolean; // Whether toast notifications are enabled
}

export const ConversationToast: React.FC<ConversationToastProps> = ({
  event,
  duration = 7000,
  onClick,
  enabled = true,
}) => {
  const [visible, setVisible] = useState(false);
  const [currentEvent, setCurrentEvent] = useState<ConversationWSNewMessageEvent | null>(null);
  const [fadeOut, setFadeOut] = useState(false);
  const [dragX, setDragX] = useState(0);
  const [dragging, setDragging] = useState(false);
  const dragStartX = React.useRef(0);
  const didDrag = React.useRef(false);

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
    didDrag.current = false;
    dragStartX.current = e.clientX;
    (e.target as HTMLElement).setPointerCapture(e.pointerId);
  };

  const handlePointerMove = (e: React.PointerEvent) => {
    if (!dragging) return;
    const delta = e.clientX - dragStartX.current;
    if (Math.abs(delta) > 5) didDrag.current = true;
    // Only allow rightward drag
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

  const { message, participants } = currentEvent.data;
  const preview =
    message.content.length > 50
      ? message.content.substring(0, 50) + "..."
      : message.content;

  // Determine the display name for the recipient:
  // - Use addressed_to if available
  // - For 2-person conversations, show the other participant's name
  // - Otherwise show "group"
  const recipientDisplay =
    message.addressed_to ||
    (participants.length === 2
      ? participants.find((p) => p !== message.sender) || "group"
      : "group");

  const handleClick = () => {
    // If the user dragged (swiped), don't open the conversation
    if (didDrag.current) return;
    if (onClick && currentEvent) {
      onClick(currentEvent.data.conversation_id);
      // Dismiss toast after clicking
      setVisible(false);
      setCurrentEvent(null);
      setFadeOut(false);
    }
  };

  return (
    <div
      onClick={handleClick}
      onPointerDown={handlePointerDown}
      onPointerMove={handlePointerMove}
      onPointerUp={handlePointerUp}
      onPointerCancel={handlePointerUp}
      style={{
        position: "fixed",
        bottom: 20,
        right: 20,
        zIndex: 9999,
        maxWidth: 360,
        background: "rgba(20, 28, 46, 0.95)",
        border: "1px solid rgba(255, 255, 255, 0.25)",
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
        animation: dragX === 0 && !fadeOut ? "slideIn 0.3s ease" : "none",
        cursor: dragging ? "grabbing" : onClick ? "pointer" : "default",
        touchAction: "none",
        userSelect: "none",
      }}
    >
      <style>
        {`
          @keyframes slideIn {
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
          marginBottom: 6,
        }}
      >
        <span
          style={{
            width: 8,
            height: 8,
            borderRadius: "50%",
            background: "#4ade80",
            animation: "pulse 1.5s infinite",
          }}
        />
        <style>
          {`
            @keyframes pulse {
              0%, 100% { opacity: 1; }
              50% { opacity: 0.5; }
            }
          `}
        </style>
        <span
          style={{
            fontSize: 11,
            fontWeight: 600,
            color: "rgba(255, 255, 255, 0.7)",
            textTransform: "uppercase",
            letterSpacing: 0.5,
          }}
        >
          New Message
        </span>
      </div>
      <div
        style={{
          fontSize: 13,
          fontWeight: 600,
          marginBottom: 4,
          color: "#fff",
        }}
      >
        <span style={{ color: "#60a5fa" }}>{message.sender}</span>
        <span style={{ color: "rgba(255, 255, 255, 0.5)", margin: "0 6px" }}>→</span>
        <span style={{ color: "#f472b6" }}>{recipientDisplay}</span>
      </div>
      <div
        style={{
          fontSize: 12,
          color: "rgba(255, 255, 255, 0.8)",
          lineHeight: 1.4,
          wordBreak: "break-word",
        }}
      >
        "{preview}"
      </div>
    </div>
  );
};
