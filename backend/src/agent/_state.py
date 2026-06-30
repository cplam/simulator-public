"""AgentStateMixin – multi-layer state management (activity / interaction / movement)."""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from ..Utils import TimeUtils
from ..SimulationLogger import get_logger

from ._constants import (
    DEFAULT_CONVERSATION_STATE,
    DEFAULT_ACTIVITY_STATE,
    DEFAULT_MOVEMENT_STATE
)


class AgentStateMixin:
    """Manages the three-layer concurrent state system.

    Layer 1 – activity_state    : background activity (reading, cooking, …)
    Layer 2 – conversation_state : foreground conversation focus pointer
    Layer 3 – movement_state    : navigation to a target venue
    """

    # ------------------------------------------------------------------
    # State queries
    # ------------------------------------------------------------------

    def get_active_states(self) -> list[str]:
        """Get a list of all active states for this agent, e.g. ``['chatting', 'moving']``. If no active states, returns ``['idle']``."""
        states = []
        if self.is_having_conversation():
            states.append('chatting')
        if self.is_moving() and not self.get_movement_state().get('paused'):
            states.append('moving')
        if self.is_doing_activity():
            states.append('activity')
        if self.get_activity_state().get('waiting'):
            states.append('waiting')
        if not states:
            states.append('idle')
        return states

    def get_display_state(self) -> str:
        """Human/LLM-friendly state string showing concurrent states, e.g. ``'chatting with Bob, Alive while playing'``."""
        parts: List[str] = []

        if self.is_having_conversation():
            conversation_id = self.conversation_state.get('conversation_id')
            participants: List[str] = []
            if conversation_id is not None:
                try:
                    raw_participants = self.sandbox.agent_manager.get_conversation_participants_by_id(conversation_id)
                    participants = [p for p in raw_participants if p != self.name]
                except Exception:
                    participants = []
                    print(f"Error fetching participants for conversation {conversation_id}")
            parts.append(f'chatting with {", ".join(participants)}')

        if self.is_doing_activity():
            name = self.get_activity_state().get('activity_name', 'activity')
            parts.append(f'while {name}' if parts else name)
        elif self.is_moving() and not self.get_movement_state().get('paused'):
            parts.append('while walking' if parts else 'walking')

        return ' '.join(parts) if parts else 'idle'
    
    def is_idle(self) -> bool:
        states = self.get_active_states()
        return len(states) == 1 and states[0] == 'idle'

    def is_doing_activity(self) -> bool:
        return self.get_activity_state().get('active', False)

    def is_having_conversation(self) -> bool:
        return self.get_conversation_state().get('active', False)

    def is_moving(self) -> bool:
        return self.get_movement_state().get('active', False)
    
    def is_waiting(self) -> bool:
        return self.get_activity_state().get('waiting', False)

    def get_activity_state(self) -> Dict[str, Any]:
        if not self.activity_state:
            self.activity_state = DEFAULT_ACTIVITY_STATE
        start = self.activity_state.get('start_time')
        duration = self.activity_state.get('duration', 0)
        if start:
            try:
                t0 = TimeUtils.strptime(start)
                t1 = TimeUtils.strptime(self.sandbox.get_datetime())
                if t0 and t1:
                    elapsed = (t1 - t0).total_seconds() / 60.0
                    remaining = max(0, duration - elapsed)
                    progress = min(100, (elapsed / duration) * 100) if duration > 0 else 0
                    return {
                        'active': self.activity_state.get('active', False),
                        'activity_name': self.activity_state.get('activity_name', None),
                        'duration': duration,
                        'start_time': start,
                        'paused': self.activity_state.get('paused', False),
                        'waiting': self.activity_state.get('waiting', False),
                        'involved_agents': self.activity_state.get('involved_agents', []),
                        'elapsed_minutes': elapsed,

                        # Calculated fields:
                        'remaining_minutes': remaining,
                        'progress_percent': progress,
                    }
            except Exception:
                pass
        # Fallback: start_time missing or unparseable – return safe defaults
        return DEFAULT_ACTIVITY_STATE
    
    def get_conversation_state(self) -> Dict[str, Any]:
        if self.conversation_state: return self.conversation_state
        self .conversation_state = DEFAULT_CONVERSATION_STATE
        return DEFAULT_CONVERSATION_STATE
    
    def get_movement_state(self) -> Dict[str, Any]:
        if self.movement_state: return self.movement_state
        self.movement_state = DEFAULT_MOVEMENT_STATE
        return DEFAULT_MOVEMENT_STATE
    
    def reset_action_states(self) -> None:
        """Reset all action states (activity, conversation, movement) to inactive."""
        self.activity_state = DEFAULT_ACTIVITY_STATE.copy()
        self.conversation_state = DEFAULT_CONVERSATION_STATE.copy()
        self.movement_state = DEFAULT_MOVEMENT_STATE.copy()
    
    def _start_activity(self) -> None:
        self.activity_state['active'] = True
        activity_name = self.activity_state.get('activity_name', 'activity')
        duration = self.activity_state.get('duration', 0)
        self.create_memory_from_event(
            f"Started activity: {activity_name} at "
            f"{self.current_venue.get('facility','unknown')} in "
            f"{self.current_venue.get('area','unknown')} for {duration} minutes."
        )

    def _complete_activity(self) -> None:
        """Mark the current activity as complete, store memory, update relationships."""
        if not self.activity_state.get('active'):
            return
        activity_name = self.activity_state.get('activity_name', 'unknown')
        venue_str = (
            f"{self.current_venue.get('facility','unknown')} in "
            f"{self.current_venue.get('area','unknown')}"
        )
        self.create_memory_from_event(f"Completed activity: {activity_name} at {venue_str}.")
        get_logger().info(f"[{self.name}] Activity '{activity_name}' completed!")

        # if hasattr(self, 'sandbox') and hasattr(self.sandbox, 'agent_manager'):
        #     co_located = self.sandbox.agent_manager.get_agents_in_same_venue(
        #         self.name, self.current_venue
        #     )
        #     if co_located:
        #         self.sandbox.agent_manager.update_relationships_after_joint_activity(
        #             agent_name=self.name,
        #             activity_name=activity_name,
        #             venue=self.current_venue,
        #             co_located_agents=co_located,
        #         )

        self.activity_state = DEFAULT_ACTIVITY_STATE.copy()

    def _end_moving(self) -> None:
        self._target_position = None
        self._movement_path = []
        self._movement_path_index = 0
        self._movement_tick_counter = 0
        self.movement_state = DEFAULT_MOVEMENT_STATE

    def _start_conversation(self, conversation_id: int) -> None:
        self.conversation_state['active'] = True
        self.conversation_state['conversation_id'] = conversation_id

        # Clear movement state
        self.get_movement_state()['paused'] = True

    