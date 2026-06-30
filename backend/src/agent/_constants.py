"""Shared constants, helpers, and prompt loader for the Agent domain."""
from __future__ import annotations

import os
import json
from functools import wraps
from string import Template
from typing import Any, Dict, List, Optional, TypedDict


# ── Memory / LLM tuning ─────────────────────────────────────────────────────
RECENT_MEMORY_K = 2
RETRIEVE_MEMORY_K = 8

LLM_TIME_OFFSET_MINUTES = 15 # LLM timestamps are often "in the past" by a few minutes; this helps with recency

# ── 1-on-1 minimum exchanges before auto-leave ──────────────────────────────
MIN_1ON1_EXCHANGES_BEFORE_LEAVE = 3     # Require at least N messages before auto-leave

# ── Conversation timeout ─────────────────────────────────────────────────────
CONV_REPLY_TIMEOUT_MINUTES = 10         # Auto-end convs with no activity (game min)
BUSY_TIMEOUT_SECONDS = 60               # Reset stuck _busy flag after (real-time seconds)

# ── Conversation duration limit ───────────────────────────────────────────────
ABSOLUTE_MAX_CONV_DURATION = 90           # game-min: engine-level kill regardless of agent state

# ── Conversation resumption ──────────────────────────────────────────────────
CONV_RESUME_WINDOW_MINUTES = 45         # Resume recently-ended conv if < N game-min (was 15)
CONV_RESUME_MIN_MESSAGES = 4            # Only resume if ended conv had < N messages

# ── Navigation ───────────────────────────────────────────────────────────────
# Cells moved per handle_continuous_job call.
# Keep this at 1 so movement adheres to path segments without skipping corners.
MOVING_SPEED = 1
# Move one step every N continuous ticks. Keep at 1 for no cooldown.
MOVEMENT_COOLDOWN_TICKS = 1
VISION_RADIUS = 2

# ── Vision / newly-seen cooldown ───────────────────────────────────────────
NEWLY_SEEN_COOLDOWN_MINUTES = 45

# ── Prompt file location ─────────────────────────────────────────────────────
PROMPTS_PATH = 'static/prompts.json'

# ── Relationship default ──────────────────────────────────────────────────────
DEFAULT_RELATIONSHIP: Dict[str, Any] = {
    "relationship_score": 0,
    "relationship_type": "stranger",
    "information": "First met",
    "collective memory description": "",
    "last_updated": "1970-01-01 00:00:00",
}


# ── TypedDicts ────────────────────────────────────────────────────────────────
class MemoryEvent(TypedDict, total=False):
    timestamp: str
    details: str
    involved_agents: List[str]
    importance: float
    happiness: float


# ── Decorators ───────────────────────────────────────────────────────────────
def synchronized_method(func):
    """Run an instance method while holding ``self._lock`` (if available)."""
    @wraps(func)
    def _wrapped(self, *args, **kwargs):
        lock = getattr(self, "_lock", None)
        if lock is None:
            return func(self, *args, **kwargs)
        with lock:
            self._busy = True
            try:
                result = func(self, *args, **kwargs)
                return result
            finally:
                self._busy = False
    return _wrapped


# ── LLM singleton ────────────────────────────────────────────────────────────
from ..LLM import LLM  # noqa: E402  (import after path constants)
# MODEL = LLM('gemini-2.0-flash')
MODEL = LLM('DeepSeek-V3')


# ── Prompt loader ─────────────────────────────────────────────────────────────
def load_prompts() -> Dict[str, Any]:
    """Load and template-ify prompts from the JSON file."""
    from ..SimulationLogger import get_logger  # noqa: E402
    try:
        path = os.path.abspath(
            os.path.join(os.path.dirname(__file__), '..', '..', PROMPTS_PATH)
        )
        with open(path, 'r', encoding='utf-8') as f:
            prompts = json.load(f)
            if isinstance(prompts, dict):
                for k, v in prompts.items():
                    if isinstance(v, dict):
                        prompts[k] = Template(json.dumps(v, indent=4))
                    elif isinstance(v, str):
                        prompts[k] = Template(v)
            return prompts
    except Exception as e:
        get_logger().warning(f"Warning: Failed to load agent prompts {e}.")
    return {}

# ── Default State ─────────────────────────────────────────────────────────────
DEFAULT_MOVEMENT_STATE = {
            'active': False,
            'target_venue': None,
            'objective': None
}

DEFAULT_ACTIVITY_STATE = {
    'active': False,
    'activity_name': "idle",
    'duration': 0,
    'start_time': 0,
    'paused': False,
    'waiting': False,
    'involved_agents': [],
    'elapsed_minutes': 0,
    'remaining_minutes': 0,
    'progress_percent': 0,
}

DEFAULT_CONVERSATION_STATE = {
    'active': False,
    'conversation_id': None,
    'turn': None,
    'paused': False
}