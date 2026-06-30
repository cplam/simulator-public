import { useCallback, useEffect, useRef, useState } from "react";
import type {
  Conversation,
  ConversationWSEvent,
  ConversationWSNewMessageEvent,
  ConversationWSEndedEvent,
  ConversationWSRelationshipUpdatedEvent,
  ConversationFilters,
} from "../types/conversation";

interface UseConversationsOptions {
  apiBase?: string;
  pollIntervalMs?: number;
  agentNameFilter?: string; // Filter conversations involving this agent
  enableWebSocket?: boolean;
}

interface UseConversationsResult {
  conversations: Conversation[];
  allConversations: Conversation[]; // Raw conversations before filtering
  isLoading: boolean;
  isConnected: boolean;
  error: string | null;
  latestEvent: ConversationWSNewMessageEvent | null;
  latestRelationshipEvent: ConversationWSRelationshipUpdatedEvent | null;
  filters: ConversationFilters;
  setFilters: React.Dispatch<React.SetStateAction<ConversationFilters>>;
  refetch: () => void;
}

export const useConversations = (
  options: UseConversationsOptions = {}
): UseConversationsResult => {
  const {
    apiBase = "/api",
    pollIntervalMs = 10000,
    agentNameFilter,
    enableWebSocket = true,
  } = options;

  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [isConnected, setIsConnected] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [latestEvent, setLatestEvent] = useState<ConversationWSNewMessageEvent | null>(null);
  const [latestRelationshipEvent, setLatestRelationshipEvent] = useState<ConversationWSRelationshipUpdatedEvent | null>(null);
  const [filters, setFilters] = useState<ConversationFilters>({
    statusFilter: "all",
  });

  const wsRef = useRef<WebSocket | null>(null);
  const reconnectTimerRef = useRef<number | null>(null);
  const pingIntervalRef = useRef<number | null>(null);

  // Fetch conversations from REST API
  const fetchConversations = useCallback(async () => {
    try {
      const url = new URL(`${window.location.origin}${apiBase}/agent/conversations`);
      url.searchParams.set("include_messages", "true");
      
      const response = await fetch(url.toString());
      if (!response.ok) {
        throw new Error(`HTTP ${response.status}`);
      }
      
      const data = await response.json();
      let convs: Conversation[] = data?.data?.conversations || [];
      
      // Apply agent name filter if provided
      if (agentNameFilter) {
        convs = convs.filter((c) =>
          c.participants.some(
            (p) => p.toLowerCase() === agentNameFilter.toLowerCase()
          )
        );
      }
      
      // Sort by most recent activity
      convs.sort((a, b) => {
        const aTime = new Date(a.last_message_at || a.started_at).getTime();
        const bTime = new Date(b.last_message_at || b.started_at).getTime();
        return bTime - aTime;
      });
      
      setConversations(convs);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to fetch conversations");
    } finally {
      setIsLoading(false);
    }
  }, [apiBase, agentNameFilter]);

  // Allow external UI actions (e.g. save/load modal) to force an immediate refresh.
  useEffect(() => {
    const handleSnapshotLoaded = () => {
      void fetchConversations();
    };

    window.addEventListener("snapshot-loaded", handleSnapshotLoaded);
    return () => window.removeEventListener("snapshot-loaded", handleSnapshotLoaded);
  }, [fetchConversations]);

  // WebSocket connection
  useEffect(() => {
    if (!enableWebSocket) return;

    let disposed = false;

    const resolveWsUrl = (): string => {
      const origin = window.location.origin.replace(/^http/, "ws");
      return `${origin}/api/conversations/ws`;
    };

    const handleMessage = (ev: MessageEvent<string>) => {
      try {
        const event: ConversationWSEvent = JSON.parse(ev.data);
        
        if (event.type === "connected") {
          setIsConnected(true);
          setError(null);
          return;
        }
        
        if (event.type === "pong") {
          return;
        }

        if (event.type === "snapshot_loaded") {
          void fetchConversations();
          window.dispatchEvent(new CustomEvent("snapshot-loaded", { detail: event.data }));
          return;
        }
        
        if (event.type === "new_message") {
          const msgEvent = event as ConversationWSNewMessageEvent;
          const { conversation_id, participants, message } = msgEvent.data;
          
          // Check if this message is relevant (matches agent filter)
          if (agentNameFilter) {
            const matches = participants.some(
              (p) => p.toLowerCase() === agentNameFilter.toLowerCase()
            );
            if (!matches) return;
          }
          
          // Update conversations state
          setConversations((prev) => {
            const existing = prev.find((c) => c.id === conversation_id);
            if (existing) {
              // Add message to existing conversation
              const updated: Conversation = {
                ...existing,
                messages: [...existing.messages, message],
                message_count: existing.message_count + 1,
                last_message_at: message.timestamp,
                ended_at: null, // Revive if ended
              };
              const filtered = prev.filter((c) => c.id !== conversation_id);
              return [updated, ...filtered]; // Move to top
            } else {
              // New conversation
              const newConv: Conversation = {
                id: conversation_id,
                participants,
                started_at: message.timestamp,
                ended_at: null,
                last_message_at: message.timestamp,
                message_count: 1,
                messages: [message],
              };
              return [newConv, ...prev];
            }
          });
          
          // Set latest event for toast notification.
          // Each WS message creates a new object reference, so React
          // will always detect the change and re-trigger the toast effect.
          setLatestEvent(msgEvent);
        }
        
        if (event.type === "conversation_ended") {
          const endEvent = event as ConversationWSEndedEvent;
          const { conversation_id, ended_at, ended_reason, participants } = endEvent.data;
          
          setConversations((prev) =>
            prev.map((c) =>
              c.id === conversation_id
                ? { ...c, ended_at, ended_reason: ended_reason || undefined }
                : c
            )
          );

          // Dispatch custom event so other components (like AgentInfoWindow) can react
          window.dispatchEvent(
            new CustomEvent("conversation_ended", {
              detail: { conversation_id, ended_at, ended_reason, participants },
            })
          );
        }
        
        // Handle relationship_updated event
        if (event.type === "relationship_updated") {
          const relEvent = event as ConversationWSRelationshipUpdatedEvent;
          const { conversation_id, updates, participants } = relEvent.data;
          
          // Update the conversation with relationship update info
          setConversations((prev) =>
            prev.map((c) =>
              c.id === conversation_id
                ? { ...c, relationship_updated: updates }
                : c
            )
          );
          
          // Set latest relationship event for toast notification.
          setLatestRelationshipEvent(relEvent);
          
          // Dispatch custom event for other components
          window.dispatchEvent(
            new CustomEvent("relationship_updated", {
              detail: { conversation_id, updates, participants },
            })
          );
        }

      } catch (err) {
        console.error("[useConversations] Failed to parse WebSocket message:", err);
      }
    };

    const connect = () => {
      if (disposed) return;
      
      const wsUrl = resolveWsUrl();
      const socket = new WebSocket(wsUrl);
      wsRef.current = socket;
      
      socket.onopen = () => {
        if (disposed) return;
        setIsConnected(true);
        setError(null);
        
        // Start ping interval to keep connection alive
        pingIntervalRef.current = window.setInterval(() => {
          if (socket.readyState === WebSocket.OPEN) {
            socket.send(JSON.stringify({ type: "ping" }));
          }
        }, 25000);
      };
      
      socket.onmessage = handleMessage;
      
      socket.onerror = () => {
        if (disposed) return;
        setError("WebSocket connection error");
      };
      
      socket.onclose = () => {
        if (disposed) return;
        setIsConnected(false);
        
        if (pingIntervalRef.current !== null) {
          clearInterval(pingIntervalRef.current);
          pingIntervalRef.current = null;
        }
        
        // Attempt to reconnect
        reconnectTimerRef.current = window.setTimeout(connect, 3000);
      };
    };

    connect();

    return () => {
      disposed = true;
      
      if (reconnectTimerRef.current !== null) {
        clearTimeout(reconnectTimerRef.current);
        reconnectTimerRef.current = null;
      }
      
      if (pingIntervalRef.current !== null) {
        clearInterval(pingIntervalRef.current);
        pingIntervalRef.current = null;
      }
      
      if (wsRef.current && wsRef.current.readyState < WebSocket.CLOSING) {
        wsRef.current.close();
      }
      wsRef.current = null;
    };
  }, [apiBase, agentNameFilter, enableWebSocket, fetchConversations]);

  // Initial fetch and polling
  useEffect(() => {
    fetchConversations();
    
    const timer = setInterval(fetchConversations, pollIntervalMs);
    return () => clearInterval(timer);
  }, [fetchConversations, pollIntervalMs]);

  // Apply filters to conversations
  const filteredConversations = conversations.filter((conv) => {
    // Status filter
    if (filters.statusFilter === "active" && conv.ended_at !== null) return false;
    if (filters.statusFilter === "ended" && conv.ended_at === null) return false;
    
    // Participant filter
    if (filters.participantFilter) {
      const matches = conv.participants.some(
        (p) => p.toLowerCase().includes(filters.participantFilter!.toLowerCase())
      );
      if (!matches) return false;
    }
    
    // Time range filters
    if (filters.timeRangeStart) {
      const startTime = new Date(filters.timeRangeStart).getTime();
      const convTime = new Date(conv.started_at).getTime();
      if (convTime < startTime) return false;
    }
    
    if (filters.timeRangeEnd) {
      const endTime = new Date(filters.timeRangeEnd).getTime();
      const convTime = new Date(conv.last_message_at || conv.started_at).getTime();
      if (convTime > endTime) return false;
    }
    
    return true;
  });

  return {
    conversations: filteredConversations,
    allConversations: conversations, // Raw conversations before filtering
    isLoading,
    isConnected,
    error,
    latestEvent,
    latestRelationshipEvent,
    filters,
    setFilters,
    refetch: fetchConversations,
  };
};
