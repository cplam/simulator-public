"""Smoke-test: verify shims and helper class imports resolve without errors."""
import sys, os, py_compile

sys.path.insert(0, os.path.dirname(__file__))

# 1. Syntax check all new files
for root, dirs, files in os.walk(os.path.join(os.path.dirname(__file__), 'src', 'agent')):
    for f in files:
        if f.endswith('.py'):
            path = os.path.join(root, f)
            py_compile.compile(path, doraise=True)
            print(f"SYNTAX OK  {os.path.relpath(path)}")

for root, dirs, files in os.walk(os.path.join(os.path.dirname(__file__), 'src', 'management')):
    for f in files:
        if f.endswith('.py'):
            path = os.path.join(root, f)
            py_compile.compile(path, doraise=True)
            print(f"SYNTAX OK  {os.path.relpath(path)}")

for path in ['src/Agent.py', 'src/AgentManager.py']:
    full = os.path.join(os.path.dirname(__file__), path)
    py_compile.compile(full, doraise=True)
    print(f"SYNTAX OK  {path}")

# 2. Import helpers that have no LLM dependency
from src.management._notification_service import NotificationService
print("IMPORT OK  NotificationService")

from src.management._group_turn import GroupTurnController
print("IMPORT OK  GroupTurnController")

from src.management._relationship_updater import RelationshipUpdater
print("IMPORT OK  RelationshipUpdater (class def)")

from src.management._simulation_engine import SimulationEngine
print("IMPORT OK  SimulationEngine (class def)")

print("\nAll checks passed.")
