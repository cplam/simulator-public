import json
import sys
from pathlib import Path
from IPython.display import display

REPO_ROOT = Path(__file__).resolve().parents[2]
SRC_DIR = REPO_ROOT / 'backend' / 'src'
if str(SRC_DIR) not in sys.path:
    sys.path.append(str(SRC_DIR))

DB_DIR = REPO_ROOT / 'backend' / 'database'

import src.Agent as Agent

def main():
    with (DB_DIR / 'agents.json').open('r', encoding='utf-8') as f:
        data = json.load(f)
    first = data[0]
    agent = Agent(first)

    profile = agent.get_profile()
    print('Profile snapshot:', json.dumps(profile))

    with (DB_DIR / 'agents_profile.json').open('w', encoding='utf-8') as f:
        f.write(json.dumps([profile], indent=4))

    # Call memory system methods (no-op)
    agent.move_short_to_long()
    agent.clear_short_term()
    agent.retrieve({'who': 'Bob'})
    agent.reflect()

    print('Memory methods invoked (no-op).')

if __name__ == '__main__':
    main()
