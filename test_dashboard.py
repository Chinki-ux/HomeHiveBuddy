#!/usr/bin/env python3
"""
HomeHive Dashboard Test Suite
Tests all functionality including real-time updates, form submissions, and API endpoints
"""

import requests
import json
import time
import threading
from datetime import datetime

# Test configuration
BASE_URL = "http://localhost:5000"
TEST_USER_ID = 123456
TEST_USERNAME = "test_user"

class DashboardTester:
    def __init__(self):
        self.session = requests.Session()
        self.test_results = []
        
    def log_test(self, test_name, success, message=""):
        """Log test result"""
        status = "✅ PASS" if success else "❌ FAIL"
        print(f"{status} {test_name}: {message}")
        self.test_results.append({
            'test': test_name,
            'success': success,
            'message': message,
            'timestamp': datetime.now().isoformat()
        })
    
    def test_health_endpoint(self):
        """Test health check endpoint"""
        try:
            response = self.session.get(f"{BASE_URL}/api/health")
            if response.status_code == 200:
                data = response.json()
                self.log_test("Health Check", True, f"Connected clients: {data.get('connected_clients', 0)}")
                return True
            else:
                self.log_test("Health Check", False, f"Status code: {response.status_code}")
                return False
        except Exception as e:
            self.log_test("Health Check", False, str(e))
            return False
    
    def test_tickets_api(self):
        """Test tickets API endpoints"""
        try:
            # Test GET tickets
            response = self.session.get(f"{BASE_URL}/api/tickets")
            if response.status_code == 200:
                data = response.json()
                self.log_test("Tickets API GET", True, f"Found {data.get('total', 0)} tickets")
            else:
                self.log_test("Tickets API GET", False, f"Status code: {response.status_code}")
                return False
            
            # Test POST ticket
            ticket_data = {
                'user_id': TEST_USER_ID,
                'username': TEST_USERNAME,
                'description': 'Test ticket from dashboard',
                'location': 'Test Location',
                'priority': 'P2'
            }
            response = self.session.post(f"{BASE_URL}/api/tickets", json=ticket_data)
            if response.status_code == 200:
                data = response.json()
                self.log_test("Tickets API POST", True, f"Created ticket: {data.get('ticket_id', 'N/A')}")
                return data.get('ticket_id')
            else:
                self.log_test("Tickets API POST", False, f"Status code: {response.status_code}")
                return False
                
        except Exception as e:
            self.log_test("Tickets API", False, str(e))
            return False
    
    def test_polls_api(self):
        """Test polls API endpoints"""
        try:
            # Test GET polls
            response = self.session.get(f"{BASE_URL}/api/polls")
            if response.status_code == 200:
                data = response.json()
                self.log_test("Polls API GET", True, f"Found {data.get('total', 0)} polls")
            else:
                self.log_test("Polls API GET", False, f"Status code: {response.status_code}")
                return False
            
            # Test POST poll
            poll_data = {
                'question': 'Test poll from dashboard',
                'options': ['Yes', 'No', 'Maybe'],
                'created_by': TEST_USER_ID
            }
            response = self.session.post(f"{BASE_URL}/api/polls", json=poll_data)
            if response.status_code == 200:
                data = response.json()
                self.log_test("Polls API POST", True, f"Created poll: {data.get('poll_id', 'N/A')}")
                return data.get('poll_id')
            else:
                self.log_test("Polls API POST", False, f"Status code: {response.status_code}")
                return False
                
        except Exception as e:
            self.log_test("Polls API", False, str(e))
            return False
    
    def test_events_api(self):
        """Test events API endpoints"""
        try:
            # Test GET events
            response = self.session.get(f"{BASE_URL}/api/events")
            if response.status_code == 200:
                data = response.json()
                self.log_test("Events API GET", True, f"Found {data.get('total', 0)} events")
            else:
                self.log_test("Events API GET", False, f"Status code: {response.status_code}")
                return False
            
            # Test POST event
            event_data = {
                'name': 'Test Event from Dashboard',
                'date_time': datetime.now().isoformat(),
                'location': 'Test Location',
                'description': 'Test event description'
            }
            response = self.session.post(f"{BASE_URL}/api/events", json=event_data)
            if response.status_code == 200:
                data = response.json()
                self.log_test("Events API POST", True, f"Created event: {data.get('event_id', 'N/A')}")
                return data.get('event_id')
            else:
                self.log_test("Events API POST", False, f"Status code: {response.status_code}")
                return False
                
        except Exception as e:
            self.log_test("Events API", False, str(e))
            return False
    
    def test_sse_connection(self):
        """Test Server-Sent Events connection"""
        try:
            # Start SSE connection
            response = self.session.get(f"{BASE_URL}/api/stream", stream=True)
            if response.status_code == 200:
                self.log_test("SSE Connection", True, "Connection established")
                
                # Read first few messages
                message_count = 0
                for line in response.iter_lines():
                    if line:
                        message_count += 1
                        if message_count >= 3:  # Read 3 messages
                            break
                
                self.log_test("SSE Messages", True, f"Received {message_count} messages")
                return True
            else:
                self.log_test("SSE Connection", False, f"Status code: {response.status_code}")
                return False
                
        except Exception as e:
            self.log_test("SSE Connection", False, str(e))
            return False
    
    def test_telegram_webhook(self):
        """Test Telegram webhook endpoint"""
        try:
            # Test poll creation webhook
            webhook_data = {
                'message': {
                    'chat': {'id': 123456789},
                    'from': {'id': TEST_USER_ID},
                    'text': 'poll: Should we have a movie night?'
                }
            }
            response = self.session.post(f"{BASE_URL}/webhook/telegram", json=webhook_data)
            if response.status_code == 200:
                self.log_test("Telegram Webhook - Poll", True, "Poll creation webhook processed")
            else:
                self.log_test("Telegram Webhook - Poll", False, f"Status code: {response.status_code}")
            
            # Test maintenance request webhook
            webhook_data = {
                'message': {
                    'chat': {'id': 123456789},
                    'from': {'id': TEST_USER_ID},
                    'text': 'The AC is broken in room 304'
                }
            }
            response = self.session.post(f"{BASE_URL}/webhook/telegram", json=webhook_data)
            if response.status_code == 200:
                self.log_test("Telegram Webhook - Ticket", True, "Maintenance request webhook processed")
                return True
            else:
                self.log_test("Telegram Webhook - Ticket", False, f"Status code: {response.status_code}")
                return False
                
        except Exception as e:
            self.log_test("Telegram Webhook", False, str(e))
            return False
    
    def test_search_functionality(self):
        """Test search functionality"""
        try:
            # Test ticket search
            response = self.session.get(f"{BASE_URL}/api/tickets?search=test")
            if response.status_code == 200:
                data = response.json()
                self.log_test("Ticket Search", True, f"Found {data.get('total', 0)} matching tickets")
            else:
                self.log_test("Ticket Search", False, f"Status code: {response.status_code}")
            
            # Test poll search
            response = self.session.get(f"{BASE_URL}/api/polls?search=test")
            if response.status_code == 200:
                data = response.json()
                self.log_test("Poll Search", True, f"Found {data.get('total', 0)} matching polls")
            else:
                self.log_test("Poll Search", False, f"Status code: {response.status_code}")
            
            # Test event search
            response = self.session.get(f"{BASE_URL}/api/events?search=test")
            if response.status_code == 200:
                data = response.json()
                self.log_test("Event Search", True, f"Found {data.get('total', 0)} matching events")
                return True
            else:
                self.log_test("Event Search", False, f"Status code: {response.status_code}")
                return False
                
        except Exception as e:
            self.log_test("Search Functionality", False, str(e))
            return False
    
    def test_pagination(self):
        """Test pagination functionality"""
        try:
            # Test ticket pagination
            response = self.session.get(f"{BASE_URL}/api/tickets?page=1&per_page=5")
            if response.status_code == 200:
                data = response.json()
                self.log_test("Ticket Pagination", True, f"Page {data.get('page', 0)} of {data.get('total', 0)} items")
            else:
                self.log_test("Ticket Pagination", False, f"Status code: {response.status_code}")
            
            # Test poll pagination
            response = self.session.get(f"{BASE_URL}/api/polls?page=1&per_page=5")
            if response.status_code == 200:
                data = response.json()
                self.log_test("Poll Pagination", True, f"Page {data.get('page', 0)} of {data.get('total', 0)} items")
            else:
                self.log_test("Poll Pagination", False, f"Status code: {response.status_code}")
            
            # Test event pagination
            response = self.session.get(f"{BASE_URL}/api/events?page=1&per_page=5")
            if response.status_code == 200:
                data = response.json()
                self.log_test("Event Pagination", True, f"Page {data.get('page', 0)} of {data.get('total', 0)} items")
                return True
            else:
                self.log_test("Event Pagination", False, f"Status code: {response.status_code}")
                return False
                
        except Exception as e:
            self.log_test("Pagination", False, str(e))
            return False
    
    def test_sorting(self):
        """Test sorting functionality"""
        try:
            # Test ticket sorting
            response = self.session.get(f"{BASE_URL}/api/tickets?sort=created_at&order=desc")
            if response.status_code == 200:
                data = response.json()
                self.log_test("Ticket Sorting", True, f"Sorted {len(data.get('rows', []))} tickets")
            else:
                self.log_test("Ticket Sorting", False, f"Status code: {response.status_code}")
            
            # Test poll sorting
            response = self.session.get(f"{BASE_URL}/api/polls?sort=created_at&order=desc")
            if response.status_code == 200:
                data = response.json()
                self.log_test("Poll Sorting", True, f"Sorted {len(data.get('rows', []))} polls")
            else:
                self.log_test("Poll Sorting", False, f"Status code: {response.status_code}")
            
            # Test event sorting
            response = self.session.get(f"{BASE_URL}/api/events?sort=date_time&order=desc")
            if response.status_code == 200:
                data = response.json()
                self.log_test("Event Sorting", True, f"Sorted {len(data.get('rows', []))} events")
                return True
            else:
                self.log_test("Event Sorting", False, f"Status code: {response.status_code}")
                return False
                
        except Exception as e:
            self.log_test("Sorting", False, str(e))
            return False
    
    def run_all_tests(self):
        """Run all tests"""
        print("🚀 Starting HomeHive Dashboard Test Suite")
        print("=" * 50)
        
        # Test basic functionality
        self.test_health_endpoint()
        self.test_tickets_api()
        self.test_polls_api()
        self.test_events_api()
        
        # Test real-time functionality
        self.test_sse_connection()
        self.test_telegram_webhook()
        
        # Test advanced functionality
        self.test_search_functionality()
        self.test_pagination()
        self.test_sorting()
        
        # Print summary
        print("\n" + "=" * 50)
        print("📊 Test Summary")
        print("=" * 50)
        
        passed = sum(1 for result in self.test_results if result['success'])
        total = len(self.test_results)
        
        print(f"Total Tests: {total}")
        print(f"Passed: {passed}")
        print(f"Failed: {total - passed}")
        print(f"Success Rate: {(passed/total)*100:.1f}%")
        
        # Save results to file
        with open('dashboard_test_results.json', 'w') as f:
            json.dump(self.test_results, f, indent=2)
        
        print(f"\n📄 Detailed results saved to: dashboard_test_results.json")
        
        return passed == total

def main():
    """Main test runner"""
    tester = DashboardTester()
    
    # Check if server is running
    try:
        response = requests.get(f"{BASE_URL}/api/health", timeout=5)
        if response.status_code != 200:
            print("❌ Error: Dashboard server is not running!")
            print("Please start the server with: python api_dashboard.py")
            return False
    except requests.exceptions.ConnectionError:
        print("❌ Error: Cannot connect to dashboard server!")
        print("Please start the server with: python api_dashboard.py")
        return False
    
    # Run tests
    success = tester.run_all_tests()
    
    if success:
        print("\n🎉 All tests passed! Dashboard is working correctly.")
    else:
        print("\n⚠️  Some tests failed. Please check the results above.")
    
    return success

if __name__ == "__main__":
    main() 