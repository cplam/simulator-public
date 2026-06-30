from unittest.mock import MagicMock
import time

from src.AgentManager import AgentManager
from src.management._simulation_engine import SimulationEngine


class _SandboxStub:
    def __init__(self, paused: bool = False, notification_gap: int = 1):
        self._paused = paused
        self.sandbox = {"notification_gap": notification_gap}

    def is_paused(self):
        return self._paused


def _wait_for(condition, timeout: float = 1.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        if condition():
            return True
        time.sleep(0.01)
    return condition()


def test_time_event_only_triggers_continuous_job():
    sandbox = _SandboxStub(paused=False, notification_gap=1)
    agent = MagicMock()
    agent.name = "Tester"
    agent.user_id = 999

    manager = AgentManager([agent], sandbox=sandbox)
    try:
        manager.engine._dispatch_time_update(
            {"event_type": "time", "current_time": "2026-01-01 08:00"}
        )

        assert _wait_for(lambda: agent.handle_continuous_job.call_count == 1)
        assert agent.handle_job.call_count == 0
    finally:
        manager.stop()


def test_time_unit_event_only_triggers_handle_job():
    sandbox = _SandboxStub(paused=False, notification_gap=1)
    agent = MagicMock()
    agent.name = "Tester"
    agent.user_id = 999

    manager = AgentManager([agent], sandbox=sandbox)
    try:
        manager.engine._dispatch_time_update(
            {"event_type": "time_unit", "current_time": "2026-01-01 08:00"}
        )

        assert _wait_for(lambda: agent.handle_job.call_count == 1)
        assert agent.handle_continuous_job.call_count == 0
    finally:
        manager.stop()


def test_snapshot_is_only_logged_every_thirty_in_game_minutes():
    manager = MagicMock()
    manager.sandbox = _SandboxStub(paused=False, notification_gap=1)
    manager.agents = []
    engine = SimulationEngine(manager)

    assert engine._should_log_snapshot("00:00") is True
    assert engine._should_log_snapshot("00:29") is False
    assert engine._should_log_snapshot("00:30") is True
    assert engine._should_log_snapshot("00:59") is False
    assert engine._should_log_snapshot(None) is False
