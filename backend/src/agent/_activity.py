"""AgentActivityMixin – activity lifecycle, navigation, and tick handling."""
from __future__ import annotations

import time as _time
from typing import Any, List

from ._constants import (
    DEFAULT_ACTIVITY_STATE,
    RECENT_MEMORY_K
)

from ..Utils import TimeUtils
from ..SimulationLogger import get_logger

class AgentActivityMixin:
    """Handles do_activity."""

    # ------------------------------------------------------------------
    # Activity lifecycle
    # ------------------------------------------------------------------

    def do_activity(self, activity_name: str, duration: int, person_required: list) -> None:
        """Start an activity in the current venue.

        Activities run in the background and persist during conversations.
        """
        required_people = [p for p in (person_required or []) if isinstance(p, str) and p.strip()]
        if self.name in required_people:
            required_people.remove(self.name)
        active_partners: list[str] = []
        conversation_id = self.get_conversation_state().get("conversation_id")
        if self.is_having_conversation() and conversation_id is not None:
            try:
                active_partners = list(
                    self.sandbox.agent_manager.get_conversation_participants_by_id(conversation_id)
                )
            except Exception:
                active_partners = []

        known_people = set(getattr(self, "relationships", {}).keys()) | set(active_partners)
        unknown_people = [p for p in required_people if p not in known_people]
        if unknown_people:
            message = (
                f"Cannot wait for {', '.join(unknown_people)} because they are not in "
                f"{self.name}'s known relationships or active conversation."
            )
            get_logger().warning(f"[{self.name}] [DO_ACTIVITY_BLOCKED] {message}")
            return message

        get_logger().info(
            f"[{self.name}] Starting activity at {self.sandbox.get_time()}: {activity_name} "
            f"(duration: {duration} min) at "
            f"{self.current_venue.get('facility','unknown')} in "
            f"{self.current_venue.get('area','unknown')}"
        )
        if required_people:
            print(
                f"[{self.name}] Activity requires: {', '.join(required_people)}. "
                "Will wait until they are present."
            )

        self.activity_state = {
            'active': False,
            'activity_name': activity_name,
            'duration': duration,
            'start_time': self.sandbox.get_datetime(),
            'paused': False,
            'waiting': required_people is not None and len(required_people) > 0,
            'involved_agents': required_people,
            'elapsed_minutes': 0,
        }
        self._end_moving()
        if self.activity_state['waiting']:
            # Delay starting the activity until the required person shows up. Check every minute.
            get_logger().info(
                f"[{self.sandbox.get_time()}] [{self.name}] "
                f"Waiting for {', '.join(required_people)} to start {activity_name}."
            )
            self.create_memory_from_event(
                f"Waiting for {', '.join(required_people)} to start {activity_name}."
            )
        else:
            self._start_activity()

        if self._pending_relationships:
            for other in self._pending_relationships:
                self.update_relationship_for(other, source="conversation ended")
            self._pending_relationships = []

    def decide_activity(self, return_prompt: bool = False) -> Any:
        """Ask LLM which activity to do next and execute it via do_activity tool."""
        from ._constants import MODEL
        from ..AgentTools import AgentTools

        attributes = self.get_profile(get_memory=False)
        attributes['current_venue'] = (
            f"{self.current_venue.get('area','unknown')} - "
            f"{self.current_venue.get('facility','unknown')}"
        )
        attributes['recent_memories'] = self.memory_system.retrieve_recent(RECENT_MEMORY_K)
        user = type(self).prompts['decide_activity'].safe_substitute(**attributes)
        system = type(self).prompts['system'].safe_substitute(**attributes)
        tools = AgentTools.memory_tools + AgentTools.cot_tools + AgentTools.action_tools + AgentTools.navigation_tools
        response = MODEL.system_prompting(user=user, system=system, caller=self.tools, tools=tools)
        if return_prompt:
            return response, {"system": system, "user": user}
        return response


    

    

 
