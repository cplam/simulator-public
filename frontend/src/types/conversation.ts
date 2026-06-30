/**
 * Types for agent conversation system
 */

export interface ConversationMessage {
  sender: string;
  recipient: string;
  /** Who this message is addressed to. */
  addressed_to?: string | null;
  content: string;
  timestamp: string;
  conversation_id: number;
}

export interface RelationshipUpdateInfo {
  updated: boolean;
  is_new?: boolean;
  target: string;
  old_score?: number | null;
  new_score?: number | null;
}

export interface Conversation {
  id: number;
  /** Full list of all participants who ever joined (never modified). */
  participants: string[];
  started_at: string;
  ended_at: string | null;
  last_message_at: string;
  message_count: number;
  messages: ConversationMessage[];
  ended_reason?: string;
  relationship_updated?: Record<string, RelationshipUpdateInfo>;
}

export interface ConversationsAPIResponse {
  data: {
    count: number;
    conversations: Conversation[];
  };
  timestamp: string;
  http_status: number;
}

export type ConversationWSEventType =
  | "connected"
  | "new_message"
  | "conversation_ended"
  | "relationship_updated"
  | "snapshot_loaded"
  | "pong";

export interface ConversationWSNewMessageEvent {
  type: "new_message";
  data: {
    conversation_id: number;
    participants: string[];
    message: ConversationMessage;
  };
}

export interface ConversationWSEndedEvent {
  type: "conversation_ended";
  data: {
    conversation_id: number;
    participants: string[];
    ended_at: string;
    ended_reason: string | null;
  };
}

export interface ConversationWSRelationshipUpdatedEvent {
  type: "relationship_updated";
  data: {
    conversation_id: number | null;
    participants: string[];
    updates: Record<string, RelationshipUpdateInfo>;
    source?: "conversation" | "joint_activity";  // Source of the relationship update
    activity?: string;  // Activity name (for joint_activity)
    location?: string;  // Location name (for joint_activity)
  };
}

export interface ConversationWSConnectedEvent {
  type: "connected";
  message: string;
}

export interface ConversationWSPongEvent {
  type: "pong";
}

export interface ConversationWSSnapshotLoadedEvent {
  type: "snapshot_loaded";
  data: {
    name?: string;
    sim_time?: string | null;
  };
}

export type ConversationWSEvent =
  | ConversationWSNewMessageEvent
  | ConversationWSEndedEvent
  | ConversationWSRelationshipUpdatedEvent
  | ConversationWSConnectedEvent
  | ConversationWSSnapshotLoadedEvent
  | ConversationWSPongEvent;

export interface ConversationFilters {
  participantFilter?: string; // Filter by specific agent name
  statusFilter?: "all" | "active" | "ended";
  timeRangeStart?: string; // ISO date string
  timeRangeEnd?: string; // ISO date string
}
