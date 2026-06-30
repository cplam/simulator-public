import pytest
from unittest.mock import MagicMock, patch
import sys
import os
import json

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
    agent = Agent(
        json_obj={"name": "TestAgent", "user_id": 1},
        sandbox=mock_sandbox
    )
    # Ensure memory system is attached and initialized
    agent.memory_system = MemorySystem(agent)
    agent.memory_stream = {
        "short_term_memory": [],
        "long_term_memory": []
    }
    return agent

def test_daily_reflection_mechanic(agent):
    """Test that daily_reflection generates M insights using K random LTMs."""
    
    # Setup memories
    stm_events = [{"details": f"STM {i}", "timestamp": "2023-01-01"} for i in range(5)]
    ltm_events = [{"details": f"LTM {i}", "timestamp": "2022-01-01"} for i in range(10)]
    
    agent.memory_stream["short_term_memory"] = stm_events
    agent.memory_stream["long_term_memory"] = ltm_events
    
    M = 3
    K = 2
    
    # Mock LLM response
    mock_response = {
        "content": """```json
        {
            "insight": "Life is complex.",
            "importance": 9.0,
            "happiness": 6.0
        }
        ```"""
    }
    
    with patch('src.Agent.MODEL') as mock_llm:
        mock_llm.system_prompting.return_value = mock_response
        
        insights = agent.daily_reflection(M=M, K=K)
        
        # Verify M insights generated
        assert len(insights) == M
        assert len(agent.memory_stream["long_term_memory"]) == 10 + M
        
        # Verify LLM called M times
        assert mock_llm.system_prompting.call_count == M
        
        # Verify content of generated insights
        for insight in insights:
            assert insight["details"] == "Life is complex."
            assert insight["importance"] == 9.0
            assert insight["happiness"] == 6.0
            assert insight["type"] == "reflection"

def test_daily_reflection_insufficient_ltm(agent):
    """Test behavior when LTM has fewer than K items."""
    
    stm_events = [{"details": "STM 1"}]
    ltm_events = [{"details": "LTM 1"}] # Only 1 LTM
    
    agent.memory_stream["short_term_memory"] = stm_events
    agent.memory_stream["long_term_memory"] = ltm_events
    
    M = 2
    K = 5 # Request 5, but only have 1
    
    mock_response = {"content": json.dumps({"insight": "Small world.", "importance": 5.0})}
    
    with patch('src.Agent.MODEL') as mock_llm:
        mock_llm.system_prompting.return_value = mock_response
        
        insights = agent.daily_reflection(M=M, K=K)
        
        assert len(insights) == M
        # Should have used the 1 available LTM without crashing
        assert mock_llm.system_prompting.call_count == M
        
        # Check that the prompt actually contained the LTM
        # We can inspect the call args of the last call
        args, kwargs = mock_llm.system_prompting.call_args
        user_prompt = kwargs.get('user', '')
        assert "LTM 1" in user_prompt

def test_daily_reflection_randomness(agent):
    """Test that different LTMs are selected (probabilistically) across iterations."""
    
    stm_events = [{"details": "STM"}]
    # Create distinct LTMs
    ltm_events = [{"details": f"LTM_{i}"} for i in range(20)]
    agent.memory_stream["short_term_memory"] = stm_events
    agent.memory_stream["long_term_memory"] = ltm_events
    
    M = 5
    K = 2
    
    mock_response = {"content": "{}"}
    
    with patch('src.Agent.MODEL') as mock_llm:
        mock_llm.system_prompting.return_value = mock_response
        
        agent.daily_reflection(M=M, K=K)
        
        # Collect the 'user' prompt from each call to see which LTMs were included
        prompts = [call.kwargs['user'] for call in mock_llm.system_prompting.call_args_list]
        
        # It's statistically very unlikely that all 5 prompts are identical if we select 2 from 20 randomly
        # We check that there is at least some variation
        unique_prompts = set(prompts)
        assert len(unique_prompts) > 1
