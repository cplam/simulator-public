import json
import os
import sys
from datetime import datetime, timezone, timedelta
from pathlib import Path

# Ensure project root is on sys.path when running as a script
REPO_ROOT = Path(__file__).resolve().parents[3]
ROOT = str(REPO_ROOT)
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

DB_DIR = REPO_ROOT / 'backend' / 'database'
AGENTS_SAMPLE_PATH = DB_DIR / 'agents_sample.json'

from backend.src.Sandbox import Sandbox
from backend.src.Agent import Agent


def test_sandbox_singleton_and_advance():
    s1 = Sandbox()
    s2 = Sandbox()
    assert s1 is s2, "Sandbox should be a singleton"

    # Freeze simulation to ensure deterministic delta for assertions
    s1.set_paused(True)

    # Capture current time and advance one unit equivalent
    t0 = s1.get_current_time()
    new_t = s1.fast_forward_minutes(s1.get_time_unit_minutes())

    # Ensure ISO format and progression by exactly one unit (30 minutes default)
    def parse_iso(s):
        if s.endswith('Z'):
            s = s[:-1] + "+00:00"
        return datetime.fromisoformat(s)

    dt0 = parse_iso(t0)
    dt1 = parse_iso(new_t)

    assert (dt1 - dt0) == timedelta(minutes=s1.get_time_unit_minutes())

    s1.set_paused(False)


def test_recency_score_units():
    with AGENTS_SAMPLE_PATH.open('r', encoding='utf-8') as f:
        data = json.load(f)
    a = Agent(data[0])
    ms = a.memory_system

    # Use sandbox current time as reference
    s = Sandbox()
    s.set_paused(True)
    unit = s.get_time_unit_minutes()

    # Build two events: one exactly 1 unit ago, one 2 units ago
    current = s.current_time_dt
    ev_1u = {"timestamp": (current - timedelta(minutes=unit)).isoformat().replace("+00:00", "Z"), "details": "one unit ago"}
    ev_2u = {"timestamp": (current - timedelta(minutes=2*unit)).isoformat().replace("+00:00", "Z"), "details": "two units ago"}
    ev_now = {"timestamp": current.isoformat().replace("+00:00", "Z"), "details": "now"}

    r1 = ms.get_recency(ev_1u)
    r2 = ms.get_recency(ev_2u)
    r_now = ms.get_recency(ev_now)

    # Expect r1 == 1/1 = 1, r2 == 1/2 = 0.5, r_now is very large (clamped to 1e6)
    assert abs(r1 - 1.0) < 1e-9
    assert abs(r2 - 0.5) < 1e-9
    assert abs(r_now - 1.0) < 1e-9

    s.set_paused(False)


if __name__ == '__main__':
    test_sandbox_singleton_and_advance()
    test_recency_score_units()
    print('Time and recency tests passed')
