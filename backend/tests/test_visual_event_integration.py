"""Integration tests for the visual-event → conversation pipeline.

These tests go through the REAL agent code:
    _tick_movement  →  decide_on_visual_event  →  invoke  →  MODEL (mocked)
    →  speak_to_others (real AgentTools method)  →  manager.send_message
    →  conversation stored in ConversationStore

Only the OpenAI API call (MODEL._get_message) is mocked to avoid network
access.  All other code paths are exercised with real Agent / Sandbox
objects loaded by the Flask application.
"""

from __future__ import annotations

import json
from datetime import timedelta
from unittest.mock import MagicMock, patch

import pytest


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _two_agents(sandbox):
    agents = getattr(sandbox, 'agent_objects', []) or []
    assert len(agents) >= 2, "Need ≥2 agents in sandbox"
    return agents[0], agents[1]


def _make_speak_tool_call(target_name: str, message: str = "Hey, how's it going?"):
    """Return a mock OpenAI message object that issues a speak_to_others tool call."""
    tc = MagicMock()
    tc.id = "fake_tc_speak_001"
    tc.function.name = "speak_to_others"
    tc.function.arguments = json.dumps({"others": target_name, "message": message})

    msg = MagicMock()
    msg.content = None
    msg.tool_calls = [tc]
    return msg


def _make_empty_msg(text: str = "ok"):
    """Return a mock OpenAI message with no tool calls (conversation complete)."""
    msg = MagicMock()
    msg.content = text
    msg.tool_calls = None
    return msg


def _mock_llm_speak_then_done(target_name: str):
    """Return a _get_message side_effect: first call speaks, subsequent calls are empty."""
    responses = [
        _make_speak_tool_call(target_name, f"Hi {target_name}! Saw you here."),
        _make_empty_msg(),
        _make_empty_msg(),  # safety – extra calls stay empty
    ]

    def _side_effect(self_llm, messages, tools, temperature):  # noqa: ANN001
        return responses.pop(0) if responses else _make_empty_msg()

    return _side_effect


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


class TestDecideOnVisualEventIntegration:
    """End-to-end: decide_on_visual_event goes through invoke → speak_to_others."""

    def test_skips_when_already_in_conversation(self, app, client):
        """decide_on_visual_event must be a no-op when conversation_state is active."""
        sandbox = app.config['SANDBOX']
        ag1, ag2 = _two_agents(sandbox)

        ag1.conversation_state = {
            'active': True,
            'conversation_id': 9999,
            'participants': [ag2.name],
        }

        invoke_calls: list = []
        original_invoke = ag1.invoke
        try:
            ag1.invoke = lambda *a, **kw: invoke_calls.append((a, kw))
            ag1.decide_on_visual_event([ag2])
        finally:
            ag1.invoke = original_invoke

        assert len(invoke_calls) == 0, (
            "invoke() must NOT be called when agent is already in a conversation"
        )

    def test_visual_event_builds_correct_context_while_moving(self, app, client):
        """decide_on_visual_event yields a prompt that includes movement context."""
        sandbox = app.config['SANDBOX']
        ag1, ag2 = _two_agents(sandbox)

        ag1.conversation_state = {'active': False}
        ag1.active_conversations = {}
        ag1.movement_state = {
            'active': True,
            'target_venue': 'library',
            'objective': 'study',
        }

        captured: dict = {}

        def mock_invoke(event, **kwargs):
            captured['event'] = event

        original_invoke = ag1.invoke
        try:
            ag1.invoke = mock_invoke
            ag1.decide_on_visual_event([ag2])
        finally:
            ag1.invoke = original_invoke

        assert 'event' in captured, "invoke was never called"
        assert 'library' in captured['event'], (
            f"Context should mention destination 'library', got: {captured['event'][:200]}"
        )
        assert ag2.name in captured['event'], (
            f"Prompt should mention the seen agent '{ag2.name}'"
        )

    def test_visual_event_creates_real_conversation(self, app, client):
        """Full pipeline: visual event → mocked LLM speaks → conversation created in store."""
        from src import LLM as llm_mod

        sandbox = app.config['SANDBOX']
        manager = sandbox.agent_manager
        manager.reset_conversations()

        ag1, ag2 = _two_agents(sandbox)

        # Place agents within vision range and set ag1 as moving
        ag1.current_position = [50, 50]
        ag2.current_position = [50, 52]
        ag1.movement_state = {
            'active': True,
            'target_venue': 'school',
            'objective': 'attend class',
        }
        # Ensure activity state is inactive to avoid get_activity_state errors
        ag1.activity_state = {
            'active': False, 'activity_name': None, 'duration': 0,
            'start_time': None, 'paused': False, 'elapsed_minutes': 0,
        }
        ag1.conversation_state = {'active': False}
        ag1.active_conversations = {}
        ag2.event_buffer = []

        with patch.object(
            llm_mod.LLM, '_get_message',
            _mock_llm_speak_then_done(ag2.name),
        ):
            ag1.decide_on_visual_event([ag2])

        # ag2 should have received the message in its buffer
        assert any(
            m.get('sender') == ag1.name for m in ag2.event_buffer
        ), (
            f"ag2 event_buffer should contain a message from {ag1.name}. "
            f"Buffer: {ag2.event_buffer}"
        )

        # ag1 should be registered in a conversation
        assert ag1.active_conversations, (
            f"{ag1.name} should be in at least one conversation after speaking. "
            f"active_conversations: {ag1.active_conversations}"
        )

    def test_visual_event_stationary_context(self, app, client):
        """decide_on_visual_event while stationary uses venue/activity as context."""
        sandbox = app.config['SANDBOX']
        ag1, ag2 = _two_agents(sandbox)

        ag1.conversation_state = {'active': False}
        ag1.active_conversations = {}
        ag1.movement_state = {'active': False, 'target_venue': None, 'objective': None}
        ag1.activity_state = {'active': True, 'activity_name': 'reading'}
        ag1.current_venue = {'area': 'library', 'facility': 'bookshelf'}

        captured: dict = {}

        def mock_invoke(event, **kwargs):
            captured['event'] = event

        original_invoke = ag1.invoke
        try:
            ag1.invoke = mock_invoke
            ag1.decide_on_visual_event([ag2])
        finally:
            ag1.invoke = original_invoke

        assert 'event' in captured, "invoke was never called"
        assert 'reading' in captured['event'].lower() or 'library' in captured['event'].lower(), (
            f"Context should mention activity or venue. Got: {captured['event'][:200]}"
        )


class TestTickMovementVisualEventTrigger:
    """_tick_movement must call decide_on_visual_event when an agent enters vision range."""

    def test_visual_event_can_cancel_movement_without_pathfind_crash(self, app, client):
        """If decide_on_visual_event cancels movement, _tick_movement should return cleanly."""
        sandbox = app.config['SANDBOX']
        ag1, ag2 = _two_agents(sandbox)

        ag1.current_position = [50, 50]
        ag2.current_position = [50, 51]
        ag1.last_seen_agents = []
        ag1.active_conversations = {}
        ag1.conversation_state = {'active': False}
        ag1.movement_state = {
            'active': True,
            'target_venue': 'park',
            'objective': 'walk',
        }
        ag1._target_position = [50, 60]
        ag1._movement_path_index = 0

        def mock_decide(_agents):
            ag1._target_position = None
            ag1.movement_state = {
                'active': False,
                'target_venue': None,
                'objective': None,
            }

        original_decide = ag1.decide_on_visual_event
        try:
            ag1.decide_on_visual_event = mock_decide
            with patch.object(ag1, 'get_visible_agents', return_value=[ag2]):
                with patch.object(sandbox.map, 'pathfind', side_effect=AssertionError('pathfind should not be called')):
                    ag1._tick_movement()
        finally:
            ag1.decide_on_visual_event = original_decide

        assert ag1._target_position is None
        assert ag1.movement_state.get('active') is False

    def test_newly_seen_agent_triggers_decide(self, app, client):
        """When _tick_movement advances and a new agent enters vision range,
        decide_on_visual_event should be called with that agent."""
        sandbox = app.config['SANDBOX']
        manager = sandbox.agent_manager
        manager.reset_conversations()

        ag1, ag2 = _two_agents(sandbox)

        # Place agents very close (within vision_radius=10)
        ag1.current_position = [50, 50]
        ag2.current_position = [50, 51]
        ag1.last_seen_agents = []       # ag2 not yet seen
        ag1.active_conversations = {}
        ag1.conversation_state = {'active': False}
        ag1.movement_state = {
            'active': True,
            'target_venue': 'park',
            'objective': 'walk',
        }
        ag1._target_position = [50, 60]
        ag1._movement_path_index = 0

        visual_event_calls: list = []

        def mock_decide(agents):
            visual_event_calls.extend(agents)

        original_decide = ag1.decide_on_visual_event
        try:
            ag1.decide_on_visual_event = mock_decide
            # Mock get_visible_agents to return ag2 (bypasses line-of-sight check on test map)
            with patch.object(ag1, 'get_visible_agents', return_value=[ag2]):
                # Also mock pathfind to return a trivial path so movement proceeds
                with patch.object(
                    sandbox.map,
                    'pathfind',
                    return_value=[[50, 50], [50, 51], [50, 52]],
                ):
                    ag1._tick_movement()
        finally:
            ag1.decide_on_visual_event = original_decide

        assert any(a.name == ag2.name for a in visual_event_calls), (
            f"decide_on_visual_event was not called with ag2. "
            f"Called with: {[a.name for a in visual_event_calls]}"
        )

    def test_already_seen_agent_does_not_retrigger(self, app, client):
        """An agent already in last_seen_agents must NOT trigger decide_on_visual_event again."""
        sandbox = app.config['SANDBOX']
        manager = sandbox.agent_manager

        ag1, ag2 = _two_agents(sandbox)

        ag1.current_position = [50, 50]
        ag2.current_position = [50, 51]
        ag1.last_seen_agents = [ag2]    # already seen ag2
        ag1.last_seen_agent_times = {ag2.name: sandbox.get_datetime()}
        ag1.movement_state = {
            'active': True,
            'target_venue': 'park',
            'objective': 'walk',
        }
        ag1._target_position = [50, 60]
        ag1._movement_path_index = 0
        ag1.active_conversations = {}
        ag1.conversation_state = {'active': False}

        visual_event_calls: list = []

        def mock_decide(agents):
            visual_event_calls.extend(agents)

        original_decide = ag1.decide_on_visual_event
        try:
            ag1.decide_on_visual_event = mock_decide
            with patch.object(ag1, 'get_visible_agents', return_value=[ag2]):
                with patch.object(
                    sandbox.map,
                    'pathfind',
                    return_value=[[50, 50], [50, 51], [50, 52]],
                ):
                    ag1._tick_movement()
        finally:
            ag1.decide_on_visual_event = original_decide

        assert len(visual_event_calls) == 0, (
            f"decide_on_visual_event should NOT be called for already-seen agents. "
            f"Called with: {[a.name for a in visual_event_calls]}"
        )

    def test_recently_seen_within_cooldown_does_not_retrigger(self, app, client):
        """An agent seen <10 minutes ago should not be added to newly_seen."""
        sandbox = app.config['SANDBOX']

        ag1, ag2 = _two_agents(sandbox)

        ag1.current_position = [50, 50]
        ag2.current_position = [50, 51]
        ag1.last_seen_agents = []
        ag1.last_seen_agent_times = {ag2.name: sandbox.get_datetime()}
        ag1.movement_state = {
            'active': True,
            'target_venue': 'park',
            'objective': 'walk',
        }
        ag1._target_position = [50, 60]
        ag1._movement_path_index = 0
        ag1.active_conversations = {}
        ag1.conversation_state = {'active': False}

        visual_event_calls: list = []

        def mock_decide(agents):
            visual_event_calls.extend(agents)

        original_decide = ag1.decide_on_visual_event
        try:
            ag1.decide_on_visual_event = mock_decide
            with patch.object(ag1, 'get_visible_agents', return_value=[ag2]):
                with patch.object(
                    sandbox.map,
                    'pathfind',
                    return_value=[[50, 50], [50, 51], [50, 52]],
                ):
                    ag1._tick_movement()
        finally:
            ag1.decide_on_visual_event = original_decide

        assert len(visual_event_calls) == 0, (
            "decide_on_visual_event should NOT be called when seen within cooldown. "
            f"Called with: {[a.name for a in visual_event_calls]}"
        )

    def test_seen_after_cooldown_retriggers(self, app, client):
        """An agent seen >=10 minutes ago should be added to newly_seen again."""
        sandbox = app.config['SANDBOX']

        ag1, ag2 = _two_agents(sandbox)

        ag1.current_position = [50, 50]
        ag2.current_position = [50, 51]
        ag1.last_seen_agents = []
        now_dt = sandbox.current_time
        eleven_minutes_ago = (now_dt - timedelta(minutes=11)).strftime('%Y-%m-%d %H:%M:%S')
        ag1.last_seen_agent_times = {ag2.name: eleven_minutes_ago}
        ag1.movement_state = {
            'active': True,
            'target_venue': 'park',
            'objective': 'walk',
        }
        ag1._target_position = [50, 60]
        ag1._movement_path_index = 0
        ag1.active_conversations = {}
        ag1.conversation_state = {'active': False}

        visual_event_calls: list = []

        def mock_decide(agents):
            visual_event_calls.extend(agents)

        original_decide = ag1.decide_on_visual_event
        try:
            ag1.decide_on_visual_event = mock_decide
            with patch.object(ag1, 'get_visible_agents', return_value=[ag2]):
                with patch.object(
                    sandbox.map,
                    'pathfind',
                    return_value=[[50, 50], [50, 51], [50, 52]],
                ):
                    ag1._tick_movement()
        finally:
            ag1.decide_on_visual_event = original_decide

        assert any(a.name == ag2.name for a in visual_event_calls), (
            "decide_on_visual_event should be called when cooldown has passed. "
            f"Called with: {[a.name for a in visual_event_calls]}"
        )
