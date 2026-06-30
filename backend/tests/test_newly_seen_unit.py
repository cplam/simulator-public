from datetime import datetime

from src.agent._movement import AgentMovementMixin


class _DummyAgent(AgentMovementMixin):
    pass


def test_is_newly_seen_cooldown_unit():
    agent = _DummyAgent()
    agent.name = "Alice"
    agent.last_seen_agent_times = {}

    other = type("Other", (), {"name": "Bob"})()
    now = datetime(2026, 1, 1, 8, 0, 0)

    # Never seen before => newly seen
    assert agent._is_newly_seen(other, now) is True

    # Seen less than 10 minutes ago => not newly seen
    agent.last_seen_agent_times["Bob"] = "2026-01-01 07:55:01"
    assert agent._is_newly_seen(other, now) is False

    # Seen 10 minutes ago (or more) => newly seen again
    agent.last_seen_agent_times["Bob"] = "2026-01-01 07:50:00"
    assert agent._is_newly_seen(other, now) is True
