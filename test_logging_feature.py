#!/usr/bin/env python3
"""
Test script to verify the SimulationLogger works correctly.
Runs a quick test to ensure logs are written to the file and console.
"""

import sys
import time
from pathlib import Path

# Add backend to path
sys.path.insert(0, str(Path(__file__).parent / "backend"))

from src.SimulationLogger import get_logger

def test_logger():
    """Test the logger with various log levels."""
    logger = get_logger("TestLogger")
    
    print("=" * 60)
    print("Testing SimulationLogger...")
    print("=" * 60)
    
    # Test different log levels
    logger.debug("This is a DEBUG message")
    logger.info("This is an INFO message")
    logger.warning("This is a WARNING message")
    logger.error("This is an ERROR message")
    
    # Simulate agent activity logs
    logger.info("[2026-01-01 08:13:22] [Alice] Deciding next action.")
    logger.info("[08:17] [Bob] Starting activity: Meeting prep (duration: 45 min) at office in area business")
    logger.info("[Bob] Scoring event: Started activity: Meeting prep -> importance: 7, happiness: 5")
    logger.warning("[WARNING] [Charlie] score_event tool was not called by LLM. Using default values (importance=0.0, happiness=0.0)")
    
    # Get the log file
    from src.SimulationLogger import SimulationLogger
    log_file = SimulationLogger.get_log_file()
    
    print("=" * 60)
    print(f"Log file created: {log_file}")
    print("=" * 60)
    
    # Verify file exists and has content
    if log_file.exists():
        file_size = log_file.stat().st_size
        print(f"✓ Log file exists")
        print(f"✓ File size: {file_size} bytes")
        
        # Show last few lines
        with open(log_file, 'r') as f:
            lines = f.readlines()
            print(f"✓ Total lines: {len(lines)}")
            print("\nLast 5 lines:")
            print("-" * 60)
            for line in lines[-5:]:
                print(line.rstrip())
            print("-" * 60)
        return True
    else:
        print(f"✗ Log file not found: {log_file}")
        return False

if __name__ == "__main__":
    success = test_logger()
    sys.exit(0 if success else 1)
