import pytest
from unittest.mock import MagicMock, patch
import json
from datetime import datetime
import sys
import os

# Ensure backend root on path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from src.Agent import Agent

class MockMap:
    def get_coordinate(self, area, facility):
        return [0, 0]

    def get_random_coordinate(self):
        return [1, 1]

class MockSandbox:
    def __init__(self):
        self.map = MockMap()
        
    def get_datetime(self):
        return "2025-10-11 10:00:00"

    def get_llm_time(self):
        return "10:00"

def test_relationship_update():
    # Setup agent
    agent = Agent(
        name="Alice",
        user_id=1,
        sandbox=MockSandbox()
    )
    
    # Setup initial relationship
    agent.relationships = {
        "Bob": {
            "relationship_score": 0.5,
            "relationship_type": "Classmate",
            "information": "Bob is a student.",
            "collective memory description": "Met once.",
            "last_updated": "2025-10-10 00:00:00"
        }
    }
    
    # Setup memories
    agent.memory_stream["short_term_memory"] = [
        {
            "timestamp": "2025-10-10 10:00:00", # Old
            "details": "Met Bob.",
            "involved_agents": ["Bob"],
            "importance": 0.5,
            "happiness": 0.5
        },
        {
            "timestamp": "2025-10-11 09:00:00", # New
            "details": "Had a great lunch with Bob.",
            "involved_agents": ["Bob"],
            "importance": 0.8,
            "happiness": 0.9
        }
    ]
    
    # Mock LLM
    mock_response = {
        "relationship_score": 0.8,
        "relationship_type": "Close Friend",
        "information": "Bob is a student and a good friend.",
        "collective memory description": "Met once and had a great lunch."
    }
    
    with patch('src.agent._relationships.MODEL') as mock_model:
        mock_model.system_prompting.return_value = json.dumps(mock_response)
        
        # Call update
        agent.update_relationships()
        
        # Assertions
        bob_rel = agent.relationships["Bob"]
        assert bob_rel["relationship_score"] == 0.8
        assert bob_rel["relationship_type"] == "Close Friend"
        assert bob_rel["collective memory description"] == "Met once and had a great lunch."
        assert bob_rel["last_updated"] == "2025-10-11 10:00:00"
        
        # Verify LLM was called with correct context
        args, kwargs = mock_model.system_prompting.call_args
        user_prompt = kwargs['user']
        assert "Had a great lunch with Bob" in user_prompt
        # Both should be in prompt because last_updated is 00:00:00
        assert "Met Bob" in user_prompt 

def test_relationship_update_filtering():
    # Setup agent
    agent = Agent(
        name="Alice",
        user_id=1,
        sandbox=MockSandbox()
    )
    
    # Setup initial relationship
    agent.relationships = {
        "Bob": {
            "relationship_score": 0.5,
            "relationship_type": "Classmate",
            "information": "Bob is a student.",
            "collective memory description": "Met once.",
            "last_updated": "2025-10-10 12:00:00" # After first memory
        }
    }
    
    # Setup memories
    agent.memory_stream["short_term_memory"] = [
        {
            "timestamp": "2025-10-10 10:00:00", # Old
            "details": "Met Bob.",
            "involved_agents": ["Bob"],
            "importance": 0.5,
            "happiness": 0.5
        },
        {
            "timestamp": "2025-10-11 09:00:00", # New
            "details": "Had a great lunch with Bob.",
            "involved_agents": ["Bob"],
            "importance": 0.8,
            "happiness": 0.9
        }
    ]
    
    # Mock LLM
    mock_response = {
        "relationship_score": 0.8,
        "relationship_type": "Close Friend",
        "information": "Bob is a student and a good friend.",
        "collective memory description": "Met once and had a great lunch."
    }
    
    with patch('src.agent._relationships.MODEL') as mock_model:
        mock_model.system_prompting.return_value = json.dumps(mock_response)
        
        # Call update
        agent.update_relationships()
        
        # Verify LLM was called with correct context
        args, kwargs = mock_model.system_prompting.call_args
        user_prompt = kwargs['user']
        assert "Had a great lunch with Bob" in user_prompt
        assert "Met Bob" not in user_prompt


def test_relationship_update_ignores_future_last_updated():
    agent = Agent(
        name="Alice",
        user_id=1,
        sandbox=MockSandbox()
    )

    # Simulate persisted relationship metadata from a later run/time.
    agent.relationships = {
        "Bob": {
            "relationship_score": 0.5,
            "relationship_type": "Classmate",
            "information": "Bob is a student.",
            "collective memory description": "Met once.",
            "last_updated": "2025-10-11 12:00:00",
        }
    }

    agent.memory_stream["short_term_memory"] = [
        {
            "timestamp": "2025-10-11 09:00:00",
            "details": "Had a great lunch with Bob.",
            "involved_agents": ["Bob"],
            "importance": 0.8,
            "happiness": 0.9,
        }
    ]

    mock_response = {
        "relationship_score": 0.9,
        "relationship_type": "Close Friend",
        "information": "Bob is a close friend.",
        "collective memory description": "Lunch together was great."
    }

    with patch('src.agent._relationships.MODEL') as mock_model:
        mock_model.system_prompting.return_value = json.dumps(mock_response)

        updated = agent.update_relationship_for("Bob", source="conversation_end")

        assert updated is True
        assert agent.relationships["Bob"]["relationship_score"] == 0.9
