#!/usr/bin/env python3
"""
Advanced automated test for Interview feature
Tests message caching and agent switching
"""

import requests
import json
import time
from typing import Dict, List, Tuple

BASE_URL = "http://localhost:5173"
API_BASE = f"{BASE_URL}/api"

class InterviewTest:
    def __init__(self):
        self.message_cache = {}  # Mimics frontend messageCache Map<agentId, messages[]>
        self.test_results = []
        
    def log(self, msg: str, prefix=""):
        timestamp = time.strftime("%H:%M:%S")
        print(f"[{timestamp}] {prefix:20} {msg}")
        
    def api_call(self, method: str, endpoint: str, data=None) -> Tuple[bool, dict]:
        """Make API call and return (success, response)"""
        url = f"{API_BASE}{endpoint}"
        try:
            if method == "POST":
                response = requests.post(url, json=data, timeout=5)
            else:
                response = requests.get(url, timeout=5)
            
            if response.status_code == 200:
                return True, response.json()
            else:
                return False, {"error": f"Status {response.status_code}"}
        except Exception as e:
            return False, {"error": str(e)}
    
    def send_message(self, agent_id: int, message: str) -> Tuple[bool, str]:
        """Send message to agent and cache response"""
        endpoint = f"/agent/{agent_id}/interview-mock"
        success, response = self.api_call("POST", endpoint, {"message": message})
        
        if success:
            agent_response = response.get("data", {}).get("response", "")
            
            # Store in cache like frontend does
            if agent_id not in self.message_cache:
                self.message_cache[agent_id] = []
            
            self.message_cache[agent_id].append({"sender": "user", "text": message})
            self.message_cache[agent_id].append({"sender": "agent", "text": agent_response})
            
            return True, agent_response
        else:
            return False, response.get("error", "Unknown error")
    
    def test_basic_api(self) -> bool:
        """TEST 1: Basic API connectivity"""
        self.log("Testing API connectivity...", "TEST 1")
        success, response = self.api_call("POST", "/agent/1/interview-mock", {"message": "hello"})
        
        if success and "data" in response and "response" in response.get("data", {}):
            self.log("✅ API endpoint working", "TEST 1")
            return True
        else:
            self.log("❌ API endpoint failed", "TEST 1")
            return False
    
    def test_agent_responses(self) -> bool:
        """TEST 2: Different agents return different responses"""
        self.log("Testing different agent responses...", "TEST 2")
        
        _, response1 = self.api_call("POST", "/agent/1/interview-mock", {"message": "hello"})
        _, response2 = self.api_call("POST", "/agent/2/interview-mock", {"message": "hello"})
        
        text1 = response1.get("data", {}).get("response", "")
        text2 = response2.get("data", {}).get("response", "")
        
        if text1 and text2 and text1 != text2:
            self.log("✅ Different agents return different responses", "TEST 2")
            self.log(f"   Agent 1: {text1[:50]}...", "TEST 2")
            self.log(f"   Agent 2: {text2[:50]}...", "TEST 2")
            return True
        else:
            self.log("❌ Agents returned same or no response", "TEST 2")
            return False
    
    def test_message_cache_isolation(self) -> bool:
        """TEST 3: Message cache is isolated per agent"""
        self.log("Testing message cache isolation...", "TEST 3")
        
        # Send 2 messages to Agent 1
        self.send_message(1, "Message 1 to Agent 1")
        self.send_message(1, "Message 2 to Agent 1")
        agent1_count_before = len(self.message_cache.get(1, []))
        self.log(f"Agent 1 has {agent1_count_before} messages after 2 sends", "TEST 3")
        
        # Agent 2 should have 0 messages yet
        agent2_count_before = len(self.message_cache.get(2, []))
        self.log(f"Agent 2 has {agent2_count_before} messages (should be 0)", "TEST 3")
        
        # Send message to Agent 2
        self.send_message(2, "Message to Agent 2")
        agent2_count = len(self.message_cache.get(2, []))
        self.log(f"Agent 2 now has {agent2_count} messages", "TEST 3")
        
        # Verify Agent 1 count unchanged
        agent1_count_after = len(self.message_cache.get(1, []))
        self.log(f"Agent 1 still has {agent1_count_after} messages (should be unchanged)", "TEST 3")
        
        if agent2_count_before == 0 and agent2_count > 0 and agent1_count_before == agent1_count_after:
            self.log("✅ Message cache properly isolated per agent", "TEST 3")
            return True
        else:
            self.log("❌ Message cache NOT properly isolated", "TEST 3")
            return False
    
    def test_response_format(self) -> bool:
        """TEST 4: Response format is correct"""
        self.log("Testing response format validation...", "TEST 4")
        
        success, response = self.api_call("POST", "/agent/1/interview-mock", {"message": "test"})
        
        required_fields = ["data", "http_status", "timestamp"]
        data_fields = ["user_id", "message", "response"]
        
        valid = True
        for field in required_fields:
            if field not in response:
                self.log(f"❌ Missing top-level field: {field}", "TEST 4")
                valid = False
        
        data = response.get("data", {})
        for field in data_fields:
            if field not in data:
                self.log(f"❌ Missing data field: {field}", "TEST 4")
                valid = False
        
        if valid:
            self.log("✅ Response format is correct", "TEST 4")
            return True
        else:
            self.log("❌ Response format is invalid", "TEST 4")
            return False
    
    def test_multiple_agent_switching(self) -> bool:
        """TEST 5: Complex agent switching scenario"""
        self.log("Testing complex agent switching...", "TEST 5")
        
        # Clear cache for agents 6-10 to use fresh agents
        agents = [6, 7, 8, 9, 10]
        
        # Send message to each agent
        for agent_id in agents:
            success, response = self.send_message(agent_id, f"Hello from test to agent {agent_id}")
            if not success:
                self.log(f"❌ Failed to send to agent {agent_id}: {response}", "TEST 5")
                return False
        
        # Verify each agent has exactly 2 messages (1 user + 1 agent response)
        all_correct = True
        for agent_id in agents:
            count = len(self.message_cache.get(agent_id, []))
            if count != 2:
                self.log(f"❌ Agent {agent_id} has {count} messages (expected 2)", "TEST 5")
                all_correct = False
        
        if all_correct:
            self.log("✅ All agents have correct message counts", "TEST 5")
            return True
        else:
            return False
    
    def run_all_tests(self):
        """Run all tests and report results"""
        print("\n" + "="*60)
        print("🧪 ADVANCED INTERVIEW FEATURE TEST SUITE")
        print("="*60 + "\n")
        
        tests = [
            ("Basic API Connectivity", self.test_basic_api),
            ("Different Agent Responses", self.test_agent_responses),
            ("Message Cache Isolation", self.test_message_cache_isolation),
            ("Response Format Validation", self.test_response_format),
            ("Complex Agent Switching", self.test_multiple_agent_switching),
        ]
        
        results = []
        for test_name, test_func in tests:
            print()
            result = test_func()
            results.append((test_name, result))
        
        # Summary
        print("\n" + "="*60)
        print("📊 TEST SUMMARY")
        print("="*60)
        
        passed = sum(1 for _, result in results if result)
        total = len(results)
        
        for test_name, result in results:
            status = "✅ PASS" if result else "❌ FAIL"
            print(f"{status:10} {test_name}")
        
        print(f"\nTotal: {passed}/{total} tests passed")
        
        if passed == total:
            print("\n🎉 ALL TESTS PASSED! Interview feature is working correctly!")
            return True
        else:
            print(f"\n⚠️  {total - passed} test(s) failed. Review above for details.")
            return False

if __name__ == "__main__":
    tester = InterviewTest()
    success = tester.run_all_tests()
    exit(0 if success else 1)
