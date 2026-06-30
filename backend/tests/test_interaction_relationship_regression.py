from __future__ import annotations

import json
import os
import sys
from unittest.mock import MagicMock, call, patch

import pytest

# Ensure backend root on path
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from src.Agent import Agent
from src.SimulationLogger import AgentTrajectoryLogger
from src.agent._constants import DEFAULT_CONVERSATION_STATE, DEFAULT_RELATIONSHIP
from src.management._manager import AgentManager
from src.management._relationship_updater import RelationshipUpdater

os.environ.setdefault("SIM_DISABLE_EMBEDDINGS", "1")
os.environ.setdefault("SIM_DISABLE_AUTOPLAN", "1")

# Keep these regression tests focused on interaction logic rather than startup LLM calls.
Agent.restore_defaults = lambda self: None


class MockMap:
    def get_coordinate(self, area, facility):
        return [0, 0]

    def get_random_coordinate(self):
        return [1, 1]

    def is_position_in_bounds(self, x, y):
        return True

    def has_line_of_sight(self, a, b):
        return True


class MockManager:
    def __init__(self, agents=None, conversation=None):
        self._agents = {a.name: a for a in (agents or [])}
        self._conversation = conversation or {}

    def get_agent_by_name(self, name):
        return self._agents.get(name)

    def get_conversation_participants_by_id(self, conversation_id):
        conv = self._conversation if self._conversation.get("id") == conversation_id else {}
        return list(conv.get("participants", []))

    def get_conversation_by_id(self, conversation_id):
        if self._conversation.get("id") == conversation_id:
            return self._conversation
        return None


class MockSandbox:
    def __init__(self, manager=None):
        self.map = MockMap()
        self.agent_manager = manager or MockManager()
        self.sandbox = {"notification_gap": 1}

    def get_datetime(self):
        return "2026-04-03 10:00:00"

    def get_llm_time(self):
        return "10:00"

    def get_time(self):
        return "04-03 10:00"


def _make_agent(name: str = "Alice", sandbox: MockSandbox | None = None) -> Agent:
    sandbox = sandbox or MockSandbox()
    return Agent(name=name, user_id=1, sandbox=sandbox)


def test_end_conversation_updates_all_participants_relationships():
    alice = _make_agent("Alice")
    bob = _make_agent("Bob")
    charlie = _make_agent("Charlie")
    conversation = {
        "id": 7,
        "participants": ["Bob", "Charlie"],
        "active_participants": ["Bob", "Charlie"],
    }
    manager = MockManager([alice, bob, charlie], conversation=conversation)
    alice.sandbox.agent_manager = manager

    alice.conversation_state = {
        **DEFAULT_CONVERSATION_STATE,
        "active": True,
        "conversation_id": 7,
        "turn": 0,
    }
    alice.clear_conversation_events = MagicMock()
    alice._mark_agents_seen = MagicMock()
    alice.update_relationship_for = MagicMock(return_value=True)

    alice.end_conversation(7, reason="done")

    assert alice.update_relationship_for.call_args_list == [
        call("Bob", source="conversation_end"),
        call("Charlie", source="conversation_end"),
    ]


def test_do_activity_waits_only_for_known_or_active_people():
    alice = _make_agent("Alice")
    alice.create_memory_from_event = MagicMock()
    alice._end_moving = MagicMock()
    alice._start_activity = MagicMock()

    # Unknown person: blocked, no memory.
    blocked = alice.do_activity("study", 30, ["Charlie"])
    assert blocked is not None
    assert "Cannot wait for Charlie" in blocked
    alice.create_memory_from_event.assert_not_called()
    assert alice.activity_state["waiting"] is False

    # Known relationship: allowed, waiting memory is created.
    alice.relationships["Bob"] = DEFAULT_RELATIONSHIP.copy()
    result = alice.do_activity("study", 30, ["Bob"])
    assert result is None
    alice.create_memory_from_event.assert_called_once()
    assert alice.activity_state["waiting"] is True
    assert alice.activity_state["involved_agents"] == ["Bob"]


def test_sighting_memory_is_stored_and_resolve_hook_is_noop():
    alice = _make_agent("Alice")

    alice.create_sighting_memory(
        "Bob",
        context="While walking in Campus",
        is_known=False,
        seen_description="a young man of age 20-25",
    )

    stm = alice.memory_stream["short_term_memory"]
    assert len(stm) == 1
    mem = stm[0]
    assert mem["memory_kind"] == "sighting"
    assert "a young man of age 20-25" in mem["details"]
    assert mem["involved_agents"] == ["a young man of age 20-25"]
    assert "sighting_ref" not in mem
    assert "sighting_display_name" not in mem
    assert "sighting_is_unknown" not in mem
    assert "sighting_context" not in mem

    alice.relationships["Bob"] = DEFAULT_RELATIONSHIP.copy()
    alice.relationships["Bob"]["relationship_type"] = "friend"

    updated = alice.resolve_sighting_memories("Bob")
    assert updated == 0
    assert "a young man of age 20-25" in stm[0]["details"]
    assert stm[0]["involved_agents"] == ["a young man of age 20-25"]


def test_joint_activity_updates_known_and_skips_unknown_agents():
    alice = _make_agent("Alice")
    bob = _make_agent("Bob")
    charlie = _make_agent("Charlie")

    alice.relationships["Bob"] = DEFAULT_RELATIONSHIP.copy()
    # Charlie intentionally omitted to simulate a stranger.

    alice.update_relationship_for = MagicMock(return_value=True)
    alice.save_profile = MagicMock(return_value=True)
    alice.create_memory_from_event = MagicMock()

    manager = MockManager([alice, bob, charlie])
    updater = RelationshipUpdater(manager)

    updater.update_after_joint_activity(
        agent_name="Alice",
        activity_name="board game",
        venue={"area": "Campus", "facility": "Lounge"},
        co_located_agents=["Bob", "Charlie"],
    )

    alice.update_relationship_for.assert_has_calls(
        [
            call("Bob", source="joint_activity"),
            call("Charlie", source="joint_activity"),
        ]
    )
    assert alice.update_relationship_for.call_count == 2
    assert alice.create_memory_from_event.call_count == 2
    assert "Charlie" not in alice.relationships


def test_relationship_update_logs_structured_event():
    alice = _make_agent("Alice")
    alice.relationships["Bob"] = {
        **DEFAULT_RELATIONSHIP,
        "relationship_score": 0.5,
        "relationship_type": "Classmate",
        "information": "Bob is a student.",
        "collective memory description": "Met once.",
        "last_updated": "2026-04-01 10:00:00",
    }
    alice.memory_stream["short_term_memory"] = [
        {
            "timestamp": "2026-04-02 09:00:00",
            "details": "Had lunch with Bob.",
            "involved_agents": ["Bob"],
            "importance": 0.8,
            "happiness": 0.9,
        }
    ]

    with patch("src.agent._relationships.MODEL.system_prompting") as mock_prompt, patch.object(
        AgentTrajectoryLogger,
        "log_event",
    ) as mock_log_event, patch.object(alice, "save_profile"), patch.object(
        alice, "resolve_sighting_memories", return_value=0
    ):
        mock_prompt.return_value = json.dumps(
            {
                "relationship_score": 0.8,
                "relationship_type": "Close Friend",
                "information": "Bob is a student and a good friend.",
                "collective memory description": "Met once and had lunch.",
            }
        )

        updated = alice.update_relationship_for("Bob")

    assert updated is True
    assert alice.relationships["Bob"]["relationship_score"] == 0.8
    assert mock_log_event.call_count == 1
    _, kwargs = mock_log_event.call_args
    assert kwargs["event_type"] == "relationship_updated"
    assert kwargs["details"]["target"] == "Bob"
    assert kwargs["details"]["source"] == "memory_update"


def test_send_message_not_blocked_by_newly_seen_cooldown():
    sandbox = MockSandbox()
    alice = _make_agent("Alice", sandbox=sandbox)
    bob = _make_agent("Bob", sandbox=sandbox)

    manager = AgentManager([alice, bob], sandbox=sandbox)
    sandbox.agent_manager = manager

    # Simulate cooldown still active for both directions.
    alice.last_seen_agent_times["Bob"] = "2026-04-03 10:00:00"
    bob.last_seen_agent_times["Alice"] = "2026-04-03 10:00:00"

    conversation_id = manager.send_message("Alice", ["Bob"], "hello Bob", turn=0)

    assert isinstance(conversation_id, int)
    conv = manager.get_conversation_by_id(conversation_id)
    assert conv is not None
    assert set(conv.get("participants", [])) == {"Alice", "Bob"}


def test_newly_seen_cooldown_blocks_visibility():
    sandbox = MockSandbox()
    alice = _make_agent("Alice", sandbox=sandbox)
    bob = _make_agent("Bob", sandbox=sandbox)

    manager = AgentManager([alice, bob], sandbox=sandbox)
    sandbox.agent_manager = manager

    alice.current_position = [0, 0]
    bob.current_position = [0, 1]
    alice.vision_radius = 5

    # Cooldown active: Bob should be hidden from Alice's vision.
    alice.last_seen_agent_times["Bob"] = "2026-04-03 10:00:00"
    visible_now = [a.name for a in alice.get_visible_agents()]
    assert "Bob" not in visible_now

    # Cooldown elapsed: Bob should be visible again.
    alice.last_seen_agent_times["Bob"] = "2026-04-03 09:00:00"
    visible_later = [a.name for a in alice.get_visible_agents()]
    assert "Bob" in visible_later