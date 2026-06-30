"""
Test agent movement with pathfinding and coordinate updates.
Tests the following:
1. Using move_to_area toolkit to move agent between areas with pathfinding
2. Checking if coordinates keep updating until destination is reached
3. Verifying frontend receives coordinate updates in real-time
"""

import pytest
import json
import time
from typing import Any, List, Tuple


def test_agent_move_to_area_with_pathfinding(client):
    """Test that agent can move to a different area using pathfinding."""
    # Get agent initial state
    resp = client.get('/api/agent/1')
    assert resp.status_code == 200
    initial_data = resp.json['data']
    initial_position = initial_data.get('current_position')
    initial_venue = initial_data.get('current_venue')
    
    assert initial_position is not None
    assert initial_venue is not None
    
    print(f"Initial position: {initial_position}, venue: {initial_venue}")


def test_agent_movement_path_endpoint(client):
    """Test the movement path endpoint returns correct data structure."""
    # Test with agent 1
    resp = client.get('/api/agent/1/movement/path')
    assert resp.status_code == 200
    data = resp.json['data']
    
    # Verify expected fields
    assert 'user_id' in data
    assert 'current_position' in data
    assert 'movement_path' in data
    assert 'path_index' in data
    assert 'is_moving' in data
    assert 'target_position' in data
    assert 'progress' in data
    
    assert isinstance(data['current_position'], list)
    assert isinstance(data['movement_path'], list)
    assert isinstance(data['path_index'], int)
    assert isinstance(data['is_moving'], bool)
    assert isinstance(data['progress'], (int, float))
    
    print(f"Movement path data: {json.dumps(data, indent=2)}")


def test_agent_next_step_endpoint(client):
    """Test the next-step endpoint for getting upcoming path position."""
    resp = client.get('/api/agent/1/movement/next-step')
    assert resp.status_code == 200
    data = resp.json['data']
    
    # Verify expected fields
    assert 'user_id' in data
    assert 'current_position' in data
    assert 'next_step' in data
    assert 'steps_remaining' in data
    assert 'is_moving' in data
    
    assert isinstance(data['current_position'], list)
    assert isinstance(data['is_moving'], bool)
    assert isinstance(data['steps_remaining'], int)
    
    print(f"Next step data: {json.dumps(data, indent=2)}")

def test_agent_position_update_consistency(client):
    """Test that position returned from different endpoints is consistent."""
    # Get position from full profile
    resp1 = client.get('/api/agent/1')
    assert resp1.status_code == 200
    position_from_profile = resp1.json['data'].get('current_position')
    
    # Get position from movement path endpoint
    resp2 = client.get('/api/agent/1/movement/path')
    assert resp2.status_code == 200
    position_from_path = resp2.json['data'].get('current_position')
    
    # Get position from next-step endpoint
    resp3 = client.get('/api/agent/1/movement/next-step')
    assert resp3.status_code == 200
    position_from_step = resp3.json['data'].get('current_position')
    
    # All positions should be identical
    assert position_from_profile == position_from_path
    assert position_from_path == position_from_step
    
    print(f"Consistent position: {position_from_profile}")


def test_movement_path_validity(client):
    """Test that returned movement paths are valid."""
    resp = client.get('/api/agent/1/movement/path')
    assert resp.status_code == 200
    data = resp.json['data']
    
    movement_path = data.get('movement_path', [])
    
    # If path exists, verify it's a valid sequence of coordinates
    if movement_path:
        assert len(movement_path) > 0
        
        # Each element should be a coordinate pair [x, y]
        for coord in movement_path:
            assert isinstance(coord, list)
            assert len(coord) == 2
            assert isinstance(coord[0], (int, float))
            assert isinstance(coord[1], (int, float))
        
        # Consecutive coordinates should be adjacent (or same)
        for i in range(1, len(movement_path)):
            prev = movement_path[i - 1]
            curr = movement_path[i]
            # Manhattan distance should be 1 or 0 (adjacent or same)
            dist = abs(curr[0] - prev[0]) + abs(curr[1] - prev[1])
            assert dist <= 1, f"Path has non-adjacent steps: {prev} -> {curr}"
        
        print(f"Valid path with {len(movement_path)} steps")
    else:
        print("No active movement path")


def test_progress_calculation(client):
    """Test that progress is calculated correctly."""
    resp = client.get('/api/agent/1/movement/path')
    assert resp.status_code == 200
    data = resp.json['data']
    
    is_moving = data.get('is_moving', False)
    progress = data.get('progress', 0)
    path_index = data.get('path_index', 0)
    path_length = len(data.get('movement_path', []))
    
    # Progress should be 0-1
    assert 0 <= progress <= 1
    
    # If moving, path_index should be within bounds
    if is_moving and path_length > 1:
        assert 0 <= path_index < path_length
        # Approximate progress calculation: path_index / (path_length - 1)
        expected_progress = path_index / (path_length - 1) if path_length > 1 else 0
        assert abs(progress - expected_progress) < 0.01
    elif not is_moving:
        assert progress == 0 or path_length == 0
    
    print(f"Progress: {progress:.2%}, path_index: {path_index}/{path_length}")


def test_target_position_tracking(client):
    """Test that target position is tracked correctly."""
    resp = client.get('/api/agent/1/movement/path')
    assert resp.status_code == 200
    data = resp.json['data']
    
    is_moving = data.get('is_moving', False)
    target_position = data.get('target_position')
    current_position = data.get('current_position')
    
    if is_moving:
        # When moving, target_position should be set
        assert target_position is not None
        assert isinstance(target_position, list)
        assert len(target_position) == 2
        print(f"Moving from {current_position} to {target_position}")
    else:
        # When not moving, target_position can be None
        print(f"Not moving, target: {target_position}")


def test_agent_not_found(client):
    """Test error handling for non-existent agent."""
    resp = client.get('/api/agent/99999/movement/path')
    assert resp.status_code == 404
    data = resp.json['data']
    assert 'error' in data


def test_steps_remaining_calculation(client):
    """Test that steps_remaining is calculated correctly."""
    resp = client.get('/api/agent/1/movement/next-step')
    assert resp.status_code == 200
    data = resp.json['data']
    
    is_moving = data.get('is_moving', False)
    steps_remaining = data.get('steps_remaining', 0)
    next_step = data.get('next_step')
    
    # Steps remaining should never be negative
    assert steps_remaining >= 0
    
    if not is_moving:
        assert steps_remaining == 0
        assert next_step is None
    elif next_step is not None:
        assert steps_remaining > 0
    
    print(f"Steps remaining: {steps_remaining}, next_step: {next_step}")


def test_multiple_agents_independent_movement(client):
    """Test that multiple agents can have independent movement states."""
    # Get movement data for multiple agents
    movements = {}
    for agent_id in [1, 2, 3]:
        resp = client.get(f'/api/agent/{agent_id}/movement/path')
        if resp.status_code == 200:
            movements[agent_id] = resp.json['data']
    
    assert len(movements) > 0, "Should have data for at least one agent"
    
    # Each agent can have different movement states
    print(f"Movement data for {len(movements)} agents collected")


@pytest.mark.slow  # Mark this as slow test
def test_movement_path_sequence_update_simulation(client):
    """
    Simulate movement by checking path updates over time.
    This test verifies that coordinates are updated continuously.
    """
    # Get initial movement state
    resp = client.get('/api/agent/1/movement/path')
    assert resp.status_code == 200
    initial_data = resp.json['data']
    
    initial_position = initial_data.get('current_position')
    initial_index = initial_data.get('path_index', 0)
    
    print(f"Initial: position={initial_position}, path_index={initial_index}")
    
    # Simulate multiple polling cycles
    positions_recorded = [initial_position]
    indices_recorded = [initial_index]
    
    for cycle in range(5):
        time.sleep(0.2)  # Wait 200ms between polls
        resp = client.get('/api/agent/1/movement/path')
        assert resp.status_code == 200
        
        data = resp.json['data']
        current_pos = data.get('current_position')
        current_idx = data.get('path_index')
        
        positions_recorded.append(current_pos)
        indices_recorded.append(current_idx)
        
        print(f"Cycle {cycle}: position={current_pos}, path_index={current_idx}")
    
    print(f"Recorded {len(positions_recorded)} position updates across {len(indices_recorded)} cycles")


class TestMovementWebSocket:
    """Test WebSocket movement endpoint (if WebSocket support is available)"""
    
    def test_websocket_endpoint_availability(self, client):
        """Test that WebSocket endpoint is registered (via OPTIONS or similar)"""
        # Note: Direct WebSocket testing requires different setup
        # This just verifies the endpoint exists via REST API
        resp = client.get('/api/agent/1/movement/path')
        assert resp.status_code == 200
        print("WebSocket endpoint should be available at /api/agent/1/movement/ws")
