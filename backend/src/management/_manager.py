"""AgentManager – composition-based orchestrator for all agent interactions.

All heavy logic lives in the specialist helpers wired up here:

    self.conv_store   – ConversationStore
    self.rel_updater  – RelationshipUpdater
    self.notifier     – NotificationService
    self.engine       – SimulationEngine
"""
from __future__ import annotations

import queue
import threading
from typing import Any, Dict, FrozenSet, Iterable, List, Optional, Set, Tuple

from ..Agent import Agent
from ..SimulationLogger import get_logger
from ..ws import broadcast_conversation_event
from ..agent._constants import NEWLY_SEEN_COOLDOWN_MINUTES
from ._conversation_store import ConversationStore
from ._notification_service import NotificationService
from ._relationship_updater import RelationshipUpdater
from ._simulation_engine import SimulationEngine


class AgentManager:
    """Top-level simulation coordinator.

    Instantiate with a list of agents and an optional sandbox:

        manager = AgentManager(agents, sandbox=sandbox)
        manager.start()
    """

    def __init__(self, agents: Iterable[Agent], sandbox: Any = None) -> None:
        self.agents: List[Agent] = list(agents)
        self.sandbox = sandbox
        self._lock = threading.RLock()

        # ── Specialist helpers (created in dependency order) ─────────────
        self.conv_store = ConversationStore(self)

        self.rel_updater = RelationshipUpdater(self)
        self.notifier = NotificationService(self)
        self.engine = SimulationEngine(self)

    # ------------------------------------------------------------------
    # Backward-compat properties (delegate to conv_store / engine)
    # ------------------------------------------------------------------

    @property
    def _conversations_by_id(self) -> Dict[int, Dict]:
        return self.conv_store._conversations_by_id

    @property
    def conversations(self) -> List[Dict[str, Any]]:
        """Backward-compatible snapshot of all conversations."""
        return self.conv_store.list_conversations()

    @property
    def notification_gap(self) -> int:
        return self.engine.notification_gap

    @notification_gap.setter
    def notification_gap(self, value: int) -> None:
        self.engine.notification_gap = value

    @property
    def _active_agent_threads(self) -> int:
        return self.engine.active_thread_count

    @property
    def _inflight_jobs(self) -> Set[Tuple[str, str]]:
        return self.engine.inflight_jobs

    # ------------------------------------------------------------------
    # Agent lookup
    # ------------------------------------------------------------------

    def get_agent_by_name(self, name: str) -> Optional[Agent]:
        name = name.strip().capitalize()
        for agent in self.agents:
            if agent.name == name:
                return agent
        return None
    
    def get_all_agent_names(self) -> List[str]:
        return [agent.name for agent in self.agents]

    # ------------------------------------------------------------------
    # Conversation – delegated to conv_store
    # ------------------------------------------------------------------

    def reset_conversations(self) -> None:
        """Clear all conversation state (mainly used in tests)."""
        with self._lock:
            self.conv_store.reset(self.agents)
            for agent in self.agents:
                agent.conversation_state = {
                    "active": False,
                    "type": None,
                    "conversation_id": None,
                    "participants": [],
                    "start_time": None,
                    "message_count": 0,
                }
                agent.clear_conversation_events()
                agent._just_spoke = {}
                agent._processed_messages = set()

    def end_conversation(
        self, conversation_id: int, reason: Optional[str] = None
    ) -> None:
        self.conv_store.end_conversation(conversation_id, reason=reason)

    def request_leave_conversation(self, conversation_id: int, agent_name: str, reason: str) -> bool:
        return self.conv_store.request_leave_conversation(conversation_id, agent_name, reason)
    
    def get_conversation_by_id(self, conversation_id: int) -> Optional[Dict]:
        return self.conv_store.get_conversation_by_id(conversation_id)
    
    def get_conversation_participants_by_id(self, conversation_id: int) -> List[str]:
        return self.conv_store.get_conversation_participants_by_id(conversation_id)
    
    def get_conversation_history_for_agent(self, conversation_id: int, agent_name: str) -> List[Dict]:
        return self.conv_store.get_conversation_history_for_agent(conversation_id, agent_name)

    def list_conversations(
        self, participants: Optional[Iterable[str]] = None
    ) -> List[Dict]:
        return self.conv_store.list_conversations(participants)

    # ------------------------------------------------------------------
    # Message delivery
    # ------------------------------------------------------------------

    def _ensure_new_conversation_cooldown(
        self,
        sender_name: str,
        recipient_names: List[str],
    ) -> None:
        sender_agent = self.get_agent_by_name(sender_name)
        if sender_agent is None:
            return

        blocked_recipients: List[str] = []
        max_remaining_minutes = 0

        for recipient in recipient_names:
            recipient_agent = self.get_agent_by_name(recipient)
            if recipient_agent is None or recipient_agent.name == sender_name:
                continue

            sender_check = getattr(sender_agent, "is_newly_seen_cooldown_finished", None)
            recipient_check = getattr(recipient_agent, "is_newly_seen_cooldown_finished", None)
            sender_remaining = getattr(sender_agent, "newly_seen_cooldown_remaining_minutes", None)
            recipient_remaining = getattr(recipient_agent, "newly_seen_cooldown_remaining_minutes", None)

            sender_finished = sender_check(recipient_agent.name) if callable(sender_check) else True
            recipient_finished = recipient_check(sender_name) if callable(recipient_check) else True

            if sender_finished and recipient_finished:
                continue

            blocked_recipients.append(recipient_agent.name)

            sender_remaining_minutes = (
                sender_remaining(recipient_agent.name) if callable(sender_remaining) else 0
            )
            recipient_remaining_minutes = (
                recipient_remaining(sender_name) if callable(recipient_remaining) else 0
            )
            max_remaining_minutes = max(
                max_remaining_minutes,
                sender_remaining_minutes,
                recipient_remaining_minutes,
            )

        if blocked_recipients:
            remaining_hint = max_remaining_minutes or NEWLY_SEEN_COOLDOWN_MINUTES
            error_message = (
                "Cannot start a new conversation with "
                f"{', '.join(blocked_recipients)} until newly-seen cooldown finishes "
                f"(about {remaining_hint} more in-game minute(s))."
            )
            get_logger().warning(
                f"[CONVERSATION_COOLDOWN_BLOCK] sender={sender_name}, "
                f"recipients={blocked_recipients}, remaining≈{remaining_hint}min"
            )
            raise ValueError(error_message)

    def send_message(
        self,
        sender_name: str,
        recipient_name: List[str],
        content: str,
        turn: int
    ) -> "int | str":
        # Step 1: Check if all recipient names are valid
        for recipient in recipient_name:
            if recipient.lower().startswith("stranger"):
                # Allow messages to "Stranger <Char>" even if "Stranger <Char>" is not an agent name, as long as there is an agent with a relationship of type "stranger" that matches the description
                recipient_name = [n for n in self.get_all_agent_names() if n.lower()[0] == recipient.lower()[-1]]
                recipient_agent = self.get_agent_by_name(recipient_name[0]) if recipient_name else None
                if not recipient_agent:
                    # Try to get the current conversation participants of the sender
                    if id:=self.get_agent_by_name(sender_name).get_conversation_state()["conversation_id"]:
                        recipient_name = self.get_conversation_by_id(id)["active_participants"]
                        break
                    raise ValueError(f"Recipient {recipient} does not exist. Use 'Stranger <Char>' to refer to an agent who is a stranger.")
            else:
                recipient_agent = self.get_agent_by_name(recipient)
                if not recipient_agent:
                    if id:=self.get_agent_by_name(sender_name).get_conversation_state()["conversation_id"]:
                        recipient_name = self.get_conversation_by_id(id)["active_participants"]
                    else:
                        raise ValueError(f"Recipient {recipient} does not exist. Make sure you know the exact name of the agent you want to message (or call them 'Stranger <Char>' if they are a stranger).")
            
        if not sender_name or not self.get_agent_by_name(sender_name):
            raise NameError(f"Sender {sender_name} does not exist.")
            
        # Step 2: Get the conversation ID for the participants
        print(f"[Manager] {sender_name} is sending a message to {', '.join(recipient_name)}: {content}")
        with self._lock:
            conversation_id = self.conv_store.get_conversation_id_by_participants(recipient_name+[sender_name])

            priority = 0
            if conversation_id is not None:
                conv = self.conv_store.get_conversation_by_id(conversation_id)
                # Check if the sender is in the conversation. If the sender is new to the conversation, add it to the conversation
                if not sender_name in conv.get("participants", []):
                    # Case 2: Sender join an existing conversation
                    self.conv_store.add_participant(conversation_id, sender_name)
                    priority = 1
            else:
                # Case 3: Create new conversation session
                # Create a new conversation session between the 2 agents
                print(f"[Conv Store] {sender_name} is starting a new conversation with {', '.join(recipient_name)}")
                conversation_id = self.conv_store.create_conversation_session([sender_name] + recipient_name)

        # Step 3: Submit the message to the conversation thread
        # print(f"[Manager] [{sender_name}] Submitted a message to conversation {conversation_id} ({', '.join(recipient_name)})")
        self.conv_store.submit_message_to_queue(conversation_id, turn, {
            "sender": sender_name,
            "content": content,
            "recipients": recipient_name,
        }, priority=priority)


        return conversation_id

    def get_agents_in_same_venue(
        self, agent_name: str, venue: Dict[str, str]
    ) -> List[str]:
        return self.rel_updater.get_agents_in_same_venue(agent_name, venue)

    def update_relationships_after_joint_activity(
        self,
        agent_name: str,
        activity_name: str,
        venue: Dict[str, str],
        co_located_agents: List[str],
    ) -> None:
        self.rel_updater.update_after_joint_activity(
            agent_name, activity_name, venue, co_located_agents
        )

    # ------------------------------------------------------------------
    # Simple agent dispatchers
    # ------------------------------------------------------------------

    def request_chat(self, initiater: str, message: str, recipient: str) -> Optional[str]:
        recipient_agent = self.get_agent_by_name(recipient)
        if recipient_agent:
            recipient_agent.response_to_chat(initiater, message)
            return None
        return "Recipient agent not found."

    # ------------------------------------------------------------------
    # Simulation lifecycle – delegated to engine
    # ------------------------------------------------------------------

    def start(self) -> None:
        self.engine.start()

    def stop(self) -> None:
        self.engine.stop()

    def drain_time_notifications(self, timeout: Optional[float] = None) -> None:
        self.engine.drain_time_notifications(timeout=timeout)

    def perform_daily_consolidation(self, agent: Agent) -> None:
        self.engine._perform_daily_consolidation(agent)

    # ------------------------------------------------------------------
    # Notification – delegated to notifier
    # ------------------------------------------------------------------

    def get_recent_notifications(self) -> List[dict]:
        return self.notifier.get_recent()

    def register_notification_listener(self) -> queue.Queue:
        return self.notifier.register_listener()

    def unregister_notification_listener(self, listener: queue.Queue) -> None:
        self.notifier.unregister_listener(listener)

    # Private backward-compat shims used by tests
    def _record_notification(
        self,
        payload: dict,
        time_component: str,
        notified_agents: List[dict],
        failures: Optional[List[dict]] = None,
    ) -> None:
        self.notifier.record(payload, time_component, notified_agents, failures)

    @staticmethod
    def _extract_time_component(current_time: Optional[str]) -> Optional[str]:
        return NotificationService.extract_time_component(current_time)
