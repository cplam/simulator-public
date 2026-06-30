"""ConversationStore – atomic conversation CRUD with thread-safe deduplication."""
from __future__ import annotations

import threading
from datetime import datetime, timezone
from difflib import SequenceMatcher
from typing import Any, Dict, FrozenSet, Iterable, List, Optional

from ..ws import broadcast_conversation_event
from ..SimulationLogger import get_logger, ConversationLogger, AgentTrajectoryLogger
from ..Utils import TimeUtils
from ..agent._constants import (
    CONV_RESUME_WINDOW_MINUTES,
    CONV_RESUME_MIN_MESSAGES,
)


class ConversationStore:
    """Owns all conversation data and enforces single-writer semantics via ``_lock``.

    Every mutating method acquires ``_lock`` internally; callers need not lock.
    """

    def __init__(self, manager: Any) -> None:
        self._manager = manager          # back-reference to AgentManager
        self._lock = threading.RLock()  # lock for all conversation state mutations

        self._conversation_counter: int = 0 # auto-incrementing conversation ID counter
        self._conversations_by_id: Dict[int, Dict[str, Any]] = {}

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _key(self, *names: str) -> FrozenSet[str]:
        return frozenset(str(n) for n in names)


    # ------------------------------------------------------------------
    # Core CRUD
    # ------------------------------------------------------------------

    def create_conversation_session(self, participants: List[str]) -> int | bool:
        # Lock to prevent creating multiple conversations with the same participants at the same time
        with self._lock:
            if self.get_conversation_id_by_participants(participants):
                return False
            self._conversation_counter += 1
            cid = self._conversation_counter
            participant_list = list(participants)
            conv = {
                # Participants will be added later in add_participant to ensure proper conversation state management in agents
                "participants": [],
                "active_participants": [],
                "started_at": self._manager.sandbox.get_datetime(),
                "ended_at": None,
                "messages": [],
                "message_queue": [],
                "last_speaker": [],
                "turn": 0
            }
            # print(f"[Conv Store] Created conversation {cid} with participants: {participant_list}")
            self._conversations_by_id[cid] = conv
            # --- Conversation state management for agents ---
            for p in participants:
                self.add_participant(cid, p) # Add participant to conversation state (even if they are the first one, for consistent processing in message queue)
                
            # --- Conversation log ---
            try:
                ConversationLogger.log_start(
                    conv_id=cid,
                    participants=list(participants),
                    started_at=conv["started_at"],
                )
            except Exception:
                pass

            for participant in participant_list:
                try:
                    AgentTrajectoryLogger.log_event(
                        agent_name=participant,
                        timestamp=conv["started_at"],
                        event_type="conversation_started",
                        details={
                            "conversation_id": cid,
                            "participants": participant_list,
                        },
                    )
                except Exception:
                    pass
            return cid
    
    def add_participant(self, conversation_id: int, agent_name: str) -> bool:
        """Add a participant to an active conversation (returns False if conv ended or agent already a participant). Start agent's conversation state"""
        conv = self.get_conversation_by_id(conversation_id)
        if not conv or conv.get("ended_at"):
            return False
        if agent_name in conv.get("participants", []):
            return False
        
        # Add participant to conversation metadata
        conv["participants"].append(agent_name)
        conv["active_participants"].append(agent_name)

        # --- Conversation state management for the new participant ---
        agent = self._manager.get_agent_by_name(agent_name)
        if not agent.is_having_conversation():
            agent._start_conversation(conversation_id)

        self.submit_message_to_queue(conversation_id, turn=9999, message={
            "sender": agent_name,
            "content": f"[{agent_name} have joined the conversation]"
        })
        # print(f"[Conv Store] Added participant {agent_name} to conversation {conversation_id}")

        # --- Conversation state management for the new participant ---
        agent = self._manager.get_agent_by_name(agent_name)
        if agent:
            agent._start_conversation(conversation_id)

        # --- Conversation log (join event) ---
        try:
            ConversationLogger.log_participant_joined(
                conv_id=conversation_id,
                new_participant=agent_name,
                active_participants=list(conv["participants"]),
                timestamp=self._manager.sandbox.get_datetime(),
            )
        except Exception:
            pass

        try:
            AgentTrajectoryLogger.log_event(
                agent_name=agent_name,
                timestamp=self._manager.sandbox.get_datetime(),
                event_type="conversation_joined",
                details={
                    "conversation_id": conversation_id,
                    "participants": list(conv.get("participants", [])),
                },
            )
        except Exception:
            pass
        return True

    def request_leave_conversation(self, conversation_id: int, agent_name: str, reason: str) -> bool:
        """Handle an agent's request to leave a conversation (returns False if agent not in conv or conv already ended)."""

        conv = self.get_conversation_by_id(conversation_id)
        if not conv or conv.get("ended_at"):
            return False
        if not agent_name in conv.get("participants", []):
            raise ValueError(f"You are not a participant of any conversation.")
        if not agent_name in conv.get("active_participants", []):
            return False
        
        # Remove agent from active participants
        if agent_name in conv.get("active_participants", []):
            with self._lock:
                conv["active_participants"].remove(agent_name)
                self.submit_message_to_queue(conversation_id, turn=9999, message={
                    "sender": agent_name,
                    "content": f"({agent_name} has left the conversation): {reason}"
                })

            try:
                now = self._manager.sandbox.get_datetime()
                ConversationLogger.log_participant_left(
                    conv_id=conversation_id,
                    agent_name=agent_name,
                    remaining=list(conv.get("active_participants", [])),
                    timestamp=now,
                )
                AgentTrajectoryLogger.log_event(
                    agent_name=agent_name,
                    timestamp=now,
                    event_type="conversation_left",
                    details={
                        "conversation_id": conversation_id,
                        "reason": reason,
                        "remaining": list(conv.get("active_participants", [])),
                    },
                )
            except Exception:
                pass

            # --- Conversation log (leave event) ---
        if len(conv.get("active_participants", [])) <= 1:
            self.kill_conversation(conversation_id, reason=f"2nd last participant ({agent_name}) left")

        return True

    def kill_conversation(
        self, conversation_id: int, reason: Optional[str] = None
    ) -> None:
        
        conv = self.get_conversation_by_id(conversation_id)
        if not conv or conv.get("ended_at"):
            return
        
        ended_at = self._manager.sandbox.get_datetime()
        with self._lock:
            conv["ended_at"] = ended_at
            if reason:
                conv["ended_reason"] = reason
        

        # ── Purge ALL remaining participants' buffers ──
        active_participants = conv.get("active_participants") or []
        for p in active_participants:
            agent = self._manager.get_agent_by_name(p)
            if agent:
                agent.clear_conversation_events()
                agent.end_conversation(conversation_id=conversation_id, reason=reason or "ended")

        # --- Conversation log ---
        try:
            ConversationLogger.log_end(
                conv_id=conversation_id,
                all_participants=list(active_participants),
                ended_at=ended_at,
                reason=reason,
                message_count=len(conv.get("messages", [])),
            )
        except Exception:
            pass

        for participant in active_participants:
            try:
                AgentTrajectoryLogger.log_event(
                    agent_name=participant,
                    timestamp=ended_at,
                    event_type="conversation_ended",
                    details={
                        "conversation_id": conversation_id,
                        "reason": reason,
                        "message_count": len(conv.get("messages", [])),
                    },
                )
            except Exception:
                pass

        try:
            broadcast_conversation_event("conversation_ended", {
                "conversation_id": conversation_id,
                "participants": list(active_participants),
                "ended_at": ended_at,
                "ended_reason": reason,
            })
        except Exception:
            pass

        conv.get("active_participants", []).clear()

        print(f"[Conv Store] Ended conversation {conversation_id} with participants: {active_participants}. Reason: {reason}")


    # ------------------------------------------------------------------
    # Message Queueing (for time-tick event dispatch)
    # ------------------------------------------------------------------
    def submit_message_to_queue(self, conversation_id: int, turn, message: Dict[str, Any], priority: int = 0) -> None:
        """
        Submit a message to the conversation's message queue, to be processed on next time tick.
        Messages will be sorted by priority (higher first) and then by arrival time. System messages (content starts with "[") will be processed before normal messages regardless of the priority number.
        """
        conversation = self.get_conversation_by_id(conversation_id)
        message["conversation_id"] = conversation_id
        message["timestamp"] = self._manager.sandbox.get_datetime()
        message["priority"] = priority
        with self._lock:
            # Critical session to prevent appending outdated messages
            if conversation.get("ended_at"):
                # print(f"[Conv Store] Discarded a message for ended conversation {conversation_id}: {message}")
                return
            if turn < conversation.get("turn", len(conversation.get("messages"))):
                # print(f"[Conv Store] Discarded an outdated message for conversation {conversation_id} (turn {turn} < current {len(conversation.get('messages'))}): {message}")
                return
            # Discard message if it is not for this turn
            conversation.get("message_queue").append(message)
        # print(f"[Conv Store] [{message.get('sender')}] Queued a message to conversation {conversation_id} ({', '.join(message.get('recipients', []))})")

    def process_message_queue(self, conversation_id: int) -> None:
        """
        Process one message from the queue for a single conversation (called on each time tick).
        """
        # Check if message have arrived the message queue
        selected_message = self.dequeue_message_reset_queue(conversation_id)
        if not selected_message: return

        conversation = self.get_conversation_by_id(conversation_id)
        if not conversation: return

        if conversation.get("messages") and selected_message.get("content") == conversation.get("messages")[-1].get("content"):
            # LLM may repeat messages said by others. If so, kill the conversation to prevent infinite loop.
            self.kill_conversation(conversation_id, reason="repeated message detected")

        # Query sender agent for memory logging
        # print(f"Selected {selected_message.get('sender')} message: {selected_message.get('content')}")
        sender = self._manager.get_agent_by_name(selected_message.get('sender'))

        # Prepare recipient info for message forwarding
        recipients: List[Any] = []
        for recipient_name in conversation.get("active_participants", []):
            # Don't forward the message to the sender agent
            if recipient_name == selected_message.get("sender"):
                continue

            # Look up recipient agent and build recipient signature for logging
            recipient = self._manager.get_agent_by_name(recipient_name)
            if recipient:
                recipients.append(recipient)
        recipient_signature: str = ", ".join(r.name for r in recipients) if recipients else "no one"
        
        # Store memory for the sender agent
        sender.create_memory_from_event(
            f"You said to {recipient_signature}: {selected_message.get('content')}",
            involved_agents=[r.name for r in recipients]
        )

        # Append attribute "recipients" to the message for later forwarding
        selected_message["recipients"] = [r.name for r in recipients]
        selected_message["timestamp"] = self._manager.sandbox.get_datetime()

        # Store the message in conversation history
        conversation.get("messages").append(selected_message)

        # Update conversation turn
        with self._lock:
            conversation["turn"] = len(conversation.get("messages"))

        selected_message["turn"] = conversation["turn"]

        try:
            ConversationLogger.log_message(
                conv_id=conversation_id,
                sender=selected_message.get("sender", "unknown"),
                recipient=recipient_signature,
                message=selected_message.get("content", ""),
                timestamp=selected_message.get("timestamp", ""),
            )
        except Exception:
            pass

        involved = [selected_message.get("sender")] + [r.name for r in recipients]
        for participant in [p for p in involved if p]:
            try:
                AgentTrajectoryLogger.log_event(
                    agent_name=participant,
                    timestamp=selected_message.get("timestamp", ""),
                    event_type="conversation_message",
                    details={
                        "conversation_id": conversation_id,
                        "turn": selected_message.get("turn"),
                        "sender": selected_message.get("sender"),
                        "recipients": [r.name for r in recipients],
                        "content": selected_message.get("content", ""),
                    },
                )
            except Exception:
                pass

        # Forward message to recipient agents
        broadcast_conversation_event("new_message", {
            "conversation_id": conversation_id,
            "participants": conversation.get("active_participants", []),
            "message": selected_message
        })

        if conversation.get("message_queue"):
            print(f"[Conv Store] {len(conversation.get('message_queue'))} messages still in queue for conversation {conversation_id} after processing one message.")
            conversation["last_speaker"].append(selected_message.get("sender"))
            return
        
        ### Maintain speaker queue for each conversation
            # Add speaker to the queue
        queue = conversation.get("last_speaker")
        queue.append(selected_message.get("sender")) if not selected_message.get("sender") in queue else None
            # Only allow mentioned ones to answer
        name_mentioned = []
        for name in queue:
            # If the name is mentioned, let them answer next round
            if selected_message.get("content").lower().find(name.lower()) != -1 and selected_message.get("sender") != name:
                queue.remove(name)
                if name not in conversation.get("active_participants", []):
                    continue
                # print(f"[Conv Store] Detected name mention in message content, let {name} answer next round.")
                name_mentioned.append(name)
                break
            # If no name is mentioned, just dequeue the first one (the longest not answered one)
        if not (name_mentioned or len(queue) == 0) and len(conversation.get("active_participants", [])) <= len(queue):
            queue.pop(0)
        elif name_mentioned:
            for r in conversation.get("active_participants", []):
                if not r in name_mentioned and r != selected_message.get("sender") and not r in queue:
                    queue.append(r)
        print(f"[Conv Store] last_speaker queue for conversation {conversation_id}: {list(queue)}")
        
        # Send message to recipients not in the queue
        for recipient in recipients:
            if recipient.name in conversation.get("last_speaker", []):
                # print(f"[Conv Store] Skipped sending message to {recipient.name}.")
                continue
            print(f"[Conv Store] Forwarded a message to {recipient.name}")
            recipient.queue_event(selected_message)
        
        # print(f"[Conv Store] Broadcasted a message from {selected_message.get('sender')} to {recipient_signature} in conversation {conversation_id}: {selected_message.get('content')}")

    def dequeue_message_reset_queue(self, conversation_id: int) -> Dict[str, Any]:
        
        conversation = self.get_conversation_by_id(conversation_id)
        if not conversation: raise ValueError(f"[File _conversation_store.py] Conversation {conversation_id} not found.")

        messages = conversation.get("message_queue")
        
        # Sort messages according to priority (if message starts with "[", put it first)
        def message_score(m: Dict[str, Any]) -> Any:
            """
                1. Sort system messages (content starts with "[") before normal messages regardless of the priority number.
                2. Then sort by priority (higher first)
            """
            priority_score = m.get("priority", 0)
            system_message_score = 0 if m.get("content", "").startswith("[") else 1
            return (-priority_score, system_message_score)

        messages.sort(key=message_score)
        message = {}

        with self._lock:
            # Critical section to prevent false turn counting
            while messages:
                message = messages.pop(0)
                print("Processing message from queue sent by {}".format(message.get("sender")))
                # System messages start with "[" and should be saved to conversation history (not forwarded to agents directly)
                if message.get("content", "").startswith("["):
                    # Never send system message directly to agents, but save it to conversation history
                    self._conversations_by_id[conversation_id]["messages"].append(message)
                    # print(f"[Conv Store] Processed a system message for conversation {conversation_id}: {message.get('content')}")
                else:
                    # print(f"[Conv Store] Discarded {len(messages)} messages in queue for conversation {conversation_id}")
                    conversation["message_queue"] = []
                    return message
            
        return {}
    
    def process_time_tick(self) -> None:
        items = self._conversations_by_id.items()

        for conv_id, conv in items:
            self.process_message_queue(conv_id)

        self.check_conversation_deadlock()

    # ------------------------------------------------------------------
    # Queries
    # ------------------------------------------------------------------

    def get_conversation_id_by_participants(self, participants_name: List[str]) -> Optional[int]:
        """Fuzzy lookup for an active conversation by participant names (returns the most recent if multiple)."""
        names = set(participants_name)
        items = self._conversations_by_id.items()
        for cid, conv in items:
            if conv.get("ended_at"):
                continue
            conv_participants = set(conv.get("active_participants", []))
            for name in names:
                if name in conv_participants:
                    return cid
        return None

    def get_conversation_by_id(self, conversation_id: int) -> Optional[Dict[str, Any]]:
        return self._conversations_by_id.get(conversation_id, None)

    def get_conversation_participants_by_id(self, conversation_id: int) -> List[str]:
        """Return the list of participants in a conversation."""
        conversation = self.get_conversation_by_id(conversation_id)
        if not conversation:
            raise ValueError(f"Conversation not found for id: {conversation_id}")
        participants = conversation.get("active_participants", [])
        return participants

    def get_conversation_history_for_agent(self, conversation_id: int, agent_name: str) -> List[Dict]:
        """Return the conversation history visible to a specific agent in OpenAi Chat Format (only messages sent after the agent joined)."""
        conversation = self.get_conversation_by_id(conversation_id)
        if not conversation:
            raise ValueError(f"Conversation not found for id: {conversation_id}")
        
        # Get only the subset of messages that were sent after the agent joined the conversation
        messages = conversation.get("messages", [])
        join_time = None
        for msg in messages:
            if msg.get("sender") == agent_name and msg.get("content", "").startswith(f"[{agent_name} have joined the conversation]"):
                join_time = TimeUtils.strptime(msg.get("timestamp"))
                break
        if not join_time:
            raise ValueError(f"Agent {agent_name} have no join time found: {messages}.")
            return []
        visible_messages = [m for m in messages if TimeUtils.strptime(m.get("timestamp")) >= join_time]

        # Format the messages to OpenAi Chat History Format
        formatted_messages = []
        for msg in visible_messages:
            sender = msg.get('sender')
            role = "assistant" if sender == agent_name else "user"
            content = msg.get('content')
            formatted_messages.append({
                "role": role,
                "name": sender,
                "content": f"{content}"
            })

        # Show formatted messages for debugging
        # for m in formatted_messages:
        #     print(m)

        return formatted_messages
    
    def list_conversations(self, participants: Optional[Iterable[str]] = None) -> List[Dict[str, Any]]:
        """Return conversation snapshots, optionally filtered by participant names for API endpoint.

        - If ``participants`` is provided, return conversations whose ``participants``
          contain all requested names.
        - Returned dicts are snapshots (lists/dicts copied) to prevent accidental
          mutation of internal store state.
        """
        participant_filter = set(participants) if participants else None

        with self._lock:
            items_raw = self._conversations_by_id.items()
            items = sorted(items_raw, key=lambda kv: kv[0])
            result: List[Dict[str, Any]] = []

            for conversation_id, conv in items:
                conv_participants = list(conv.get("participants", []))
                if participant_filter and not participant_filter.issubset(set(conv_participants)):
                    continue

                messages = list(conv.get("messages", []))
                active_participants = list(conv.get("active_participants", []))
                if not messages:
                    last_message_at = self._manager.sandbox.get_datetime()
                else:
                    last_message_at = messages[-1].get("timestamp")

                snapshot: Dict[str, Any] = {
                    "id": conversation_id,
                    "participants": conv_participants,
                    "active_participants": active_participants,
                    "started_at": conv.get("started_at"),
                    "ended_at": conv.get("ended_at"),
                    "ended_reason": conv.get("ended_reason"),
                    "last_message_at": last_message_at,
                    "message_count": len(messages),
                    "messages": messages,
                }

                result.append(snapshot)

            return result

    def reset(self, agents: List) -> None:
        """Clear all conversation state (used in tests / manager.reset_conversations)."""
        with self._lock:
            self._conversation_counter = 0
            self._conversations_by_id.clear()

    def replace_with_snapshot(
        self,
        conversations: List[Dict[str, Any]],
        *,
        default_started_at: str,
    ) -> None:
        """Replace entire conversation store with snapshot records.

        This is used by save/load restore and intentionally discards all runtime
        queues from the previous simulation state.
        """
        with self._lock:
            self._conversations_by_id.clear()
            max_id = 0

            for raw in conversations or []:
                if not isinstance(raw, dict):
                    continue

                raw_id = raw.get("id")
                try:
                    conversation_id = int(raw_id)
                except Exception:
                    continue

                participants_raw = raw.get("participants", [])
                participants = [
                    str(name)
                    for name in participants_raw
                    if isinstance(name, str) and str(name).strip()
                ]

                active_raw = raw.get("active_participants")
                if isinstance(active_raw, list):
                    active_participants = [
                        str(name)
                        for name in active_raw
                        if isinstance(name, str) and str(name).strip()
                    ]
                else:
                    # Ended conversations should not have active participants.
                    active_participants = [] if raw.get("ended_at") else list(participants)

                messages_raw = raw.get("messages", [])
                messages = [
                    dict(message)
                    for message in messages_raw
                    if isinstance(message, dict)
                ]

                try:
                    turn = int(raw.get("turn", len(messages)))
                except Exception:
                    turn = len(messages)

                record: Dict[str, Any] = {
                    "participants": participants,
                    "active_participants": active_participants,
                    "started_at": raw.get("started_at") or default_started_at,
                    "ended_at": raw.get("ended_at"),
                    "ended_reason": raw.get("ended_reason"),
                    "messages": messages,
                    "message_queue": [],
                    "turn": max(turn, len(messages)),
                }

                self._conversations_by_id[conversation_id] = record
                max_id = max(max_id, conversation_id)

            self._conversation_counter = max_id

    def check_conversation_deadlock(self) -> None:
        for conv_id, conv in self._conversations_by_id.items():
            last_message_time = conv.get("messages", [])[-1].get("timestamp") if conv.get("messages") else None
            if not last_message_time:
                continue
            last_message_time = TimeUtils.strptime(last_message_time)
            now = TimeUtils.strptime(self._manager.sandbox.get_datetime())
            minutes_since_last_message = (now - last_message_time).total_seconds() / 60
            if minutes_since_last_message >= CONV_RESUME_WINDOW_MINUTES:
                self.kill_conversation(conv_id, reason=f"deadlock detected: no messages for {minutes_since_last_message:.1f} minutes")