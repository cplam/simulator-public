from datetime import timedelta

import pytest

from backend.src.Utils import TimeUtils
from backend.src.agent._constants import NEWLY_SEEN_COOLDOWN_MINUTES


def _pick_two_agents(sandbox):
    agents = getattr(sandbox, "agent_objects", []) or []
    assert len(agents) >= 2, "Need at least two agents for cooldown tests"
    return agents[0], agents[1]


def test_new_conversation_blocked_during_newly_seen_cooldown(app):
    sandbox = app.config["SANDBOX"]
    manager = sandbox.agent_manager
    manager.reset_conversations()

    ag1, ag2 = _pick_two_agents(sandbox)
    now = sandbox.get_datetime()

    ag1.last_seen_agent_times[ag2.name] = now
    ag2.last_seen_agent_times[ag1.name] = now

    with pytest.raises(ValueError, match="newly-seen cooldown"):
        manager.send_message(ag1.name, [ag2.name], "hello", 0)


def test_new_conversation_allowed_after_newly_seen_cooldown(app):
    sandbox = app.config["SANDBOX"]
    manager = sandbox.agent_manager
    manager.reset_conversations()

    ag1, ag2 = _pick_two_agents(sandbox)
    now_dt = TimeUtils.strptime(sandbox.get_datetime())
    assert now_dt is not None
    old_dt = now_dt - timedelta(minutes=NEWLY_SEEN_COOLDOWN_MINUTES + 1)
    old_time = old_dt.strftime("%Y-%m-%d %H:%M:%S")

    ag1.last_seen_agent_times[ag2.name] = old_time
    ag2.last_seen_agent_times[ag1.name] = old_time

    conv_id = manager.send_message(ag1.name, [ag2.name], "hello", 0)
    assert isinstance(conv_id, int)


def test_toolkit_layer_receives_cooldown_block_message(app):
    sandbox = app.config["SANDBOX"]
    manager = sandbox.agent_manager
    manager.reset_conversations()

    ag1, ag2 = _pick_two_agents(sandbox)
    now = sandbox.get_datetime()

    ag1.last_seen_agent_times[ag2.name] = now
    ag2.last_seen_agent_times[ag1.name] = now

    result = ag1.tools.speak_to_others([ag2.name], "hello")
    assert isinstance(result, str)
    assert "newly-seen cooldown" in result
