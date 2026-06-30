from __future__ import annotations

import argparse
import copy
import json
from pathlib import Path
from typing import Dict, List

try:
    from .scenario_config import COMMON_AGE, COMMON_GOALS, COMMON_HABITS, AgentSpec, ScenarioSpec, get_scenarios
except ImportError:  # pragma: no cover
    from scenario_config import COMMON_AGE, COMMON_GOALS, COMMON_HABITS, AgentSpec, ScenarioSpec, get_scenarios


ROOT = Path(__file__).resolve().parents[1]
DB_DIR = ROOT / "database"
TEMPLATE_AGENT = DB_DIR / "agents" / "Ada.json"
EXPERIMENTS_DIR = DB_DIR / "agents_experiments"


def _load_template() -> Dict:
    with open(TEMPLATE_AGENT, "r", encoding="utf-8") as fh:
        return json.load(fh)


def _agent_payload(base: Dict, user_id: int, spec: AgentSpec) -> Dict:
    payload = copy.deepcopy(base)
    payload["user_id"] = user_id
    payload["name"] = spec.name
    payload["age"] = COMMON_AGE
    payload["gender"] = spec.gender
    payload["personality"] = list(spec.personality)
    payload["identity"] = spec.identity
    payload["hobbies"] = list(spec.hobbies)
    payload["habits"] = list(COMMON_HABITS)
    payload["goals"] = list(COMMON_GOALS)
    payload["relationships"] = {}
    payload["todo"] = "1. Attend school during daytime."
    payload["memory_stream"] = {"short_term_memory": [], "long_term_memory": []}
    payload["action_icon"] = "S"
    payload["cot_enabled"] = True
    payload["scenario_catalog"] = spec.catalog
    payload["activity_state"] = {
        "active": False,
        "activity_name": "idle",
        "duration": 0,
        "start_time": 0,
        "paused": False,
        "waiting": False,
        "involved_agents": [],
        "elapsed_minutes": 0,
        "remaining_minutes": 0,
        "progress_percent": 0,
    }
    payload["conversation_state"] = {
        "active": False,
        "conversation_id": None,
        "turn": None,
        "paused": False,
    }
    payload["movement_state"] = {
        "active": False,
        "target_venue": None,
        "objective": None,
        "paused": False,
    }
    return payload


def _write_scenario(base_template: Dict, scenario: ScenarioSpec, out_dir: Path) -> Dict:
    scenario_dir = out_dir / scenario.name
    scenario_dir.mkdir(parents=True, exist_ok=True)

    manifest = {
        "scenario": scenario.name,
        "kind": scenario.kind,
        "catalogs": scenario.catalogs,
        "agents": [],
    }

    for idx, spec in enumerate(scenario.agents, start=1):
        payload = _agent_payload(base_template, user_id=1000 + idx, spec=spec)
        filename = f"{idx:02d}_{spec.catalog}_{spec.name}.json"
        path = scenario_dir / filename
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, indent=2, ensure_ascii=False)
        manifest["agents"].append(
            {
                "name": spec.name,
                "catalog": spec.catalog,
                "file": filename,
            }
        )

    with open(scenario_dir / "manifest.json", "w", encoding="utf-8") as fh:
        json.dump(manifest, fh, indent=2, ensure_ascii=False)

    return manifest


def generate(selected: List[str] | None = None) -> Dict[str, Dict]:
    scenarios = get_scenarios()
    base = _load_template()
    EXPERIMENTS_DIR.mkdir(parents=True, exist_ok=True)

    selected_names = selected or sorted(scenarios.keys())
    out = {}
    for name in selected_names:
        if name not in scenarios:
            raise ValueError(f"Unknown scenario: {name}")
        out[name] = _write_scenario(base, scenarios[name], EXPERIMENTS_DIR)

    with open(EXPERIMENTS_DIR / "index.json", "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=2, ensure_ascii=False)
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate organized experiment agents by scenario")
    parser.add_argument("--scenario", action="append", dest="scenarios", help="Scenario name (repeatable)")
    args = parser.parse_args()

    generated = generate(selected=args.scenarios)
    print(f"Generated {len(generated)} scenario folders in {EXPERIMENTS_DIR}")
    for name, manifest in generated.items():
        print(f"- {name}: {len(manifest['agents'])} agents")


if __name__ == "__main__":
    main()
