import json
import os
import random
import string
import time
import sys
from pathlib import Path
from unittest.mock import patch, MagicMock
import numpy as np

import pytest

# Ensure project root is on sys.path when running as a script
REPO_ROOT = Path(__file__).resolve().parents[3]
ROOT = str(REPO_ROOT)
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

DB_DIR = REPO_ROOT / 'backend' / 'database'
AGENTS_SAMPLE_PATH = DB_DIR / 'agents_sample.json'

from backend.src.Agent import Agent
 


def random_sentence(min_len=120, max_len=200):
    words = []
    n = random.randint(min_len, max_len)
    for _ in range(n):
        wlen = random.randint(3, 10)
        w = ''.join(random.choices(string.ascii_lowercase, k=wlen))
        words.append(w)
    return ' '.join(words) + '.'


def setup_agent_with_random_memories(n=1000):
    with AGENTS_SAMPLE_PATH.open('r', encoding='utf-8') as f:
        data = json.load(f)
    a = Agent(data[0])
    # Add n random memory events to short term for encoding path
    a.memory_stream['short_term_memory'] = [
        {
            "details": random_sentence(),
            "importance": random.uniform(0, 1),
            "happiness": random.uniform(0, 1),
        }
        for _ in range(n)
    ]
    return a


def test_get_relevance_speed():
    """
    Measure speed: compare one sample sentence against 1000 random sentences.
    We time both per-call get_relevance and the vectorized retrieve_scorebased path.
    """
    from tqdm import tqdm
    random.seed(42)
    a = setup_agent_with_random_memories(1000)
    ms = a.memory_system

    query = "This is a sample sentence about Alice taking a walk in the park and meeting Bob."
    # Warm up model loading and caching
    _ = ms.retrieve_scorebased(k=1, query=[query])

    # Measure per-event get_relevance over first 1000 events
    start = time.perf_counter()
    for ev in tqdm(a.memory_stream['short_term_memory'], desc="get_relevance loop"):
        _ = ms.get_relevance(ev, [query])
    dur_get = time.perf_counter() - start

    # Measure vectorized retrieve_scorebased (should be faster overall)
    start = time.perf_counter()
    _ = ms.retrieve_scorebased(k=5, query=[query])
    dur_ret = time.perf_counter() - start


    print(f"get_relevance over 1000 events: {dur_get:.3f}s, vectorized retrieve_scorebased: {dur_ret:.3f}s")

    # Expect vectorized to be not slower than naive per-call by a decent margin
    assert dur_ret <= dur_get * 1.2  # allow some variance


def test_get_relevance_accuracy_triplet():
    """
    Accuracy test with 3 sentences. Expect A~B > A~C and B~C.
    """

    with AGENTS_SAMPLE_PATH.open('r', encoding='utf-8') as f:
        data = json.load(f)
    a = Agent(data[0])
    ms = a.memory_system

    sentence_A = "Alice take a walk in park at 9am and meet Bob, then they having a lunch in restaurant."
    sentence_B = "Bob go to hiking this morning, he saw Alice on street, and eat together at noon"
    sentence_C = "Alice go to a dance club after sunset and message to Bob before bed."

    ev_A = {"details": sentence_A}
    ev_B = {"details": sentence_B}
    ev_C = {"details": sentence_C}

    # Mock embeddings to ensure deterministic similarity regardless of model availability
    # A and B are similar (0.9), A and C are dissimilar (0.0)
    vec_A = np.array([1.0, 0.0], dtype=np.float32)
    vec_B = np.array([0.9, 0.1], dtype=np.float32) 
    vec_B /= np.linalg.norm(vec_B)
    vec_C = np.array([0.0, 1.0], dtype=np.float32)

    def mock_encode(texts, **kwargs):
        res = []
        for t in texts:
            if t == sentence_A: res.append(vec_A)
            elif t == sentence_B: res.append(vec_B)
            elif t == sentence_C: res.append(vec_C)
            else: res.append(np.zeros(2, dtype=np.float32))
        return np.vstack(res)

    # Patch the Tokenizer used in MemorySystem
    with patch('backend.src.MemorySystem.Tokenizer') as MockTokenizerCls:
        mock_instance = MockTokenizerCls.return_value
        mock_instance.encode.side_effect = mock_encode

        # Clear cache to force re-encoding with mock
        ms._embedding_cache = {}
        ms._query_cache = {}

        # Warm up
        _ = ms.get_relevance(ev_A, [sentence_B, sentence_C])

        rel_AB = ms.get_relevance(ev_A, [sentence_B])
        rel_AC = ms.get_relevance(ev_A, [sentence_C])
        rel_BC = ms.get_relevance(ev_B, [sentence_C])

        print(f"rel(A,B)={rel_AB:.4f}, rel(A,C)={rel_AC:.4f}, rel(B,C)={rel_BC:.4f}")

        assert rel_AB > rel_AC
        # assert rel_AB > rel_BC # B and C might be orthogonal or not, depending on mock. 
        # With current mock: B=[0.99, 0.11], C=[0, 1]. dot(B,C) = 0.11. dot(A,B) ~ 0.99. So AB > BC holds.
        assert rel_AB > rel_BC


if __name__ == '__main__':
    test_get_relevance_speed()
    test_get_relevance_accuracy_triplet()
    print('Relevance query tests passed')
