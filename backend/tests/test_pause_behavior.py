import sys
from pathlib import Path
from unittest.mock import MagicMock

REPO_ROOT = Path(__file__).resolve().parents[2]
ROOT = str(REPO_ROOT)
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from backend.src.Sandbox import Sandbox
from backend.src.AgentManager import AgentManager


def test_paused_state_blocks_agent_progress_dispatch():
    sandbox = Sandbox()
    original_paused = sandbox.is_paused()

    mock_agent = MagicMock()
    mock_agent.user_id = 999
    mock_agent.name = "Paused Guard Agent"

    manager = AgentManager([mock_agent], sandbox=sandbox)
    manager.notification_gap = 10**9

    try:
        payload = {"current_time": sandbox.get_current_time()}

        sandbox.set_paused(True)
        manager._dispatch_time_update(payload)
        assert mock_agent.handle_continuous_job.call_count == 0
        assert mock_agent.handle_job.call_count == 0

        sandbox.set_paused(False)
        manager._dispatch_time_update(payload)
        assert mock_agent.handle_continuous_job.call_count == 1
        assert mock_agent.handle_job.call_count == 0
    finally:
        manager.stop()
        sandbox.set_paused(original_paused)
