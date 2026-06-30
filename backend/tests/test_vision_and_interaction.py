import pytest
import math
from unittest.mock import MagicMock, patch
from src.SandboxMap import SandboxMap
from src.Agent import Agent
from src.AgentManager import AgentManager

# --- 1. Map & Line of Sight (Unit Tests) ---

class MockSandboxMap(SandboxMap):
    def __init__(self, grids, palette):
        self.grids = grids
        self.palette = palette
        self.width = len(grids[0])
        self.height = len(grids)
        self.config = {}
        self.area_types = {}
        self.facility_definitions = {}
        self.categories = {}
        self.facilities = []

    def get_coordinate(self, area_name, facility_name):
        return [0, 0]

def test_is_blocked_wall():
    # 0 = Road (open), 1 = Wall (blocked)
    grids = [[0, 1, 0]]
    palette = {0: {"walled": False}, 1: {"walled": True}}
    map_obj = MockSandboxMap(grids, palette)
    
    assert map_obj.is_blocked(1, 0) == True

def test_is_blocked_open():
    grids = [[0, 1, 0]]
    palette = {0: {"walled": False}, 1: {"walled": True}}
    map_obj = MockSandboxMap(grids, palette)
    
    assert map_obj.is_blocked(0, 0) == False
    assert map_obj.is_blocked(2, 0) == False

def test_los_clear_straight():
    grids = [[0, 0, 0, 0, 0]]
    palette = {0: {"walled": False}}
    map_obj = MockSandboxMap(grids, palette)
    
    assert map_obj.has_line_of_sight([0, 0], [4, 0]) == True

def test_los_blocked_straight():
    grids = [[0, 1, 0]]
    palette = {0: {"walled": False}, 1: {"walled": True}}
    map_obj = MockSandboxMap(grids, palette)
    
    assert map_obj.has_line_of_sight([0, 0], [2, 0]) == False

def test_los_diagonal_clear():
    # 3x3 open grid
    grids = [
        [0, 0, 0],
        [0, 0, 0],
        [0, 0, 0]
    ]
    palette = {0: {"walled": False}}
    map_obj = MockSandboxMap(grids, palette)
    
    assert map_obj.has_line_of_sight([0, 0], [2, 2]) == True

def test_los_diagonal_blocked():
    # 3x3 grid with center blocked
    grids = [
        [0, 0, 0],
        [0, 1, 0],
        [0, 0, 0]
    ]
    palette = {0: {"walled": False}, 1: {"walled": True}}
    map_obj = MockSandboxMap(grids, palette)
    
    assert map_obj.has_line_of_sight([0, 0], [2, 2]) == False

# --- 2. Agent Vision (Unit Tests) ---

@pytest.fixture
def mock_sandbox():
    sandbox = MagicMock()
    # Setup a simple map
    grids = [[0] * 20 for _ in range(20)]
    palette = {0: {"walled": False}, 1: {"walled": True}}
    sandbox.map = MockSandboxMap(grids, palette)
    return sandbox

@pytest.fixture
def agent_manager(mock_sandbox):
    am = MagicMock()
    mock_sandbox.agent_manager = am
    return am

def test_vision_nearby_clear(mock_sandbox, agent_manager):
    agent_a = Agent(name="Agent A", sandbox=mock_sandbox)
    agent_a.current_position = [10, 10]
    agent_a.vision_radius = 10
    
    agent_b = Agent(name="Agent B", sandbox=mock_sandbox)
    agent_b.current_position = [12, 10]
    
    agent_manager.agents = [agent_a, agent_b]
    
    visible = agent_a.get_visible_agents()
    visible = [agent.name for agent in visible]
    assert "Agent B" in visible

def test_vision_too_far(mock_sandbox, agent_manager):
    agent_a = Agent(name="Agent A", sandbox=mock_sandbox)
    agent_a.current_position = [0, 0]
    agent_a.vision_radius = 5
    
    agent_b = Agent(name="Agent B", sandbox=mock_sandbox)
    agent_b.current_position = [10, 0] # Distance 10 > 5
    
    agent_manager.agents = [agent_a, agent_b]
    
    visible = agent_a.get_visible_agents()
    visible = [agent.name for agent in visible]
    assert "Agent B" not in visible

def test_vision_blocked_by_wall(mock_sandbox, agent_manager):
    # Place wall at (11, 10)
    mock_sandbox.map.grids[10][11] = 1
    
    agent_a = Agent(name="Agent A", sandbox=mock_sandbox)
    agent_a.current_position = [10, 10]
    
    agent_b = Agent(name="Agent B", sandbox=mock_sandbox)
    agent_b.current_position = [12, 10]
    
    agent_manager.agents = [agent_a, agent_b]
    
    visible = agent_a.get_visible_agents()
    visible = [agent.name for agent in visible]
    assert "Agent B" not in visible

# --- 3. Interaction Flow (Integration Tests) ---

def test_detect_new_agent_while_moving(mock_sandbox, agent_manager):
    agent_a = Agent(name="Agent A", sandbox=mock_sandbox)
    agent_a.current_position = [0, 0]
    agent_a._movement_path = [[0,0], [1,0], [2,0], [3,0], [4,0], [5,0]]
    agent_a._movement_path_index = 0
    agent_a.vision_radius = 5
    
    agent_b = Agent(name="Agent B", sandbox=mock_sandbox)
    agent_b.current_position = [5, 0]
    
    agent_manager.agents = [agent_a, agent_b]
    
    # Mock decide_on_visual_event
    agent_a.decide_on_visual_event = MagicMock()
    
    # Step 1: Move to [1,0]. Dist to B is 4. Visible.
    # last_seen_agents is empty. So B is newly seen.
    agent_a.handle_continuous_job()
    
    agent_a.decide_on_visual_event.assert_called_with(['Agent B'])

def test_decision_stop_and_chat(mock_sandbox, agent_manager):
    agent_a = Agent(name="Agent A", sandbox=mock_sandbox)
    agent_a.current_position = [0, 0]
    agent_a._movement_path = [[0,0], [1,0], [2,0]]
    agent_a._movement_path_index = 0
    
    agent_b = Agent(name="Agent B", sandbox=mock_sandbox)
    agent_b.current_position = [2, 0]
    agent_manager.agents = [agent_a, agent_b]
    
    # Mock invoke to simulate LLM choosing 'speak_to_others'
    def mock_invoke(*args, **kwargs):
        # Simulate tool call
        agent_a.tools.speak_to_others("Agent B", "Hi")
        return "I spoke to Agent B"
    
    agent_a.invoke = MagicMock(side_effect=mock_invoke)
    
    # Mock agent manager get_agent_by_name for tool
    agent_manager.get_agent_by_name.return_value = agent_b
    
    # Trigger decision
    agent_a.decide_on_visual_event(['Agent B'])
    

def test_decision_ignore_and_continue(mock_sandbox, agent_manager):
    agent_a = Agent(name="Agent A", sandbox=mock_sandbox)
    agent_a.current_position = [0, 0]
    
    # Mock invoke to simulate LLM choosing 'continue'
    agent_a.invoke = MagicMock(return_value="continue")
    
    # Trigger decision
    agent_a.decide_on_visual_event(['Agent B'])
    

def test_chat_too_far_fails(mock_sandbox, agent_manager):
    agent_a = Agent(name="Agent A", sandbox=mock_sandbox)
    agent_a.current_position = [0, 0]
    
    agent_b = Agent(name="Agent B", sandbox=mock_sandbox)
    agent_b.current_position = [20, 0] # Far away
    
    agent_manager.get_agent_by_name.return_value = agent_b
    
    result = agent_a.tools.speak_to_others("Agent B", "Hi")
    
    assert "too far away" in result

def test_chat_receipt_too_far(mock_sandbox, agent_manager):
    agent_a = Agent(name="Agent A", sandbox=mock_sandbox)
    agent_a.current_position = [0, 0]
    
    agent_b = Agent(name="Agent B", sandbox=mock_sandbox)
    agent_b.current_position = [20, 0] # Far away
    
    # Setup agent manager to return correct agent
    def get_agent(name):
        if name == "Agent A": return agent_a
        if name == "Agent B": return agent_b
        return None
    agent_manager.get_agent_by_name.side_effect = get_agent
    
    # We call B.invoke directly to test the logic in Agent.invoke
    result = agent_b.invoke("Agent A says Hi", involved_agents=["Agent A"], initiater="Agent A")
    
    assert "lost due to distance" in result

