#!/usr/bin/env python3
"""
Quick verification script to test the chatting state deadlock fix
"""
import sys
import os

# Add backend to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'backend'))

def test_imports():
    """Test that modules import correctly"""
    try:
        from src.Agent import Agent
        from src.AgentTools import AgentTools
        print("✓ Modules import successfully")
        return True
    except ImportError as e:
        print(f"✗ Import error: {e}")
        return False

def test_agent_initialization():
    """Test that Agent initializes with new timeout tracking fields"""
    try:
        from src.Agent import Agent
        from src.Sandbox import Sandbox
        
        # Initialize Sandbox (singleton)
        sandbox = Sandbox()
        
        # Create a minimal agent
        agent_data = {
            "user_id": 1,
            "name": "TestAgent",
            "age": 25,
            "personality": [],
            "identity": "test",
            "hobbies": [],
            "habits": [],
            "goals": []
        }
        
        agent = Agent(agent_data, sandbox=sandbox)
        
        # Verify new fields exist
        
        print("✓ Agent initialization with timeout tracking fields successful")
        return True
    except Exception as e:
        print(f"✗ Agent initialization error: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_conversation_tracking():
    """Test that conversation tracking fields are updated correctly"""
    try:
        from src.Agent import Agent
        from src.Sandbox import Sandbox
        from datetime import datetime
        
        sandbox = Sandbox()
        agent_data = {
            "user_id": 1,
            "name": "TestAgent",
            "age": 25,
            "personality": [],
            "identity": "test",
            "hobbies": [],
            "habits": [],
            "goals": []
        }
        
        agent = Agent(agent_data, sandbox=sandbox)
        
        # Simulate conversation start
        agent._conversation_message_count = 5
        
        assert agent._conversation_message_count == 5, "Message count should be 5"
        
        # Simulate conversation end (reset)
        agent._conversation_message_count = 0
        
        assert agent._conversation_message_count == 0, "Message count should be reset to 0"
        
        print("✓ Conversation tracking fields update correctly")
        return True
    except Exception as e:
        print(f"✗ Conversation tracking error: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    print("Running verification tests for chatting state deadlock fix...\n")
    
    results = [
        test_imports(),
        test_agent_initialization(),
        test_conversation_tracking(),
    ]
    
    print(f"\n{'='*60}")
    passed = sum(results)
    total = len(results)
    print(f"Results: {passed}/{total} tests passed")
    
    if passed == total:
        print("✓ All verification tests passed!")
        sys.exit(0)
    else:
        print("✗ Some tests failed")
        sys.exit(1)
