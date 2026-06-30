"""AgentPersistenceMixin – JSON file save/load for agent profiles."""
from __future__ import annotations

import json
import os
import sys


class AgentPersistenceMixin:
    """Handles save_profile with cross-platform file locking."""

    def save_profile(self) -> bool:
        """Persist current state to the agent's JSON file.

        Returns True on success, False on failure.
        """
        try:
            base_dir = os.path.abspath(
                os.path.join(os.path.dirname(__file__), '..', '..', 'database')
            )
            agent_file = os.path.join(base_dir, 'agents', f'{self.name}.json')

            if not os.path.exists(agent_file):
                print(
                    f"[{self.name}] Warning: Agent file {agent_file} does not exist, "
                    "cannot save."
                )
                return False

            with open(agent_file, 'r', encoding='utf-8') as f:
                existing_data = json.load(f)

            existing_data['relationships'] = self.relationships
            existing_data['memory_stream'] = {
                "short_term_memory": [
                    {k: v for k, v in m.items() if k != '_embedding'}
                    for m in self.memory_stream.get("short_term_memory", [])
                ],
                "long_term_memory": [
                    {k: v for k, v in m.items() if k != '_embedding'}
                    for m in self.memory_stream.get("long_term_memory", [])
                ],
            }
            existing_data['action_icon'] = self.action_icon
            existing_data['activity_state'] = self.activity_state
            existing_data['conversation_state'] = self.conversation_state
            existing_data['movement_state'] = self.movement_state
            existing_data['current_venue'] = self.current_venue
            existing_data['current_position'] = self.current_position
            existing_data['todo'] = self.todo
            existing_data['cot_enabled'] = self.cot_enabled

            if sys.platform == 'win32':
                import msvcrt
                with open(agent_file, 'w', encoding='utf-8') as f:
                    msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
                    try:
                        json.dump(existing_data, f, indent=4, ensure_ascii=False)
                    finally:
                        f.seek(0)
                        msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                import fcntl
                with open(agent_file, 'w', encoding='utf-8') as f:
                    fcntl.flock(f.fileno(), fcntl.LOCK_EX)
                    try:
                        json.dump(existing_data, f, indent=4, ensure_ascii=False)
                    finally:
                        fcntl.flock(f.fileno(), fcntl.LOCK_UN)

            # print(f"[{self.name}] Profile saved successfully to {agent_file}")
            return True

        except Exception as e:
            print(f"[{self.name}] Failed to save profile: {e}")
            return False
