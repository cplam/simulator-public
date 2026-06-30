import json
import os
import sys
from pathlib import Path

# Ensure project root on path
REPO_ROOT = Path(__file__).resolve().parents[3]
ROOT = str(REPO_ROOT)
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

DB_DIR = REPO_ROOT / 'backend' / 'database'
AGENTS_SAMPLE_PATH = DB_DIR / 'agents_sample.json'

from backend.src.Agent import Agent


def _run_once():
    with AGENTS_SAMPLE_PATH.open('r', encoding='utf-8') as f:
        data = json.load(f)
    a = Agent(data[0])
    moved = a.move_short_to_long()  # union of importance / happiness / goal relevance top-k
    # Return a frozenset of (timestamp, details) for deterministic comparison
    def key(ev):
        return (ev.get('timestamp'), ev.get('details'))
    return frozenset(key(ev) for ev in moved)


def test_move_short_to_long_relevance_stability():
    """Ensure that selective consolidation produces stable results across fresh runs.

    We instantiate two fresh Agents (same input dataset) and verify that the
    set of consolidated memory events (union of the three scoring channels) is identical.
    This indirectly confirms deterministic ordering for the goal relevance channel,
    which previously could fluctuate due to unstable top-k selection.
    """
    first = _run_once()
    second = _run_once()
    assert first == second, (
        "Expected deterministic consolidated memory selection; got differences.\n"
        f"First only: {first - second}\nSecond only: {second - first}"
    )


if __name__ == '__main__':
    test_move_short_to_long_relevance_stability()
    print('Stability test passed.')
