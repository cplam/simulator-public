"""
Test script to verify the duplicate message bug fix.

Bug description:
Agents repeat the same message in group conversations.
"""

import sys
import time
import requests

API_BASE = "http://localhost:5000/api"

def get_conversations():
    """Fetch all conversations."""
    response = requests.get(f"{API_BASE}/agent/conversations?include_messages=true")
    response.raise_for_status()
    return response.json()["data"]["conversations"]

def check_duplicate_messages():
    """Check if any conversation has duplicate consecutive messages from the same sender."""
    convs = get_conversations()
    duplicates_found = []
    
    for conv in convs:
        messages = conv.get("messages", [])
        if len(messages) < 2:
            continue
            
        # Check for duplicate consecutive messages
        for i in range(len(messages) - 1):
            msg1 = messages[i]
            msg2 = messages[i + 1]
            
            if (msg1["sender"] == msg2["sender"] and 
                msg1["message"] == msg2["message"]):
                duplicates_found.append({
                    "conversation_id": conv["id"],
                    "sender": msg1["sender"],
                    "message": msg1["message"],
                    "participants": conv["participants"]
                })
                print(f"❌ DUPLICATE FOUND in conversation {conv['id']}:")
                print(f"   Sender: {msg1['sender']}")
                print(f"   Message: {msg1['message'][:50]}...")
                print(f"   Participants: {conv['participants']}")
    
    if duplicates_found:
        print(f"\n❌ Found {len(duplicates_found)} duplicate message issues")
        return False
    else:
        print("✅ No duplicate messages found!")
        return True

def check_left_participant_visibility():
    """Check if participants who left are still visible in conversation history."""
    convs = get_conversations()
    issues_found = []
    
    for conv in convs:
        if conv.get("ended_at") and conv.get("ended_reason") == "participant_left":
            messages = conv.get("messages", [])
            all_senders = set(msg["sender"] for msg in messages)
            current_participants = set(conv.get("participants", []))
            
            # Check if any sender is not in current participants
            missing = all_senders - current_participants
            if missing:
                issues_found.append({
                    "conversation_id": conv["id"],
                    "missing_participants": list(missing),
                    "current_participants": list(current_participants),
                    "all_senders": list(all_senders)
                })
                print(f"❌ VISIBILITY ISSUE in conversation {conv['id']}:")
                print(f"   Missing from participants list: {missing}")
                print(f"   Current participants: {current_participants}")
    
    if issues_found:
        print(f"\n❌ Found {len(issues_found)} participant visibility issues")
        return False
    else:
        print("✅ All participants properly tracked!")
        return True

if __name__ == "__main__":
    print("=" * 60)
    print("Testing duplicate message and participant visibility fixes")
    print("=" * 60)
    
    try:
        print("\n1. Checking for duplicate messages...")
        dup_ok = check_duplicate_messages()
        
        print("\n2. Checking participant visibility after leaving...")
        vis_ok = check_left_participant_visibility()
        
        print("\n" + "=" * 60)
        if dup_ok and vis_ok:
            print("✅ ALL TESTS PASSED!")
            sys.exit(0)
        else:
            print("❌ SOME TESTS FAILED")
            sys.exit(1)
    except requests.exceptions.ConnectionError:
        print("❌ ERROR: Cannot connect to backend at", API_BASE)
        print("   Please ensure the backend is running.")
        sys.exit(1)
    except Exception as e:
        print(f"❌ ERROR: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
