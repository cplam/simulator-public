import pytest
from unittest.mock import MagicMock, patch
import sys
import os

# Ensure backend root on path
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '../..'))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from src.Agent import Agent
from src.MemorySystem import MemorySystem
from src.Sandbox import Sandbox

@pytest.fixture
def mock_sandbox():
    sandbox = MagicMock(spec=Sandbox)
    sandbox.get_datetime.return_value = "2023-01-01 12:00:00"
    sandbox.get_time.return_value = "12:00"
    
    # Mock map
    mock_map = MagicMock()
    mock_map.get_coordinate.return_value = [0, 0]
    sandbox.map = mock_map
    
    return sandbox

@pytest.fixture
def agent(mock_sandbox):
    # Create agent with minimal data
    agent = Agent(
        json_obj={"name": "TestAgent", "user_id": 1},
        sandbox=mock_sandbox
    )
    # Mock memory system to verify calls
    agent.memory_system = MagicMock(spec=MemorySystem)
    agent.memory_system.retrieve_recent.return_value = []
    return agent

def test_create_memory_from_event(agent):
    event_details = "I ate a delicious apple."
    
    # Mock the LLM response
    mock_response = {
        "content": """```json
        {
            "reflection": "Eating the apple was refreshing.",
            "importance": 3.5,
            "happiness": 7.0
        }
        ```"""
    }
    
    with patch('src.Agent.MODEL') as mock_llm:
        mock_llm.system_prompting.return_value = mock_response
        
        agent.create_memory_from_event(event_details)
        
        # Verify LLM was called
        mock_llm.system_prompting.assert_called_once()
        
        # Verify memory_system.store_memory was called with correct values
        agent.memory_system.store_memory.assert_called_once()
        args, _ = agent.memory_system.store_memory.call_args
        memory_piece = args[0]
        
        assert memory_piece['details'] == "Eating the apple was refreshing."
        assert memory_piece['importance'] == 3.5
        assert memory_piece['happiness'] == 7.0
        assert memory_piece['timestamp'] == "2023-01-01 12:00:00"

def test_create_memory_fallback(agent):
    event_details = "Something happened."
    
    # Mock LLM failure or invalid JSON
    mock_response = {"content": "Not valid JSON"}
    
    with patch('src.Agent.MODEL') as mock_llm:
        mock_llm.system_prompting.return_value = mock_response
        
        agent.create_memory_from_event(event_details)
        
        # Verify fallback values
        agent.memory_system.store_memory.assert_called_once()
        args, _ = agent.memory_system.store_memory.call_args
        memory_piece = args[0]
        
        assert memory_piece['details'] == event_details
        assert memory_piece['importance'] == 5.0
        assert memory_piece['happiness'] == 0.0
