#!/usr/bin/env python3
"""
Update all agent JSON files to include new state structures:
- activity_state
- conversation_state  
- movement_state
"""
import json
import os
from pathlib import Path

# Default state structures
DEFAULT_ACTIVITY_STATE = {
    "active": False,
    "activity_name": None,
    "duration": None,
    "start_time": None,
    "paused": False,
    "elapsed_minutes": 0
}

DEFAULT_INTERACTION_STATE = {
    "active": False,
    "type": None,
    "conversation_id": None,
    "participants": [],
    "start_time": None,
    "message_count": 0
}

DEFAULT_MOVEMENT_STATE = {
    "active": False,
    "target_venue": None,
    "objective": None
}

def update_agent_file(filepath: Path):
    """Update a single agent JSON file with new state structures."""
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        # Check if already has new states
        has_new_states = all(key in data for key in ['activity_state', 'conversation_state', 'movement_state'])
        
        if has_new_states:
            print(f"✓ {filepath.name} already has new state structures")
            return
        
        # Add new state structures if missing
        if 'activity_state' not in data:
            data['activity_state'] = DEFAULT_ACTIVITY_STATE.copy()
        if 'conversation_state' not in data:
            data['conversation_state'] = DEFAULT_INTERACTION_STATE.copy()
        if 'movement_state' not in data:
            data['movement_state'] = DEFAULT_MOVEMENT_STATE.copy()
        
        # Write back to file
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=4, ensure_ascii=False)
        
        print(f"✓ Updated {filepath.name}")
        
    except Exception as e:
        print(f"✗ Failed to update {filepath.name}: {e}")

def main():
    agents_dir = Path(__file__).parent / 'backend' / 'database' / 'agents'
    
    if not agents_dir.exists():
        print(f"Error: Agents directory not found at {agents_dir}")
        return
    
    # Get all JSON files
    agent_files = sorted(agents_dir.glob('*.json'))
    
    print(f"Found {len(agent_files)} agent files to update\n")
    
    for filepath in agent_files:
        update_agent_file(filepath)
    
    print(f"\n✓ All agent files processed!")

if __name__ == '__main__':
    main()
