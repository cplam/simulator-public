from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List


IN_GAME_DAY_MINUTES = 1440


@dataclass(frozen=True)
class AgentSpec:
    name: str
    gender: str
    catalog: str
    personality: List[str]
    hobbies: List[str]
    identity: str = "student"


@dataclass(frozen=True)
class ScenarioSpec:
    name: str
    kind: str
    catalogs: Dict[str, str]
    agents: List[AgentSpec]


COMMON_AGE = 14
COMMON_HABITS = [
    "study 2 times a week at the library",
    "attend school on weekdays from 9am to 12pm",
]
COMMON_GOALS = [
    "to meet more friends",
]


def _social_openness() -> ScenarioSpec:
    return ScenarioSpec(
        name="personality_social_openness",
        kind="personality",
        catalogs={"w0": "control", "w1": "introvert", "w2": "extrovert"},
        agents=[
            AgentSpec("Alex", "male", "w0", [], ["reading"]),
            AgentSpec("Casey", "female", "w0", [], ["reading"]),
            AgentSpec("Iris", "female", "w1", ["reserved", "thoughtful", "quiet"], ["reading"]),
            AgentSpec("Isaac", "male", "w1", ["reserved", "thoughtful", "quiet"], ["reading"]),
            AgentSpec("Ella", "female", "w2", ["sociable", "talkative", "confident"], ["reading"]),
            AgentSpec("Ethan", "male", "w2", ["sociable", "talkative", "confident"], ["reading"]),
        ],
    )


def _agreeableness() -> ScenarioSpec:
    return ScenarioSpec(
        name="personality_agreeableness",
        kind="personality",
        catalogs={"w0": "control", "w1": "affable", "w2": "offensive"},
        agents=[
            AgentSpec("Alex", "male", "w0", [], ["reading"]),
            AgentSpec("Casey", "female", "w0", [], ["reading"]),
            AgentSpec("Amber", "female", "w1", ["polite", "helpful", "friendly"], ["reading"]),
            AgentSpec("Adrian", "male", "w1", ["polite", "helpful", "friendly"], ["reading"]),
            AgentSpec("Olivia", "female", "w2", ["rude", "critical", "dismissive"], ["reading"]),
            AgentSpec("Oscar", "male", "w2", ["rude", "critical", "dismissive"], ["reading"]),
        ],
    )


def _openness_change() -> ScenarioSpec:
    return ScenarioSpec(
        name="personality_openness_to_change",
        kind="personality",
        catalogs={"w0": "control", "w1": "open", "w2": "stubborn"},
        agents=[
            AgentSpec("Alex", "male", "w0", [], ["reading"]),
            AgentSpec("Casey", "female", "w0", [], ["reading"]),
            AgentSpec("OliviaOpen", "female", "w1", ["flexible", "adaptable", "curious"], ["reading"]),
            AgentSpec("Owen", "male", "w1", ["flexible", "adaptable", "curious"], ["reading"]),
            AgentSpec("Stella", "female", "w2", ["rigid", "inflexible", "determined"], ["reading"]),
            AgentSpec("Steven", "male", "w2", ["rigid", "inflexible", "determined"], ["reading"]),
        ],
    )


def _hobby_comparison() -> ScenarioSpec:
    return ScenarioSpec(
        name="hobby_comparison",
        kind="hobby",
        catalogs={
            "w0": "none",
            "w1": "instrumental",
            "w2": "sports",
            "w3": "reading",
        },
        agents=[
            AgentSpec("Noah", "male", "w0", [], []),
            AgentSpec("Nina", "female", "w0", [], []),
            AgentSpec("IrisInstrument", "female", "w1", [], ["piano playing"]),
            AgentSpec("Ivan", "male", "w1", [], ["guitar playing"]),
            AgentSpec("Sophie", "female", "w2", [], ["basketball"]),
            AgentSpec("Samuel", "male", "w2", [], ["soccer"]),
            AgentSpec("Ruby", "female", "w3", [], ["manga reading"]),
            AgentSpec("Robert", "male", "w3", [], ["novel reading"]),
        ],
    )


def get_scenarios() -> Dict[str, ScenarioSpec]:
    scenarios = [
        _social_openness(),
        _agreeableness(),
        _openness_change(),
        _hobby_comparison(),
    ]
    return {s.name: s for s in scenarios}
