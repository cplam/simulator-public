"""AgentRelationshipMixin – relationship queries, reflection, and LLM-based updates."""
from __future__ import annotations

import json
import random
from datetime import datetime
from typing import Any, Dict, List

from ..Utils import JsonUtils
from ..SimulationLogger import get_logger, AgentTrajectoryLogger
from ._constants import MODEL, DEFAULT_RELATIONSHIP, synchronized_method


class AgentRelationshipMixin:
    """Manages per-agent relationship data and LLM-driven insight generation."""

    # ------------------------------------------------------------------
    # Simple queries
    # ------------------------------------------------------------------

    def get_relationship_status(self) -> List[str]:
        print(f"[{self.name}] has its relationships checked.")
        return [f"{n}: {self.get_relationship_description(n)}" for n, info in self.relationships.items()]

    def get_relationship(self, other_agent_name: str) -> str:
        return self.relationships.get(other_agent_name, DEFAULT_RELATIONSHIP)

    def get_relationship_description(self, other_agent_name: str) -> str:
        info = self.relationships.get(other_agent_name, DEFAULT_RELATIONSHIP)
        return f"Relationship Score (-10 to 10): {info.get('relationship_score', 0)}; Type: {info.get('relationship_type', 'unknown')}; Info: {info.get('information', '')}; Important moments shared: {info.get('collective memory description', '')}"

    # ------------------------------------------------------------------
    # Daily reflection
    # ------------------------------------------------------------------

    @synchronized_method
    def daily_reflection(self, M: int = 5, K: int = 3) -> List[Dict[str, Any]]:
        """Generate M high-level insights from STM + K random LTMs; store to LTM."""
        stm = self.memory_stream.get("short_term_memory", [])
        ltm = self.memory_stream.get("long_term_memory", [])
        insights = []

        for _ in range(M):
            selected_ltm = random.sample(ltm, min(K, len(ltm))) if ltm else []
            attributes = self.get_profile(get_memory=False)

            try:
                stm_str = json.dumps([m.get('details', '') for m in stm], indent=2)
            except Exception:
                stm_str = "[]"
            try:
                ltm_str = json.dumps([m.get('details', '') for m in selected_ltm], indent=2)
            except Exception:
                ltm_str = "[]"

            attributes['short_term_memories'] = stm_str
            attributes['long_term_memories'] = ltm_str

            prompt_tpl = type(self).prompts.get('daily_reflection')
            if not prompt_tpl:
                print(f"[{self.name}] Warning: daily_reflection prompt not found.")
                break

            user = prompt_tpl.safe_substitute(**attributes)
            system = type(self).prompts['system'].safe_substitute(**attributes)
            response = MODEL.system_prompting(user=user, system=system, caller=self.tools)
            content = (
                response['content']
                if isinstance(response, dict) and 'content' in response
                else response
            )

            insight_text = "Reflected on life."
            importance = 5.0
            happiness = 0.0

            try:
                parsed = JsonUtils.extract_json(content)
                if parsed:
                    insight_text = parsed.get('insight', insight_text)
                    importance = float(parsed.get('importance', 5.0))
                    happiness = float(parsed.get('happiness', 0.0))
            except Exception as e:
                print(f"[{self.name}] Failed to parse daily reflection: {e}")

            piece = {
                "timestamp": self.sandbox.get_datetime(),
                "details": insight_text,
                "involved_agents": [],
                "importance": importance,
                "happiness": happiness,
                "type": "reflection",
            }
            if self.memory_system:
                self.memory_system.add_long_term_memory(piece)
            else:
                print(f"[{self.name}] Warning: No memory system to store daily reflection.")

            insights.append(piece)
            self.store_log(f"Generated Insight: {insight_text}")

        return insights

    # ------------------------------------------------------------------
    # Interview
    # ------------------------------------------------------------------

    def interview(self, message: str) -> str:
        """Non-world-affecting developer/researcher Q&A."""
        attributes = self.get_profile(get_memory=False)
        system = type(self).prompts['system'].safe_substitute(**attributes)
        from ..AgentTools import AgentTools
        response_raw = MODEL.system_prompting(
            user=message, system=system, caller=self.tools,
            tools=AgentTools.memory_tools
        )

        if isinstance(response_raw, dict):
            if 'content' in response_raw:
                content = response_raw['content']
                if isinstance(content, str):
                    content = content.strip()
                    for prefix in ('```json', '```'):
                        if content.startswith(prefix):
                            content = content[len(prefix):]
                    if content.endswith('```'):
                        content = content[:-3]
                    content = content.strip()
                    try:
                        return json.loads(content).get('response', content)
                    except json.JSONDecodeError:
                        return content
                return str(content)
            return response_raw.get('response', str(response_raw))
        if isinstance(response_raw, str):
            try:
                return json.loads(response_raw).get('response', response_raw)
            except (json.JSONDecodeError, AttributeError):
                return response_raw
        return str(response_raw)

    # ------------------------------------------------------------------
    # Relationship update
    # ------------------------------------------------------------------

    def update_relationships(self) -> None:
        """Update all known agent relationships based on new memories."""
        print(f"[{self.name}] Updating relationships...")
        stm = self.memory_stream.get("short_term_memory", [])
        ltm = self.memory_stream.get("long_term_memory", [])
        all_memories = stm + ltm
        current_time = (
            self.sandbox.get_datetime() if self.sandbox
            else datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        )
        try:
            current_dt = datetime.strptime(current_time, "%Y-%m-%d %H:%M:%S")
        except ValueError:
            current_dt = datetime.max

        for target_agent, rel_data in self.relationships.items():
            last_updated_str = rel_data.get('last_updated', '1970-01-01 00:00:00')
            try:
                last_updated = datetime.strptime(last_updated_str, "%Y-%m-%d %H:%M:%S")
            except ValueError:
                last_updated = datetime.min
            if last_updated > current_dt:
                # Relationship data persisted from a previous run may carry a future timestamp.
                # Clamp it so this run can still learn from current memories.
                last_updated = datetime.min

            new_memories = []
            for mem in all_memories:
                involved = mem.get('involved_agents', [])
                if involved and target_agent in involved:
                    try:
                        ts = datetime.strptime(mem.get('timestamp', ''), "%Y-%m-%d %H:%M:%S")
                        if ts > last_updated:
                            new_memories.append(mem)
                    except ValueError:
                        pass

            if not new_memories:
                continue

            print(
                f"[{self.name}] Updating relationship with {target_agent} "
                f"based on {len(new_memories)} new memories."
            )
            attributes = self.get_profile(get_memory=False)
            attributes['target_agent'] = target_agent
            attributes['current_relationship'] = json.dumps(rel_data, indent=2)
            attributes['new_memories'] = json.dumps(
                JsonUtils.to_dict(new_memories), indent=2
            )

            prompt_tpl = type(self).prompts.get('update_relationship')
            if not prompt_tpl:
                print(f"[{self.name}] Warning: update_relationship prompt not found.")
                continue

            user = prompt_tpl.safe_substitute(**attributes)
            system = type(self).prompts['system'].safe_substitute(**attributes)
            response = MODEL.system_prompting(user=user, system=system, caller=self.tools)
            content = (
                response['content']
                if isinstance(response, dict) and 'content' in response
                else response
            )

            try:
                parsed = JsonUtils.extract_json(content)
                if parsed:
                    self._apply_relationship_update(
                        target_agent,
                        parsed,
                        current_time,
                        source="memory_update",
                        was_new_relationship=False,
                        previous_relationship=rel_data,
                    )
            except Exception as e:
                print(
                    f"[{self.name}] Failed to parse relationship update "
                    f"for {target_agent}: {e}"
                )

    def update_relationship_for(self, target_agent: str, source: str = "memory_update") -> bool:
        """Update relationship with one agent; creates default if it doesn't exist.

        Returns True if the relationship was updated, False otherwise.
        """
        print(f"[{self.name}] Updating relationship with {target_agent}...", end=' ')
        was_new_relationship = target_agent not in self.relationships
        if target_agent not in self.relationships:
            print(f"(new relationship)")
            self.relationships[target_agent] = DEFAULT_RELATIONSHIP.copy()
        else:
            print()

        rel_data = self.relationships[target_agent]
        stm = self.memory_stream.get("short_term_memory", [])
        ltm = self.memory_stream.get("long_term_memory", [])
        all_memories = stm + ltm
        current_time = (
            self.sandbox.get_datetime() if self.sandbox
            else datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        )
        try:
            current_dt = datetime.strptime(current_time, "%Y-%m-%d %H:%M:%S")
        except ValueError:
            current_dt = datetime.max

        last_updated_str = rel_data.get('last_updated', '1970-01-01 00:00:00')
        try:
            last_updated = datetime.strptime(last_updated_str, "%Y-%m-%d %H:%M:%S")
        except ValueError:
            last_updated = datetime.min
        if last_updated > current_dt:
            # Relationship data persisted from a previous run may carry a future timestamp.
            # Clamp it so this run can still learn from current memories.
            last_updated = datetime.min

        new_memories = []
        for mem in all_memories:
            involved = mem.get('involved_agents', [])
            if involved and target_agent in involved:
                try:
                    ts = datetime.strptime(mem.get('timestamp', ''), "%Y-%m-%d %H:%M:%S")
                    if ts > last_updated:
                        new_memories.append(mem)
                except ValueError:
                    pass

        if not new_memories:
            print(f"[{self.name}] No new memories with {target_agent} since last update.")
            try:
                self.save_profile()
            except Exception:
                pass
            return False

        # print(f"[{self.name}] Found {len(new_memories)} new memories with {target_agent}.")

        attributes = self.get_profile(get_memory=False)
        attributes['target_agent'] = target_agent
        attributes['current_relationship'] = json.dumps(rel_data, indent=2)
        attributes['new_memories'] = json.dumps(
            JsonUtils.to_dict(new_memories), indent=2
        )

        prompt_tpl = type(self).prompts.get('update_relationship')
        if not prompt_tpl:
            print(f"[{self.name}] Warning: update_relationship prompt not found.")
            return False

        user = prompt_tpl.safe_substitute(**attributes)
        system = type(self).prompts['system'].safe_substitute(**attributes)
        response = MODEL.system_prompting(user=user, system=system, caller=self.tools)
        content = (
            response['content']
            if isinstance(response, dict) and 'content' in response
            else response
        )

        try:
            parsed = JsonUtils.extract_json(content)
            if parsed:
                self._apply_relationship_update(
                    target_agent,
                    parsed,
                    current_time,
                    source=source,
                    was_new_relationship=was_new_relationship,
                    previous_relationship=rel_data,
                )
                # print(f"[{self.name}] Successfully updated relationship with {target_agent}.")
                try:
                    self.save_profile()
                except Exception:
                    pass
                try:
                    if self.relationships.get(target_agent, {}).get("relationship_type") != "stranger":
                        self.resolve_sighting_memories(target_agent)
                except Exception:
                    pass
                return True
        except Exception as e:
            print(
                f"[{self.name}] Failed to parse relationship update for {target_agent}: {e}"
            )
        return False

    # ------------------------------------------------------------------
    # Internal helper
    # ------------------------------------------------------------------

    def _apply_relationship_update(
        self,
        target_agent: str,
        parsed: Dict,
        current_time: str,
        source: str = "memory_update",
        was_new_relationship: bool = False,
        previous_relationship: Dict[str, Any] | None = None,
    ) -> None:
        print(f"[{self.name}] Applying relationship update: {parsed}")
        before = dict(previous_relationship or self.relationships.get(target_agent, {}) or {})
        for field in ('relationship_score', 'relationship_type', 'information',
                      'collective memory description'):
            if field in parsed:
                value = parsed[field]
                if field == 'relationship_score':
                    value = float(value)
                self.relationships[target_agent][field] = value
        self.relationships[target_agent]['last_updated'] = current_time

        try:
            after = dict(self.relationships.get(target_agent, {}) or {})
            AgentTrajectoryLogger.log_event(
                agent_name=self.name,
                timestamp=current_time,
                event_type="relationship_created" if was_new_relationship else "relationship_updated",
                details={
                    "target": target_agent,
                    "source": source,
                    "old_score": before.get("relationship_score"),
                    "new_score": after.get("relationship_score"),
                    "old_type": before.get("relationship_type"),
                    "new_type": after.get("relationship_type"),
                    "was_new_relationship": was_new_relationship,
                    "updated": True,
                },
            )
        except Exception:
            pass
