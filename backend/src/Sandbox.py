import json
import os
import threading
import traceback
import queue
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Iterable, List, Optional

from .Utils import TimeUtils
from .WeatherModel import WeatherModel
from .SandboxMap import SandboxMap
from .SandboxTimer import SandboxTimer
from .AgentManager import AgentManager
from .SimulationLogger import SimulationLogger, get_logger

from .Agent import DEFAULT_CONVERSATION_STATE, DEFAULT_ACTIVITY_STATE, DEFAULT_MOVEMENT_STATE, LLM_TIME_OFFSET_MINUTES

AGENTS_FOLDER = 'agents'
SANDBOX_FILE = 'sandbox.json'
MAP_FILE = 'world_map_default.json'  # Use the 250x150 map, small map
MAP_FILE = 'world_map_default.json'  # Use the 250x150 map, small map

MAX_AGENT = 6

class Sandbox:
    """Singleton Sandbox for world state and time progression.

    - Reads agents and sandbox config from backend/database/*.
    - Maintains current time as naive datetime (no timezone).
    - time_unit is configured in minutes (default 30 if missing).
    """

    _instance: Optional["Sandbox"] = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    @classmethod
    def get_instance(cls) -> Optional["Sandbox"]:
        """Return the existing Sandbox instance if already created; otherwise None.
        This avoids implicit creation from other modules like MemorySystem.
        """
        return cls._instance

    def __init__(self):
        # Guard against reinitialization in singleton pattern
        if getattr(self, "_initialized", False):
            return
        self._initialized = True

        self._lock = threading.RLock()
        self._resources_stopped = False
        self._analysis_generated = False

        # Raw agent definitions (list[dict])
        # Use paths relative to this file so tests can run from repository root.
        base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'database'))
        
                
        sandbox_path = os.path.join(base_dir, SANDBOX_FILE)
       
        self.agents = []
        # Allow experiments to select a dedicated agents folder and max count.
        # Defaults preserve existing behavior.
        env_agents_dir = os.environ.get("SIM_AGENTS_FOLDER", "").strip()
        agents_dir = env_agents_dir if env_agents_dir else os.path.join(base_dir, AGENTS_FOLDER)
        try:
            max_agent = int(os.environ.get("SIM_MAX_AGENT", str(MAX_AGENT)))
        except ValueError:
            max_agent = MAX_AGENT
        max_agent = max(1, max_agent)

        # Filter for JSON files first, then apply max-agent limit.
        agent_files = sorted([f for f in os.listdir(agents_dir) if f.endswith('.json')])[:max_agent]
        for agent_file in agent_files:
            agents_path = os.path.join(agents_dir, agent_file)
            print(f"Loading agents from {agents_path}...")
            try:
                with open(agents_path, 'r', encoding='utf-8') as f:
                    agent_data = json.load(f)
                    self.agents.append(agent_data)
            except FileNotFoundError as e:
                # Fall back to empty list so tests that only need time still function
                print(f"Failed to load agents from {agents_path}: {e}")
        try:
            with open(sandbox_path, 'r') as f:
                self.sandbox = json.load(f)
        except FileNotFoundError:
            # Minimal defaults if sandbox.json missing
            # self.sandbox = {
            #     "starting_time": datetime.now().strftime('%Y-%m-%d %H:%M'),
            #     "current_time": datetime.now().strftime('%Y-%m-%d %H:%M'),
            #     "time_unit_minutes": 30,
            #     "paused": False,
            # }
            self.sandbox = {
                "starting_time": "2026-01-01 08:00",
                "current_time": "2026-01-01 08:00",
                "time_unit_minutes": 30,
                "paused": False,
            }
        test_map_path = os.path.join(base_dir, 'world_map.json')
        map_path = test_map_path if os.path.exists(test_map_path) else os.path.join(base_dir, MAP_FILE)
        # Optional speed override for scripted experiments.
        speed_override = os.environ.get("SIM_SIMULATION_SPEED", "").strip()
        if speed_override:
            try:
                self.sandbox["simulation_speed"] = float(speed_override)
            except ValueError:
                pass

        self.map = SandboxMap(self, map_path)

        ''' Time Management '''
        # Parse times as naive datetime
        print(f"Sandbox starting_time: {self.sandbox.get('starting_time')}")
        self.starting_time = TimeUtils.parse_human_time(self.sandbox.get("starting_time"))
        #self.starting_time = self.sandbox.get("starting_time")
        print(f"Parsed starting_time: {self.starting_time}")
        self.current_time = TimeUtils.parse_human_time(self.sandbox.get("current_time"))
        #self.current_time = self.sandbox.get("current_time")
        # Fallbacks if parsing failed
        if self.starting_time is None:
            self.starting_time = datetime.now()
        if self.current_time is None:
            self.current_time = self.starting_time

        # Time unit length in minutes; default 30
        self.time_unit_minutes: int = int(self.sandbox.get("time_unit_minutes", 30))
        # Simulation pause flag
        self.paused: bool = bool(self.sandbox.get("paused", False))

        # Weather model (Markov + season etc.)
        self.weather_model = WeatherModel()

        # Instantiate Agent domain objects lazily (avoid circular imports at module load time)
        self._init_agent_objects()
        self.timer = SandboxTimer(self)
        self.timer.start()

        self.agent_manager = AgentManager(self.agent_objects, sandbox=self)
        self.agent_manager.start()

    # ---- internal helpers ----
    def _init_agent_objects(self):
        """Create Agent instances from loaded self.agents JSON list.

        Keeps original JSON list in self.agents (backward compatibility for tests) and
        stores instantiated objects in self.agent_objects plus quick lookups by id & name.
        Safe to call multiple times (will rebuild structures).
        """
        try:
            from .Agent import Agent  # local import to avoid circular dependency
        except Exception:
            self.agent_objects = []
            self.agents_by_id = {}
            self.agents_by_name = {}
            return
        raw_list = self.agents if isinstance(self.agents, list) else []
        objs = []
        by_id = {}
        by_name = {}
        # Check sandbox config for reset flags
        reset_memory = bool(self.sandbox.get("reset_agent_memory", False))
        reset_relationships = bool(self.sandbox.get("reset_agent_relationships", False))
        spawn_same_position = bool(self.sandbox.get("spawn_all_same_position", False))
        first_agent_position: Optional[List[int]] = None  # resolved after first agent is created
        
        for i, item in enumerate(raw_list):
            try:
                clean_item = dict(item) if isinstance(item, dict) else item
                if isinstance(clean_item, dict):
                    # Always reset state structures to avoid stale timestamps
                    # clean_item["activity_state"] = DEFAULT_ACTIVITY_STATE.copy()
                    clean_item["conversation_state"] = DEFAULT_CONVERSATION_STATE.copy()
                    clean_item["movement_state"] = DEFAULT_MOVEMENT_STATE.copy()
                    
                    # Conditionally reset memory and relationships based on config
                    if reset_memory:
                        clean_item["memory_stream"] = {
                            "short_term_memory": [],
                            "long_term_memory": [],
                        }
                    # else: keep memory_stream from JSON
                    
                    if reset_relationships:
                        clean_item["relationships"] = {}
                    # else: keep relationships from JSON

                    # If spawn_all_same_position is enabled, override position for all
                    # agents after the first one with the first agent's resolved position.
                    if spawn_same_position and i > 0 and first_agent_position is not None:
                        clean_item["current_position"] = list(first_agent_position)

                ag = Agent(clean_item, sandbox=self)

                # Capture the resolved position of the first agent for subsequent agents.
                if spawn_same_position and i == 0:
                    first_agent_position = ag.current_position

                objs.append(ag)
                by_id[ag.user_id] = ag
                by_name[ag.name] = ag
                print(f"{ag.name} is initialized.")
            except Exception as e:
                agent_name = item.get('name', 'Unknown') if isinstance(item, dict) else 'Unknown'
                print(f"Failed to instantiate Agent '{agent_name}': {e}")
                traceback.print_exc()
                continue
        self.agent_objects = objs  # type: ignore
        self.agents_by_id = by_id  # type: ignore
        self.agents_by_name = by_name  # type: ignore

    # ---- continuous time management ----
    def get_time_state(self) -> Dict[str, Any]:
        return self.timer.get_time_state()

    def register_time_listener(self, events: Optional[Iterable[str]] = None, maxsize: int = 16) -> queue.Queue:
        """Register for time updates; pass {'time_unit'} to receive discrete events."""
        return self.timer.register_time_listener(events, maxsize=maxsize)

    def unregister_time_listener(self, listener) -> None:
        self.timer.unregister_time_listener(listener)

    def shutdown(self, finalize: bool = False) -> None:
        with self._lock:
            resources_already_stopped = self._resources_stopped
            if not self._resources_stopped:
                self._resources_stopped = True

        if not resources_already_stopped:
            try:
                if hasattr(self, "agent_manager") and self.agent_manager is not None:
                    self.agent_manager.stop()
            except Exception as exc:
                get_logger().warning(f"[SHUTDOWN] AgentManager stop failed: {exc}")

            try:
                if hasattr(self, "timer") and self.timer is not None:
                    self.timer.stop()
            except Exception as exc:
                get_logger().warning(f"[SHUTDOWN] Timer stop failed: {exc}")

        if finalize:
            self._generate_simulation_report()

    def _generate_simulation_report(self) -> None:
        """Generate summary report files for the current simulation run folder."""
        with self._lock:
            if self._analysis_generated:
                return
            self._analysis_generated = True

        try:
            run_dir = SimulationLogger.get_run_dir()
        except Exception:
            return

        if run_dir is None or not run_dir.exists() or not run_dir.is_dir():
            return

        try:
            from analyze_simulation_run import generate_analysis_for_run

            out_json, out_md = generate_analysis_for_run(run_dir)
            try:
                get_logger().info(
                    f"[ANALYSIS] Auto-generated run report: {out_json} and {out_md}"
                )
            except ValueError:
                # Suppress logging errors during finalization (e.g., I/O on closed file)
                pass
        except Exception as exc:
            try:
                get_logger().warning(f"[ANALYSIS] Failed to auto-generate report: {exc}")
            except ValueError:
                # Suppress logging errors during finalization
                pass

    # ---- public API ----

    def list_agents_summary(self) -> List[Dict[str, Any]]:
        """Return summary list of all agents with display state for concurrent activities."""
        result = []
        for a in getattr(self, 'agent_objects', []):
            # Use display_state (shows concurrent states like "chatting (reading)")
            display_state = ""
            display_state = a.get_display_state()
            
            result.append({
                "user_id": a.user_id,
                "name": a.name,
                "age": a.age,
                "action_state": display_state,
                "action_icon": getattr(a, 'action_icon', None) or "",
            })
        return result

    def get_agent(self, user_id: int):
        return getattr(self, 'agents_by_id', {}).get(int(user_id))
    
    def get_map(self) -> dict:
        """Get the map data in tiles format for frontend consumption."""
        return self.map.get_tiles()
    
    def get_map_raw(self) -> dict:
        """Get the raw map data in template format (grids + object palette)."""
        return self.map.get_raw()

    # ---- public API ----
    async def run(self):
        # Simulate the sandbox environment
        pass

    # ---- map access API ----
    def get_map_info(self) -> List:
        return self.map.get_areas()
    
    def get_area_info(self, area_id: int) -> List:
        return self.map.get_area_info(area_id)
    
    # --- time management API ----
    
    def advance_one_unit(self) -> str:
        """Advance one discrete unit (legacy)."""
        return self.timer.advance_one_unit()

    def fast_forward_minutes(self, minutes: float) -> str:
        return self.timer.fast_forward_minutes(minutes)

    def fast_forward_seconds(self, seconds: float) -> str:
        return self.timer.fast_forward_seconds(seconds)

    def get_current_time(self) -> str:
        """Return current sandbox time as human-readable string (naive formatting)."""
        return TimeUtils.format_short_time(self.current_time)

    def get_human_time(self) -> str:
        """Return current sandbox time as human-readable string with weekday."""
        return TimeUtils.format_human_time(self.current_time)
    
    def get_llm_time(self) -> str:
        """Return current sandbox time as ISO string for LLM prompting."""
        return TimeUtils.format_human_time(self.current_time + timedelta(minutes=LLM_TIME_OFFSET_MINUTES))
        
    def get_datetime(self) -> datetime:
        return self.current_time.strftime('%Y-%m-%d %H:%M:%S')
    
    def get_date(self) -> str:
        return self.current_time.strftime('%Y-%m-%d (%a)')
    def get_time(self) -> str:
        return self.current_time.strftime('%H:%M')
    

    # Additional helper expected by some tests
    @property
    def current_time_dt(self) -> datetime:
        """Return current time as timezone-aware (UTC) datetime.

        Tests rely on this attribute for constructing ISO timestamps.
        """
        with self._lock:
            ct = self.current_time
        if ct.tzinfo is None:
            return ct.replace(tzinfo=timezone.utc)
        return ct.astimezone(timezone.utc)

    def get_time_unit_minutes(self) -> int:
        return self.time_unit_minutes

    def is_paused(self) -> bool:
        with self._lock:
            return bool(getattr(self, 'paused', False))

    def set_paused(self, paused: bool) -> bool:
        return self.timer.set_paused(paused)

    def toggle_paused(self) -> bool:
        return self.timer.toggle_paused()

    def get_current_weather(self):
        return self.weather_model.get()

    def set_weather(self, weather: str) -> str:
        self.weather_model.force_set(weather, self.current_time_dt)
        return self.weather_model.get()

    def get_weather_details(self):
        return self.weather_model.get_details()

    def get_weather_history(self):
        return list(self.weather_model.history)

    def reload_weather_config(self):
        self.weather_model.reload()

    def reset(self) -> str:
        """Reset sandbox environment to initial state from disk.

        - Re-read agents.json and sandbox.json
        - Reset current_time to starting_time (or now if parsing fails)
        - Reload time_unit_minutes
        Returns the new current_time (human-readable string)
        """
        with self._lock:
            base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'database'))
            with open(os.path.join(base_dir, 'agents.json'), 'r') as f:
                self.agents = json.load(f)
            with open(os.path.join(base_dir, 'sandbox.json'), 'r') as f:
                self.sandbox = json.load(f)

            self.starting_time = TimeUtils.parse_human_time(self.sandbox.get("starting_time")) or datetime.now()
            # After reset, current_time goes back to starting_time
            self.current_time = self.starting_time
            self.time_unit_minutes = int(self.sandbox.get("time_unit_minutes", 30))
            self.paused = bool(self.sandbox.get("paused", False))
            self.sandbox["paused"] = self.paused
            # Mirror current_time string into in-memory sandbox dict for consistency
            self.sandbox["current_time"] = TimeUtils.format_short_time(self.current_time)
            # Recreate weather model to fresh random state
            self.weather_model = WeatherModel()
            # Rebuild agent objects from (possibly) reloaded JSON
            self._init_agent_objects()
            if hasattr(self, "timer"):
                self.timer.on_sandbox_reset()
            return TimeUtils.format_short_time(self.current_time)

    # ---- save / load snapshot ----

    def snapshot(self) -> Dict[str, Any]:
        """Serialize current simulation state into a plain-dict snapshot.

        Captures:
        - sandbox config (time, speed, weather, paused flag)
        - all agent profiles (memory, relationships, position, states)
        - all conversation records from AgentManager
        """
        with self._lock:
            sandbox_state = {
                "starting_time": self.starting_time.strftime("%Y-%m-%d %H:%M"),
                "current_time": self.current_time.strftime("%Y-%m-%d %H:%M"),
                "time_unit_minutes": self.time_unit_minutes,
                "paused": self.paused,
                "simulation_speed": getattr(self.timer, "_simulation_speed", 60.0),
            }
            # Weather state
            sandbox_state["weather"] = self.weather_model.get()
            sandbox_state["weather_details"] = self.weather_model.get_details()

            # Agent profiles
            agents_data: List[Dict[str, Any]] = []
            for agent in getattr(self, "agent_objects", []):
                try:
                    profile: Dict[str, Any] = {
                        "user_id": agent.user_id,
                        "name": agent.name,
                        "age": getattr(agent, "age", None),
                        "gender": getattr(agent, "gender", None),
                        "personality": getattr(agent, "personality", []),
                        "identity": getattr(agent, "identity", ""),
                        "hobbies": getattr(agent, "hobbies", []),
                        "habits": getattr(agent, "habits", []),
                        "goals": getattr(agent, "goals", []),
                        "relationships": dict(getattr(agent, "relationships", {})),
                        "memory_stream": {
                            "short_term_memory": [
                                {k: v for k, v in m.items() if k != "_embedding"}
                                for m in agent.memory_stream.get("short_term_memory", [])
                            ],
                            "long_term_memory": [
                                {k: v for k, v in m.items() if k != "_embedding"}
                                for m in agent.memory_stream.get("long_term_memory", [])
                            ],
                        },
                        "last_seen_agent_times": dict(getattr(agent, "last_seen_agent_times", {})),
                        "current_position": list(getattr(agent, "current_position", [])),
                        "current_venue": getattr(agent, "current_venue", None),
                        "action_icon": getattr(agent, "action_icon", ""),
                        "activity_state": dict(getattr(agent, "activity_state", {})),
                        "conversation_state": dict(getattr(agent, "conversation_state", {})),
                        "movement_state": dict(getattr(agent, "movement_state", {})),
                        # _target_position is the actual map coordinate for in-progress movement.
                        # It is stored as a private attr (not inside movement_state dict) and must
                        # be serialised explicitly so movement can resume after a restore.
                        "_target_position": getattr(agent, "_target_position", None),
                        "todo": getattr(agent, "todo", []),
                        "cot_enabled": getattr(agent, "cot_enabled", False)
                    }
                    agents_data.append(profile)
                except Exception as e:
                    print(f"[Sandbox.snapshot] Failed to serialize agent {getattr(agent, 'name', '?')}: {e}")

            # Conversation records
            conversations: List[Dict[str, Any]] = []
            try:
                conv_list = getattr(self.agent_manager, "conversations", None)
                if conv_list is None and hasattr(self.agent_manager, "list_conversations"):
                    conv_list = self.agent_manager.list_conversations()
                conversations = [dict(c) for c in (conv_list or [])]
            except Exception as e:
                print(f"[Sandbox.snapshot] Failed to serialize conversations: {e}")

            return {
                "sandbox": sandbox_state,
                "agents": agents_data,
                "conversations": conversations,
            }

    def restore_snapshot(self, data: Dict[str, Any]) -> None:
        """Restore simulation state from a snapshot dict (in-place, no restart needed).

        Updates:
        - sandbox time / speed / weather
        - agent memory, relationships, positions, states
        - conversation records in AgentManager
        """
        with self._lock:
            sb = data.get("sandbox", {})

            manager = getattr(self, "agent_manager", None)

            # Clear engine runtime queues so old jobs/events cannot leak across snapshots.
            try:
                if manager is not None and hasattr(manager, "engine"):
                    manager.engine._inflight_jobs.clear()
            except Exception as e:
                print(f"[Sandbox.restore_snapshot] Failed to reset inflight jobs: {e}")

            # ── Restore time ──────────────────────────────────────────────
            new_time = TimeUtils.parse_human_time(sb.get("current_time", ""))
            if new_time is not None:
                self.current_time = new_time
            new_start = TimeUtils.parse_human_time(sb.get("starting_time", ""))
            if new_start is not None:
                self.starting_time = new_start
            self.time_unit_minutes = int(sb.get("time_unit_minutes", self.time_unit_minutes))
            self.paused = bool(sb.get("paused", False))
            # Sync sandbox dict
            self.sandbox["current_time"] = self.current_time.strftime("%Y-%m-%d %H:%M")
            self.sandbox["starting_time"] = self.starting_time.strftime("%Y-%m-%d %H:%M")
            self.sandbox["time_unit_minutes"] = self.time_unit_minutes
            self.sandbox["paused"] = self.paused

            # ── Restore simulation speed ───────────────────────────────────
            speed = sb.get("simulation_speed")
            if speed is not None:
                self.sandbox["simulation_speed"] = float(speed)
                # Only update the speed value; do NOT call apply_config() here because
                # it reads self.sandbox["paused"] which we may have temporarily overridden
                # (the route handler pauses the sim before calling restore_snapshot).
                self.timer._simulation_speed = float(speed)

            # ── Restore weather ────────────────────────────────────────────
            weather_str = sb.get("weather")
            if weather_str:
                self.weather_model.force_set(weather_str, self.current_time_dt)

            # Notify timer of the new time (broadcast to listeners)
            self.timer._last_time_unit_index = self.timer._compute_time_unit_index(self.current_time)
            self.timer._needs_broadcast = True

            # ── Restore agents ─────────────────────────────────────────────
            agents_data: List[Dict[str, Any]] = data.get("agents", [])
            agents_map = {a.get("name"): a for a in agents_data}

            runtime_agent_names = {a.name for a in getattr(self, "agent_objects", [])}
            snapshot_agent_names = set(agents_map.keys())

            missing_in_runtime = snapshot_agent_names - runtime_agent_names
            extra_in_runtime = runtime_agent_names - snapshot_agent_names

            if missing_in_runtime:
                print(
                    f"[Sandbox.restore_snapshot] WARNING: {len(missing_in_runtime)} agent(s) in "
                    f"snapshot not found in current runtime (will be skipped): "
                    f"{sorted(missing_in_runtime)}"
                )
            if extra_in_runtime:
                print(
                    f"[Sandbox.restore_snapshot] WARNING: {len(extra_in_runtime)} agent(s) in "
                    f"current runtime have no matching snapshot data — their states will be "
                    f"reset to idle: {sorted(extra_in_runtime)}"
                )

            for agent in getattr(self, "agent_objects", []):
                # Always clear transient runtime fields first to avoid stale carry-over.
                try:
                    agent.event_buffer = queue.Queue()
                except Exception:
                    pass
                agent._just_spoke = {}
                agent._processed_messages = set()
                agent._last_processed_message_index = {}
                agent._conversation_message_count = 0
                agent._invoke_conv_id = None
                agent.last_seen_conversations = set()
                agent._busy = False  # type: ignore[attr-defined]

                profile = agents_map.get(agent.name)
                if profile is None:
                    # Agent exists in runtime but NOT in snapshot — reset to safe idle state
                    # so it does not carry stale movement/activity from a previous session.
                    agent.activity_state = {
                        'active': False, 'activity_name': None, 'duration': 0,
                        'start_time': None, 'paused': False, 'elapsed_minutes': 0,
                        'waiting': False, 'involved_agents': [],
                    }
                    agent.movement_state = {'active': False, 'target_venue': None, 'objective': None, 'paused': False}
                    agent.conversation_state = DEFAULT_CONVERSATION_STATE.copy()
                    agent.relationships = {}
                    agent.memory_stream = {
                        "short_term_memory": [],
                        "long_term_memory": [],
                    }
                    agent.last_seen_agent_times = {}
                    agent._target_position = None  # type: ignore[attr-defined]
                    agent._busy = False  # type: ignore[attr-defined]
                    continue
                try:
                    relationships = profile.get("relationships", {})
                    if isinstance(relationships, dict):
                        agent.relationships = {
                            str(other): dict(info) if isinstance(info, dict) else {}
                            for other, info in relationships.items()
                        }
                    else:
                        agent.relationships = {}

                    memory_stream = profile.get("memory_stream", {})
                    short_mem = memory_stream.get("short_term_memory", []) if isinstance(memory_stream, dict) else []
                    long_mem = memory_stream.get("long_term_memory", []) if isinstance(memory_stream, dict) else []
                    agent.memory_stream = {
                        "short_term_memory": [m for m in short_mem if isinstance(m, dict)],
                        "long_term_memory": [m for m in long_mem if isinstance(m, dict)],
                    }

                    lst = profile.get("last_seen_agent_times", {})
                    agent.last_seen_agent_times = dict(lst) if isinstance(lst, dict) else {}

                    pos = profile.get("current_position")
                    if pos:
                        agent.current_position = list(pos)
                    agent.current_venue = profile.get("current_venue", agent.current_venue)
                    agent.action_icon = profile.get("action_icon", "")

                    profile_activity = profile.get("activity_state", {})
                    activity_state = dict(DEFAULT_ACTIVITY_STATE)
                    if isinstance(profile_activity, dict):
                        activity_state.update(profile_activity)
                    agent.activity_state = activity_state

                    profile_conversation = profile.get("conversation_state", {})
                    conversation_state = dict(DEFAULT_CONVERSATION_STATE)
                    if isinstance(profile_conversation, dict):
                        conversation_state.update(profile_conversation)
                    agent.conversation_state = conversation_state

                    profile_movement = profile.get("movement_state", {})
                    movement_state = dict(DEFAULT_MOVEMENT_STATE)
                    if isinstance(profile_movement, dict):
                        movement_state.update(profile_movement)
                    agent.movement_state = movement_state

                    # Restore the private movement target so _tick_movement can resume navigation.
                    raw_tp = profile.get("_target_position")
                    agent._target_position = list(raw_tp) if raw_tp else None  # type: ignore[attr-defined]
                    # Clear the _busy flag so the next tick can pick up the agent immediately.
                    agent._busy = False  # type: ignore[attr-defined]

                    raw_todo = profile.get("todo", "")
                    if isinstance(raw_todo, str):
                        agent.todo = raw_todo
                    elif isinstance(raw_todo, list):
                        # Legacy snapshots may store todo as a list; render as multiline text.
                        todo_lines = [str(item) for item in raw_todo if str(item).strip()]
                        agent.todo = "\n".join(todo_lines)
                    elif isinstance(raw_todo, dict):
                        todo_lines = [f"{k}: {v}" for k, v in raw_todo.items()]
                        agent.todo = "\n".join(todo_lines)
                    else:
                        agent.todo = ""

                    agent.cot_enabled = bool(profile.get("cot_enabled", False))
                    # coerce safely — skip any non-integer keys to avoid ValueError.
                except Exception as e:
                    print(f"[Sandbox.restore_snapshot] Failed to restore agent {agent.name}: {e}")

            conversations_data: List[Dict[str, Any]] = data.get("conversations", [])
            try:
                if manager is not None and hasattr(manager, "conv_store"):
                    manager.conv_store.replace_with_snapshot(
                        conversations_data,
                        default_started_at=self.get_datetime(),
                    )
            except Exception as e:
                print(f"[Sandbox.restore_snapshot] Failed to restore conversations: {e}")

    def __del__(self):
        try:
            self.shutdown(finalize=False)
        except Exception:
            pass
    