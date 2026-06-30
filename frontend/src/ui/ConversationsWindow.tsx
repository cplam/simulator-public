import React, { useState, useRef, useEffect, useMemo } from "react";
import { useConversations } from "../hooks/useConversations";
import { EmptyConversations } from "./EmptyConversations";

interface ConversationsWindowProps {
  open: boolean;
  onClose: () => void;
  apiBase?: string;
  initialConversationId?: number | null; // Pre-select a specific conversation
}

/** Stable colors for up to 6 participants; cycles for larger groups */
const PARTICIPANT_COLORS = [
  "#60a5fa", // blue
  "#f472b6", // pink
  "#34d399", // green
  "#fbbf24", // amber
  "#a78bfa", // violet
  "#fb923c", // orange
];

function getParticipantColor(participants: string[], name: string): string {
  const idx = participants.indexOf(name);
  if (idx < 0) return "#94a3b8";
  return PARTICIPANT_COLORS[idx % PARTICIPANT_COLORS.length];
}

const ConversationsWindow: React.FC<ConversationsWindowProps> = ({
  open,
  onClose,
  apiBase = "/api",
  initialConversationId = null,
}) => {
  const { conversations, allConversations, isLoading, isConnected, filters, setFilters, refetch } =
    useConversations({
      apiBase,
      enableWebSocket: true,
    });

  const [selectedConvId, setSelectedConvId] = useState<number | null>(null);
  const messagesEndRef = useRef<HTMLDivElement>(null);

  // Get all unique participants for filter dropdown from ALL conversations (not filtered)
  // This ensures the dropdown shows all available agents even when filters are active
  const allParticipants = useMemo(() => {
    const names = new Set<string>();
    allConversations.forEach((c) => {
      c.participants.forEach((p) => names.add(p));
    });
    return Array.from(names).sort();
  }, [allConversations]);

  // Find selected conversation
  const selectedConv = conversations.find((c) => c.id === selectedConvId);

  // Handle initial conversation selection from prop
  useEffect(() => {
    if (initialConversationId !== null) {
      setSelectedConvId(initialConversationId);
    }
  }, [initialConversationId]);

  // Keep selected conversation stable across refreshes; recover gracefully when ids change.
  useEffect(() => {
    if (conversations.length === 0) {
      if (selectedConvId !== null) {
        setSelectedConvId(null);
      }
      return;
    }

    if (selectedConvId === null) {
      setSelectedConvId(conversations[0].id);
      return;
    }

    const stillExists = conversations.some((conv) => conv.id === selectedConvId);
    if (!stillExists) {
      setSelectedConvId(conversations[0].id);
    }
  }, [conversations, selectedConvId]);

  useEffect(() => {
    const handleSnapshotLoaded = () => {
      setSelectedConvId(null);
      void refetch();
    };

    window.addEventListener("snapshot-loaded", handleSnapshotLoaded);
    return () => window.removeEventListener("snapshot-loaded", handleSnapshotLoaded);
  }, [refetch]);

  // Auto-scroll to bottom when selected conversation updates
  useEffect(() => {
    if (selectedConv) {
      messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
    }
  }, [selectedConv?.messages.length]);

  const formatTime = (timestamp: string): string => {
    try {
      const date = new Date(timestamp.replace(" ", "T"));
      return date.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
    } catch {
      return timestamp;
    }
  };

  const formatDate = (timestamp: string): string => {
    try {
      const date = new Date(timestamp.replace(" ", "T"));
      return date.toLocaleDateString([], {
        month: "short",
        day: "numeric",
        year: "numeric",
      });
    } catch {
      return "";
    }
  };

  const formatDateTime = (timestamp: string): string => {
    return `${formatDate(timestamp)} ${formatTime(timestamp)}`;
  };

  const btnStyle: React.CSSProperties = {
    background: "rgba(255,255,255,0.12)",
    border: "1px solid rgba(255,255,255,0.35)",
    color: "#fff",
    padding: "6px 12px",
    borderRadius: 8,
    cursor: "pointer",
    fontSize: 12,
    fontWeight: 600,
  };

  const activeBtnStyle: React.CSSProperties = {
    ...btnStyle,
    background: "rgba(255,255,255,0.28)",
  };

  if (!open) return null;

  return (
    <>
      {/* Backdrop */}
      <div
        onClick={onClose}
        style={{
          position: "absolute",
          left: 0,
          top: 0,
          width: "100%",
          height: "100%",
          background: "rgba(0,0,0,0.25)",
          backdropFilter: "blur(2px)",
          zIndex: 230,
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
        }}
      >
        {/* Window container */}
        <div
          onClick={(e) => e.stopPropagation()}
          style={{
            width: "75%",
            height: "75%",
            minWidth: 800,
            minHeight: 500,
            maxWidth: 1200,
            maxHeight: 800,
            background: "#0d1520",
            border: "1px solid rgba(255,255,255,0.15)",
            borderRadius: 14,
            boxShadow: "0 4px 18px rgba(0,0,0,0.4)",
            display: "flex",
            flexDirection: "column",
            fontFamily: "system-ui, sans-serif",
            color: "#d9e8f7",
            position: "relative",
            overflow: "hidden",
          }}
        >
          {/* Header bar */}
          <div
            style={{
              padding: "12px 16px",
              display: "flex",
              alignItems: "center",
              gap: 12,
              borderBottom: "1px solid rgba(255,255,255,0.08)",
              flexShrink: 0,
            }}
          >
            <div style={{ fontWeight: 600, letterSpacing: 0.5, fontSize: 15 }}>
              Conversations
            </div>

            {/* Connection status */}
            {isConnected && (
              <span
                style={{
                  fontSize: 11,
                  color: "#4ade80",
                  display: "flex",
                  alignItems: "center",
                  gap: 4,
                }}
              >
                <span
                  style={{
                    width: 6,
                    height: 6,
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
                Live Updates
              </span>
            )}

            <div style={{ marginLeft: "auto", display: "flex", gap: 8 }}>
              <button onClick={onClose} style={btnStyle}>
                Close
              </button>
            </div>
          </div>

          {/* Main content area - split pane */}
          <div style={{ flex: 1, display: "flex", minHeight: 0 }}>
            {/* Left panel - Conversation list (30%) */}
            <div
              style={{
                width: "30%",
                minWidth: 250,
                borderRight: "1px solid rgba(255,255,255,0.08)",
                display: "flex",
                flexDirection: "column",
              }}
            >
              {/* Filters */}
              <div
                style={{
                  padding: "10px 12px",
                  borderBottom: "1px solid rgba(255,255,255,0.06)",
                  display: "flex",
                  flexDirection: "column",
                  gap: 8,
                }}
              >
                {/* Agent filter */}
                <select
                  value={filters.participantFilter || ""}
                  onChange={(e) =>
                    setFilters((f) => ({
                      ...f,
                      participantFilter: e.target.value || undefined,
                    }))
                  }
                  style={{
                    background: "rgba(255,255,255,0.08)",
                    color: "#fff",
                    border: "1px solid rgba(255,255,255,0.2)",
                    borderRadius: 6,
                    padding: "6px 8px",
                    fontSize: 11,
                    cursor: "pointer",
                    width: "100%",
                  }}
                >
                  <option value="">All Agents</option>
                  {allParticipants.map((name) => (
                    <option key={name} value={name}>
                      {name}
                    </option>
                  ))}
                </select>

                {/* Status filter buttons */}
                <div style={{ display: "flex", gap: 4 }}>
                  {(["all", "active", "ended"] as const).map((status) => (
                    <button
                      key={status}
                      onClick={() =>
                        setFilters((f) => ({ ...f, statusFilter: status }))
                      }
                      style={{
                        ...(filters.statusFilter === status
                          ? activeBtnStyle
                          : btnStyle),
                        flex: 1,
                        padding: "5px 6px",
                        fontSize: 10,
                      }}
                    >
                      {status.charAt(0).toUpperCase() + status.slice(1)}
                    </button>
                  ))}
                </div>
              </div>

              {/* Conversation list */}
              <div
                style={{
                  flex: 1,
                  overflowY: "auto",
                  padding: 8,
                }}
              >
                {isLoading ? (
                  <div
                    style={{
                      display: "flex",
                      alignItems: "center",
                      justifyContent: "center",
                      height: "100%",
                      color: "rgba(255,255,255,0.5)",
                      fontSize: 12,
                    }}
                  >
                    Loading...
                  </div>
                ) : conversations.length === 0 ? (
                  <EmptyConversations />
                ) : (
                  <div style={{ display: "flex", flexDirection: "column", gap: 4 }}>
                    {conversations.map((conv) => {
                      const isSelected = selectedConvId === conv.id;
                      const isActive = conv.ended_at === null;

                      return (
                        <button
                          key={conv.id}
                          onClick={() => setSelectedConvId(conv.id)}
                          style={{
                            padding: "10px 12px",
                            background: isSelected
                              ? "rgba(96, 165, 250, 0.2)"
                              : "rgba(255,255,255,0.04)",
                            border: isSelected
                              ? "1px solid rgba(96, 165, 250, 0.4)"
                              : "1px solid transparent",
                            borderRadius: 8,
                            cursor: "pointer",
                            textAlign: "left",
                            transition: "background 0.15s ease",
                          }}
                          onMouseEnter={(e) => {
                            if (!isSelected) {
                              e.currentTarget.style.background =
                                "rgba(255,255,255,0.08)";
                            }
                          }}
                          onMouseLeave={(e) => {
                            if (!isSelected) {
                              e.currentTarget.style.background =
                                "rgba(255,255,255,0.04)";
                            }
                          }}
                        >
                          {/* Row 1: active participants (who is currently in) */}
                          <div
                            style={{
                              display: "flex",
                              alignItems: "center",
                              gap: 6,
                              marginBottom: 4,
                              flexWrap: "wrap",
                            }}
                          >
                            {conv.participants.map((name, idx) => (
                              <React.Fragment key={name}>
                                {idx > 0 && (
                                  <span style={{ color: "rgba(255,255,255,0.3)", fontSize: 10 }}>
                                    ↔
                                  </span>
                                )}
                                <span
                                  style={{
                                    fontSize: 12,
                                    fontWeight: 600,
                                    color: getParticipantColor(conv.participants, name),
                                  }}
                                >
                                  {name}
                                </span>
                              </React.Fragment>
                            ))}
                            <span

                              style={{
                                marginLeft: "auto",
                                fontSize: 8,
                                padding: "2px 5px",
                                borderRadius: 3,
                                background: isActive
                                  ? "rgba(74, 222, 128, 0.2)"
                                  : "rgba(255, 255, 255, 0.08)",
                                color: isActive
                                  ? "#4ade80"
                                  : "rgba(255,255,255,0.4)",
                              }}
                            >
                              {isActive ? "Active" : "Ended"}
                            </span>
                          </div>
                          <div
                            style={{
                              fontSize: 10,
                              color: "rgba(255,255,255,0.5)",
                              overflow: "hidden",
                              textOverflow: "ellipsis",
                              whiteSpace: "nowrap",
                              marginBottom: 4,
                            }}
                          >
                            {conv.messages.length > 0
                              ? conv.messages[conv.messages.length - 1].content.substring(0, 35) +
                                (conv.messages[conv.messages.length - 1].content.length > 35
                                  ? "..."
                                  : "")
                              : "No messages"}
                          </div>
                          <div
                            style={{
                              display: "flex",
                              justifyContent: "space-between",
                              fontSize: 9,
                              color: "rgba(255,255,255,0.35)",
                            }}
                          >
                            <span>{conv.message_count} messages</span>
                            <span>
                              {formatTime(conv.last_message_at || conv.started_at)}
                            </span>
                          </div>
                        </button>
                      );
                    })}
                  </div>
                )}
              </div>
            </div>

            {/* Right panel - Message detail (70%) */}
            <div
              style={{
                flex: 1,
                display: "flex",
                flexDirection: "column",
                background: "rgba(0,0,0,0.15)",
              }}
            >
              {selectedConv ? (
                <>
                  {/* Conversation header */}
                  {(() => {
                    const isSelActive = selectedConv.ended_at === null;
                    return (
                  <div
                    style={{
                      padding: "12px 16px",
                      borderBottom: "1px solid rgba(255,255,255,0.06)",
                      display: "flex",
                      alignItems: "flex-start",
                      gap: 12,
                    }}
                  >
                    <div style={{ flex: 1, minWidth: 0 }}>
                      {/* Currently-in-conversation participants */}
                      <div
                        style={{
                          fontSize: 14,
                          fontWeight: 600,
                          marginBottom: 2,
                          display: "flex",
                          alignItems: "center",
                          gap: 6,
                          flexWrap: "wrap",
                        }}
                      >
                        {selectedConv.participants.map((name, idx) => (
                          <React.Fragment key={name}>
                            {idx > 0 && (
                              <span style={{ color: "rgba(255,255,255,0.4)", margin: "0 4px" }}>
                                ↔
                              </span>
                            )}
                            <span style={{ color: getParticipantColor(selectedConv.participants, name) }}>
                              {name}
                            </span>
                          </React.Fragment>
                        ))}
                      </div>

                      <div
                        style={{
                          fontSize: 11,
                          color: "rgba(255,255,255,0.5)",
                        }}
                      >
                        Started {formatDateTime(selectedConv.started_at)}
                        {selectedConv.ended_at && (
                          <span>
                            {" "}
                            • Ended {formatDateTime(selectedConv.ended_at)}
                          </span>
                        )}
                      </div>
                    </div>
                    <div
                      style={{
                        marginLeft: "auto",
                        fontSize: 11,
                        color: "rgba(255,255,255,0.4)",
                        flexShrink: 0,
                      }}
                    >
                      {selectedConv.message_count} messages
                    </div>
                  </div>
                    );
                  })()}

                  {/* Messages */}
                  <div
                    style={{
                      flex: 1,
                      overflowY: "auto",
                      padding: 16,
                    }}
                  >
                    {selectedConv.messages.map((msg, idx) => {
                      const isSystemMsg = msg.sender === "system";
                      const senderColor = getParticipantColor(selectedConv.participants, msg.sender);
                      const senderIdx = selectedConv.participants.indexOf(msg.sender);
                      const isOwnMessage = senderIdx === 0;

                      // ── System messages (join / leave / rejoin) ──
                      if (isSystemMsg) {
                        return (
                          <div
                            key={idx}
                            style={{
                              textAlign: "center",
                              margin: "6px 0",
                              fontSize: 11,
                              color: "rgba(255,255,255,0.45)",
                              fontStyle: "italic",
                            }}
                          >
                            {msg.content}
                            <span
                              style={{
                                marginLeft: 6,
                                fontSize: 10,
                                color: "rgba(255,255,255,0.25)",
                              }}
                            >
                              {formatTime(msg.timestamp)}
                            </span>
                          </div>
                        );
                      }

                      // ── Normal agent messages ──
                      return (
                        <div
                          key={idx}
                          style={{
                            display: "flex",
                            justifyContent: isOwnMessage ? "flex-start" : "flex-end",
                            marginBottom: 10,
                          }}
                        >
                          <div
                            style={{
                              maxWidth: "70%",
                              padding: "10px 14px",
                              borderRadius: 14,
                              background: `${senderColor}22`,
                              border: `1px solid ${senderColor}55`,
                            }}
                          >
                            <div
                              style={{
                                display: "flex",
                                alignItems: "center",
                                gap: 6,
                                marginBottom: 4,
                              }}
                            >
                              <span
                                style={{
                                  fontSize: 11,
                                  fontWeight: 600,
                                  color: senderColor,
                                }}
                              >
                                {msg.sender}
                              </span>
                            </div>
                            <div
                              style={{
                                fontSize: 13,
                                color: "#e5e5e5",
                                wordWrap: "break-word",
                                whiteSpace: "pre-wrap",
                                lineHeight: 1.5,
                              }}
                            >
                              {msg.content}
                            </div>
                            <div
                              style={{
                                fontSize: 10,
                                color: "rgba(255,255,255,0.35)",
                                marginTop: 6,
                                textAlign: isOwnMessage ? "left" : "right",
                              }}
                            >
                              {formatTime(msg.timestamp)}
                            </div>
                          </div>
                        </div>
                      );
                    })}
                    <div ref={messagesEndRef} />

                    {/* Conversation ended notification */}
                    {selectedConv.ended_at && (
                      <div
                        style={{
                          textAlign: "center",
                          fontSize: 11,
                          marginTop: 12,
                          padding: "8px 14px",
                          color: "rgba(255,255,255,0.5)",
                        }}
                      >
                        Conversation ended{selectedConv.ended_reason ? `: ${selectedConv.ended_reason}` : ""}
                      </div>
                    )}
                  </div>
                </>
              ) : (
                <EmptyConversations
                  message="Select a conversation"
                  subtext="Choose a conversation from the list to view messages"
                />
              )}
            </div>
          </div>
        </div>
      </div>
    </>
  );
};

export default ConversationsWindow;

