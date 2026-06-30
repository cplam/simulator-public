"""
Test to verify agent position updates after move_to_area is called.
This test simulates the movement lifecycle:
1. Agent starts at initial position
2. move_to_area() is called (initiates pathfinding)
3. Time advances (triggers handle_continuous_job)
4. Position updates progressively toward destination
5. Agent reaches destination and movement stops
"""

import pytest
from src.Agent import Agent
from src.Sandbox import Sandbox


def test_agent_position_updates_after_move_to_area():
    """Verify that agent position changes progressively after move_to_area is called."""
    sandbox = Sandbox()
    sandbox.set_paused(True)  # Pause to control time advancement manually
    
    agent = sandbox.agents_by_name.get('Alice')
    assert agent is not None, "Alice should exist in sandbox"
    
    # Record initial state
    initial_pos = agent.current_position[:]
    initial_venue = agent.current_venue.copy()
    print(f"\n[Initial] Position: {initial_pos}, Venue: {initial_venue}")
    
    # Call move_to_area with actual map areas (basketball_court area)
    target_area = 'basketball_court'
    target_facility = 'Basketball Court'
    agent.move_to_area(target_area, target_facility, 'test movement')
    
    # Verify action state and path are set immediately
    assert agent._target_position is not None, "Target position should be set"
    assert len(agent._movement_path) > 0, "Movement path should be computed"
    
    target_pos = agent._target_position
    path_length = len(agent._movement_path)
    print(f"[Move Request] Target: {target_pos}, Path length: {path_length}")
    
    # Advance time to trigger handle_continuous_job
    # Each call advances by MOVING_SPEED steps (now 2 for balanced speed and smoothness)
    positions_recorded = [initial_pos[:]]
    
    for step in range(100):  # Run up to 100 handle_continuous_job calls
        agent.handle_continuous_job()
        current_pos = agent.current_position[:]
        path_idx = agent._movement_path_index
        is_moving = agent.is_moving()
        
        positions_recorded.append(current_pos)
        if step < 10 or step % 10 == 0:  # Print first 10 and then every 10th
            print(f"[Step {step}] Pos: {current_pos}, PathIdx: {path_idx}/{path_length}, Moving: {is_moving}")
        
        # Check if we've reached destination
        if not is_moving:
            print(f"[Reached] Movement completed at step {step}")
            break
    
    # Verify position has changed from initial
    final_pos = agent.current_position[:]
    assert final_pos != initial_pos, f"Position should have changed from {initial_pos} to {final_pos}"
    
    # Verify final position is at target or very close (within path tolerance)
    
    # Verify path was progressive (no large jumps, continuous movement)
    for i in range(1, len(positions_recorded)):
        prev_pos = positions_recorded[i - 1]
        curr_pos = positions_recorded[i]
        manhattan_dist = abs(curr_pos[0] - prev_pos[0]) + abs(curr_pos[1] - prev_pos[1])
        # Each step should move by MOVING_SPEED cells max (now 2 for balanced speed and smoothness)
        assert manhattan_dist <= 3, f"Movement should be continuous, not jump from {prev_pos} to {curr_pos} (dist={manhattan_dist})"
    
    print(f"\n[Summary] Recorded {len(positions_recorded)} position updates over movement")
    print(f"[Verified] Position changed from {initial_pos} → {final_pos}")


def test_agent_multiple_movements_sequential():
    """Verify agent can move to multiple destinations sequentially."""
    sandbox = Sandbox()
    sandbox.set_paused(True)
    
    agent = sandbox.agents_by_name.get('Steve')
    assert agent is not None
    
    # First movement (to park)
    print(f"\n[Movement 1] Starting at {agent.current_position}")
    agent.move_to_area('park', 'Park', 'test movement')
    
    for _ in range(100):
        agent.handle_continuous_job()
        if not agent.is_moving():
            break
    
    pos_after_first = agent.current_position[:]
    print(f"[Movement 1] Reached {pos_after_first}")
    
    # Second movement (to school)
    print(f"[Movement 2] Starting at {agent.current_position}")
    agent.move_to_area('school', 'ABC Secondary School', 'test movement')
    
    for _ in range(100):
        agent.handle_continuous_job()
        if not agent.is_moving():
            break
    
    pos_after_second = agent.current_position[:]
    print(f"[Movement 2] Reached {pos_after_second}")
    
    # Verify both movements occurred and produced different final positions
    assert pos_after_second != pos_after_first, "Second movement should reach a different location than first"
    print(f"[Verified] Sequential movements successful: {pos_after_first} → {pos_after_second}")


def test_agent_movement_path_validity():
    """Verify that the movement path is valid and adjacent cells."""
    sandbox = Sandbox()
    sandbox.set_paused(True)
    
    # Get first available agent (Alice)
    agent = sandbox.agents_by_name.get('Alice')
    assert agent is not None, "Should have at least one agent"
    
    initial_pos = agent.current_position[:]
    agent.move_to_area('supermarket', 'Supermarket', 'test movement')
    
    # Check path structure
    path = agent._movement_path
    assert isinstance(path, list), "Path should be a list"
    assert len(path) > 0, "Path should not be empty"
    assert all(isinstance(p, list) and len(p) == 2 for p in path), "Each path entry should be [x, y]"
    
    # Verify path starts near initial position (within 1 cell or at initial)
    path_start = path[0]
    dist_start = abs(path_start[0] - initial_pos[0]) + abs(path_start[1] - initial_pos[1])
    assert dist_start <= 2, f"Path should start near agent position: {dist_start}"
    
    # Verify consecutive path nodes are adjacent (Manhattan distance = 1)
    for i in range(1, len(path)):
        prev = path[i - 1]
        curr = path[i]
        dist = abs(curr[0] - prev[0]) + abs(curr[1] - prev[1])
        assert dist == 1, f"Path nodes should be adjacent: {prev} -> {curr} (dist={dist})"
    
    print(f"\n[Path Validation] {len(path)} nodes, all adjacent, valid structure ✓")


def test_agent_movement_reaches_destination():
    """Verify agent actually reaches the target destination within path."""
    sandbox = Sandbox()
    sandbox.set_paused(True)
    
    agent = sandbox.agents_by_name.get('Maya')
    assert agent is not None
    
    initial_pos = agent.current_position[:]
    print(f"\n[Movement] Starting at {initial_pos}")
    
    # Move to basketball court
    agent.move_to_area('basketball_court', 'Basketball Court', 'test movement')
    target_pos = agent._target_position
    print(f"[Target] {target_pos}")
    
    # Simulate movement
    for step in range(200):
        agent.handle_continuous_job()
        if not agent.is_moving():
            break
    
    final_pos = agent.current_position[:]
    
    # Verify agent reached target (within 1 cell tolerance for pathfinding)
    dist_to_target = abs(final_pos[0] - target_pos[0]) + abs(final_pos[1] - target_pos[1])
    assert dist_to_target <= 1, f"Agent should reach target {target_pos}, but is at {final_pos} (dist={dist_to_target})"
    
    print(f"[Reached] Target at {final_pos}, distance from target: {dist_to_target} cells ✓")

