"""Backward-compatibility shim.

The ``Agent`` class has been refactored into the ``agent`` sub-package.
All existing imports of the form ``from .Agent import Agent`` continue to work.
"""
from .agent import Agent  # noqa: F401
from .agent import (  # noqa: F401
    DEFAULT_RELATIONSHIP,
    MemoryEvent,
    synchronized_method,
    MODEL,
    MOVING_SPEED,
    RECENT_MEMORY_K,
    DEFAULT_CONVERSATION_STATE,
    DEFAULT_MOVEMENT_STATE,
    DEFAULT_ACTIVITY_STATE,
    MIN_1ON1_EXCHANGES_BEFORE_LEAVE,
    PROMPTS_PATH,
    LLM_TIME_OFFSET_MINUTES
)

__all__ = [
    "Agent",
    "DEFAULT_RELATIONSHIP",
    "MemoryEvent",
    "synchronized_method",
    "MODEL",
    "MOVING_SPEED",
    "RECENT_MEMORY_K",
    "CONVERSATION_INSTRUCTION",
    "DEFAULT_CONVERSATION_STATE",
    "DEFAULT_MOVEMENT_STATE",
    "DEFAULT_ACTIVITY_STATE",
    "MIN_1ON1_EXCHANGES_BEFORE_LEAVE",
    "PROMPTS_PATH",
    "LLM_TIME_OFFSET_MINUTES",
]
