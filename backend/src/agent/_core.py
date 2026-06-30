"""Agent – assembled from domain-specific mixins.

Mixin resolution order (MRO, left-to-right = highest priority):
  AgentDiaryMixin         (end-of-day diary generation)
  AgentLLMMixin         (core invoke loop, get_profile, vision)
  AgentPersistenceMixin (save_profile)
  AgentRelationshipMixin(relationships, daily_reflection, interview)
  AgentPlanningMixin    (todo list / restore_defaults)
  AgentMemoryMixin      (store / retrieve / score_event)
  AgentConversationMixin(respond_to_chat, decide_on_visual_event)
  AgentActivityMixin    (do_activity, move_to_area, handle_*_job)
  AgentStateMixin       (layered state machine, conversation tracking)
"""
from __future__ import annotations

from queue import Queue
import threading
from datetime import datetime
from typing import Any, Dict, List, Optional, TypedDict

from ._constants import (
    DEFAULT_ACTIVITY_STATE,
    DEFAULT_CONVERSATION_STATE,
    DEFAULT_MOVEMENT_STATE,
    MOVEMENT_COOLDOWN_TICKS,
    VISION_RADIUS,
    MemoryEvent,
    load_prompts,
    synchronized_method,   # re-exported for backward compat
)
from ._state import AgentStateMixin
from ._activity import AgentActivityMixin
from ._conversation import AgentConversationMixin
from ._memory import AgentMemoryMixin
from ._planning import AgentPlanningMixin
from ._relationships import AgentRelationshipMixin
from ._llm_invoke import AgentLLMMixin
from ._persistence import AgentPersistenceMixin
from ._movement import AgentMovementMixin
from ._ticking import AgentTickingMixin
from ._log_gen import AgentDiaryMixin

from ..AgentTools import AgentTools
from ..SimulationLogger import get_logger


class Agent(
    AgentDiaryMixin,
    AgentLLMMixin,
    AgentPersistenceMixin,
    AgentRelationshipMixin,
    AgentPlanningMixin,
    AgentMemoryMixin,
    AgentConversationMixin,
    AgentActivityMixin,
    AgentMovementMixin,
    AgentStateMixin,
    AgentTickingMixin
):
    """Full agent model.  Constructor accepts a JSON/dict object or explicit fields."""

    # Class-level prompt templates (shared across instances)
    prompts: Dict[str, Any] = load_prompts()

    def __init__(
        self,
        json_obj: Optional[Dict[str, Any]] = None,
        *,
        user_id: Optional[int] = None,
        name: Optional[str] = None,
        age: Optional[int] = None,
        memory_system: Any = None,
        sandbox: Any = None,
    ) -> None:
        data: Dict[str, Any] = json_obj or {}
        self.sandbox = sandbox
        self.tools = AgentTools(self)

        # ── Personal info ─────────────────────────────────────────────
        self.user_id: int = int(data.get("user_id", user_id if user_id is not None else 0))
        self.name: str = str(
            data.get("name", name if name is not None else f"Agent {self.user_id}")
        )
        self.age: int = int(data.get("age", age if age is not None else 0))
        self.gender: str = str(data.get("gender", "unknown"))

        personality = data.get("personality", data.get("Personality", []))
        self.personality: List[str] = (
            list(personality) if isinstance(personality, list) else []
        )
        self.identity: str = str(data.get("identity", ""))

        hobbies = data.get("hobbies", [])
        self.hobbies: List[str] = list(hobbies) if isinstance(hobbies, list) else []
        self.habits: List[str] = list(data.get("habits", []))

        goals = data.get("goals", data.get("Goals", []))
        self.goals: List[str] = list(goals) if isinstance(goals, list) else []

        self.action_icon: Optional[str] = data.get("action_icon")

        # ── Multi-layer state system ──────────────────────────────────
        # Layer 1: Activity (background)
        saved_activity = data.get("activity_state")
        if isinstance(saved_activity, dict) and saved_activity.get('active'):
            self.activity_state: Dict[str, Any] = saved_activity
        else:
            self.activity_state = DEFAULT_ACTIVITY_STATE.copy()

        # Layer 2: Interaction focus pointer (foreground)
        saved_interaction = data.get("conversation_state")
        if isinstance(saved_interaction, dict) and saved_interaction.get('active'):
            self.conversation_state: Dict[str, Any] = saved_interaction
        else:
            self.conversation_state = DEFAULT_CONVERSATION_STATE.copy()

        # Multi-conversation registry
        self.last_seen_conversations: set = set()

        # Layer 3: Movement
        saved_movement = data.get("movement_state")
        if isinstance(saved_movement, dict) and saved_movement.get('active'):
            self.movement_state: Dict[str, Any] = saved_movement
        else:
            self.movement_state = DEFAULT_MOVEMENT_STATE.copy()

        # ── Spatial ───────────────────────────────────────────────────
        self.current_venue: Dict[str, str] = data.get(
            "current_venue", {"area": "Road", "facility": "Road"}
        )
        self.current_position: Optional[List[int]] = data.get("current_position")

        position_valid = True
        if (
            self.current_position is None
            or len(self.current_position) != 2
            or not self.sandbox.map.is_position_in_bounds(*self.current_position)
        ):
            position_valid = False
        if not position_valid and self.current_venue:
            self.current_position = self.sandbox.map.get_coordinate(
                self.current_venue.get('area'), self.current_venue.get('facility')
            )
        if not position_valid:
            self.current_position = self.sandbox.map.get_random_coordinate()

        self._target_position: Optional[List[int]] = None
        self._movement_path: List[List[int]] = []
        self._movement_path_index: int = 0
        cooldown_cfg = None
        try:
            cooldown_cfg = getattr(self.sandbox, 'sandbox', {}).get('movement_cooldown_ticks')
        except Exception:
            cooldown_cfg = None
        try:
            parsed_cooldown = int(cooldown_cfg) if cooldown_cfg is not None else MOVEMENT_COOLDOWN_TICKS
        except Exception:
            parsed_cooldown = MOVEMENT_COOLDOWN_TICKS
        self._movement_cooldown_ticks: int = max(1, parsed_cooldown)
        self._movement_tick_counter: int = 0
        self.vision_radius: int = VISION_RADIUS
        self.last_seen_agents: List[Any] = []
        last_seen_times = data.get("last_seen_agent_times", {})
        self.last_seen_agent_times: Dict[str, str] = (
            dict(last_seen_times) if isinstance(last_seen_times, dict) else {}
        )

        # ── Memory ────────────────────────────────────────────────────
        self.todo: str = data.get("todo", "")
        self.relationships: Dict[str, Dict[str, Any]] = data.get("relationships", {})

        mem_stream = data.get("memory_stream", {})
        if not isinstance(mem_stream, dict):
            mem_stream = {}
        stm = mem_stream.get("short_term_memory", [])
        ltm = mem_stream.get("long_term_memory", [])
        self.memory_stream: Dict[str, List[MemoryEvent]] = {
            "short_term_memory": list(stm) if isinstance(stm, list) else [],
            "long_term_memory": list(ltm) if isinstance(ltm, list) else [],
        }

        if memory_system is not None:
            self.memory_system = memory_system
        else:
            from ..MemorySystem import MemorySystem
            self.memory_system = MemorySystem(self)
            try:
                import os as _os
                _disable = str(_os.environ.get('SIM_DISABLE_EMBEDDINGS', '0')).strip() == '1'
            except Exception:
                _disable = False
            if not _disable and hasattr(self.memory_system, 'initialize_longterm_embeddings'):
                self.memory_system.initialize_longterm_embeddings()

        # ── Transient runtime state ───────────────────────────────────
        self.logs: List[str] = []
        self.event_buffer: Queue = Queue()
        self._just_spoke: Dict[int, bool] = {}
        self._conversation_message_count: int = 0
        self._invoke_conv_id: Optional[int] = None
        self._last_processed_message_index: Dict[int, int] = {}
        self._processed_messages: set = set()
        self._pending_relationships: List[str] = []  # For relationships to update after conversation ends

        # ── Feature flags ─────────────────────────────────────────────
        self.cot_enabled: bool = data.get("cot_enabled", True)

        # ── Concurrency guard ─────────────────────────────────────────
        self._lock = threading.RLock()
        self._busy: bool = False

        # Must come last – calls plan_todo_list which needs all fields above
        self.restore_defaults()
