import json
import os
import sys
from pathlib import Path

from jsonschema import Draft7Validator

# Ensure project root in path (follow existing tests pattern)
REPO_ROOT = Path(__file__).resolve().parents[2]
ROOT = str(REPO_ROOT)
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

DB_DIR = REPO_ROOT / 'backend' / 'database'
AGENTS_PATH = DB_DIR / 'agents.json'
SCHEMA_PATH = DB_DIR / 'agents.schema.json'


def _load(path: Path):
    with path.open('r', encoding='utf-8') as f:
        return json.load(f)


def test_agents_schema_structure():
    agents = _load(AGENTS_PATH)
    schema = _load(SCHEMA_PATH)
    validator = Draft7Validator(schema)

    errors = sorted(validator.iter_errors(agents), key=lambda e: e.path)
    assert not errors, "Schema validation failed:\n" + '\n'.join(
        f"Path {list(e.path)}: {e.message}" for e in errors
    )


def test_agents_semantic_rules():
    agents = _load(AGENTS_PATH)

    # 1. user_id uniqueness
    ids = [a['user_id'] for a in agents]
    assert len(ids) == len(set(ids)), 'Duplicate user_id detected'

    # 2. alphabetical names
    names = [a['name'] for a in agents]
    assert names == sorted(names), 'Names not in alphabetical order'

    # 4. relationships should be a mapping keyed by partner name (may be empty)
    for a in agents:
        rels = a.get('relationships', {})
        assert isinstance(rels, dict), f"Agent {a['name']} relationships should be a dict"
        for partner, rel_data in rels.items():
            assert isinstance(partner, str) and partner, f"Invalid relationship key for agent {a['name']}"
            assert isinstance(rel_data, dict), f"Relationship data for {partner} on {a['name']} must be a dict"

    # 5. memory streams well-formed
    for a in agents:
        ms = a.get('memory_stream', {})
        assert isinstance(ms, dict), f"Agent {a['name']} memory_stream must be a dict"

        short = ms.get('short_term_memory', [])
        assert isinstance(short, list), f"Agent {a['name']} short_term_memory must be a list"
        for idx, entry in enumerate(short):
            assert isinstance(entry, dict), (
                f"Agent {a['name']} short_term_memory entry {idx} must be a dict"
            )
            assert entry.get('timestamp'), (
                f"Agent {a['name']} short_term_memory entry {idx} missing timestamp"
            )
            assert 'details' in entry, (
                f"Agent {a['name']} short_term_memory entry {idx} missing details"
            )

        long = ms.get('long_term_memory', [])
        assert isinstance(long, list), f"Agent {a['name']} long_term_memory must be a list"
        for idx, entry in enumerate(long):
            assert isinstance(entry, dict), (
                f"Agent {a['name']} long_term_memory entry {idx} must be a dict"
            )
            assert entry.get('timestamp'), (
                f"Agent {a['name']} long_term_memory entry {idx} missing timestamp"
            )
            assert 'details' in entry, (
                f"Agent {a['name']} long_term_memory entry {idx} missing details"
            )


if __name__ == '__main__':
    # Allow running standalone similar to other tests style
    test_agents_schema_structure()
    test_agents_semantic_rules()
    print('Agent schema tests passed')
