"""AgentMemoryMixin – memory storage, retrieval, and scoring."""
from __future__ import annotations

from typing import Any, List, Optional

from ..AgentTools import AgentTools
from ..SimulationLogger import get_logger, AgentTrajectoryLogger
from ._constants import MODEL, RECENT_MEMORY_K, RETRIEVE_MEMORY_K, synchronized_method
from threading import Thread


class AgentMemoryMixin:
    """Wraps MemorySystem with agent-level helpers and LLM-driven scoring."""

    _SIGHTING_METADATA_FIELDS = {
        "sighting_ref",
        "sighting_display_name",
        "sighting_is_unknown",
        "sighting_context",
    }

    # ------------------------------------------------------------------
    # Memory creation
    # ------------------------------------------------------------------

    def _memory_counts(self) -> dict:
        stream = getattr(self, "memory_stream", {}) or {}
        stm = stream.get("short_term_memory", [])
        ltm = stream.get("long_term_memory", [])
        return {
            "short_term_count": len(stm) if isinstance(stm, list) else 0,
            "long_term_count": len(ltm) if isinstance(ltm, list) else 0,
        }

    def _log_memory_event(self, event_type: str, event: dict, source: str) -> None:
        try:
            AgentTrajectoryLogger.log_event(
                agent_name=self.name,
                timestamp=event.get("timestamp") or self.sandbox.get_datetime(),
                event_type=event_type,
                details={
                    "source": source,
                    "memory": {
                        "timestamp": event.get("timestamp"),
                        "details": event.get("details"),
                        "involved_agents": list(event.get("involved_agents", []) or []),
                        "importance": event.get("importance"),
                        "happiness": event.get("happiness"),
                        "memory_kind": event.get("memory_kind", "generic"),
                    },
                    "stream": self._memory_counts(),
                },
            )
        except Exception:
            pass

    def create_memory_from_event(
        self,
        event_details: str,
        involved_agents: Optional[List[str]] = None,
    ) -> None:
        """Ask LLM to score an event for importance/happiness, then store it."""
        # Fallback: if the prompt is missing, just store with default scores
        
        
        # First, store the memory with a placeholder score
        event = self.store_memory(
                event_details, 10, 10,
                involved_agents=involved_agents
            )

        self._log_memory_event(
            event_type="memory_created",
            event=event,
            source="create_memory_from_event",
        )
        
        # Then, asynchronously ask the LLM to score it and update the memory        
        def score_and_update(event: dict) -> None:
            # print(f"[{self.name}] Scoring new memory event (this may take a moment...)")
            attributes = self.get_profile(get_memory=False)
            attributes['event_details'] = event_details
            attributes['recent_memories'] = self.memory_system.retrieve_general(RETRIEVE_MEMORY_K)

            user = type(self).prompts.get('score_memory')
            user = user.safe_substitute(**attributes)
            system = type(self).prompts['system'].safe_substitute(**attributes)
            tools = AgentTools.memory_tools + AgentTools.scoring_tools

            if not user:
                event['importance'] = 0.0
                event['happiness'] = 0.0
                get_logger().warning(
                    f"[WARNING] [{self.name}] score_memory prompt not found. "
                    "Using defaults (importance=0.0, happiness=0.0)."
                )
                self.store_log(event)
                return

            self._importance = 0.0
            self._happiness = 0.0
            response = MODEL.system_prompting(
                user=user, system=system, caller=self.tools, tools=tools, force_toolcall_message="Now use the score_event tool to return importance and happiness scores for this memory."
            )
            if response:
                if not hasattr(self, '_importance') or not hasattr(self, '_happiness'):
                    get_logger().warning(
                        f"[WARNING] [{self.name}] score_event not called. "
                        "Using defaults (importance=0.0, happiness=0.0)."
                    )
                    self._importance = 0.0
                    self._happiness = 0.0
            else:
                raise ValueError(f"LLM did not return a response for scoring memory: {response}")

            event['importance'] = self._importance
            event['happiness'] = self._happiness

            self._log_memory_event(
                event_type="memory_scored",
                event=event,
                source="create_memory_from_event",
            )

            print(
                f"[{self.name}] Scored: {event['details']} ({self.action_icon}) "
                f"→ importance={event['importance']}, happiness={event['happiness']}"
            )

            self.store_log(event) # Log the scored event
        Thread(target=score_and_update, args=(event,)).start()

    def _normalize_sighting_context(self, context: str) -> str:
        text = (context or "").strip().rstrip(",")
        if text.startswith("While "):
            text = "while " + text[6:]
        return text

    def create_sighting_memory(
        self,
        agent_name: str,
        *,
        context: str,
        is_known: bool,
        seen_description: str | None = None,
    ) -> None:
        """Store a memory for seeing another agent, preserving anonymity for strangers."""
        display_name = agent_name if is_known else (seen_description or "someone I don't know")
        normalized_context = self._normalize_sighting_context(context)
        details = f"Saw {display_name} {normalized_context}.".strip()
        memory = {
            "timestamp": self.sandbox.get_datetime(),
            "details": details,
            "involved_agents": [agent_name if is_known else (seen_description or "don't know the name")],
            "importance": 0.5,
            "happiness": 0.0,
            "memory_kind": "sighting",
            # "sighting_ref": agent_name,
            # "sighting_display_name": display_name,
            # "sighting_is_unknown": not is_known,
            # "sighting_context": normalized_context,
        }
        if self.memory_system:
            self.memory_system.store_memory(memory)
        self.store_log(memory)
        self._log_memory_event(
            event_type="memory_created",
            event=memory,
            source="create_sighting_memory",
        )

    def resolve_sighting_memories(self, agent_name: str) -> int:
        """Legacy hook kept for compatibility; sighting metadata rewrite is currently disabled."""
        # Legacy logic intentionally disabled to reduce sighting-memory metadata usage.
        # if not getattr(self, "memory_stream", None):
        #     return 0
        #
        # normalized_context = None
        # updated = 0
        # for bucket in ("short_term_memory", "long_term_memory"):
        #     memories = self.memory_stream.get(bucket, [])
        #     if not isinstance(memories, list):
        #         continue
        #     for mem in memories:
        #         if not isinstance(mem, dict):
        #             continue
        #         if mem.get("memory_kind") != "sighting":
        #             continue
        #         if mem.get("sighting_ref") != agent_name:
        #             continue
        #         if not mem.get("sighting_is_unknown", False):
        #             continue
        #
        #         normalized_context = mem.get("sighting_context") or normalized_context or ""
        #         context = self._normalize_sighting_context(normalized_context)
        #         mem["details"] = f"Saw {agent_name} {context}.".strip()
        #         mem["involved_agents"] = [agent_name]
        #         mem["sighting_display_name"] = agent_name
        #         mem["sighting_is_unknown"] = False
        #         updated += 1
        #
        # if updated:
        #     try:
        #         self.save_profile()
        #     except Exception:
        #         pass
        # return updated
        _ = agent_name
        return 0
            

    def score_event(self, importance: float, happiness: float) -> None:
        """Tool callback: LLM calls this to record scores."""
        self._importance = importance
        self._happiness = happiness

    def update_action_icon(self, action_icon: str) -> None:
        self.action_icon = action_icon

    # ------------------------------------------------------------------
    # Raw storage
    # ------------------------------------------------------------------
    def store_memory(
        self,
        details: str,
        importance: float = 0.5,
        happiness: float = 0.0,
        involved_agents: Optional[List[str]] = None,
    ) -> None:
        piece = {
            "timestamp": self.sandbox.get_datetime(),
            "details": details,
            "involved_agents": involved_agents if involved_agents is not None else [],
            "importance": importance,
            "happiness": happiness,
        }
        return self.memory_system.store_memory(piece)
        

    def store_log(self, log: Any) -> None:
        self.logs.append(str(log))

    # ------------------------------------------------------------------
    # Retrieval pass-throughs
    # ------------------------------------------------------------------

    @synchronized_method
    def move_short_to_long(self) -> Optional[List]:
        return self.memory_system.move_short_to_long() if self.memory_system else []

    def clear_short_term(self) -> None:
        return self.memory_system.clear_short_term() if self.memory_system else None

    def reflect(self) -> Any:
        return self.memory_system.reflect() if self.memory_system else None

    def retrieve_keysearch(self, keywords: List[str]) -> List:
        return self.memory_system.retrieve_keysearch(keywords) if self.memory_system else []

    def retrieve_scorebased(
        self, k: int = RETRIEVE_MEMORY_K, query: Optional[List[str]] = None
    ) -> List:
        return (
            self.memory_system.retrieve_scorebased(k, query)
            if self.memory_system else []
        )

    def retrieve(
        self,
        k: int = RETRIEVE_MEMORY_K,
        q: int = RETRIEVE_MEMORY_K,
        query: Optional[List[str]] = None,
    ) -> List:
        return self.memory_system.retrieve_scorebased(k, query) if self.memory_system else []

    def retrieve_recent(self, k: int = RECENT_MEMORY_K) -> List:
        return self.memory_system.retrieve_recent(k) if self.memory_system else []
