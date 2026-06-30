import sys
import time
from pathlib import Path
from unittest.mock import MagicMock
from queue import Empty

REPO_ROOT = Path(__file__).resolve().parents[2]
ROOT = str(REPO_ROOT)
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from backend.src.Sandbox import Sandbox
from backend.src.AgentManager import AgentManager


def test_agent_manager_receives_time_notifications():
    sandbox = Sandbox()
    was_paused = sandbox.is_paused()
    sandbox.set_paused(True)

    try:
        mock_agent = MagicMock()
        mock_agent.user_id = 999
        mock_agent.name = "Test Agent"
        manager = AgentManager([mock_agent], sandbox=sandbox)

        manager.drain_time_notifications()

        unit_minutes = sandbox.get_time_unit_minutes()
        sandbox.fast_forward_minutes(unit_minutes)

        manager.drain_time_notifications(timeout=1.0)

        assert mock_agent.handle_job.call_count == 1
        forwarded_time = sandbox.get_current_time().split(" ")[1]
        called_time = mock_agent.handle_job.call_args[0][0]
        assert called_time == forwarded_time

        notifications = manager.get_recent_notifications()
        assert notifications, "Expected at least one notification entry"
        last_entry = notifications[-1]
        assert last_entry["time_component"] == called_time
        assert last_entry["agent_count"] == 1
        assert last_entry["agents"], "Agent list should not be empty"

        listener = manager.register_notification_listener()
        try:
            manager.drain_time_notifications()
            try:
                event = listener.get(timeout=0.5)
            except Empty:
                raise AssertionError("Listener did not receive notification")
            assert event["time_component"] == called_time
        finally:
            manager.unregister_notification_listener(listener)
    finally:
        manager.stop()
        sandbox.set_paused(was_paused)


def test_time_listener_survives_dispatch_exception():
    class _SandboxStub:
        def __init__(self):
            self.sandbox = {"notification_gap": "1"}
            self._q = None

        def register_time_listener(self, events=None, maxsize=16):
            import queue
            self._q = queue.Queue(maxsize=maxsize)
            return self._q

        def unregister_time_listener(self, listener):
            return None

        def is_paused(self):
            return False

    sandbox = _SandboxStub()
    manager = AgentManager([], sandbox=sandbox)

    calls = {"count": 0}

    def _flaky_dispatch(payload):
        calls["count"] += 1
        if calls["count"] == 1:
            raise RuntimeError("synthetic dispatch failure")

    manager._dispatch_time_update = _flaky_dispatch

    try:
        manager.start()
        assert manager._listener_thread is not None
        assert manager._listener_thread.is_alive()

        assert sandbox._q is not None
        sandbox._q.put({"current_time": "2026-01-01 08:00", "event_type": "time_unit"})
        sandbox._q.put({"current_time": "2026-01-01 08:30", "event_type": "time_unit"})

        for _ in range(40):
            if calls["count"] >= 2:
                break
            time.sleep(0.02)

        assert calls["count"] >= 2
        assert manager._listener_thread is not None
        assert manager._listener_thread.is_alive()
    finally:
        manager.stop()
