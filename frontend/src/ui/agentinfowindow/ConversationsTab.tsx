import React, { useState, useRef, useEffect } from "react";
import { useConversations } from "../../hooks/useConversations";
import { EmptyConversations } from "../EmptyConversations";
import type { AgentInfoData } from "./types";
import type { Conversation } from "../../types/conversation";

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

interface ConversationsTabProps {
  agent: AgentInfoData;
  apiBase?: string;
}

export const ConversationsTab: React.FC<ConversationsTabProps> = ({
  agent,
  apiBase = "/api",
}) => {
  const { conversations, isLoading, isConnected, filters, setFilters } =
    useConversations({
      apiBase,
      agentNameFilter: agent.name,
      enableWebSocket: true,
    });

  const [expandedId, setExpandedId] = useState<number | null>(null);
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const prevExpandedIdRef = useRef<number | null>(null);
  const prevMessageCountRef = useRef<number>(0);
  const userHasScrolledRef = useRef<boolean>(false);
  const scrollContainerRef = useRef<HTMLDivElement>(null);

  // Get unique other participants for filter dropdown
  const otherParticipants = Array.from(
    new Set(
      conversations.flatMap((c) =>
        c.participants.filter(
          (p) => p.toLowerCase() !== agent.name.toLowerCase()
        )
      )
    )
  ).sort();

  // Track if user has manually scrolled (not at bottom)
  const handleScroll = (e: React.UIEvent<HTMLDivElement>) => {
    const el = e.currentTarget;
    const isAtBottom = el.scrollHeight - el.scrollTop - el.clientHeight < 30;
    userHasScrolledRef.current = !isAtBottom;
  };

  // Auto-scroll to bottom ONLY when:
  // 1. A conversation is first expanded (expandedId changes from null or different value)
  // 2. A NEW message is added to the currently expanded conversation AND user hasn't scrolled up
  useEffect(() => {
    if (expandedId === null) {
      prevExpandedIdRef.current = null;
      prevMessageCountRef.current = 0;
      userHasScrolledRef.current = false;
      return;
    }

    const expandedConv = conversations.find((c) => c.id === expandedId);
    const currentMessageCount = expandedConv?.messages?.length || 0;

    // Case 1: Conversation just expanded (different from previous)
    const justExpanded = prevExpandedIdRef.current !== expandedId;
    
    // Case 2: New message added to currently expanded conversation
    const newMessageAdded = 
      prevExpandedIdRef.current === expandedId && 
      currentMessageCount > prevMessageCountRef.current;

    if (justExpanded) {
      // Always scroll to bottom when first expanding
      userHasScrolledRef.current = false;
      setTimeout(() => {
        messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
      }, 50);
    } else if (newMessageAdded && !userHasScrolledRef.current) {
      // Only scroll for new messages if user hasn't scrolled up
      messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
    }

    // Update refs for next comparison
    prevExpandedIdRef.current = expandedId;
    prevMessageCountRef.current = currentMessageCount;
  }, [expandedId, conversations]);

  const getOtherParticipants = (conv: Conversation): string[] => {
    const others = conv.participants.filter(
      (p) => p.toLowerCase() !== agent.name.toLowerCase()
    );
    return others.length > 0 ? others : conv.participants;
  };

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
      return date.toLocaleDateString([], { month: "short", day: "numeric" });
    } catch {
      return "";
    }
  };

  const btnStyle: React.CSSProperties = {
    background: "rgba(255,255,255,0.12)",
    border: "1px solid rgba(255,255,255,0.35)",
    color: "#fff",
    padding: "6px 10px",
    borderRadius: 8,
    cursor: "pointer",
    fontSize: 11,
    fontWeight: 600,
  };

  const activeBtnStyle: React.CSSProperties = {
    ...btnStyle,
    background: "rgba(255,255,255,0.28)",
  };

  return (
    <div style={{ display: "flex", flexDirection: "column", height: "100%", minHeight: 0, overflow: "hidden" }}>
      {/* Filters */}
      <div
        style={{
          display: "flex",
          gap: 8,
          marginBottom: 12,
          flexWrap: "wrap",
          alignItems: "center",
        }}
      >
        <select
          value={filters.participantFilter || ""}
          onChange={(e) =>
            setFilters((f) => ({
              ...f,
              participantFilter: e.target.value || undefined,
            }))
          }
          style={{
            background: "rgba(255,255,255,0.12)",
            color: "#fff",
            border: "1px solid rgba(255,255,255,0.35)",
            borderRadius: 8,
            padding: "6px 8px",
            fontSize: 11,
            cursor: "pointer",
          }}
        >
          <option value="">All conversations</option>
          {otherParticipants.map((name) => (
            <option key={name} value={name}>
              With {name}
            </option>
          ))}
        </select>

        <div style={{ display: "flex", gap: 4 }}>
          {(["all", "active", "ended"] as const).map((status) => (
            <button
              key={status}
              onClick={() => setFilters((f) => ({ ...f, statusFilter: status }))}
              style={filters.statusFilter === status ? activeBtnStyle : btnStyle}
            >
              {status.charAt(0).toUpperCase() + status.slice(1)}
            </button>
          ))}
        </div>

        {isConnected && (
          <span
            style={{
              marginLeft: "auto",
              fontSize: 10,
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
              }}
            />
            Live
          </span>
        )}
      </div>

      {/* Conversations list */}
      <div
        style={{
          flex: 1,
          overflowY: "auto",
          minHeight: 0,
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
              fontSize: 13,
            }}
          >
            Loading conversations...
          </div>
        ) : conversations.length === 0 ? (
          <EmptyConversations
            message={`No conversations for ${agent.name}`}
            subtext="Conversations will appear here when this agent interacts with others"
          />
        ) : (
          <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
            {conversations.map((conv) => {
              const isExpanded = expandedId === conv.id;
              const otherPeople = getOtherParticipants(conv);
              const isActive = conv.ended_at === null;

              return (
                <div
                  key={conv.id}
                  style={{
                    background: "rgba(255,255,255,0.06)",
                    border: "1px solid rgba(255,255,255,0.15)",
                    borderRadius: 10,
                    overflow: "hidden",
                  }}
                >
                  {/* Conversation header */}
                  <button
                    onClick={() => setExpandedId(isExpanded ? null : conv.id)}
                    style={{
                      width: "100%",
                      padding: "10px 12px",
                      background: "transparent",
                      border: "none",
                      cursor: "pointer",
                      display: "flex",
                      alignItems: "center",
                      gap: 10,
                      textAlign: "left",
                    }}
                  >
                    <div
                      style={{
                        width: 32,
                        height: 32,
                        borderRadius: "50%",
                        background: "rgba(96, 165, 250, 0.3)",
                        display: "flex",
                        alignItems: "center",
                        justifyContent: "center",
                        fontSize: 14,
                        fontWeight: 600,
                        color: "#60a5fa",
                        flexShrink: 0,
                      }}
                    >
                      {otherPeople[0].charAt(0).toUpperCase()}
                    </div>
                    <div style={{ flex: 1, minWidth: 0 }}>
                      <div
                        style={{
                          fontSize: 13,
                          fontWeight: 600,
                          color: "#fff",
                          marginBottom: 2,
                          display: "flex",
                          alignItems: "center",
                          gap: 4,
                          flexWrap: "wrap",
                        }}
                      >
                        {otherPeople.map((name, idx) => (
                          <React.Fragment key={name}>
                            {idx > 0 && (
                              <span style={{ color: "rgba(255,255,255,0.3)", fontSize: 10 }}>·</span>
                            )}
                            <span style={{ color: getParticipantColor(conv.participants, name) }}>
                              {name}
                            </span>
                          </React.Fragment>
                        ))}
                      </div>
                      <div
                        style={{
                          fontSize: 11,
                          color: "rgba(255,255,255,0.5)",
                          overflow: "hidden",
                          textOverflow: "ellipsis",
                          whiteSpace: "nowrap",
                        }}
                      >
                        {conv.messages.length > 0
                          ? conv.messages[conv.messages.length - 1].content.substring(
                              0,
                              40
                            ) + (conv.messages[conv.messages.length - 1].content.length > 40 ? "..." : "")
                          : "No messages"}
                      </div>
                    </div>
                    <div
                      style={{
                        display: "flex",
                        flexDirection: "column",
                        alignItems: "flex-end",
                        gap: 4,
                        flexShrink: 0,
                      }}
                    >
                      <span
                        style={{
                          fontSize: 10,
                          color: "rgba(255,255,255,0.4)",
                        }}
                      >
                        {formatDate(conv.last_message_at || conv.started_at)}{" "}
                        {formatTime(conv.last_message_at || conv.started_at)}
                      </span>
                      <span
                        style={{
                          fontSize: 9,
                          padding: "2px 6px",
                          borderRadius: 4,
                          background: isActive
                            ? "rgba(74, 222, 128, 0.2)"
                            : "rgba(255, 255, 255, 0.1)",
                          color: isActive ? "#4ade80" : "rgba(255,255,255,0.5)",
                        }}
                      >
                        {isActive ? "Active" : "Ended"}
                      </span>
                    </div>
                    <span
                      style={{
                        color: "rgba(255,255,255,0.4)",
                        fontSize: 12,
                        transform: isExpanded ? "rotate(180deg)" : "rotate(0deg)",
                        transition: "transform 0.2s ease",
                      }}
                    >
                      ▼
                    </span>
                  </button>

                  {/* Expanded messages */}
                  {isExpanded && (
                    <div
                      ref={scrollContainerRef}
                      onScroll={handleScroll}
                      style={{
                        maxHeight: 280,
                        overflowY: "auto",
                        padding: "8px 12px 12px",
                        borderTop: "1px solid rgba(255,255,255,0.1)",
                        background: "rgba(0,0,0,0.2)",
                      }}
                    >
                      {conv.messages.map((msg, idx) => {
                        const isSelf =
                          msg.sender.toLowerCase() === agent.name.toLowerCase();
                        const senderColor = getParticipantColor(conv.participants, msg.sender);
                        return (
                          <div
                            key={idx}
                            style={{
                              display: "flex",
                              justifyContent: isSelf ? "flex-end" : "flex-start",
                              marginBottom: 6,
                            }}
                          >
                            <div
                              style={{
                                maxWidth: "75%",
                                padding: "8px 12px",
                                borderRadius: 12,
                                background: `${senderColor}22`,
                                border: `1px solid ${senderColor}55`,
                                boxShadow: "0 1px 2px rgba(0,0,0,0.2)",
                              }}
                            >
                              <div
                                style={{
                                  display: "flex",
                                  alignItems: "center",
                                  gap: 4,
                                  marginBottom: 2,
                                }}
                              >
                                <span
                                  style={{
                                    fontSize: 10,
                                    fontWeight: 600,
                                    color: senderColor,
                                  }}
                                >
                                  {msg.sender}
                                </span>
                              </div>
                              <div
                                style={{
                                  fontSize: 12,
                                  color: "#e5e5e5",
                                  wordWrap: "break-word",
                                  whiteSpace: "pre-wrap",
                                  lineHeight: 1.4,
                                }}
                              >
                                {msg.content}
                              </div>
                              <div
                                style={{
                                  fontSize: 9,
                                  color: "rgba(255,255,255,0.4)",
                                  marginTop: 4,
                                  textAlign: isSelf ? "right" : "left",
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
                      {conv.ended_at && (
                        <div
                          style={{
                            textAlign: "center",
                            fontSize: 10,
                            marginTop: 8,
                            padding: "6px 12px",
                            color: "rgba(255,255,255,0.5)",
                          }}
                        >
                          Conversation ended{conv.ended_reason ? `: ${conv.ended_reason}` : ""}
                        </div>
                      )}
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
};
