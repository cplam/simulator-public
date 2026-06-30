"""AgentPlanningMixin – todo list management and initial defaults."""
from __future__ import annotations

from typing import Any

from ..AgentTools import AgentTools
from ..SimulationLogger import get_logger
from ._constants import MODEL


class AgentPlanningMixin:
    """Generates and maintains the agent's todo list."""

    def restore_defaults(self) -> None:
        """Ensure non-empty todo list on startup."""
        if not self.todo:
            self.plan_todo_list()

    def plan_todo_list(self, return_prompt: bool = False) -> Any:
        """Ask LLM to generate a todo list and persist it."""
        attributes = self.get_profile(get_memory=False)
        attributes['recent_memories'] = self.retrieve(k=4)
        user = type(self).prompts['plan_todo'].safe_substitute(**attributes)
        system = type(self).prompts['system'].safe_substitute(**attributes)
        # Exclude plan_todo_list tool to avoid infinite recursion
        tools = [
            t for t in AgentTools.memory_tools
            if t.get('function', {}).get('name') != 'plan_todo_list'
        ] + AgentTools.cot_tools
        response = MODEL.system_prompting(
            user=user, system=system, caller=self.tools,
            tools=tools if tools else None
        )
        if isinstance(response, dict) and 'content' in response:
            response = response['content']
        self.update_todo_list(response)
        get_logger().info(
            f"[{attributes['time']}] [{self.name}] New todo list planned: {self.todo}"
        )
        if return_prompt:
            return response, {"system": system, "user": user}
        return response

    def update_todo_list(self, updated_todo_list: str) -> str:
        get_logger().debug(f"[{self.name}] Updating todo list.")
        self.todo = updated_todo_list
        return "You have updated your todo list."

    def plan_daily(self, return_prompt: bool = False) -> Any:  # noqa: D401
        pass

    def plan_weekly(self, return_prompt: bool = False) -> Any:  # noqa: D401
        pass
