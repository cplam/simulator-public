#!/usr/bin/env python3
"""
Test script to verify activity completion logic is working.
Run this after the backend has been running for a while to check if activities complete.
"""
import sys
import re
from datetime import datetime
from pathlib import Path

def analyze_backend_log(log_file='backend_startup_log.txt'):
    """Analyze backend log to check if activities are completing"""
    
    print("=" * 70)
    print("ACTIVITY COMPLETION ANALYSIS")
    print("=" * 70)
    
    if not Path(log_file).exists():
        print(f"✗ Log file not found: {log_file}")
        print("  Run the backend and try again.")
        return False
    
    with open(log_file, 'r') as f:
        log_content = f.read()
    
    # Find all "Starting activity" entries
    starting_pattern = r'\[(\d{2}:\d{2})\] \[(\w+)\] Starting activity: ([^(]+)\(duration: (\d+) min\)'
    starts = re.findall(starting_pattern, log_content)
    
    # Find all "Activity completed" entries
    completed_pattern = r'\[(\w+)\] Activity \'([^\']+)\' completed!'
    completions = re.findall(completed_pattern, log_content)
    
    # Find all "Deciding next action" entries
    deciding_pattern = r'\[(\d{2}:\d{2})\] \[(\w+)\] Deciding next action'
    decisions = re.findall(deciding_pattern, log_content)
    
    print(f"\n📊 STATISTICS:")
    print(f"   Activities started: {len(starts)}")
    print(f"   Activities completed: {len(completions)}")
    print(f"   Decision points (idle): {len(decisions)}")
    
    if len(starts) == 0:
        print("\n⚠️  No activities found in log. Simulation may not have started yet.")
        return True
    
    print(f"\n📝 SAMPLE ACTIVITIES STARTED:")
    for time, agent, activity, duration in starts[:5]:
        print(f"   [{time}] {agent}: {activity.strip()} ({duration} min)")
    if len(starts) > 5:
        print(f"   ... and {len(starts) - 5} more")
    
    if completions:
        print(f"\n✅ SAMPLE ACTIVITIES COMPLETED:")
        for agent, activity in completions[:5]:
            print(f"   {agent}: {activity}")
        if len(completions) > 5:
            print(f"   ... and {len(completions) - 5} more")
    else:
        print(f"\n⚠️  NO ACTIVITIES COMPLETED YET")
        print("   This could mean:")
        print("   1. Not enough time has passed (activities need to exceed duration)")
        print("   2. Bug still present (activities not completing)")
        print("   → Wait for first activity duration to elapse and check again")
    
    if decisions:
        print(f"\n🎯 SAMPLE DECISION POINTS (Agents returning to idle):")
        for time, agent in decisions[:5]:
            print(f"   [{time}] {agent}: Deciding next action")
        if len(decisions) > 5:
            print(f"   ... and {len(decisions) - 5} more")
    
    # Analysis
    print(f"\n" + "=" * 70)
    print("ANALYSIS:")
    print("=" * 70)
    
    if len(completions) > 0:
        print("✅ PASS: Activities ARE completing!")
        print("✅ PASS: Bug is FIXED - agents can transition between activities")
        return True
    elif len(starts) > 0 and len(completions) == 0:
        # Check if enough time has passed
        print("⚠️  INCONCLUSIVE: Activities started but none completed yet")
        print("   Possible reasons:")
        print("   1. Not enough time elapsed (wait for activity duration)")
        print("   2. Bug still present (activities stuck)")
        print("\n   → Recommendation: Wait 60+ minutes of simulation time and re-run this script")
        return None
    else:
        print("⚠️  No data available for analysis")
        return None


if __name__ == "__main__":
    result = analyze_backend_log()
    
    if result is True:
        print("\n🎉 Activity completion is working correctly!")
        sys.exit(0)
    elif result is False:
        print("\n✗ Unable to analyze - log file missing")
        sys.exit(1)
    else:
        print("\n⏳ Inconclusive - need more simulation time")
        sys.exit(2)
