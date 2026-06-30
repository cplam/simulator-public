#!/usr/bin/env python3
"""
Test the configurable reset behavior for agent memory and relationships.
"""
import json
from pathlib import Path

backend_dir = Path(__file__).parent / 'backend'
alice_json_path = backend_dir / 'database' / 'agents' / 'Alice.json'
sandbox_json_path = backend_dir / 'database' / 'sandbox.json'

# Load Alice's data
with open(alice_json_path, 'r') as f:
    alice_data = json.load(f)

print("Testing configurable agent data reset behavior")
print("=" * 70)
print(f"\nAlice's JSON file contains:")
print(f"  - Relationships: {len(alice_data.get('relationships', {}))} ({list(alice_data.get('relationships', {}).keys())})")
print(f"  - Short-term memories: {len(alice_data.get('memory_stream', {}).get('short_term_memory', []))}")
print(f"  - Long-term memories: {len(alice_data.get('memory_stream', {}).get('long_term_memory', []))}")

# Load sandbox config
with open(sandbox_json_path, 'r') as f:
    sandbox_config = json.load(f)

reset_memory = sandbox_config.get("reset_agent_memory", False)
reset_relationships = sandbox_config.get("reset_agent_relationships", False)

print(f"\n📋 Current sandbox.json configuration:")
print(f"  - reset_agent_memory: {reset_memory}")
print(f"  - reset_agent_relationships: {reset_relationships}")

# Simulate the behavior
clean_item = dict(alice_data)

# Reset states (always happens)
clean_item["activity_state"] = {'active': False, 'activity_name': None, 'duration': None, 
                                  'start_time': None, 'paused': False, 'elapsed_minutes': 0}
clean_item["conversation_state"] = {'active': False, 'type': None, 'conversation_id': None,
                                     'participants': [], 'start_time': None, 'message_count': 0}
clean_item["movement_state"] = {'active': False, 'target_venue': None, 'objective': None}

# Conditionally reset memory and relationships
if reset_memory:
    clean_item["memory_stream"] = {"short_term_memory": [], "long_term_memory": []}
    
if reset_relationships:
    clean_item["relationships"] = {}

print(f"\n✨ Agent will be initialized with:")
print(f"  - Relationships: {len(clean_item.get('relationships', {}))} ({list(clean_item.get('relationships', {}).keys())})")
print(f"  - Short-term memories: {len(clean_item.get('memory_stream', {}).get('short_term_memory', []))}")
print(f"  - Long-term memories: {len(clean_item.get('memory_stream', {}).get('long_term_memory', []))}")
print(f"  - Activity state reset: ✓")
print(f"  - Interaction state reset: ✓")
print(f"  - Movement state reset: ✓")

print("\n" + "=" * 70)
print("📝 Configuration guide:")
print("\nTo preserve data from previous simulation (current setting):")
print('  Set in sandbox.json: "reset_agent_memory": false, "reset_agent_relationships": false')
print("  → Agents continue with their memories and relationships")
print("\nTo start fresh each simulation:")
print('  Set in sandbox.json: "reset_agent_memory": true, "reset_agent_relationships": true')
print("  → Agents start with empty memories and no relationships")
print("\nMixed mode (e.g., keep relationships but clear memories):")
print('  Set in sandbox.json: "reset_agent_memory": true, "reset_agent_relationships": false')
print("  → Flexible control for different scenarios")
print("=" * 70)
