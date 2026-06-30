import queue
import threading
import time

from backend.src.agent._ticking import AgentTickingMixin
from backend.src.agent._constants import BUSY_TIMEOUT_SECONDS


class _DummyAgent(AgentTickingMixin):
    def __init__(self):
        self.name = "Dummy"
        self._lock = threading.RLock()
        self._busy = False
        self._busy_since = None
        self.event_buffer = queue.Queue()
        self.activity_state = {"active": False, "waiting": False}
        self._movement_ticks = 0
        self._activity_ticks = 0

    def _tick_movement(self):
        self._movement_ticks += 1

    def _tick_activity_progress(self):
        self._activity_ticks += 1

    def is_idle(self):
        return False

    def is_waiting(self):
        return False


def test_handle_continuous_job_recovers_from_stuck_busy_state():
    agent = _DummyAgent()
    agent._busy = True
    agent._busy_since = time.monotonic() - (BUSY_TIMEOUT_SECONDS + 1)

    agent.handle_continuous_job()

    assert agent._movement_ticks == 1
    assert agent._activity_ticks == 1
    assert agent._busy is False


def test_handle_continuous_job_skips_when_busy_without_timestamp():
    agent = _DummyAgent()
    agent._busy = True
    agent._busy_since = None

    agent.handle_continuous_job()

    assert agent._movement_ticks == 0
    assert agent._activity_ticks == 0
    assert agent._busy is True
