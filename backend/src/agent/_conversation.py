"""AgentConversationMixin – LLM-driven conversation."""
from __future__ import annotations

from typing import Any, List, Optional
from threading import Thread

from ..AgentTools import AgentTools
from ..SimulationLogger import get_logger, ConversationLogger
from ._constants import (
    DEFAULT_CONVERSATION_STATE,
    MODEL,
)

class AgentConversationMixin:
    """Handles response_to_chat and decide_on_visual_event."""

    def speak_to_others(self, others: List[str], message: str) -> None:
        """Speak to another person nearby to start or continue a conversation."""
        manager = self.sandbox.agent_manager

        # Start or continue conversation with valid others
        get_logger().info(
            f"[{self.name}] Speaking to {', '.join(others)}: {message}"
        )
        
        turn = self.get_conversation_state().get("turn")
        if not turn or turn < 0: turn = 0

        manager.send_message(self.name, others, message, turn)

    def leave_conversation(self, reason: Optional[str] = None) -> None:
        """Stub called by AgentTools – actual cleanup is in AgentStateMixin.end_conversation."""
        conversation = self.sandbox.agent_manager.get_conversation_by_id(self.conversation_state.get('conversation_id'))
        if not conversation:
            raise ValueError(f"No conversation found for conversation_id {self.conversation_state.get('conversation_id')}")
        participants = ', '.join(conversation.get('active_participants'))
        get_logger().info(f"[{self.name}] Leaving conversation with {participants}. Reason: {reason}")

        conversation_id = self.get_conversation_state().get('conversation_id')
        if not conversation_id:
            return "Failed to leave conversation. You are not in any conversation."

        # Store the reason for leaving
        leave_reason = reason or f"{self.name} chose to leave."
        
        # Record reason as a system note in the conversation
        manager = self.sandbox.agent_manager
        if conversation:
            timestamp = self.sandbox.get_time() if self.sandbox else ""
            ConversationLogger.log_decision(
                conv_id=conversation_id,
                agent_name=self.name,
                decision_type="leave",
                reason=leave_reason,
                timestamp=timestamp,
            )

        # Inform other participants about the departure
        manager.request_leave_conversation(conversation_id, self.name, leave_reason)

        # Leave conversation (handles participant_left and state cleanup)
        self.end_conversation(reason="agent_chose_to_leave")

    def end_conversation(self, conversation_id: Optional[int] = None, reason: str = "ended") -> None:
        if conversation_id is None:
            conversation_id = self.conversation_state.get('conversation_id')

        recently_seen_participants: List[str] = []
        conversation = None
        if conversation_id is not None:
            try:
                conversation = self.sandbox.agent_manager.get_conversation_by_id(conversation_id)
                if isinstance(conversation, dict):
                    participants = conversation.get('active_participants') or conversation.get('participants') or []
                    recently_seen_participants = [
                        p for p in participants if isinstance(p, str) and p and p != self.name
                    ]
            except Exception:
                recently_seen_participants = []

        # if agent is moving, stop it moving
        # if self.is_moving():
        #     if self.get_movement_state().get('paused'):
        #         # Held previous movement state
        #         pass
        #     else:
        #         self._end_moving()  # also stop movement since conversation is interrupted
        if self.is_doing_activity():
            self._complete_activity()  # also stop any active activity since movement is interrupted

        # Purge messages from the conversation being left
        if conversation_id is not None:
            self.clear_conversation_events()

        if recently_seen_participants:
            self._mark_agents_seen(recently_seen_participants)

        self.conversation_state = DEFAULT_CONVERSATION_STATE.copy()

        # Update relationships with all participants
        if conversation and isinstance(conversation, dict):
            pending_relationships = conversation.get("participants", [])
            pending_relationships = [p for p in pending_relationships if p != self.name]
            for p in pending_relationships:
                if not p in self._pending_relationships:
                    self._pending_relationships.append(p)
        # If agent is idle, will tick new actions naturally
        # if not self.is_idle():
        #     # Ask agent to decide next action immediately for possible plan change
        #     attributes = self.get_profile(get_memory=False)
        #     attributes['extra_context'] = ""
        #     if self.get_movement_state().get('paused'):
        #         attributes['extra_context'] = "You are previously moving towards " + f"[{self.current_venue.get('area','unknown')}: " + f"{self.current_venue.get('facility','unknown')}] for {self.get_movement_state().get('objective','unknown')} before interrupted by a conversation."
        #     else:
        #         attributes['extra_context'] = "You are previously " + ("doing " + self.activity_state.get('activity_name') if self.is_doing_activity() else "at " + f"[{self.current_venue.get('area','unknown')}: " + f"{self.current_venue.get('facility','unknown')}]") + " before interrupted by a conversation."
        #     get_logger().info(
        #         f"[{attributes['time']}] [{self.name}] Deciding post-conversation action."
        #     )
        #     self.invoke(
        #         type(self).prompts['handle_job'].safe_substitute(**attributes),
        #         store_to_memory=False,
        #         allow_chatting=False
        #     )


    def decide_on_visual_event(self, agents: List[any]) -> None:
        """Ask LLM for a reaction to NEWLY SEEN agents."""
        if self.is_having_conversation():
            # If we're currently in a conversation, we are too focused to see other agents
            return
        if self.is_waiting():
            # If we're waiting for something, we are too focused to see other agents
            return

        moving = self.is_moving()
        for other_agent in agents:
            get_logger().debug(
                f"[{self.name}] Saw {other_agent.name} while {'moving' if moving else 'stationary'}."
            )

        # Build context once (same for all seen agents since it reflects THIS agent's state)
        if moving:
            context = f"While moving to {self.movement_state.get('target_venue')}, "
        else:
            venue = self.current_venue or {}
            area = venue.get('area', 'here')
            facility = venue.get('facility', '')
            activity = (
                self.activity_state.get('activity_name')
                if self.activity_state.get('active')
                else None
            )
            context = (
                f"While {activity} at {area} {facility}, "
                if activity
                else f"While at {area} {facility}, "
            )

        # Build relationship summary for all seen agents
        relationship_parts = []
        for a in agents:
            knowledge = self._retrieve_agent_knowledge(a, prefix="the")
            rel = self.get_relationship(a.name)
            if rel.get('relationship_type') != 'stranger':
                desc = self.get_relationship_description(a.name)
            else:
                desc = f'Stranger (referred as Stranger {a.name[0]})'
            relationship_parts.append(f"{knowledge}: {desc}")
        relationship_with_seen = '; '.join(relationship_parts)

        

        for a in agents:
            is_known = self.get_relationship(a.name).get("relationship_type") != "stranger"
            seen_description = None
            if not is_known:
                try:
                    seen_description = self._retrieve_agent_knowledge(a, prefix="a")
                except Exception:
                    seen_description = None
            try:
                self.create_sighting_memory(
                    a.name,
                    context=context,
                    is_known=is_known,
                    seen_description=seen_description,
                )
            except Exception:
                pass

        # print(f"[{self.name}] Deciding how to react to seeing {', '.join(a.name for a in agents)} with relationship summary: {relationship_with_seen}")

        prompt = type(self).prompts['see_agent'].safe_substitute(
            context=context,
            seen_agents=', '.join([self._retrieve_agent_knowledge(a) + ' ' + a.get_display_state() for a in agents]),
            relationship_with_seen_agents=relationship_with_seen,
        )

        get_logger().info(
            f"[{self.name}] {context} {self.name} saw {', '.join([a.name for a in agents])}. "
        )
        
        # print("Invoke conversation at decide_on_visual_event")
        self.invoke(prompt, store_to_memory=False)
        # except Exception as exc:  # noqa: BLE001
        #     get_logger().error(
        #         f"[{self.name}] decide_on_visual_event crashed: {exc}", exc_info=True
        #     )
    
    def _retrieve_agent_knowledge(self, agent: any, prefix: str = "a") -> str:
        """Helper to retrieve what the agent should know about another agent, including relationship and last known state."""
        
        def _agent_description(agent: any) -> str:
            age_lower_limit = agent.age // 5 * 5
            age_upper_limit = age_lower_limit + 5
            if agent.gender == 'male':
                if agent.age < 20:
                    return f"{prefix} boy of age {age_lower_limit}-{age_upper_limit}"
                elif agent.age < 30:
                    return f"{prefix} young man of age {age_lower_limit}-{age_upper_limit}"
                elif agent.age < 55:
                    return f"{prefix} man of age {age_lower_limit}-{age_upper_limit}"
                else:
                    return f"{prefix} old man of age {age_lower_limit}-{age_upper_limit}"
            elif agent.gender == 'female':
                if agent.age < 20:
                    return f"{prefix} girl of age {age_lower_limit}-{age_upper_limit}"
                elif agent.age < 30:
                    return f"{prefix} young woman of age {age_lower_limit}-{age_upper_limit}"
                elif agent.age < 55:
                    return f"{prefix} woman of age {age_lower_limit}-{age_upper_limit}"
                else:
                    return f"{prefix} old woman of age {age_lower_limit}-{age_upper_limit}"
            else:
                raise ValueError(f"Unknown gender: {agent.gender}")
            
        relationship = self.get_relationship(agent.name)
        if relationship.get("relationship_type") == "stranger":
            return _agent_description(agent)
        else:
            return agent.name
