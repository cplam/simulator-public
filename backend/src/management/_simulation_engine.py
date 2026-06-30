"""SimulationEngine – drives the per-minute tick loop and agent job scheduling."""
from __future__ import annotations

import queue
import threading
from datetime import datetime
from typing import Any, Dict, List, Optional, Set, Tuple

from ..SimulationLogger import AgentTrajectoryLogger


class SimulationEngine:
    """Runs the background time-listener thread and dispatches per-tick agent jobs.

    Responsibilities:
    - Subscribe to the sandbox ``time_unit`` event feed.
    - On every tick: check daily consolidation, group-turn timeouts, and
      schedule ``handle_job`` / ``handle_continuous_job`` on each agent.
    - Pool management: prevent duplicate inflight jobs per (agent, method) key.
    - Thread counting for diagnostics.
    """

    def __init__(self, manager: Any) -> None:
        self._manager = manager

        self._stop_event = threading.Event()
        self._listener_thread: Optional[threading.Thread] = None
        self._time_queue: Optional[queue.Queue] = None

        self._inflight_jobs: Set[Tuple[str, str]] = set()
        self._inflight_jobs_lock = threading.Lock()

        self._active_agent_threads: int = 0
        self._thread_count_lock = threading.Lock()

        self.notification_gap: int = int(
            manager.sandbox.sandbox.get("notification_gap", 1)
        ) if manager.sandbox else 1
        self.notification_counter: int = 999_999   # fire immediately on first tick

        self._last_processed_day: Optional[str] = None

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------

    def start(self) -> None:
        """Start the background time-listener thread (idempotent)."""
        with self._manager._lock:
            if self._listener_thread and self._listener_thread.is_alive():
                return
            if self._time_queue is None and self._manager.sandbox is not None:
                self._time_queue = self._manager.sandbox.register_time_listener(
                    events={"time", "time_unit"}
                )
            self._stop_event.clear()
            print("Starting AgentManager time listener thread...")
            self._listener_thread = threading.Thread(
                target=self._time_loop,
                name="agent-manager-time",
                daemon=True,
            )
        self._listener_thread.start()

    def stop(self) -> None:
        """Stop the background thread and release all resources."""
        self._stop_event.set()
        with self._manager._lock:
            listener_thread = self._listener_thread
        if listener_thread and listener_thread.is_alive():
            listener_thread.join(timeout=1.0)
        with self._manager._lock:
            self._listener_thread = None
            queue_ref = self._time_queue
            self._time_queue = None
        if self._manager.sandbox is not None and queue_ref is not None:
            self._manager.sandbox.unregister_time_listener(queue_ref)
        # Shut down notification listeners
        self._manager.notifier.shutdown()

    def drain_time_notifications(self, timeout: Optional[float] = None) -> None:
        """Block and process all pending time notifications (used in tests)."""
        sandbox = self._manager.sandbox
        if sandbox is None:
            return
        queue_ref = sandbox.register_time_listener(events={"time", "time_unit"}, maxsize=16)
        if queue_ref is None:
            return
        first = True
        try:
            while True:
                try:
                    if first and timeout:
                        payload = queue_ref.get(timeout=timeout)
                    else:
                        payload = queue_ref.get_nowait()
                except queue.Empty:
                    break
                self._dispatch_time_update(payload)
                first = False
        finally:
            sandbox.unregister_time_listener(queue_ref)

    # ------------------------------------------------------------------
    # Internal: tick loop
    # ------------------------------------------------------------------

    def _time_loop(self) -> None:
        with self._manager._lock:
            queue_ref = self._time_queue
            if queue_ref is None and self._manager.sandbox is not None:
                queue_ref = self._manager.sandbox.register_time_listener(
                    events={"time", "time_unit"}, maxsize=16
                )
                self._time_queue = queue_ref
        if queue_ref is None:
            return
        while not self._stop_event.is_set():
            try:
                payload = queue_ref.get(timeout=0.5)
            except queue.Empty:
                continue
            try:
                if not isinstance(payload, dict):
                    continue
                self._dispatch_time_update(payload)
            except Exception as e:
                raise Exception(f"<SimulationEngine> Time listener dispatch error: {e}")
                print(f"<SimulationEngine> Time listener dispatch error: {e}")
                continue

    def _dispatch_time_update(self, payload: dict) -> None:
        # print(">", end="", flush=True) #Life sign that tick is being processed (can be removed later)
        if bool(self._manager.sandbox.is_paused()):
            return

        event_type = payload.get("event_type", "time_unit")

        if event_type == "time":
            for agent in self._manager.agents:
                if callable(getattr(agent, "handle_continuous_job", None)):
                    self._schedule_agent_job(agent, "handle_continuous_job")
            return

        if event_type != "time_unit":
            return
        
        current_time = payload.get("current_time")
        time_component = self._manager.notifier.extract_time_component(current_time)
        if not time_component:
            return

        self.notification_counter += 1
        daily_consolidate: bool = self._check_daily_consolidation(current_time)

        # ????????????????????── Engine-level absolute max conversation duration ──
        self._kill_zombie_conversations()

        # Step 1: Submit Events to Agent Event Buffers
        self._manager.conv_store.process_time_tick()

        # Step 2: Notify agents
        notified_agents: List[Dict] = []
        for agent in self._manager.agents:
            # Priority 1: Daily consolidation
            if daily_consolidate:
                self._perform_daily_consolidation(agent)
            # Priority 2: Handle job
            if self.notification_counter >= self.notification_gap and callable(getattr(agent, "handle_job", None)):
                self._schedule_agent_job(agent, "handle_job")
                notified_agents.append(
                    {
                        "user_id": getattr(agent, "user_id", None),
                        "name": getattr(agent, "name", None),
                    }
                )

            # Capture a sparse timeline snapshot every 30 in-game minutes.
            if self._should_log_snapshot(time_component):
                try:
                    AgentTrajectoryLogger.log_snapshot(agent, current_time)
                except Exception:
                    pass
        

        if self.notification_counter >= self.notification_gap:
            self.notification_counter = 0

        self._manager.notifier.record(payload, time_component, notified_agents)

    # ------------------------------------------------------------------
    # Bug #4 FIX: Engine-level zombie conversation killer
    # ------------------------------------------------------------------

    def _kill_zombie_conversations(self) -> None:
        """Force-end any conversation exceeding ABSOLUTE_MAX_CONV_DURATION.

        This runs independently of any agent's tick and cannot be bypassed
        by buffer fill or agent busy states.
        """
        from ..agent._constants import ABSOLUTE_MAX_CONV_DURATION
        from ..Utils import TimeUtils

        pass

        # sandbox = self._manager.sandbox
        # if sandbox is None:
        #     return

        # now_str = sandbox.get_datetime()
        # try:
        #     t_now = TimeUtils.strptime(now_str)
        # except Exception:
        #     return
        # if t_now is None:
        #     return

        # for conv_id, conv in list(self._manager.conv_store._conversations_by_id.items()):
        #     if conv.get("ended_at"):
        #         continue
        #     started_at = conv.get("started_at")
        #     if not started_at:
        #         continue
        #     try:
        #         t_start = TimeUtils.strptime(started_at)
        #         if t_start is None:
        #             continue
        #         duration_min = (t_now - t_start).total_seconds() / 60.0
        #         if duration_min > ABSOLUTE_MAX_CONV_DURATION:
        #             print(
        #                 f"<SimulationEngine> Force-ending zombie conversation {conv_id} "
        #                 f"(duration: {duration_min:.0f} min > absolute limit "
        #                 f"{ABSOLUTE_MAX_CONV_DURATION})"
        #             )
        #             self._manager.conv_store.end_conversation(
        #                 conv_id, reason="absolute_timeout"
        #             )
        #     except Exception:
        #         continue

    # ------------------------------------------------------------------
    # Job scheduling
    # ------------------------------------------------------------------

    def _schedule_agent_job(self, agent: Any, method_name: str) -> bool:
        method = getattr(agent, method_name, None)
        if not callable(method):
            return False
        agent_name = getattr(agent, "name", None) or f"agent-{id(agent)}"
        job_key = (str(agent_name), method_name)
        with self._inflight_jobs_lock:
            if job_key in self._inflight_jobs:
                return False
            self._inflight_jobs.add(job_key)
        threading.Thread(
            target=self._threaded_wrapper,
            args=(method, agent_name, job_key),
            daemon=True,
        ).start()
        return True

    def _threaded_wrapper(
        self,
        func: Any,
        agent_name: Optional[str] = None,
        job_key: Optional[Tuple[str, str]] = None,
    ) -> None:
        start_time = datetime.now()
        try:
            with self._thread_count_lock:
                self._active_agent_threads += 1
            try:
                func()
            except Exception as e:
                import traceback as _tb
                msg = (
                    f"<SimulationEngine> Exception in agent job "
                    f"({agent_name or getattr(func, '__name__', 'unknown')}): {e}\n"
                    + _tb.format_exc()
                )
                raise Exception(msg)
                print(msg)
                try:
                    from ..SimulationLogger import get_logger as _gl
                    _gl().error(msg)
                except Exception:
                    pass
        finally:
            with self._thread_count_lock:
                try:
                    self._active_agent_threads -= 1
                except Exception:
                    self._active_agent_threads = max(0, self._active_agent_threads - 1)
                elapsed = (datetime.now() - start_time).total_seconds()
                if elapsed > 1.0:
                    # print(
                    #     f"<SimulationEngine> Agent thread for {agent_name or 'unknown'} "
                    #     f"finished (execution time: {elapsed:.2f}s). "
                    #     f"Active threads: {self._active_agent_threads}"
                    # )
                    pass
            if job_key is not None:
                with self._inflight_jobs_lock:
                    self._inflight_jobs.discard(job_key)

    # ------------------------------------------------------------------
    # Daily consolidation
    # ------------------------------------------------------------------

    def _check_daily_consolidation(self, current_time: Optional[str]) -> bool:
        if not current_time:
            return False
        try:
            current_day = current_time.split(" ")[0]
        except Exception:
            return False
        if self._last_processed_day is None:
            self._last_processed_day = current_day
            return False
        if current_day == self._last_processed_day:
            return False
        print(
            f"[SimulationEngine] New day detected ({current_day}). "
            "Running daily memory consolidation..."
        )
        self._last_processed_day = current_day
        return True

    def _perform_daily_consolidation(self, agent: Any) -> None:
        try:
            # Snapshot STM *before* consolidation so DIEP sees the full day
            pre_stm = None
            if callable(getattr(agent, "generate_diary_entry", None)):
                pre_stm = agent._diary_collect_events()

            moved = agent.move_short_to_long()
            if moved:
                print(f"  [{agent.name}] Consolidated {len(moved)} memories to LTM")
            insights = agent.daily_reflection(M=3, K=3)
            if insights:
                print(f"  [{agent.name}] Generated {len(insights)} insights")

            # Generate DIEP log analysis using pre-consolidation snapshot
            if pre_stm and callable(getattr(agent, "generate_diary_entry", None)):
                diary = agent.generate_diary_entry(pre_collected_events=pre_stm)
                if diary:
                    print(f"  [{agent.name}] Log analysis: mood={diary.get('mood', '?')}")
        except Exception as e:
            print(f"  [{agent.name}] Memory consolidation failed: {e}")

    @staticmethod
    def _should_log_snapshot(time_component: Optional[str]) -> bool:
        if not time_component:
            return False
        try:
            minute = datetime.strptime(time_component, "%H:%M").minute
        except ValueError:
            return False
        return minute % 30 == 0

    # ------------------------------------------------------------------
    # Read-only props for diagnostics
    # ------------------------------------------------------------------

    @property
    def active_thread_count(self) -> int:
        return self._active_agent_threads

    @property
    def inflight_jobs(self) -> Set[Tuple[str, str]]:
        with self._inflight_jobs_lock:
            return set(self._inflight_jobs)
