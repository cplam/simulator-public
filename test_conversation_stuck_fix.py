#!/usr/bin/env python3
"""
Test that conversation doesn't get stuck when:
1. A selected speaker stays silent
2. No one is selected to speak (all scores too low)
"""
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'backend'))

from src.Sandbox import Sandbox
import time

def test_conversation_continues_after_silence():
    """Test that conversation can continue after a speaker stays silent"""
    print("=" * 70)
    print("TEST: Conversation Continues After Selected Speaker Stays Silent")
    print("=" * 70)
    
    sandbox = Sandbox()
    manager = sandbox.agent_manager
    agents = sandbox.agent_objects
    
    alice, bob, anya = agents[0], agents[2], agents[1]
    
    # Position agents close together
    alice.current_position = [0, 0]
    bob.current_position = [1, 1]
    anya.current_position = [2, 2]
    
    # Reset conversations
    manager.reset_conversations()
    
    # Create a group conversation
    alice.tools.speak_to_others(bob.name, "Hi everyone!")
    conv_id = alice.conversation_state.get('conversation_id')
    
    # Manually add participants
    bob._add_conversation(conv_id, ['Alice', 'Bob'])
    manager.add_participant_to_conversation(conv_id, anya.name)
    anya._add_conversation(conv_id, ['Alice', 'Bob', 'Anya'])
    
    conv = manager._conversations_by_id[conv_id]
    
    print(f"\n1. Initial message sent by Alice")
    print(f"   Conversation ID: {conv_id}")
    print(f"   Participants: {conv['participants']}")
    print(f"   Messages: {len(conv['messages'])}")
    
    # Simulate a turn where the selected speaker stays silent
    # This would normally happen if an agent decides not to respond
    print(f"\n2. Initiating group turn (scoring phase)...")
    
    # Check if there's a turn state
    turn_state_before = manager._group_turn_states.get(conv_id)
    print(f"   Turn state before: {turn_state_before is not None}")
    
    # Wait for any pending turn to resolve
    time.sleep(4)
    
    # Send another message to trigger a new turn
    print(f"\n3. Bob sends a new message...")
    result = manager.send_message(
        bob.name, "group", "How is everyone?",
        conversation_id=conv_id, addressed_to=None
    )
    
    print(f"   Result: {result}")
    print(f"   Messages now: {len(conv['messages'])}")
    
    # Check if new turn state was created
    time.sleep(1)
    turn_state_after = manager._group_turn_states.get(conv_id)
    print(f"   Turn state after new message: {turn_state_after is not None}")
    
    if turn_state_after is not None:
        print(f"   Turn resolved: {turn_state_after.get('resolved', False)}")
        print(f"   Selected speaker: {turn_state_after.get('selected_speaker')}")
    
    # Wait for turn to complete
    time.sleep(6)
    
    # Check if turn state was cleaned up
    turn_state_final = manager._group_turn_states.get(conv_id)
    print(f"\n4. After turn completion:")
    print(f"   Turn state cleaned up: {turn_state_final is None}")
    
    # Try sending one more message to ensure conversation isn't stuck
    print(f"\n5. Anya sends another message...")
    result2 = manager.send_message(
        anya.name, "group", "I'm doing great!",
        conversation_id=conv_id, addressed_to=None
    )
    
    print(f"   Result: {result2}")
    print(f"   Final message count: {len(conv['messages'])}")
    
    # Success if we can send multiple messages without getting stuck
    if len(conv['messages']) >= 3 and result2 == conv_id:
        print("\n   ✓ PASS: Conversation can continue after silence!")
        return True
    else:
        print("\n   ✗ FAIL: Conversation appears stuck")
        return False


def test_cleaned_up_resolved_states():
    """Test that resolved turn states are cleaned up properly"""
    print("\n" + "=" * 70)
    print("TEST: Resolved Turn States Are Cleaned Up")
    print("=" * 70)
    
    sandbox = Sandbox()
    manager = sandbox.agent_manager
    agents = sandbox.agent_objects
    
    alice, bob, anya = agents[0], agents[2], agents[1]
    
    # Position agents close together
    alice.current_position = [0, 0]
    bob.current_position = [1, 1]
    anya.current_position = [2, 2]
    
    # Reset conversations
    manager.reset_conversations()
    
    # Create a group conversation
    alice.tools.speak_to_others(bob.name, "Testing!")
    conv_id = alice.conversation_state.get('conversation_id')
    
    # Add participants
    bob._add_conversation(conv_id, ['Alice', 'Bob'])
    manager.add_participant_to_conversation(conv_id, anya.name)
    anya._add_conversation(conv_id, ['Alice', 'Bob', 'Anya'])
    
    print(f"\n1. Group conversation created with 3 participants")
    print(f"   Conversation ID: {conv_id}")
    
    # Send a message to trigger turn
    manager.send_message(bob.name, "group", "Hello!", conversation_id=conv_id)
    
    print(f"\n2. Message sent, turn initiated")
    turn_states_count = len(manager._group_turn_states)
    print(f"   Active turn states: {turn_states_count}")
    
    # Wait for turn to resolve (3 second timeout)
    time.sleep(4)
    
    print(f"\n3. After resolution timeout:")
    turn_state = manager._group_turn_states.get(conv_id)
    if turn_state:
        print(f"   Turn state still exists: {turn_state.get('resolved', False)}")
    else:
        print(f"   Turn state: None (cleaned up)")
    
    # Wait for cleanup (5 second timeout for resolved states)
    time.sleep(6)
    
    print(f"\n4. After cleanup timeout:")
    turn_state_final = manager._group_turn_states.get(conv_id)
    print(f"   Turn state exists: {turn_state_final is not None}")
    
    if turn_state_final is None:
        print("\n   ✓ PASS: Resolved states are cleaned up!")
        return True
    else:
        print("\n   ✗ FAIL: Resolved state not cleaned up")
        return False


def run_all_tests():
    """Run all conversation stuck fix tests"""
    print("\n" + "=" * 70)
    print("CONVERSATION STUCK FIX - TEST SUITE")
    print("=" * 70)
    
    results = []
    
    try:
        results.append(("Conversation Continues After Silence", test_conversation_continues_after_silence()))
    except Exception as e:
        print(f"\n✗ TEST 1 FAILED WITH EXCEPTION: {e}")
        import traceback
        traceback.print_exc()
        results.append(("Conversation Continues After Silence", False))
    
    try:
        results.append(("Resolved States Cleaned Up", test_cleaned_up_resolved_states()))
    except Exception as e:
        print(f"\n✗ TEST 2 FAILED WITH EXCEPTION: {e}")
        import traceback
        traceback.print_exc()
        results.append(("Resolved States Cleaned Up", False))
    
    # Print summary
    print("\n" + "=" * 70)
    print("TEST SUMMARY")
    print("=" * 70)
    
    passed = sum(1 for _, result in results if result)
    total = len(results)
    
    for test_name, result in results:
        status = "✓ PASS" if result else "✗ FAIL"
        print(f"{status}: {test_name}")
    
    print(f"\nTotal: {passed}/{total} tests passed")
    
    if passed == total:
        print("\n🎉 ALL TESTS PASSED!")
        return 0
    else:
        print(f"\n⚠️  {total - passed} test(s) failed")
        return 1


if __name__ == "__main__":
    exit_code = run_all_tests()
    sys.exit(exit_code)
