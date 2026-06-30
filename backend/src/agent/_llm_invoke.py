"""AgentLLMMixin – core invoke loop, profile serialization, and vision."""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from ..AgentTools import AgentTools
from ..Utils import TimeUtils
from ..SimulationLogger import get_logger, ConversationLogger
from ._constants import MODEL, RECENT_MEMORY_K, MIN_1ON1_EXCHANGES_BEFORE_LEAVE


class AgentLLMMixin:
    """Core LLM invocation logic, get_profile, and vision helpers."""

    _SIGHTING_METADATA_FIELDS = {
        "sighting_ref",
        "sighting_display_name",
        "sighting_is_unknown",
        "sighting_context",
    }

    # ------------------------------------------------------------------
    # Profile serialization (used by every LLM call)
    # ------------------------------------------------------------------

    def get_profile(self, get_memory: bool = False) -> Dict[str, Any]:
        """Build a JSON-safe profile dict for use in prompt templates."""
        def _sanitize_memory_event(ev: Dict[str, Any]) -> Dict[str, Any]:
            return {
                kk: vv
                for kk, vv in ev.items()
                if kk != '_embedding' and kk not in self._SIGHTING_METADATA_FIELDS
            }

        mem_safe: Dict[str, Any] = {"short_term_memory": [], "long_term_memory": []}
        for k in ("short_term_memory", "long_term_memory"):
            lst = (
                self.memory_stream.get(k, [])
                if isinstance(self.memory_stream, dict) else []
            )
            if isinstance(lst, list):
                mem_safe[k] = [
                    _sanitize_memory_event(ev)
                    for ev in lst if isinstance(ev, dict)
                ]

        if get_memory:
            recent_memories = [
                _sanitize_memory_event(ev)
                for ev in self.retrieve_recent(k=RECENT_MEMORY_K)
                if isinstance(ev, dict)
            ]
        else:
            recent_memories = []

        return {
            "user_id": self.user_id,
            "name": self.name,
            "age": self.age,
            "personality": self.personality if get_memory else ', '.join(self.personality),
            "identity": self.identity,
            "hobbies": self.hobbies,
            "habits": self.habits,
            "goals": self.goals,
            "todo": self.todo,
            "daily_plan": [],
            "weekly_plan": [],
            "display_state": self.get_display_state(),
            "activity_state": self.activity_state,
            "conversation_state": self.conversation_state,
            "movement_state": self.movement_state,
            "current_venue": self.current_venue,
            "current_position": self.current_position,
            "recent_memories": recent_memories,
            "relationships": self.relationships,
            "memory_stream": mem_safe,
            "logs": self.logs,
            "location": (
                f"{self.current_venue.get('area','wandering')} - "
                f"{self.current_venue.get('facility','unknown')}"
            ),
            "time": self.sandbox.get_llm_time(),
            "weather": self._get_weather_description(),
            "day_phase": self._get_day_phase(),
            "action_icon": self.action_icon,
            "current_activity": "",  # filled by invoke() when needed
        }

    # ------------------------------------------------------------------
    # Weather / Day-phase helpers for prompt context
    # ------------------------------------------------------------------

    def _get_weather_description(self) -> str:
        """Return a human-readable weather string for the system prompt."""
        try:
            details = self.sandbox.weather_model.get_details()
            weather = details.get('weather', 'unknown').replace('_', ' ')
            temp = details.get('temperature_c', '?')
            humidity = details.get('humidity', 0)
            hum_pct = round(humidity * 100) if isinstance(humidity, (int, float)) else '?'
            return f"{weather}, {temp}°C, humidity {hum_pct}%"
        except Exception:
            return "unknown"

    def _get_day_phase(self) -> str:
        """Return the current day-cycle phase label."""
        try:
            from datetime import timezone as _tz
            ct = self.sandbox.current_time
            if ct.tzinfo is None:
                ct = ct.replace(tzinfo=_tz.utc)
            info = self.sandbox.weather_model.get_day_cycle_info(ct)
            return info.get('phase', 'unknown')
        except Exception:
            return "unknown"

    # ------------------------------------------------------------------
    # Core LLM loop
    # ------------------------------------------------------------------

    def invoke(
        self,
        event: str,
        involved_agents: Optional[List[str]] = None,
        store_to_memory: bool = True,
        allow_chatting: bool = True
    ) -> Any:
        """Main LLM call - dispatches event, handles tool calls, updates state."""

        if store_to_memory:
            self.create_memory_from_event(event, involved_agents=involved_agents)

        attributes = self.get_profile(get_memory=False)

        system = type(self).prompts['system'].safe_substitute(**attributes)
        tools = AgentTools.memory_tools + AgentTools.cot_tools + AgentTools.action_tools + AgentTools.navigation_tools
        if allow_chatting:
            # print("Allow chatting is enabled in this invoke, adding conversation tools")
            tools += AgentTools.conversation_tools

        # Do the invokation with system prompting
        response = MODEL.system_prompting(user=event, system=system, caller=self.tools, tools=tools)

        return response
