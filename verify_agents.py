#!/usr/bin/env python3
import json
import os

agents_dir = '/Users/automatocti/Documents/ust/course/FYP/simulator/backend/database/agents'
agent_files = sorted([f for f in os.listdir(agents_dir) if f.endswith('.json')])

print(f"Checking all {len(agent_files)} agent files:\n")
print(f"{'Agent':<12} {'activity_state':<16} {'conversation_state':<19} {'movement_state':<16}")
print("=" * 70)

all_valid = True
for filename in agent_files:
    try:
        with open(os.path.join(agents_dir, filename), 'r') as f:
            data = json.load(f)
        
        has_activity = 'activity_state' in data and isinstance(data['activity_state'], dict)
        has_interaction = 'conversation_state' in data and isinstance(data['conversation_state'], dict)
        has_movement = 'movement_state' in data and isinstance(data['movement_state'], dict)
        
        status = "✓" if (has_activity and has_interaction and has_movement) else "✗"
        all_valid = all_valid and (has_activity and has_interaction and has_movement)
        
        print(f"{filename[:-5]:<12} {str(has_activity):<16} {str(has_interaction):<19} {str(has_movement):<16} {status}")
    except Exception as e:
        print(f"{filename[:-5]:<12} ERROR: {e}")
        all_valid = False

print("=" * 70)
if all_valid:
    print("✓ All 15 agents have the required state structures!")
else:
    print("✗ Some agents are missing state structures")
