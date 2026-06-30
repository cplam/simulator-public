"""AgentDiaryMixin – end-of-day DIEP log analysis."""
from __future__ import annotations

import json
import threading
from pathlib import Path
from typing import Any, Dict, List, Optional

from ..Utils import JsonUtils
from ..SimulationLogger import SimulationLogger, get_logger
from ._constants import MODEL, synchronized_method


class AgentDiaryMixin:
    """Generates a per-agent DIEP log analysis at the end of each simulation day.

    Two-tier pipeline:
      Tier 1 – Data collection (STM events from the day)
      Tier 2 – DIEP cognitive analysis (structured JSON)
    """

    _diary_lock = threading.Lock()

    # ------------------------------------------------------------------
    # Public entry point (called from SimulationEngine)
    # ------------------------------------------------------------------

    @synchronized_method
    def generate_diary_entry(self, pre_collected_events: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """Run the DIEP analysis pipeline and persist the result.

        Args:
            pre_collected_events: If provided, use this STM snapshot instead of
                reading current STM (which may already be post-consolidation).

        Returns the analysis dict on success, or *None* if the day was too
        uneventful or an error occurred.
        """
        # ── Tier 1: collect today's events ────────────────────────────
        todays_events = pre_collected_events or self._diary_collect_events()
        if not todays_events:
            print(f"  [{self.name}] Skipping log analysis – no events today.")
            return None

        # ── Tier 2: DIEP analysis ─────────────────────────────────────
        analysis = self._diary_diep_analysis(todays_events)
        if analysis is None:
            return None

        # ── Persist ───────────────────────────────────────────────────
        entry = {
            "day": self.sandbox.get_datetime(),
            "agent": self.name,
            "title": analysis.get("title", "Untitled"),
            "mood": analysis.get("overall_mood", "neutral"),
            "describe": analysis.get("describe", ""),
            "interpret": analysis.get("interpret", ""),
            "evaluate": analysis.get("evaluate", ""),
            "plan": analysis.get("plan", ""),
        }
        self._diary_write(entry)
        self.store_log(f"Log analysis written: {entry['title']}")
        return entry

    # ------------------------------------------------------------------
    # Tier 1 – Data collection
    # ------------------------------------------------------------------

    def _diary_collect_events(self) -> str:
        """Gather STM events as a JSON string for the LLM."""
        stm = self.memory_stream.get("short_term_memory", [])
        if not stm:
            return ""
        events = []
        for m in stm:
            events.append({
                "time": m.get("timestamp", "?"),
                "event": m.get("details", ""),
                "importance": m.get("importance", 0),
                "happiness": m.get("happiness", 0),
            })
        try:
            return json.dumps(events, indent=2, ensure_ascii=False)
        except Exception:
            return ""

    # ------------------------------------------------------------------
    # Tier 2 – DIEP cognitive analysis
    # ------------------------------------------------------------------

    def _diary_diep_analysis(self, todays_events: str) -> Optional[Dict[str, Any]]:
        """Ask the LLM to produce a structured DIEP analysis of the day."""
        attributes = self.get_profile(get_memory=False)

        # Build relationship summary
        rel_lines = []
        for name, info in self.relationships.items():
            if isinstance(info, dict):
                score = info.get("relationship_score", 0)
                rtype = info.get("relationship_type", "unknown")
                rel_lines.append(f"{name}: {rtype} (score {score})")
        attributes["todays_events"] = todays_events
        attributes["relationship_summary"] = "; ".join(rel_lines) if rel_lines else "No relationships yet."

        prompt_tpl = type(self).prompts.get("log_analysis")
        if not prompt_tpl:
            print(f"  [{self.name}] Warning: log_analysis prompt not found.")
            return None

        user = prompt_tpl.safe_substitute(**attributes)
        system = type(self).prompts["system"].safe_substitute(**attributes)
        response = MODEL.system_prompting(user=user, system=system, caller=self.tools)

        content = (
            response["content"]
            if isinstance(response, dict) and "content" in response
            else response
        )

        try:
            parsed = JsonUtils.extract_json(content)
            if parsed and "describe" in parsed:
                return parsed
        except Exception as exc:
            print(f"  [{self.name}] Failed to parse DIEP log analysis: {exc}")
        return None

    # ------------------------------------------------------------------
    # File output
    # ------------------------------------------------------------------

    def _diary_write(self, entry: Dict[str, Any]) -> None:
        """Append a DIEP day review to the per-agent markdown log in the run dir."""
        run_dir = SimulationLogger.get_run_dir()
        if run_dir is None:
            return
        safe_name = self.name.replace(" ", "_")
        log_path = run_dir / f"diary_{safe_name}.md"

        lines = [
            f"## {entry.get('title', 'Untitled')}",
            f"**Date:** {entry.get('day', '?')}  |  **Mood:** {entry.get('mood', '?')}",
            "",
            "### Describe",
            entry.get("describe", ""),
            "",
            "### Interpret",
            entry.get("interpret", ""),
            "",
            "### Evaluate",
            entry.get("evaluate", ""),
            "",
            "### Plan",
            entry.get("plan", ""),
            "",
            "---",
            "",
        ]

        with self._diary_lock:
            try:
                with open(log_path, "a", encoding="utf-8") as fh:
                    fh.write("\n".join(lines))
            except Exception as exc:
                print(f"  [{self.name}] Log analysis write error: {exc}")
