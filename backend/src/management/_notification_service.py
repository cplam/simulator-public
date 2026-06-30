"""NotificationService – records time-unit notifications and distributes them to listeners."""
from __future__ import annotations

import queue
from collections import deque
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
import threading

class NotificationService:
    """Stores and distributes simulation time-unit notifications.

    Responsibilities:
    - Keep a rolling ring-buffer of the last 100 notifications.
    - Fan-out each notification to all registered ``queue.Queue`` listeners
      (e.g. SSE/WebSocket streams).
    - Provide snapshot access for late-joining listeners.
    """

    def __init__(self, manager: Any) -> None:
        self._manager = manager
        self._recent_notifications: deque = deque(maxlen=100)
        self._notification_listeners: List[queue.Queue] = []

        self._notification_lock = threading.RLock()  # To synchronize access to listeners and recent notifications

    # ------------------------------------------------------------------
    # Recording
    # ------------------------------------------------------------------

    def record(
        self,
        payload: dict,
        time_component: str,
        notified_agents: List[dict],
        failures: Optional[List[dict]] = None,
    ) -> None:
        """Append one notification entry and push it to all registered listeners."""
        delivered_at = (
            datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
        )
        entry: Dict[str, Any] = {
            "current_time": payload.get("current_time"),
            "time_component": time_component,
            "agent_count": len(notified_agents),
            "agents": notified_agents,
            "delivered_at": delivered_at,
        }
        if failures:
            entry["errors"] = failures
        raw_day_cycle = payload.get("day_cycle")
        if raw_day_cycle is not None:
            entry["day_cycle"] = raw_day_cycle

        listeners: List[queue.Queue]
        with self._notification_lock:
            self._recent_notifications.append(entry)
            listeners = list(self._notification_listeners)

        for q in listeners:
            try:
                q.put_nowait(entry)
            except queue.Full:
                q.get_nowait()
                q.put_nowait(entry)
                
    # ------------------------------------------------------------------
    # Listener management
    # ------------------------------------------------------------------

    def get_recent(self) -> List[dict]:
        """Return a snapshot of recent notification entries."""
        with self._notification_lock:
            return list(self._recent_notifications)

    def register_listener(self) -> queue.Queue:
        """Create and return a new listener queue pre-filled with recent history."""
        listener: queue.Queue = queue.Queue(maxsize=32)
        with self._notification_lock:
            self._notification_listeners.append(listener)
            snapshot = list(self._recent_notifications)
        for entry in snapshot:
            listener.put_nowait(entry)
        return listener

    def unregister_listener(self, listener: queue.Queue) -> None:
        """Remove *listener* from the distribution list."""
        with self._notification_lock:
            self._notification_listeners.remove(listener)

    def shutdown(self) -> None:
        """Drain listeners list and send a sentinel to each."""
        with self._notification_lock:
            listeners = list(self._notification_listeners)
            self._notification_listeners.clear()
        for q in listeners:
            q.put_nowait(None)

    # ------------------------------------------------------------------
    # Static helpers
    # ------------------------------------------------------------------

    @staticmethod
    def extract_time_component(current_time: Optional[str]) -> Optional[str]:
        """Parse 'YYYY-MM-DD HH:MM' or 'HH:MM' → 'HH:MM'; return None on failure."""
        if not isinstance(current_time, str):
            return None
        from datetime import datetime as _dt
        try:
            return _dt.strptime(current_time, "%Y-%m-%d %H:%M").strftime("%H:%M")
        except ValueError:
            parts = current_time.split(" ")
            if len(parts) == 2 and ":" in parts[1]:
                return parts[1]
            if ":" in current_time and len(current_time) == 5:
                return current_time
        return None
