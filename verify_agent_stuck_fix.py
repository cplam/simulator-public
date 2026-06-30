#!/usr/bin/env python3
"""
Quick verification script to check that the agent stuck bug is fixed.
This script verifies that there are no duplicate method definitions in AgentManager.
"""
import ast
import sys
from collections import Counter

def check_duplicate_methods():
    """Check for duplicate method definitions in AgentManager"""
    print("Verifying Agent Stuck Bug Fix...")
    print("=" * 60)
    
    try:
        # Parse the AgentManager.py file
        with open('backend/src/AgentManager.py', 'r') as f:
            tree = ast.parse(f.read())
        
        # Find all method definitions in the AgentManager class
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef) and node.name == 'AgentManager':
                method_names = [item.name for item in node.body if isinstance(item, ast.FunctionDef)]
                
                # Count duplicates
                method_counts = Counter(method_names)
                duplicates = {name: count for name, count in method_counts.items() if count > 1}
                
                print(f"Total methods in AgentManager: {len(method_names)}")
                print(f"Unique methods: {len(method_counts)}")
                
                if duplicates:
                    print("\n✗ FAIL: Duplicate methods found:")
                    for name, count in duplicates.items():
                        print(f"  - {name}: {count} definitions")
                    return False
                else:
                    print("\n✓ PASS: No duplicate methods found!")
                    
                # Specific check for _schedule_agent_job
                schedule_count = method_counts.get('_schedule_agent_job', 0)
                print(f"\n_schedule_agent_job method count: {schedule_count}")
                
                if schedule_count == 1:
                    print("✓ PASS: Exactly one _schedule_agent_job method")
                    return True
                else:
                    print(f"✗ FAIL: Expected 1 _schedule_agent_job, found {schedule_count}")
                    return False
                    
    except FileNotFoundError:
        print("✗ FAIL: backend/src/AgentManager.py not found")
        print("Make sure you're running this from the project root directory")
        return False
    except Exception as e:
        print(f"✗ FAIL: Error during verification: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    result = check_duplicate_methods()
    print("=" * 60)
    if result:
        print("✓ Agent stuck bug fix verified successfully!")
        sys.exit(0)
    else:
        print("✗ Verification failed - bug may still be present")
        sys.exit(1)
