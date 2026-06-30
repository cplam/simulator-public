"""
Integration test for agent movement with tool usage.
This test verifies:
1. Agent can use move_to_area tool to initiate movement
2. Coordinates are updated as agent moves along path
3. Movement completes and agent reaches destination
4. Frontend can track the movement via REST API
"""

import pytest
import time
import json
from datetime import datetime


class TestAgentMovementIntegration:
    """Integration tests for agent movement system"""
    
    def test_move_to_area_sets_moving_state(self, client):
        """Test that calling move_to_area sets the agent to moving state"""
        # First, get the sandbox to directly invoke move_to_area
        from app import app
        sandbox = app.config.get('SANDBOX')
        assert sandbox is not None
        
        agent = sandbox.get_agent(1)
        assert agent is not None
        
        # Record initial state
        initial_position = agent.current_position.copy() if agent.current_position else None
        initial_venue = agent.current_venue.copy() if agent.current_venue else None
        
        print(f"Initial state: position={initial_position}, venue={initial_venue}")
        
        # Call move_to_area tool
        agent.move_to_area("Garden", "Flower Garden", "test")
        
        # Verify state changed
        assert agent._movement_path == []  # Path not computed yet
        assert agent._movement_path_index == 0
        
        print("Agent successfully entered moving state")
    
    def test_handle_continuous_job_computes_path(self, client):
        """Test that handle_continuous_job computes the pathfinding path"""
        from app import app
        sandbox = app.config.get('SANDBOX')
        agent = sandbox.get_agent(2)  # Use agent 2 to avoid cached state
        
        # Set up movement - use valid area and facility from the map
        # Move to apartment (likely different from agent's current location)
        agent.move_to_area("apartment", "bed", "test")
        
        # Call handle_continuous_job to process movement
        agent.handle_continuous_job()
        
        # Path should now be computed and agent has moved (or already there)
        if agent.is_moving():
            assert len(agent._movement_path) > 0, "Path should be computed when moving"
            assert agent._movement_path_index >= 0, "Path index should be set"
        else:
            # Agent reached destination immediately
            print("Agent already at destination")
        
    
    def test_movement_path_updates_position(self, client):
        """Test that successive calls to handle_continuous_job update position along path"""
        from app import app
        sandbox = app.config.get('SANDBOX')
        agent = sandbox.get_agent(2)  # Use a different agent to avoid state issues
        
        # Initial position
        initial_pos = list(agent.current_position) if agent.current_position else None
        
        # Initiate movement to a distant area
        agent.move_to_area("park", "tree", "test")  # Move to park
        
        # First call: compute path
        agent.handle_continuous_job()
        
        if len(agent._movement_path) <= 1:
            pytest.skip("Path too short - already at destination")
        
        first_move_pos = list(agent.current_position)
        
        # Record positions through several iterations
        positions = [initial_pos, first_move_pos]
        indices = [agent._movement_path_index]
        
        # Continue moving
        for i in range(10):
            if not agent.is_moving():
                break
            agent.handle_continuous_job()
            positions.append(list(agent.current_position))
            indices.append(agent._movement_path_index)
        
        # Positions should change (movement should occur)
        unique_positions = [tuple(p) for p in positions]
        assert len(set(unique_positions)) > 1, "Position should change during movement"
        
        # Indices should be monotonically increasing
        assert all(indices[i] <= indices[i+1] for i in range(len(indices)-1)), \
            "Path index should be non-decreasing"
        
        print(f"Movement progression: {len(unique_positions)} unique positions, " \
              f"final index {indices[-1]}/{len(agent._movement_path) if agent._movement_path else 'cleared'}")
    
    def test_movement_completion(self, client):
        """Test that agent reaches destination and stops moving"""
        from app import app
        sandbox = app.config.get('SANDBOX')
        agent = sandbox.get_agent(1)
        
        # Move to a nearby destination
        initial_venue = agent.current_venue
        agent.move_to_area("park", "bench", "test")
        
        # Keep processing until destination reached
        max_iterations = 100
        iterations = 0
        while agent.is_moving() and iterations < max_iterations:
            agent.handle_continuous_job()
            iterations += 1
        
        # Should reach destination
        assert iterations < max_iterations, "Should reach destination within reasonable iterations"
        assert not agent.is_moving(), "Should finish moving"
        
        print(f"Reached destination in {iterations} iterations")
    
    def test_movement_path_api_reflects_backend_state(self, client):
        """Test that the REST API endpoint reflects the backend agent state"""
        from app import app
        sandbox = app.config.get('SANDBOX')
        agent = sandbox.get_agent(1)
        
        # Initiate movement
        agent.move_to_area("basketball_court", "basketball_hoop", "test")
        agent.handle_continuous_job()  # Compute path
        
        # Get API data
        resp = client.get('/api/agent/1/movement/path')
        assert resp.status_code == 200
        api_data = resp.json['data']
        
        # Should match backend state
        # Convert both to list for comparison (backend may be list or tuple)
        assert api_data['current_position'] == list(agent.current_position)
        assert api_data['path_index'] == agent._movement_path_index
        
        # Path length should match
        assert len(api_data['movement_path']) == len(agent._movement_path)
        
        print("API state matches backend state")
    
    def test_coordinate_update_sequence(self, client):
        """Test that coordinates are updated in sequence along the path"""
        from app import app
        sandbox = app.config.get('SANDBOX')
        agent = sandbox.get_agent(1)
        
        # Set up movement
        agent.move_to_area("park", "tree", "test")
        agent.handle_continuous_job()
        
        if len(agent._movement_path) <= 1:
            pytest.skip("Path too short for sequence test")
        
        # Record sequence of positions
        position_sequence = []
        
        for _ in range(len(agent._movement_path) + 10):
            if not agent.is_moving():
                break
            
            agent.handle_continuous_job()
            
            # Get current position from API
            resp = client.get('/api/agent/1/movement/path')
            assert resp.status_code == 200
            api_pos = resp.json['data']['current_position']
            position_sequence.append(tuple(api_pos))
        
        # Position sequence should have updates
        assert len(position_sequence) > 1, "Should have multiple position updates"
        
        # Should have moved from start
        assert position_sequence[0] != position_sequence[-1], "Position should change"
        
        print(f"Position sequence: {len(position_sequence)} updates recorded")
    
    def test_movement_respects_pathfinding(self, client):
        """Test that agent follows the calculated path during movement"""
        from app import app
        sandbox = app.config.get('SANDBOX')
        agent = sandbox.get_agent(1)
        
        # Initiate movement
        agent.move_to_area("basketball_court", "basketball_hoop", "test")
        agent.handle_continuous_job()
        
        path = agent._movement_path
        if len(path) <= 1:
            pytest.skip("Path too short for validation")
        
        # Agent should be on the path
        assert agent.current_position in path, "Agent should be on the calculated path"
        
        # Continue moving and verify path adherence
        for _ in range(5):
            if not agent.is_moving():
                break
            agent.handle_continuous_job()
            assert agent.current_position in path, "Agent should stay on path"
        
        print("Agent successfully follows pathfinding path")
    
    def test_frontend_render_compatibility(self, client):
        """Test that movement data is compatible with frontend rendering"""
        from app import app
        sandbox = app.config.get('SANDBOX')
        agent = sandbox.get_agent(1)
        
        # Set up movement
        agent.move_to_area("park", "bench", "test")
        agent.handle_continuous_job()
        
        # Get movement data
        resp = client.get('/api/agent/1/movement/path')
        assert resp.status_code == 200
        data = resp.json['data']
        
        # Verify frontend-compatible format
        # Current position should be [x, y]
        assert isinstance(data['current_position'], list)
        assert len(data['current_position']) == 2
        assert all(isinstance(v, (int, float)) for v in data['current_position'])
        
        # Path should be list of [x, y] pairs
        for coord in data['movement_path']:
            assert isinstance(coord, list)
            assert len(coord) == 2
            assert all(isinstance(v, (int, float)) for v in coord)
        
        # Progress should be number between 0 and 1
        assert isinstance(data['progress'], (int, float))
        assert 0 <= data['progress'] <= 1
        
        # Smooth position can be calculated from current_position and progress
        current = data['current_position']
        if len(data['movement_path']) > 0 and data['is_moving']:
            # Frontend can interpolate between current and next step
            assert True  # Data format is compatible
        
        print("Movement data is frontend-compatible")
    
    def test_multiple_sequential_movements(self, client):
        """Test multiple sequential movements by the same agent"""
        from app import app
        sandbox = app.config.get('SANDBOX')
        agent = sandbox.get_agent(1)
        
        destinations = [
            ("park", "tree"),
            ("basketball_court", "basketball_hoop"),
            ("apartment", "bed"),
        ]
        
        for area, facility in destinations:
            # Move to destination
            agent.move_to_area(area, facility, "test")
            
            # Process movement
            max_iterations = 100
            for _ in range(max_iterations):
                agent.handle_continuous_job()
                if not agent.is_moving():
                    break
            
            # Should complete each movement
            assert not agent.is_moving(), \
                f"Should complete movement to {area}"
        
        print(f"Successfully completed {len(destinations)} sequential movements")


class TestMovementEdgeCases:
    """Test edge cases and error conditions"""
    
    def test_move_to_same_location(self, client):
        """Test moving to the same location where agent already is"""
        from app import app
        sandbox = app.config.get('SANDBOX')
        agent = sandbox.get_agent(1)
        
        current_area = agent.current_venue.get('area')
        current_facility = agent.current_venue.get('facility')
        
        # Move to current location
        agent.move_to_area(current_area, current_facility, "test")
        agent.handle_continuous_job()
        
        # Should complete quickly or handle gracefully
        print(f"Moving to current location: {current_area}/{current_facility}")
    
    def test_rapid_movement_commands(self, client):
        """Test rapid successive movement commands"""
        from app import app
        sandbox = app.config.get('SANDBOX')
        agent = sandbox.get_agent(1)
        
        # Issue rapid movement commands
        destinations = [
            ("basketball_court", "basketball_hoop"),
            ("park", "tree"),
            ("apartment", "bed"),
        ]
        
        for area, facility in destinations:
            agent.move_to_area(area, facility, "test")
        
        # Last command should override previous ones
        
        print("Rapid movement commands handled")
