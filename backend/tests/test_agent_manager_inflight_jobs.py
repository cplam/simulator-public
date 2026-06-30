import queue
import threading
import time

from backend.src.AgentManager import AgentManager


class _SandboxStub:
    def __init__(self):
        self.sandbox = {"notification_gap": "1"}

    def register_time_listener(self, events=None, maxsize=16):
        return queue.Queue(maxsize=maxsize)

    def unregister_time_listener(self, listener):
        return None

    def is_paused(self):
        return False


class _SlowAgent:
    def __init__(self, name: str):
        self.user_id = 1
        self.name = name
        self.handle_job_count = 0
        self.handle_continuous_count = 0
        self._release = threading.Event()

    def handle_job(self):
        self.handle_job_count += 1
        self._release.wait(timeout=0.3)

    def handle_continuous_job(self):
        self.handle_continuous_count += 1
        self._release.wait(timeout=0.3)

    def release(self):
        self._release.set()


def test_dispatch_deduplicates_inflight_agent_jobs():
    sandbox = _SandboxStub()
    agent = _SlowAgent("Inflight Agent")
    manager = AgentManager([agent], sandbox=sandbox)

    payload = {"current_time": "2026-01-01 08:00"}

    try:
        manager._dispatch_time_update(payload)
        manager._dispatch_time_update(payload)
        manager._dispatch_time_update(payload)

        time.sleep(0.05)

        assert agent.handle_job_count == 1
        assert agent.handle_continuous_count == 1

        agent.release()
        time.sleep(0.05)

        manager._dispatch_time_update(payload)
        time.sleep(0.05)

        assert agent.handle_job_count == 2
        assert agent.handle_continuous_count == 2
    finally:
        agent.release()
        manager.stop()
