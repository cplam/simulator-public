from __future__ import annotations

import queue
import threading
from datetime import datetime, timedelta, timezone
from typing import TYPE_CHECKING, Any, Dict, Iterable, List, Optional, Set, Tuple

from .Utils import TimeUtils

if TYPE_CHECKING:
    from .Sandbox import Sandbox


_SUPPORTED_EVENTS = {"time", "time_unit"}


class SandboxTimer:
    """Manage continuous simulation time and listener notifications for the sandbox."""

    def __init__(self, sandbox: "Sandbox") -> None:
        self._sandbox = sandbox
        self._lock = sandbox._lock
        self._listeners: List[Tuple[queue.Queue, Set[str]]] = []
        self._time_unit_events: List[datetime] = []
        self._stop_event = threading.Event()
        self._continuous_thread: Optional[threading.Thread] = None
        self._last_real_update: datetime = datetime.now(timezone.utc)
        self._weather_buffer_minutes: float = 0.0
        self._broadcast_elapsed: float = 0.0
        self._needs_broadcast: bool = True
        self._last_time_unit_index: Optional[int] = None
        self._simulation_speed: float = 60.0
        self._minimum_tick_seconds: float = 0.2
        self._broadcast_interval: float = 0.5
        self.apply_config()
        self._last_time_unit_index = self._compute_time_unit_index(self._sandbox.current_time)
        self._notification_counter = 0


    # ---- lifecycle -------------------------------------------------
    def apply_config(self) -> None:
        cfg = self._sandbox.sandbox if isinstance(self._sandbox.sandbox, dict) else {}
        self._simulation_speed = float(cfg.get("simulation_speed", 60.0))
        self._minimum_tick_seconds = max(0.05, float(cfg.get("minimum_tick_seconds", 0.2)))
        interval_ms = float(cfg.get("time_broadcast_interval_ms", 500))
        self._broadcast_interval = max(0.1, interval_ms / 1000.0)

    def start(self) -> None:
        if self._continuous_thread and self._continuous_thread.is_alive():
            return
        self._stop_event.clear()
        thread = threading.Thread(target=self._continuous_loop, name="sandbox-continuous-time", daemon=True)
        self._continuous_thread = thread
        thread.start()

    def stop(self) -> None:
        self._stop_event.set()
        thread = self._continuous_thread
        if thread and thread.is_alive():
            thread.join(timeout=1.0)
        self._continuous_thread = None

    # ---- public API ------------------------------------------------
    def advance_one_unit(self) -> str:
        return self.fast_forward_minutes(self._sandbox.time_unit_minutes)

    def fast_forward_minutes(self, minutes: float) -> str:
        return self.fast_forward_seconds(minutes * 60.0)

    def fast_forward_seconds(self, seconds: float) -> str:
        with self._lock:
            sec = max(0.0, float(seconds))
            if sec > 0:
                self._advance_sim_seconds_locked(sec)
                self._broadcast_time_locked()
                self._broadcast_elapsed = 0.0
            self._last_real_update = datetime.now(timezone.utc)
            return self._build_time_payload_locked()["current_time"]

    def set_paused(self, paused: bool) -> bool:
        with self._lock:
            self._sandbox.paused = bool(paused)
            self._sandbox.sandbox["paused"] = self._sandbox.paused
            self._last_real_update = datetime.now(timezone.utc)
            self._needs_broadcast = True
            self._broadcast_time_locked()
            self._broadcast_elapsed = 0.0
            return self._sandbox.paused

    def toggle_paused(self) -> bool:
        return self.set_paused(not self._sandbox.paused)

    def get_time_state(self) -> Dict[str, Any]:
        with self._lock:
            return dict(self._build_time_payload_locked())

    def register_time_listener(self, events: Optional[Iterable[str]] = None, maxsize: int = 16) -> queue.Queue:
        """Return a queue that receives payloads tagged by event_type."""
        listener = queue.Queue(maxsize=maxsize)
        event_set = self._normalize_events(events)
        with self._lock:
            self._listeners.append((listener, event_set))
            if "time" in event_set:
                try:
                    payload = self._payload_with_type(self._build_time_payload_locked(), "time")
                    listener.put_nowait(payload)
                except queue.Full:
                    pass
        return listener

    def unregister_time_listener(self, listener: queue.Queue) -> None:
        with self._lock:
            self._listeners = [(q, ev) for (q, ev) in self._listeners if q is not listener]

    def on_sandbox_reset(self) -> None:
        with self._lock:
            self.apply_config()
            self._weather_buffer_minutes = 0.0
            self._broadcast_elapsed = 0.0
            self._needs_broadcast = True
            self._last_real_update = datetime.now(timezone.utc)
            self._time_unit_events.clear()
            self._last_time_unit_index = self._compute_time_unit_index(self._sandbox.current_time)
            self._broadcast_time_locked()

    # ---- internal helpers -----------------------------------------
    def _continuous_loop(self) -> None:
        while not self._stop_event.is_set():
            if self._stop_event.wait(self._minimum_tick_seconds):
                break
            now = datetime.now(timezone.utc)
            with self._lock:
                real_delta = (now - self._last_real_update).total_seconds()
                if real_delta < 0:
                    real_delta = 0.0
                self._last_real_update = now
                if not self._sandbox.paused and real_delta > 0:
                    sim_seconds = real_delta * self._simulation_speed
                    if sim_seconds > 0:
                        self._advance_sim_seconds_locked(sim_seconds)
                self._broadcast_elapsed += real_delta
                if self._broadcast_elapsed >= self._broadcast_interval or self._needs_broadcast:
                    self._broadcast_elapsed = 0.0
                    self._broadcast_time_locked()

    def _advance_sim_seconds_locked(self, sim_seconds: float) -> None:
        delta = timedelta(seconds=sim_seconds)
        previous_time = self._sandbox.current_time or datetime.now()
        new_time = previous_time + delta
        self._sandbox.current_time = new_time
        self._sandbox.sandbox["current_time"] = TimeUtils.format_short_time(new_time)
        self._sandbox.sandbox["paused"] = self._sandbox.paused
        self._schedule_time_unit_events_locked(previous_time, new_time)
        self._weather_buffer_minutes += sim_seconds / 60.0
        weather_interval = 10.0  # weather only updates every 10 game-minutes
        if weather_interval > 0:
            steps = int(self._weather_buffer_minutes // weather_interval)
            if steps > 0:
                for _ in range(steps):
                    self._sandbox.weather_model.step(self._sandbox.current_time)
                self._weather_buffer_minutes -= steps * weather_interval
        self._needs_broadcast = True

    def _broadcast_time_locked(self) -> None:
        unit_payloads: List[Dict[str, Any]] = []
        if self._time_unit_events:
            for dt in self._time_unit_events:
                unit_payloads.append(self._payload_with_type(self._build_time_payload_for_dt(dt), "time_unit"))
            self._time_unit_events.clear()
        for payload in unit_payloads:
            self._publish(payload, "time_unit")
        time_payload = self._payload_with_type(self._build_time_payload_locked(), "time")
        self._publish(time_payload, "time")
        self._needs_broadcast = False

    def _build_time_payload_locked(self) -> Dict[str, Any]:
        current = self._sandbox.current_time or datetime.now()
        if current.tzinfo is None:
            aware_current = current.replace(tzinfo=timezone.utc)
        else:
            aware_current = current.astimezone(timezone.utc)
        day_cycle = self._sandbox.weather_model.get_day_cycle_info(aware_current)
        return {
            "current_time": TimeUtils.format_short_time(current),
            "current_time_iso": aware_current.isoformat(),
            "paused": self._sandbox.paused,
            "time_unit_minutes": self._sandbox.time_unit_minutes,
            "simulation_speed": self._simulation_speed,
            "current_time_epoch_ms": int(aware_current.timestamp() * 1000),
            "day_cycle": day_cycle,
        }

    def _build_time_payload_for_dt(self, dt: datetime) -> Dict[str, Any]:
        if dt.tzinfo is None:
            aware_dt = dt.replace(tzinfo=timezone.utc)
        else:
            aware_dt = dt.astimezone(timezone.utc)
        day_cycle = self._sandbox.weather_model.get_day_cycle_info(aware_dt)
        return {
            "current_time": TimeUtils.format_short_time(dt),
            "current_time_iso": aware_dt.isoformat(),
            "paused": self._sandbox.paused,
            "time_unit_minutes": self._sandbox.time_unit_minutes,
            "simulation_speed": self._simulation_speed,
            "current_time_epoch_ms": int(aware_dt.timestamp() * 1000),
            "day_cycle": day_cycle,
        }

    def _schedule_time_unit_events_locked(self, previous_dt: datetime, new_dt: datetime) -> None:
        minutes = self._sandbox.time_unit_minutes
        if minutes <= 0:
            return
        prev_index = self._compute_time_unit_index(previous_dt)
        new_index = self._compute_time_unit_index(new_dt)
        if prev_index is None or new_index is None:
            return
        if self._last_time_unit_index is None:
            self._last_time_unit_index = prev_index
        if prev_index > self._last_time_unit_index:
            self._last_time_unit_index = prev_index
        if new_index <= self._last_time_unit_index:
            return
        start_idx = max(self._last_time_unit_index + 1, 0)
        base = self._sandbox.starting_time if isinstance(self._sandbox.starting_time, datetime) else previous_dt
        for idx in range(start_idx, new_index + 1):
            boundary_dt = base + timedelta(minutes=idx * minutes)
            if boundary_dt <= previous_dt:
                continue
            if boundary_dt > new_dt:
                break
            self._time_unit_events.append(boundary_dt)
        self._last_time_unit_index = new_index

    def _compute_time_unit_index(self, dt: Optional[datetime]) -> Optional[int]:
        if not isinstance(dt, datetime):
            return None
        minutes = self._sandbox.time_unit_minutes
        if minutes <= 0:
            return None
        base = self._sandbox.starting_time or dt
        delta = dt - base
        total_minutes = delta.total_seconds() / 60.0
        return int(total_minutes // minutes)

    def _publish(self, payload: Dict[str, Any], event_type: str) -> None:
        enriched_payload = self._payload_with_type(payload, event_type)
        for listener, events in list(self._listeners):
            if events and event_type not in events:
                continue
            try:
                listener.put_nowait(enriched_payload)
            except queue.Full:
                listener.get_nowait()
                listener.put_nowait(enriched_payload)

    @staticmethod
    def _payload_with_type(payload: Dict[str, Any], event_type: str) -> Dict[str, Any]:
        enriched = dict(payload)
        enriched["event_type"] = event_type
        return enriched

    @staticmethod
    def _normalize_events(events: Optional[Iterable[str]]) -> Set[str]:
        if events is None:
            return {"time"}
        if isinstance(events, str):
            raw = {events}
        else:
            raw = {evt for evt in events}
        if "all" in raw:
            return set(_SUPPORTED_EVENTS)
        filtered = {evt for evt in raw if evt in _SUPPORTED_EVENTS}
        return filtered or {"time"}
