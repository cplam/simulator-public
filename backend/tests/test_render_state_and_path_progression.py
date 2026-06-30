import pytest

from src.Sandbox import Sandbox


@pytest.fixture
def sandbox():
    sb = Sandbox()
    sb.set_paused(True)
    return sb


def test_render_state_endpoint_returns_batched_positions(client):
    resp = client.get('/api/agent/render-state')
    assert resp.status_code == 200

    payload = resp.json.get('data')
    assert isinstance(payload, list)
    assert len(payload) > 0

    sample = payload[0]
    assert 'user_id' in sample
    assert 'name' in sample
    assert 'action_state' in sample
    assert 'action_icon' in sample
    assert 'current_position' in sample

    pos = sample['current_position']
    assert isinstance(pos, list)
    assert len(pos) == 2
    assert all(isinstance(v, (int, float)) for v in pos)


def test_tick_movement_reuses_existing_path_and_advances_on_path(sandbox):
    agent = sandbox.agents_by_name.get('Ada')
    assert agent is not None

    # Avoid social-interruption side effects in this stress test.
    agent.get_visible_agents = lambda: []
    agent.decide_on_visual_event = lambda _agents: None

    agent.move_to_area('basketball_court', 'Basketball Court', 'test movement')
    if len(agent._movement_path) <= 2:
        pytest.skip('Path too short for progression test')

    original_pathfind = sandbox.map.pathfind
    calls = {'count': 0}

    def wrapped_pathfind(start, end):
        calls['count'] += 1
        return original_pathfind(start, end)

    sandbox.map.pathfind = wrapped_pathfind

    try:
        previous_idx = agent._movement_path_index
        for _ in range(8):
            if not agent.is_moving():
                break
            agent.handle_continuous_job()
            assert agent._movement_path_index >= previous_idx
            previous_idx = agent._movement_path_index

            # Current position should align to the indexed node on the retained path.
            if agent._movement_path:
                idx = min(agent._movement_path_index, len(agent._movement_path) - 1)
                assert list(agent.current_position) == list(agent._movement_path[idx])
    finally:
        sandbox.map.pathfind = original_pathfind

    assert calls['count'] == 0, 'Path should not be recomputed every tick when still valid'


def test_tick_movement_recomputes_when_current_position_is_off_path(sandbox):
    agent = sandbox.agents_by_name.get('Ada')
    assert agent is not None

    agent.get_visible_agents = lambda: []
    agent.decide_on_visual_event = lambda _agents: None
    agent._movement_cooldown_ticks = 1
    agent._movement_tick_counter = 0

    # Set up pathfinding tracking before move_to_area so we can see the initial call + recompute call
    original_pathfind = sandbox.map.pathfind
    calls = {'count': 0}

    def wrapped_pathfind(start, end):
        calls['count'] += 1
        return original_pathfind(start, end)

    sandbox.map.pathfind = wrapped_pathfind

    try:
        # move_to_area calls pathfind once - this is call #1
        agent.move_to_area('basketball_court', 'Basketball Court', 'test movement')
        initial_pathfind_count = calls['count']
        assert initial_pathfind_count >= 1, 'move_to_area should call pathfind initially'
        
        if len(agent._movement_path) <= 2:
            pytest.skip('Path too short for off-path recompute test')

        # Force agent off-path to trigger recompute on next handle_continuous_job
        agent.current_position = [0, 0]
        agent._movement_path_index = 0
        
        # Reset _busy flag so handle_continuous_job will actually run
        agent._busy = False
        
        # This should detect off-path and call pathfind again - call #2
        agent.handle_continuous_job()
        
        assert calls['count'] > initial_pathfind_count, 'Off-path movement should trigger path recomputation'
    finally:
        sandbox.map.pathfind = original_pathfind


def test_movement_cooldown_throttles_real_position_updates(sandbox):
    agent = sandbox.agents_by_name.get('Ada')
    assert agent is not None

    agent.get_visible_agents = lambda: []
    agent.decide_on_visual_event = lambda _agents: None
    agent._busy = False
    agent._movement_cooldown_ticks = 3
    agent._movement_tick_counter = 0

    agent.move_to_area('basketball_court', 'Basketball Court', 'cooldown test')
    if len(agent._movement_path) <= 2:
        pytest.skip('Path too short for cooldown test')

    start_pos = list(agent.current_position)
    start_index = agent._movement_path_index

    # First two ticks: should not move.
    agent.handle_continuous_job()
    assert list(agent.current_position) == start_pos
    assert agent._movement_path_index == start_index

    agent._busy = False
    agent.handle_continuous_job()
    assert list(agent.current_position) == start_pos
    assert agent._movement_path_index == start_index

    # Third tick: should move exactly one backend step.
    agent._busy = False
    agent.handle_continuous_job()
    assert agent._movement_path_index == start_index + 1
    assert list(agent.current_position) != start_pos


def test_event_buffer_processing_still_runs_during_movement_cooldown(sandbox):
    agent = sandbox.agents_by_name.get('Ada')
    assert agent is not None

    agent.get_visible_agents = lambda: []
    agent.decide_on_visual_event = lambda _agents: None
    agent._busy = False
    agent._movement_cooldown_ticks = 5
    agent._movement_tick_counter = 0

    processed = {'count': 0}

    def _mock_process_event():
        processed['count'] += 1
        if not agent.event_buffer.empty():
            agent.event_buffer.get_nowait()

    agent._process_next_event = _mock_process_event

    agent.move_to_area('basketball_court', 'Basketball Court', 'event test')
    if len(agent._movement_path) <= 2:
        pytest.skip('Path too short for event/cooldown test')

    agent.event_buffer.put({'type': 'test'})
    start_pos = list(agent.current_position)

    # On cooldown tick, movement should not advance, but queued event should still be processed.
    agent.handle_continuous_job()

    assert processed['count'] == 1
    assert list(agent.current_position) == start_pos
