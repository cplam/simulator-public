#!/usr/bin/env python3
"""
Test that the duplicate _schedule_agent_job method bug is fixed.

The bug was:
- Two identical _schedule_agent_job methods defined in AgentManager.py
- This caused double execution of agent jobs
- Double thread count decrements in _threaded_wrapper
- Race conditions with _inflight_jobs tracking
- Eventually caused agents to get stuck

This test verifies:
1. Only one _schedule_agent_job method exists
2. Agent jobs execute exactly once (not duplicated)
3. Thread counts are accurate
4. No duplicate log messages appear
"""
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'backend'))

from src.Sandbox import Sandbox
from src.AgentManager import AgentManager
import time
import inspect

def test_no_duplicate_method():
    """Test that _schedule_agent_job is only defined once"""
    print("=" * 70)
    print("TEST: No Duplicate _schedule_agent_job Method")
    print("=" * 70)
    
    # Get all methods of AgentManager class
    methods = [name for name, _ in inspect.getmembers(AgentManager, predicate=inspect.ismethod)]
    
    # Count how many times _schedule_agent_job appears
    schedule_count = methods.count('_schedule_agent_job')
    
    print(f"\n_schedule_agent_job method count: {schedule_count}")
    
    if schedule_count == 1:
        print("✓ PASS: Only one _schedule_agent_job method exists")
        return True
    else:
        print(f"✗ FAIL: Found {schedule_count} _schedule_agent_job methods (expected 1)")
        return False


def test_job_executes_once():
    """Test that agent jobs execute exactly once, not duplicated"""
    print("\n" + "=" * 70)
    print("TEST: Agent Jobs Execute Only Once")
    print("=" * 70)
    
    sandbox = Sandbox()
    manager = sandbox.agent_manager
    agents = sandbox.agent_objects
    
    if len(agents) == 0:
        print("✗ FAIL: No agents available for testing")
        return False
    
    agent = agents[0]
    
    # Track execution count
    execution_count = [0]
    original_method = agent.handle_continuous_job
    
    def tracked_method():
        execution_count[0] += 1
        print(f"  Job executed (count: {execution_count[0]})")
        return original_method()
    
    agent.handle_continuous_job = tracked_method
    
    print(f"\n1. Scheduling job for agent: {agent.name}")
    
    # Schedule the job
    result = manager._schedule_agent_job(agent, "handle_continuous_job")
    print(f"   Schedule result: {result}")
    
    # Wait for job to complete
    time.sleep(2)
    
    print(f"\n2. Execution count: {execution_count[0]}")
    
    # Restore original method
    agent.handle_continuous_job = original_method
    
    if execution_count[0] == 1:
        print("✓ PASS: Job executed exactly once")
        return True
    else:
        print(f"✗ FAIL: Job executed {execution_count[0]} times (expected 1)")
        return False


def test_thread_count_accuracy():
    """Test that thread counts are accurately tracked"""
    print("\n" + "=" * 70)
    print("TEST: Thread Count Tracking Accuracy")
    print("=" * 70)
    
    sandbox = Sandbox()
    manager = sandbox.agent_manager
    agents = sandbox.agent_objects
    
    if len(agents) == 0:
        print("✗ FAIL: No agents available for testing")
        return False
    
    agent = agents[0]
    
    print(f"\n1. Initial active thread count: {manager._active_agent_threads}")
    initial_count = manager._active_agent_threads
    
    # Schedule multiple jobs
    print(f"\n2. Scheduling 3 jobs...")
    for i in range(3):
        manager._schedule_agent_job(agent, "handle_continuous_job")
        time.sleep(0.1)
    
    time.sleep(0.5)
    during_count = manager._active_agent_threads
    print(f"   Active threads during execution: {during_count}")
    
    # Wait for all jobs to complete
    print(f"\n3. Waiting for jobs to complete...")
    time.sleep(3)
    
    final_count = manager._active_agent_threads
    print(f"   Final active thread count: {final_count}")
    
    # Thread count should return to initial value (or close to it)
    # Allow some tolerance for other background jobs
    if abs(final_count - initial_count) <= 1:
        print(f"✓ PASS: Thread count accurate (initial: {initial_count}, final: {final_count})")
        return True
    else:
        print(f"✗ FAIL: Thread count mismatch (initial: {initial_count}, final: {final_count})")
        return False


def test_no_negative_thread_count():
    """Test that thread count never goes negative"""
    print("\n" + "=" * 70)
    print("TEST: Thread Count Never Goes Negative")
    print("=" * 70)
    
    sandbox = Sandbox()
    manager = sandbox.agent_manager
    agents = sandbox.agent_objects
    
    if len(agents) == 0:
        print("✗ FAIL: No agents available for testing")
        return False
    
    agent = agents[0]
    min_thread_count = [float('inf')]
    
    # Monitor thread count
    def check_thread_count():
        count = manager._active_agent_threads
        if count < min_thread_count[0]:
            min_thread_count[0] = count
    
    print(f"\n1. Monitoring thread count during job execution...")
    
    # Schedule multiple jobs and monitor
    for i in range(5):
        manager._schedule_agent_job(agent, "handle_continuous_job")
        check_thread_count()
        time.sleep(0.2)
    
    # Continue monitoring
    for i in range(20):
        check_thread_count()
        time.sleep(0.2)
    
    print(f"\n2. Minimum thread count observed: {min_thread_count[0]}")
    
    if min_thread_count[0] >= 0:
        print("✓ PASS: Thread count never went negative")
        return True
    else:
        print(f"✗ FAIL: Thread count went negative: {min_thread_count[0]}")
        return False


def run_all_tests():
    """Run all duplicate schedule fix tests"""
    print("\n" + "=" * 70)
    print("DUPLICATE _schedule_agent_job FIX - TEST SUITE")
    print("=" * 70)
    
    results = []
    
    try:
        results.append(("No Duplicate Method", test_no_duplicate_method()))
    except Exception as e:
        print(f"\n✗ TEST 1 FAILED WITH EXCEPTION: {e}")
        import traceback
        traceback.print_exc()
        results.append(("No Duplicate Method", False))
    
    try:
        results.append(("Job Executes Once", test_job_executes_once()))
    except Exception as e:
        print(f"\n✗ TEST 2 FAILED WITH EXCEPTION: {e}")
        import traceback
        traceback.print_exc()
        results.append(("Job Executes Once", False))
    
    try:
        results.append(("Thread Count Accuracy", test_thread_count_accuracy()))
    except Exception as e:
        print(f"\n✗ TEST 3 FAILED WITH EXCEPTION: {e}")
        import traceback
        traceback.print_exc()
        results.append(("Thread Count Accuracy", False))
    
    try:
        results.append(("No Negative Thread Count", test_no_negative_thread_count()))
    except Exception as e:
        print(f"\n✗ TEST 4 FAILED WITH EXCEPTION: {e}")
        import traceback
        traceback.print_exc()
        results.append(("No Negative Thread Count", False))
    
    # Print summary
    print("\n" + "=" * 70)
    print("TEST SUMMARY")
    print("=" * 70)
    
    passed = sum(1 for _, result in results if result)
    total = len(results)
    
    for test_name, result in results:
        status = "✓ PASS" if result else "✗ FAIL"
        print(f"{status}: {test_name}")
    
    print(f"\nTotal: {passed}/{total} tests passed")
    
    if passed == total:
        print("\n🎉 ALL TESTS PASSED!")
        return 0
    else:
        print(f"\n⚠️  {total - passed} test(s) failed")
        return 1


if __name__ == "__main__":
    exit_code = run_all_tests()
    sys.exit(exit_code)
