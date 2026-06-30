import pytest
import threading


def _pick_two_agents(sandbox):
    agents = getattr(sandbox, 'agent_objects', []) or []
    assert len(agents) >= 2, "Need at least two agents for conversation tests"
    return agents[0], agents[1]


def _pick_three_agents(sandbox):
    agents = getattr(sandbox, 'agent_objects', []) or []
    if len(agents) < 3:
        pytest.skip("Need at least three agents for group conversation tests")
    return agents[0], agents[1], agents[2]


def test_conversation_grouped_under_single_id(app, client):
    sandbox = app.config['SANDBOX']
    manager = sandbox.agent_manager
    manager.reset_conversations()

    ag1, ag2 = _pick_two_agents(sandbox)
    manager.send_message(ag1.name, ag2.name, "hello")
    manager.send_message(ag2.name, ag1.name, "hi back")

    resp = client.get(f"/api/agent/conversations?participants={ag1.name},{ag2.name}")
    assert resp.status_code == 200
    data = resp.json['data']
    assert data['count'] == 1

    conv = data['conversations'][0]
    assert conv['message_count'] == 2
    assert {m['conversation_id'] for m in conv['messages']} == {conv['id']}
    assert {m['sender'] for m in conv['messages']} == {ag1.name, ag2.name}

def test_concurrent_conversation_starts(app, client):
    """Test that simultaneous message sends are grouped under one conversation."""
    sandbox = app.config['SANDBOX']
    manager = sandbox.agent_manager
    manager.reset_conversations()

    ag1, ag2 = _pick_two_agents(sandbox)

    # Simulate race condition: both agents try to start conversation at same time
    results = {'conv_id_1': None, 'conv_id_2': None}

    def agent1_speaks():
        results['conv_id_1'] = manager.send_message(ag1.name, ag2.name, "Hi from agent1!")

    def agent2_speaks():
        results['conv_id_2'] = manager.send_message(ag2.name, ag1.name, "Hi from agent2!")

    # Launch both threads simultaneously
    t1 = threading.Thread(target=agent1_speaks)
    t2 = threading.Thread(target=agent2_speaks)
    t1.start()
    t2.start()
    t1.join()
    t2.join()

    # Both should return the same conversation ID
    assert results['conv_id_1'] == results['conv_id_2'], \
        f"Expected same conversation ID, got {results['conv_id_1']} and {results['conv_id_2']}"

    # Verify via API: should have exactly 1 conversation with 2 messages
    resp = client.get(f"/api/agent/conversations?participants={ag1.name},{ag2.name}")
    assert resp.status_code == 200
    data = resp.json['data']
    assert data['count'] == 1, f"Expected 1 conversation, got {data['count']}"

    conv = data['conversations'][0]
    assert conv['message_count'] == 2
    assert conv['id'] == results['conv_id_1']

    # Both messages should be under the same conversation ID
    msg_conv_ids = {m['conversation_id'] for m in conv['messages']}
    assert len(msg_conv_ids) == 1
    assert msg_conv_ids.pop() == conv['id']


# ── Group conversation tests ────────────────────────────────────────────────


def test_group_ends_when_penultimate_leaves(app, client):
    """When the second-to-last agent leaves a 2-party conversation it should end."""
    sandbox = app.config['SANDBOX']
    manager = sandbox.agent_manager
    manager.reset_conversations()

    ag1, ag2 = _pick_two_agents(sandbox)

    conv_id = manager.send_message(ag1.name, ag2.name, "hello")

    # ag2 leaves — only ag1 would remain, so the conversation must end
    result = manager.participant_left(conv_id, ag2.name)
    assert result is True

    conv = manager._conversations_by_id[conv_id]
    assert conv["ended_at"] is not None, "Conversation should be marked ended when only 1 participant remains"


def test_addressed_to_field_stored(app, client):
    """addressed_to value passed to send_message must be stored on the message record."""
    sandbox = app.config['SANDBOX']
    manager = sandbox.agent_manager
    manager.reset_conversations()

    ag1, ag2 = _pick_two_agents(sandbox)

    conv_id = manager.send_message(
        ag1.name, ag2.name, "hi specifically", addressed_to=ag2.name
    )
    assert isinstance(conv_id, int)

    conv = manager._conversations_by_id[conv_id]
    assert len(conv["messages"]) == 1
    msg = conv["messages"][0]
    assert msg.get("addressed_to") == ag2.name, (
        f"Expected addressed_to={ag2.name!r}, got {msg.get('addressed_to')!r}"
    )

def test_leave_specific_conversation(app, client):
    """Agent leaves one conversation while staying in another."""
    sandbox = app.config['SANDBOX']
    manager = sandbox.agent_manager
    manager.reset_conversations()

    ag1, ag2, ag3 = _pick_three_agents(sandbox)

    # ag1 starts two conversations
    conv_id_1 = manager.send_message(ag1.name, ag2.name, "conversation 1")
    conv_id_2 = manager.send_message(ag1.name, ag3.name, "conversation 2")


    # ag1 leaves conversation 1
    ag1.end_conversation(conv_id_1, reason="test")



def test_auto_leave_on_distance(app, client):
    """end_conversation + participant_left; if only 1 remains the conv ends."""
    sandbox = app.config['SANDBOX']
    manager = sandbox.agent_manager
    manager.reset_conversations()
    ag1, ag2 = _pick_two_agents(sandbox)
    conv_id = manager.send_message(ag1.name, ag2.name, "chat")
    ag1._add_conversation(conv_id, [ag1.name, ag2.name])
    # Simulate auto-leave (distance check triggered)
    ag1.end_conversation(conv_id, reason="out_of_range")
    assert conv_id not in ag1.active_conversations
    assert not ag1.is_having_conversation()
    conv = manager._conversations_by_id[conv_id]
    assert conv.get('ended_at') is not None, "Conv should end when only 1 participant remains"


def test_last_agent_state_cleaned_during_2party_leave(app, client):
    """
    When the second participant leaves a 1-on-1 conversation the first participant's
    state must also be cleaned up (same code path, simpler case).
    """
    sandbox = app.config['SANDBOX']
    manager = sandbox.agent_manager
    manager.reset_conversations()

    ag1, ag2 = _pick_two_agents(sandbox)

    conv_id = manager.send_message(ag1.name, ag2.name, "hello")
    ag1._add_conversation(conv_id, [ag1.name, ag2.name])
    ag2._add_conversation(conv_id, [ag1.name, ag2.name])

    # ag2 leaves; ag1 is the last remaining agent
    manager.participant_left(conv_id, ag2.name)

    conv = manager._conversations_by_id[conv_id]
    assert conv.get("ended_at") is not None

    assert conv_id not in ag1.active_conversations, \
        "ag1 must not retain ended conversation in active_conversations"
    assert not ag1.is_having_conversation(), "ag1 should be idle after conversation ends"
    assert conv_id not in manager._agent_conversations.get(ag1.name, set()), \
        "_agent_conversations index must be updated for ag1"


# ── Bug-fix regression tests ─────────────────────────────────────────────────


def test_distance_departure_in_group_only_removes_one_agent(app, client):
    """
    Bug 2 regression: when invoke()'s distance check fires for agent C in a 3-way
    group conversation, end_conversation (participant_left) is used, so the group
    continues for A and B.  The old code called manager.end_conversation() which
    would have killed the entire conversation.
    """
    sandbox = app.config['SANDBOX']
    manager = sandbox.agent_manager
    manager.reset_conversations()

    ag1, ag2, ag3 = _pick_three_agents(sandbox)

    # Build a 3-agent group and register it on all agent objects
    conv_id = manager.send_message(ag1.name, ag2.name, "group start")
    manager.add_participant_to_conversation(conv_id, ag3.name)
    ag1._add_conversation(conv_id, [ag1.name, ag2.name, ag3.name])
    ag2._add_conversation(conv_id, [ag1.name, ag2.name, ag3.name])
    ag3._add_conversation(conv_id, [ag1.name, ag2.name, ag3.name])

    # Simulate what invoke()'s distance check now does for ag3:
    # end_conversation (which calls participant_left), NOT manager.end_conversation
    ag3.end_conversation(conv_id, reason="distance")

    conv = manager._conversations_by_id[conv_id]

    # Conversation must still be active for ag1 and ag2
    assert conv.get("ended_at") is None, \
        "Group conversation must NOT end when only one distant participant leaves"
    assert set(conv.get("active_participants", [])) == {ag1.name, ag2.name}, \
        "active_participants should be ag1 and ag2 after ag3 leaves"

    # ag3's state must be cleaned up
    assert conv_id not in ag3.active_conversations, \
        "ag3 must not retain the conversation it just left"

    # ag1 and ag2 still registered in conversation index
    assert conv_id in manager._agent_conversations.get(ag1.name, set()), \
        "ag1 should still be tracked in the conversation"
    assert conv_id in manager._agent_conversations.get(ag2.name, set()), \
        "ag2 should still be tracked in the conversation"


def test_auto_leave_distance_check_group_partial(app, client):
    """
    Bug 2 regression: auto-leave in handle_continuous_job fires for C (out of range)
    but A and B remain close to each other.  The conversation must survive and only
    C should be removed.
    """
    import math
    sandbox = app.config['SANDBOX']
    manager = sandbox.agent_manager
    manager.reset_conversations()

    ag1, ag2, ag3 = _pick_three_agents(sandbox)

    # Place ag1 and ag2 adjacent so they are always in each other's vision
    ag1.current_position = (10, 10)
    ag2.current_position = (11, 10)
    # Place ag3 very far away so it's out of everyone's range
    ag3.current_position = (9999, 9999)

    # Set a small vision radius so distance matters
    for ag in (ag1, ag2, ag3):
        ag.vision_radius = 20

    # Build 3-agent group
    conv_id = manager.send_message(ag1.name, ag2.name, "group start")
    manager.add_participant_to_conversation(conv_id, ag3.name)
    ag1._add_conversation(conv_id, [ag1.name, ag2.name, ag3.name])
    ag2._add_conversation(conv_id, [ag1.name, ag2.name, ag3.name])
    ag3._add_conversation(conv_id, [ag1.name, ag2.name, ag3.name])

    # Simulate ag3's auto-leave distance check triggering
    # ag3 is far from both ag1 and ag2 → _in_range = False → ag3 leaves
    _conv_state = ag3.active_conversations.get(conv_id, {})
    _others = [p for p in _conv_state.get('participants', []) if p != ag3.name]
    _in_range = any(
        (lambda _a: _a is not None and
         getattr(_a, 'current_position', None) is not None and
         math.dist(ag3.current_position, _a.current_position) <= ag3.vision_radius)(
            manager.get_agent_by_name(p)
        )
        for p in _others
    )
    assert not _in_range, "ag3 should be out of range of both ag1 and ag2"

    ag3.end_conversation(conv_id, reason='out_of_range')

    conv = manager._conversations_by_id[conv_id]

    # Group must survive for ag1 + ag2
    assert conv.get("ended_at") is None, \
        "Group conversation must remain active when the distant agent auto-leaves"
    assert set(conv.get("active_participants", [])) == {ag1.name, ag2.name}
    assert conv_id not in ag3.active_conversations

    # A system leave message should be present
    sys_msgs = [m for m in conv.get("messages", []) if m.get("system")]
    assert any(ag3.name in m["message"] for m in sys_msgs), \
        "System leave message should appear in group conversation history"


def test_participant_left_system_message_in_history(app, client):
    """
    Bug 1 regression: when a participant leaves a group conversation that continues,
    a system message '[X has left the conversation]' must be injected into the
    conversation message history so remaining agents can see it on next invoke.
    """
    sandbox = app.config['SANDBOX']
    manager = sandbox.agent_manager
    manager.reset_conversations()

    ag1, ag2, ag3 = _pick_three_agents(sandbox)

    conv_id = manager.send_message(ag1.name, ag2.name, "group start")
    manager.add_participant_to_conversation(conv_id, ag3.name)

    msg_count_before = len(manager._conversations_by_id[conv_id].get("messages", []))

    # ag3 leaves while ag1+ag2 remain
    manager.participant_left(conv_id, ag3.name)

    conv = manager._conversations_by_id[conv_id]
    messages = conv.get("messages", [])

    assert len(messages) > msg_count_before, "A system message must be added when participant leaves"

    last_msg = messages[-1]
    assert last_msg.get("system") is True, "Leave message must be flagged as system=True"
    assert ag3.name in last_msg["message"], "Leave message must mention the departing agent"
    assert last_msg["sender"] == "system"
