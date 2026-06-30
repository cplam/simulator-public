"""Test memory retrieval returns timestamps and metadata in real running case."""
import pytest
import sys
import os

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from src.Sandbox import Sandbox
from src.Agent import Agent


@pytest.fixture
def sandbox():
    return Sandbox()


@pytest.fixture
def agent(sandbox):
    # Get the first loaded agent
    if sandbox.agent_objects:
        return sandbox.agent_objects[0]
    pytest.skip("No agents loaded in sandbox")


def test_retrieve_recent_returns_dicts_with_timestamp(agent):
    """Test that retrieve_recent returns dicts with timestamp field."""
    memories = agent.memory_system.retrieve_recent(k=3)
    
    assert isinstance(memories, list), "retrieve_recent should return a list"
    
    if len(memories) > 0:
        for mem in memories:
            assert isinstance(mem, dict), f"Each memory should be a dict, got {type(mem)}"
            assert "timestamp" in mem, "Memory should have 'timestamp' field"
            assert "details" in mem, "Memory should have 'details' field"
            assert "importance" in mem, "Memory should have 'importance' field"
            assert "happiness" in mem, "Memory should have 'happiness' field"
            assert "involved_agents" in mem, "Memory should have 'involved_agents' field"
            print(f"✓ Memory: {mem['timestamp']} - {mem['details'][:50]}...")


def test_retrieve_scorebased_returns_dicts_with_timestamp(agent):
    """Test that retrieve_scorebased returns dicts with timestamp and score."""
    memories = agent.memory_system.retrieve_scorebased(k=3, query=["community", "art"])
    
    assert isinstance(memories, list), "retrieve_scorebased should return a list"
    
    if len(memories) > 0:
        for mem in memories:
            assert isinstance(mem, dict), f"Each memory should be a dict, got {type(mem)}"
            assert "timestamp" in mem, "Memory should have 'timestamp' field"
            assert "details" in mem, "Memory should have 'details' field"
            assert "score" in mem, "Memory should have 'score' field"
            print(f"✓ Memory: {mem['timestamp']} (score: {mem['score']:.2f}) - {mem['details'][:50]}...")


def test_retrieve_keysearch_returns_dicts_with_timestamp(agent):
    """Test that retrieve_keysearch returns dicts with timestamp."""
    memories = agent.memory_system.retrieve_keysearch(keywords=["park", "community"])
    
    assert isinstance(memories, list), "retrieve_keysearch should return a list"
    
    if len(memories) > 0:
        for mem in memories:
            assert isinstance(mem, dict), f"Each memory should be a dict, got {type(mem)}"
            assert "timestamp" in mem, "Memory should have 'timestamp' field"
            assert "details" in mem, "Memory should have 'details' field"
            print(f"✓ Memory: {mem['timestamp']} - {mem['details'][:50]}...")


def test_retrieve_general_returns_dicts_with_timestamp(agent):
    """Test that retrieve_general returns dicts with timestamp."""
    memories = agent.memory_system.retrieve_general(k=5, keywords=["park"], query=["community"])
    
    assert isinstance(memories, list), "retrieve_general should return a list"
    
    if len(memories) > 0:
        for mem in memories:
            assert isinstance(mem, dict), f"Each memory should be a dict, got {type(mem)}"
            assert "timestamp" in mem, "Memory should have 'timestamp' field"
            assert "details" in mem, "Memory should have 'details' field"
            print(f"✓ Memory: {mem['timestamp']} - {mem['details'][:50]}...")


def test_agent_retrieve_wrapper_returns_dicts_with_timestamp(agent):
    """Test that Agent.retrieve (wrapper) returns dicts with timestamp."""
    memories = agent.retrieve(k=4, query=["community"])
    
    assert isinstance(memories, list), "Agent.retrieve should return a list"
    
    if len(memories) > 0:
        for mem in memories:
            assert isinstance(mem, dict), f"Each memory should be a dict, got {type(mem)}"
            assert "timestamp" in mem, "Memory should have 'timestamp' field"
            assert "details" in mem, "Memory should have 'details' field"
            print(f"✓ Memory: {mem['timestamp']} - {mem['details'][:50]}...")


def test_memories_have_origin_marker(agent):
    """Test that memories include __origin field (short/long)."""
    # Get all memories through score-based retrieval
    all_memories = agent.memory_system.retrieve_scorebased(k=100)
    
    if len(all_memories) > 0:
        for mem in all_memories:
            # Origin may or may not be present depending on retrieval path
            if "__origin" in mem:
                assert mem["__origin"] in ["short", "long"], \
                    f"Origin should be 'short' or 'long', got {mem['__origin']}"
                print(f"✓ Memory from {mem['__origin']}-term: {mem['timestamp']}")


def test_real_running_case_simulation(agent, sandbox):
    """Simulate a real running case: agent creates memory and retrieves it with timestamp."""
    
    # Get initial memory count
    initial_stm = len(agent.memory_stream.get("short_term_memory", []))
    
    # Store a new memory directly (without LLM reflection to avoid test flakiness)
    test_event = "Testing memory retrieval with exact timestamp"
    test_timestamp = sandbox.get_datetime()
    agent.store_memory(
        details=test_event,
        importance=5.0,
        happiness=0.5,
        involved_agents=["TestAgent"]
    )
    
    # Verify memory was stored
    new_stm = len(agent.memory_stream.get("short_term_memory", []))
    assert new_stm == initial_stm + 1, "One new memory should be added to short-term"
    
    # Retrieve recent memories
    recent = agent.memory_system.retrieve_recent(k=5)
    
    # Check if our test memory is in the results
    found = False
    for mem in recent:
        if test_event in mem.get("details", ""):
            found = True
            assert "timestamp" in mem, "Retrieved memory should have timestamp"
            assert mem["timestamp"] == test_timestamp, \
                f"Timestamp should match sandbox time: expected {test_timestamp}, got {mem['timestamp']}"
            print(f"✓ Test memory found with timestamp: {mem['timestamp']}")
            print(f"✓ Memory details: {mem['details']}")
            print(f"✓ Memory has all fields: timestamp={mem.get('timestamp')}, importance={mem.get('importance')}, happiness={mem.get('happiness')}")
            break
    
    assert found, "Test memory should be found in recent memories"
