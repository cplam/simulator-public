"""RelationshipUpdater – updates agent-pair relationship scores post-interaction."""
from __future__ import annotations

import itertools
from typing import Any, Dict, List, Optional

from ..ws import broadcast_conversation_event


class RelationshipUpdater:
    """Orchestrates relationship updates between agent pairs.

    Called after:
    - Agents share a venue during an activity (``update_after_joint_activity``)
    """

    def __init__(self, manager: Any) -> None:
        self._manager = manager

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def update_after_joint_activity(
        self,
        agent_name: str,
        activity_name: str,
        venue: Dict[str, str],
        co_located_agents: List[str],
    ) -> None:
        """Update relationships between *agent_name* and agents at the same venue."""
        if not co_located_agents:
            return

        agent = self._manager.get_agent_by_name(agent_name)
        if not agent:
            return

        updates: Dict[str, Dict] = {}
        location_str = (
            f"{venue.get('area', 'unknown')} - {venue.get('facility', 'unknown')}"
        )

        for other_name in co_located_agents:
            other_agent = self._manager.get_agent_by_name(other_name)
            if not other_agent:
                continue

            try:
                updated_ok = agent.update_relationship_for(
                    other_name, source="joint_activity"
                )
                updates[other_name] = {
                    "updated": bool(updated_ok),
                    "target": other_name,
                    "activity": activity_name,
                    "location": location_str,
                }

                agent.save_profile()
                try:
                    agent.resolve_sighting_memories(other_name)
                except Exception:
                    pass
                agent.create_memory_from_event(
                    f"Spent time doing '{activity_name}' at {location_str} with {other_name}.",
                    involved_agents=[other_name],
                )
                print(
                    f"[RelationshipUpdater] Updated {agent_name} → {other_name} "
                    f"after joint activity '{activity_name}'"
                )
            except Exception as e:
                print(
                    f"[RelationshipUpdater] Failed {agent_name} → {other_name} "
                    f"after joint activity: {e}"
                )
                updates[other_name] = {
                    "updated": False,
                    "target": other_name,
                    "activity": activity_name,
                    "location": location_str,
                }

        if updates:
            try:
                broadcast_conversation_event(
                    "relationship_updated",
                    {
                        "conversation_id": None,
                        "participants": [agent_name] + co_located_agents,
                        "updates": updates,
                        "source": "joint_activity",
                        "activity": activity_name,
                        "location": location_str,
                    },
                )
            except Exception:
                pass

    def get_agents_in_same_venue(
        self, agent_name: str, venue: Dict[str, str]
    ) -> List[str]:
        """Return names of all agents co-located in *venue* (area + facility)."""
        area, facility = venue.get("area"), venue.get("facility")
        if not area or not facility:
            return []
        result = []
        for ag in self._manager.agents:
            if ag.name == agent_name:
                continue
            v = getattr(ag, "current_venue", {})
            if v.get("area") == area and v.get("facility") == facility:
                result.append(ag.name)
        return result
