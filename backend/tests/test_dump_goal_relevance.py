import json
import os
import sys
from pathlib import Path
import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[2]
ROOT = str(REPO_ROOT)
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

DB_DIR = REPO_ROOT / 'backend' / 'database'
AGENTS_SAMPLE_PATH = DB_DIR / 'agents_sample.json'

from backend.src.Agent import Agent


def compute_goal_relevance_matrix(agent: Agent):
    ms = agent.memory_system
    stm = agent.memory_stream['short_term_memory']
    goals = agent.goals
    if not stm or not goals:
        return []

    # Ensure embeddings for events exist (reuse same logic as in move_short_to_long)
    texts = []
    idxs = []
    for idx, ev in enumerate(stm):
        if ev.get('_embedding') is None:
            det = str(ev.get('details',''))
            if det in ms._embedding_cache:
                ev['_embedding'] = ms._embedding_cache[det]
            else:
                texts.append(det)
                idxs.append(idx)
    if texts:
        batch = ms._encode_texts(texts)
        for j, si in enumerate(idxs):
            emb = batch[j]
            stm[si]['_embedding'] = emb
            ms._embedding_cache[str(stm[si].get('details',''))] = emb

    # Goal embeddings
    gkey = tuple(map(str, goals))
    G = ms._query_cache.get(gkey)
    if G is None:
        G = ms._encode_texts(list(goals))
        ms._query_cache[gkey] = G
    if G.size == 0:
        return []

    E = np.vstack([np.asarray(ev.get('_embedding')) for ev in stm])
    sims = E @ G.T  # (n_events, n_goals)
    avg = sims.mean(axis=1)

    rows = []
    for i, (ev, mean_score) in enumerate(zip(stm, avg.tolist())):
        rows.append({
            'idx': i,
            'timestamp': ev.get('timestamp'),
            'importance': ev.get('importance'),
            'happiness': ev.get('happiness'),
            'avg_goal_relevance': float(mean_score),
            'details': ev.get('details','')
        })
    return rows


def test_dump_goal_relevance():
    with AGENTS_SAMPLE_PATH.open('r', encoding='utf-8') as f:
        data = json.load(f)
    a = Agent(data[0])
    rows = compute_goal_relevance_matrix(a)
    assert rows, 'No goal relevance rows computed (agent may have no goals or stm empty)'

    # Sort by avg_goal_relevance desc
    rows_sorted = sorted(rows, key=lambda r: r['avg_goal_relevance'], reverse=True)

    # Simulate the same top-k picking path for goal relevance only (k=3)
    k = 3
    top_goal = {r['idx'] for r in rows_sorted[:k]}

    print('\n===== GOAL RELEVANCE DUMP (sorted) =====')
    for r in rows_sorted:
        mark = '*' if r['idx'] in top_goal else ' '
        det = r['details']
        det_short = (det[:90] + '...') if len(det) > 93 else det
        print(f"{mark} idx={r['idx']:2d} rel={r['avg_goal_relevance']:.4f} imp={r['importance']} hap={r['happiness']} | {det_short}")
    print('(* indicates top-3 by goal relevance)')

    # Now call move_short_to_long and check its internally selected goal indices are a subset of these top 3
    # To avoid side-effects, re-instantiate Agent
    b = Agent(data[0])
    # Monkeypatch: capture indices chosen for goal relevance by temporarily wrapping top_k_indices? Simpler: replicate logic.
    ms = b.memory_system
    stm = b.memory_stream['short_term_memory']
    # Ensure embeddings
    _ = compute_goal_relevance_matrix(b)  # populates embeddings & caches
    goals = b.goals
    gkey = tuple(map(str, goals))
    G = ms._query_cache.get(gkey)
    E = np.vstack([np.asarray(ev.get('_embedding')) for ev in stm])
    sims = E @ G.T
    avg2 = sims.mean(axis=1)
    # Deterministic top-k indices using same stable method
    order = np.argsort(-avg2, kind='mergesort')
    idx_goal = order[:k].tolist()

    assert set(idx_goal) == top_goal, 'Internal top-k computation mismatch with sorted result (should not happen).'

    # Finally call move_short_to_long and ensure its union contains these indices (if not already long-term duplicates)
    moved = b.move_short_to_long()
    moved_keys = { (ev.get('timestamp'), ev.get('details')) for ev in moved }
    stm_index_map = { (ev.get('timestamp'), ev.get('details')): i for i, ev in enumerate(stm) }
    chosen_present = { stm_index_map[k] for k in moved_keys if k in stm_index_map }
    assert chosen_present & top_goal, 'Expected at least one goal-top-k memory to be moved.'

if __name__ == '__main__':
    test_dump_goal_relevance()
    print('Goal relevance dump complete.')
