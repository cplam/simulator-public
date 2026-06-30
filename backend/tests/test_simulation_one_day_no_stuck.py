import math
import os
import time
import importlib

from backend.src.Sandbox import Sandbox
from backend.src.Utils import TimeUtils


class _FastModel:
    def single_prompting(self, *args, **kwargs):
        return "0.3"

    def system_prompting(self, *args, **kwargs):
        return ""

    def history_prompting(self, *args, **kwargs):
        return ""


def _safe_reset_sandbox_singleton() -> None:
    existing = Sandbox.get_instance()
    if existing is None:
        return
    try:
        existing.agent_manager.stop()
    except Exception:
        pass
    try:
        existing.shutdown()
    except Exception:
        pass
    Sandbox._instance = None


def test_simulation_runs_one_day_without_stuck(monkeypatch):
    os.environ.setdefault("SIM_DISABLE_EMBEDDINGS", "1")

    agent_module = importlib.import_module("backend.src.Agent")

    monkeypatch.setattr(agent_module, "MODEL", _FastModel())

    def _quick_plan(self, return_prompt=False):
        self.todo = "- quick todo"
        if return_prompt:
            return self.todo, {"system": "", "user": ""}
        return self.todo

    monkeypatch.setattr(agent_module.Agent, "plan_todo_list", _quick_plan)

    _safe_reset_sandbox_singleton()
    sandbox = Sandbox()
    manager = sandbox.agent_manager

    try:
        start_dt = TimeUtils.strptime(sandbox.get_datetime())
        assert start_dt is not None

        step_minutes = max(1, int(sandbox.get_time_unit_minutes()))
        total_steps = int(math.ceil((24 * 60) / step_minutes))

        observed_peak_threads = 0
        for i in range(total_steps):
            sandbox.fast_forward_minutes(step_minutes)
            time.sleep(0.02)

            if (i + 1) % 6 == 0:
                assert manager._listener_thread is not None
                assert manager._listener_thread.is_alive()

            observed_peak_threads = max(observed_peak_threads, manager._active_agent_threads)

        # Give background jobs time to drain
        for _ in range(80):
            if manager._active_agent_threads == 0:
                break
            time.sleep(0.05)

        end_dt = TimeUtils.strptime(sandbox.get_datetime())
        assert end_dt is not None

        elapsed_minutes = (end_dt - start_dt).total_seconds() / 60.0
        assert elapsed_minutes >= 24 * 60

        assert manager._listener_thread is not None
        assert manager._listener_thread.is_alive()
        assert manager._active_agent_threads == 0
        assert observed_peak_threads <= max(24, len(manager.agents) * 4)
        assert manager.get_recent_notifications()
    finally:
        manager.stop()
        sandbox.shutdown()
        Sandbox._instance = None
