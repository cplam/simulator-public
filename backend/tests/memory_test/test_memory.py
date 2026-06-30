import json
import os
import sys
import time
from pathlib import Path

# Ensure project root is on sys.path when running as a script
REPO_ROOT = Path(__file__).resolve().parents[3]
ROOT = str(REPO_ROOT)
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

DB_DIR = REPO_ROOT / 'backend' / 'database'
AGENTS_DIR = DB_DIR / 'agents'


def load_agents_sample():
    # Load Alice.json as sample agent
    with (AGENTS_DIR / 'Alice.json').open('r', encoding='utf-8') as f:
        alice = json.load(f)
    return [alice]

from backend.src.Agent import Agent
from backend.src.Sandbox import Sandbox


def test_connect_and_move_clear():
    """Legacy test adjusted: now move_short_to_long is selective & non-destructive to STM."""
    data = load_agents_sample()
    sandbox = Sandbox()  # ensure sandbox is available
    a = Agent(data[0], sandbox=sandbox)
    stm0 = len(a.memory_stream['short_term_memory'])
    ltm0 = len(a.memory_stream['long_term_memory'])
    moved = a.move_short_to_long()
    assert isinstance(moved, list)
    # short term retained
    assert len(a.memory_stream['short_term_memory']) == stm0
    # long term increased by at most 9 (3 channels * k, k=3) and at least 1 if stm not empty
    assert ltm0 <= len(a.memory_stream['long_term_memory']) <= ltm0 + 9
    # clear short still works (explicit call)
    a.clear_short_term()
    assert len(a.memory_stream['short_term_memory']) == 0


def test_move_short_to_long_selective():
    data = load_agents_sample()
    sandbox = Sandbox()  # ensure sandbox is available
    a = Agent(data[0], sandbox=sandbox)
    ms = a.memory_system
    stm = a.memory_stream['short_term_memory']
    ltm_before = list(a.memory_stream['long_term_memory'])

    moved = a.move_short_to_long()
    #print(f"moved memories: {moved}")
    assert moved, "Expected some memories to be consolidated"

    # Build key sets
    def key(ev):
        return (ev.get('timestamp'), ev.get('details'))
    moved_keys = {key(ev) for ev in moved}

    # Ensure uniqueness in moved list
    assert len(moved_keys) == len(moved)

    # Ensure not duplicating existing long-term (by key)
    ltm_after = a.memory_stream['long_term_memory']
    #print(f"Long term memory before: {ltm_before}, ")
    #print(f"\n\nLong term memory after: {ltm_after}")
    prev_keys = {key(ev) for ev in ltm_before}
    new_part = [ev for ev in ltm_after if key(ev) not in prev_keys]
    assert len(new_part) == len(moved)

    # Validate each moved exists originally in STM
    stm_keys = {key(ev) for ev in stm}
    assert moved_keys.issubset(stm_keys)

    # Check top-k logic heuristically: moved should include highest importance or happiness events
    # Extract arrays
    import numpy as _np
    importance = _np.array([float(ev.get('importance', 0) or 0) for ev in stm])
    happiness = _np.array([abs(float(ev.get('happiness', 0) or 0)) for ev in stm])
    # top 3 indices by each
    def top3(arr):
        k = min(3, arr.size)
        part = _np.argpartition(-arr, k-1)[:k]
        return {i for i in part}
    imp_top = top3(importance)
    hap_top = top3(happiness)
    candidate_keys = {key(stm[i]) for i in (imp_top | hap_top)}
    # At least one of these key high-scorers must be in moved
    assert moved_keys & candidate_keys, "Expected moved set to intersect with top importance/happiness events"

    # Short term unchanged size
    assert len(a.memory_stream['short_term_memory']) == len(stm)


def test_retrieve_keysearch():
    data = load_agents_sample()
    sandbox = Sandbox()  # ensure sandbox is available
    a = Agent(data[0], sandbox=sandbox)
    keys = ['Bob', 'hiking']
    hits = a.retrieve_keysearch(keys)
    assert isinstance(hits, list)


def test_retrieve_scorebased():
    print("\nRunning test_retrieve_scorebased")
    starting_time = time.perf_counter()
    data = load_agents_sample()
    sandbox = Sandbox()  # ensure sandbox is available
    a = Agent(data[0], sandbox=sandbox)
    n = 4

    middle_time = time.perf_counter()
    print(f"Agent init took {middle_time - starting_time:.2f} seconds")
    res = a.retrieve_scorebased(k=n, query=["drawing"])
    ending_time = time.perf_counter()
    print(f"Score-based retrieval took {ending_time - starting_time:.2f} seconds")
    print('scorebased results:', res)
    assert isinstance(res, list)


if __name__ == '__main__':
    print('Running Agent memory system tests...')

    sandbox = Sandbox()  # ensure singleton is created

    start_time = time.perf_counter()
    #test_connect_and_move_clear()

    test_retrieve_keysearch()
    end_time = time.perf_counter()
    print(f"Keysearch test took {end_time - start_time:.2f} seconds")
    test_retrieve_scorebased()
    print('All tests passed')
    end_time = time.perf_counter()
    print(f"Total test time: {end_time - start_time:.2f} seconds")
