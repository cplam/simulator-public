import json
import sys
import time
from pathlib import Path
from datetime import datetime, timedelta, timezone
import pytest

# Ensure project root is on sys.path
REPO_ROOT = Path(__file__).resolve().parents[3]
ROOT = str(REPO_ROOT)
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from backend.src.Agent import Agent
from backend.src.Sandbox import Sandbox

def test_retrieve_scorebased_rank_normalization():
    """
    Test that retrieve_scorebased uses rank normalization.
    We construct events such that their raw scores would produce one ordering,
    but rank normalization produces another (or at least ensures balanced contribution).
    
    We will use 3 events.
    """
    # Mock agent and memory system
    class MockAgent:
        def __init__(self):
            self.memory_stream = {"short_term_memory": [], "long_term_memory": []}
            self.goals = []
    
    a = MockAgent()
    from backend.src.MemorySystem import MemorySystem
    ms = MemorySystem(a)
    
    # Setup Sandbox for recency
    s = Sandbox()
    s.set_paused(True)
    # Ensure time is set
    current_time = datetime(2023, 1, 1, 12, 0, 0) # Naive
    s.current_time = current_time
    
    # Create 3 events
    # Event A: High Importance, Low Happiness, Low Recency
    # Event B: Low Importance, High Happiness, Medium Recency
    # Event C: Medium Importance, Medium Happiness, High Recency
    
    # Timestamps (ISO format with Z for UTC, which MemorySystem parses)
    t_now = current_time.replace(tzinfo=timezone.utc)
    t_recent = t_now - timedelta(minutes=10) # High recency
    t_medium = t_now - timedelta(hours=5)    # Medium recency
    t_old = t_now - timedelta(hours=100)     # Low recency
    
    ev_A = {
        "details": "Event A",
        "timestamp": t_old.isoformat(),
        "importance": 100, # Outlier high
        "happiness": 1,
        "_embedding": [0.1]*384 # Dummy embedding
    }
    ev_B = {
        "details": "Event B",
        "timestamp": t_medium.isoformat(),
        "importance": 10,
        "happiness": 100, # Outlier high
        "_embedding": [0.1]*384
    }
    ev_C = {
        "details": "Event C",
        "timestamp": t_recent.isoformat(),
        "importance": 50,
        "happiness": 50,
        "_embedding": [0.1]*384
    }
    
    # Inject into memory
    a.memory_stream["short_term_memory"] = [ev_A, ev_B, ev_C]
    
    # We query with NO query string, so relevance is constant (all 1.0 -> rank 0.5)
    # Ranks:
    # Importance: A(100)->2, C(50)->1, B(10)->0. Norm: A=1.0, C=0.5, B=0.0
    # Happiness: B(100)->2, C(50)->1, A(1)->0. Norm: B=1.0, C=0.5, A=0.0
    # Recency: C(new)->2, B(med)->1, A(old)->0. Norm: C=1.0, B=0.5, A=0.0
    # Relevance: All equal -> 0.5
    
    # Total Scores:
    # A: 1.0 + 0.0 + 0.0 + 0.5 = 1.5
    # B: 0.0 + 1.0 + 0.5 + 0.5 = 2.0
    # C: 0.5 + 0.5 + 1.0 + 0.5 = 2.5
    
    # Expected Order: C, B, A
    
    results = ms.retrieve_scorebased(k=3, query=None)
    
    print(f"Results: {results}")
    
    assert len(results) == 3
    assert results[0] == "Event C"
    assert results[1] == "Event B"
    assert results[2] == "Event A"

if __name__ == "__main__":
    test_retrieve_scorebased_rank_normalization()
    print("Test passed!")
