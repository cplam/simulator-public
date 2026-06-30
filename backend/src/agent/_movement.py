"""AgentMovementMixin – movement state, pathfinding, and navigation."""
from __future__ import annotations

from datetime import datetime
import time as _time
from typing import Any, Iterable, List, Optional
import math

from ..Utils import TimeUtils
from ..SimulationLogger import get_logger, ConversationLogger
from ._constants import (
    MOVING_SPEED,
    NEWLY_SEEN_COOLDOWN_MINUTES,
)

class AgentMovementMixin:
    """Manages movement state, pathfinding, and navigation to target venues."""
    def _mark_agents_seen(self, agents: Iterable[Any], seen_time: Optional[str] = None) -> None:
        # time independent array
        self.last_seen_agents = list(agents)

        # time based dict
        timestamp = seen_time or self.sandbox.get_datetime()
        for agent in agents:
            if type(agent) == str:
                name = agent
            else:
                name = agent.name
            if name and name != self.name:
                self.last_seen_agent_times[name] = timestamp
                # print(
                #     f"[{self.name}] Marked agents as seen: {[a.name if not isinstance(a, str) else a for a in agents]} at time {timestamp}."
                # )
        

    def _is_newly_seen(self, agent: Any) -> bool:
        # 1st check: time-independent array
        name = agent.name
        if name in self.last_seen_agents:
            return False
        
        # 2nd check: time-based cooldown
        now_dt = TimeUtils.strptime(self.sandbox.get_datetime())
        if not name:
            return False
        last_seen_raw = self.last_seen_agent_times.get(name)
        if not last_seen_raw:
            return True
        last_seen_dt = TimeUtils.strptime(last_seen_raw)
        if last_seen_dt is None:
            return True
        elapsed_seconds = (now_dt - last_seen_dt).total_seconds()
        return elapsed_seconds >= (NEWLY_SEEN_COOLDOWN_MINUTES * 60)

    def is_newly_seen_cooldown_finished(self, agent_name: Optional[str]) -> bool:
        if not agent_name:
            return True
        now_dt = TimeUtils.strptime(self.sandbox.get_datetime())
        if now_dt is None:
            return True
        last_seen_raw = self.last_seen_agent_times.get(agent_name)
        if not last_seen_raw:
            return True
        last_seen_dt = TimeUtils.strptime(last_seen_raw)
        if last_seen_dt is None:
            return True
        elapsed_seconds = (now_dt - last_seen_dt).total_seconds()
        return elapsed_seconds >= (NEWLY_SEEN_COOLDOWN_MINUTES * 60)

    def newly_seen_cooldown_remaining_minutes(self, agent_name: Optional[str]) -> int:
        if not agent_name:
            return 0
        now_dt = TimeUtils.strptime(self.sandbox.get_datetime())
        if now_dt is None:
            return 0
        last_seen_raw = self.last_seen_agent_times.get(agent_name)
        if not last_seen_raw:
            return 0
        last_seen_dt = TimeUtils.strptime(last_seen_raw)
        if last_seen_dt is None:
            return 0
        elapsed_seconds = max(0.0, (now_dt - last_seen_dt).total_seconds())
        remaining_seconds = (NEWLY_SEEN_COOLDOWN_MINUTES * 60) - elapsed_seconds
        if remaining_seconds <= 0:
            return 0
        return math.ceil(remaining_seconds / 60)

    def _init_movement(self) -> None:
        self.movement_state: dict[str, Any] = {
            "active": False,
            "target_venue": None,
            "target_position": None,
            "objective": None,
            "paused": False,
        }
        self._movement_path: List[tuple[float, float]] = []
        self._movement_path_index: int = 0

    # ------------------------------------------------------------------
    # Vision
    # ------------------------------------------------------------------

    def get_visible_agents(self) -> List[any]:
        """Return agent within vision_radius with line-of-sight."""
        visible = []
        for other in self.sandbox.agent_manager.agents:
            if other.name == self.name:
                continue
            if not self.is_newly_seen_cooldown_finished(other.name):
                remaining = self.newly_seen_cooldown_remaining_minutes(other.name)
                get_logger().debug(
                    f"[{self.name}] {other.name} is outside vision cone for now "
                    f"(newly-seen cooldown {remaining} min remaining)."
                )
                continue
            if not self.current_position or not other.current_position:
                continue
            if len(self.current_position) != len(other.current_position):
                continue
            if math.dist(self.current_position, other.current_position) > self.vision_radius:
                continue
            if not self.sandbox.map.has_line_of_sight(self.current_position, other.current_position):
                continue

            visible.append(other)
        return visible

    def get_agents_in_same_venue(self) -> List[str]:
        return [
            other.name
            for other in self.sandbox.agent_manager.agents
            if other.name != self.name and other.current_venue == self.current_venue
        ]

    # ------------------------------------------------------------------
    # Navigation
    # ------------------------------------------------------------------

    def move_to_area(self, area_name: str, facility_name: str, objective: str, target_position: List[int] = None) -> List[int]:
        current_area = self.current_venue.get('area')
        if self.is_doing_activity() and current_area != area_name:
            get_logger().info(
                f"[{self.name}] Leaving {current_area}. "
                f"Ending activity: {self.activity_state.get('activity_name')}"
            )
            self._complete_activity()


        self._target_position = target_position or self.sandbox.map.get_coordinate(area_name, facility_name)
        if not self._target_position:
            raise RuntimeError(
                f"Failed to find coordinates for area '{area_name}', facility '{facility_name}'"
            )

        self.create_memory_from_event(
            f"Moved from [{self.current_venue.get('area','unknown')}: "
            f"{self.current_venue.get('facility','unknown')}] "
            f"to [{area_name}: {facility_name}], objective: {objective}"
        )
        self.current_venue = {"area": area_name, "facility": facility_name}
        self.movement_state = {
            'active': True,
            'target_venue': {"area": area_name, "facility": facility_name},
            'objective': objective,
            'paused': False
        }
        self._movement_path = (
            self.sandbox.map.pathfind(self.current_position, self._target_position) or []
        )
        self._movement_path_index = 0
        self._movement_tick_counter = 0

        return self._target_position
    
    def _tick_movement(self) -> None:
        """Advance the agent one step along its path."""
        if self._target_position is None or not self.movement_state.get('active'):
            return
        
        ### 1st step: check for newly seen agents and react to them
        visible_now = self.get_visible_agents()
        newly_seen = [a for a in visible_now if self._is_newly_seen(a)]

        # mark agents seen AFTER checking newly seen
        self._mark_agents_seen(visible_now)

        if newly_seen:
            # print(
            #     f"[{self.name}] Newly saw {[a.name for a in newly_seen]} while moving."
            # )
            self.decide_on_visual_event(newly_seen)
            # If agent is having a conversation, they will have stopped current movement, return early
            if self.is_having_conversation():
                self._busy = False
                return
            # decide_on_visual_event may also cancel movement without entering conversation
            if self._target_position is None or not self.movement_state.get('active'):
                self._busy = False
                return

        ### 2nd step: if still moving, advance along existing path
        if self.get_movement_state().get('paused'):
            return
        # Slow real movement without affecting conversation/message processing cadence.
        cooldown = max(1, int(getattr(self, '_movement_cooldown_ticks', 1)))
        self._movement_tick_counter = int(getattr(self, '_movement_tick_counter', 0)) + 1
        if self._movement_tick_counter < cooldown:
            return
        self._movement_tick_counter = 0

        # Keep the path stable for smooth tracking; only recompute when stale/missing.
        if not self._movement_path:
            try:
                self._movement_path = self.sandbox.map.pathfind(
                    self.current_position, self._target_position
                ) or []
                self._movement_path_index = 0
            except ValueError:
                get_logger().warning(
                    f"[{self.name}] No path from {self.current_position} to "
                    f"{self._target_position}. Cancelling movement."
                )
                self._target_position = None
                self._movement_path = []
                self._movement_path_index = 0
                self.movement_state = {'active': False, 'target_venue': None, 'objective': None, 'paused': False}
                self._busy = False
                return
        else:
            current_as_list = list(self.current_position) if self.current_position is not None else None
            if (
                self._movement_path_index >= len(self._movement_path)
                or self._movement_path[self._movement_path_index] != current_as_list
            ):
                aligned_index = None
                if current_as_list is not None:
                    try:
                        aligned_index = self._movement_path.index(current_as_list)
                    except ValueError:
                        aligned_index = None

                if aligned_index is not None:
                    self._movement_path_index = aligned_index
                else:
                    try:
                        self._movement_path = self.sandbox.map.pathfind(
                            self.current_position, self._target_position
                        ) or []
                        self._movement_path_index = 0
                    except ValueError:
                        get_logger().warning(
                            f"[{self.name}] Path became invalid from {self.current_position} to "
                            f"{self._target_position}. Cancelling movement."
                        )
                        self._target_position = None
                        self._movement_path = []
                        self._movement_path_index = 0
                        self.movement_state = {'active': False, 'target_venue': None, 'objective': None, 'paused': False}
                        self._busy = False
                        return

        if not self._movement_path or len(self._movement_path) <= 1:
            self._reached_destination()
            self._busy = False
            return

        next_index = min(
            self._movement_path_index + MOVING_SPEED, len(self._movement_path) - 1
        )
        position = self._movement_path[next_index]
        if self.sandbox.map.is_grid_occupied(position[0], position[1]):
            position[0], position[1] = self.sandbox.map.get_nearest_unoccupied(position[0], position[1])
        self.current_position = position
        self._movement_path_index = next_index

        if self._movement_path_index >= len(self._movement_path) - 1:
            self._reached_destination()

    def _reached_destination(self) -> None:
        # End moving
        self._end_moving()
        attributes = self.get_profile(get_memory=False)
        self.invoke(
            type(self).prompts['reached_destination'].safe_substitute(**attributes),
            store_to_memory=False,
            allow_chatting=False
        )