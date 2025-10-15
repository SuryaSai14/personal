#!/usr/bin/env python3
import requests
import sys
import json
from datetime import datetime, timedelta
from typing import Dict, Any

class ExpenseTrackerAPITester:
    def __init__(self, base_url="https://spendwise-624.preview.emergentagent.com/api"):
        self.base_url = base_url
        self.token = None
        self.user_id = None
        self.tests_run = 0
        self.tests_passed = 0
        self.test_results = []

    def log_test(self, name: str, success: bool, details: str = ""):
        """Log test result"""
        self.tests_run += 1
        if success:
            self.tests_passed += 1
            print(f"✅ {name} - PASSED")
        else:
            print(f"❌ {name} - FAILED: {details}")
        
        self.test_results.append({
            "test": name,
            "success": success,
            "details": details
        })

    def make_request(self, method: str, endpoint: str, data: Dict[Any, Any] = None, expected_status: int = 200) -> tuple:
        """Make HTTP request and return success status and response"""
        url = f"{self.base_url}/{endpoint}"
        headers = {'Content-Type': 'application/json'}
        
        if self.token:
            headers['Authorization'] = f'Bearer {self.token}'

        try:
            if method == 'GET':
                response = requests.get(url, headers=headers, timeout=10)
            elif method == 'POST':
                response = requests.post(url, json=data, headers=headers, timeout=10)
            elif method == 'PUT':
                response = requests.put(url, json=data, headers=headers, timeout=10)
            elif method == 'DELETE':
                response = requests.delete(url, headers=headers, timeout=10)
            else:
                return False, {"error": f"Unsupported method: {method}"}

            success = response.status_code == expected_status
            try:
                response_data = response.json()
            except:
                response_data = {"status_code": response.status_code, "text": response.text}

            return success, response_data

        except requests.exceptions.RequestException as e:
            return False, {"error": str(e)}

    def test_auth_signup(self):
        """Test user signup"""
        test_email = f"test_{datetime.now().strftime('%H%M%S')}@example.com"
        signup_data = {
            "email": test_email,
            "password": "password123",
            "name": "Test User"
        }
        
        success, response = self.make_request('POST', 'auth/signup', signup_data)
        
        if success and 'access_token' in response:
            self.token = response['access_token']
            self.user_id = response['user']['id']
            self.log_test("User Signup", True)
            return True
        else:
            self.log_test("User Signup", False, str(response))
            return False

    def test_auth_login(self):
        """Test user login with existing credentials"""
        login_data = {
            "email": "test@example.com",
            "password": "password123"
        }
        
        success, response = self.make_request('POST', 'auth/login', login_data)
        
        if success and 'access_token' in response:
            self.token = response['access_token']
            self.user_id = response['user']['id']
            self.log_test("User Login", True)
            return True
        else:
            self.log_test("User Login", False, str(response))
            return False

    def test_auth_me(self):
        """Test get current user"""
        success, response = self.make_request('GET', 'auth/me')
        
        if success and 'email' in response:
            self.log_test("Get Current User", True)
            return True
        else:
            self.log_test("Get Current User", False, str(response))
            return False

    def test_categories(self):
        """Test categories endpoints"""
        # Get categories
        success, response = self.make_request('GET', 'categories')
        
        if success and isinstance(response, list):
            self.log_test("Get Categories", True)
            
            # Test create category
            category_data = {
                "name": "Test Category",
                "icon": "test-icon",
                "color": "#ff0000"
            }
            
            success, response = self.make_request('POST', 'categories', category_data, 200)
            if success and 'id' in response:
                self.log_test("Create Category", True)
                return True
            else:
                self.log_test("Create Category", False, str(response))
                return False
        else:
            self.log_test("Get Categories", False, str(response))
            return False

    def test_expenses_crud(self):
        """Test expenses CRUD operations"""
        # Create expense
        expense_data = {
            "title": "Test Expense",
            "amount": 100.50,
            "category": "Food & Dining",
            "date": datetime.now().isoformat(),
            "description": "Test expense description",
            "is_recurring": False
        }
        
        success, response = self.make_request('POST', 'expenses', expense_data, 200)
        
        if success and 'id' in response:
            expense_id = response['id']
            self.log_test("Create Expense", True)
            
            # Get expenses
            success, response = self.make_request('GET', 'expenses')
            if success and isinstance(response, list) and len(response) > 0:
                self.log_test("Get Expenses", True)
                
                # Update expense
                update_data = {
                    "title": "Updated Test Expense",
                    "amount": 150.75
                }
                
                success, response = self.make_request('PUT', f'expenses/{expense_id}', update_data)
                if success:
                    self.log_test("Update Expense", True)
                    
                    # Delete expense
                    success, response = self.make_request('DELETE', f'expenses/{expense_id}')
                    if success:
                        self.log_test("Delete Expense", True)
                        return True
                    else:
                        self.log_test("Delete Expense", False, str(response))
                else:
                    self.log_test("Update Expense", False, str(response))
            else:
                self.log_test("Get Expenses", False, str(response))
        else:
            self.log_test("Create Expense", False, str(response))
            return False

    def test_income_crud(self):
        """Test income CRUD operations"""
        # Create income
        income_data = {
            "title": "Test Income",
            "amount": 5000.00,
            "source": "Salary",
            "date": datetime.now().isoformat()
        }
        
        success, response = self.make_request('POST', 'income', income_data, 200)
        
        if success and 'id' in response:
            self.log_test("Create Income", True)
            
            # Get income
            success, response = self.make_request('GET', 'income')
            if success and isinstance(response, list):
                self.log_test("Get Income", True)
                return True
            else:
                self.log_test("Get Income", False, str(response))
        else:
            self.log_test("Create Income", False, str(response))
            return False

    def test_budgets_crud(self):
        """Test budgets CRUD operations"""
        # Create budget
        current_month = datetime.now().strftime("%Y-%m")
        budget_data = {
            "category": "Food & Dining",
            "monthly_limit": 5000.00,
            "month": current_month
        }
        
        success, response = self.make_request('POST', 'budgets', budget_data, 200)
        
        if success and 'id' in response:
            budget_id = response['id']
            self.log_test("Create Budget", True)
            
            # Get budgets
            success, response = self.make_request('GET', 'budgets')
            if success and isinstance(response, list):
                self.log_test("Get Budgets", True)
                
                # Update budget
                success, response = self.make_request('PUT', f'budgets/{budget_id}', {"monthly_limit": 6000.00})
                if success:
                    self.log_test("Update Budget", True)
                    return True
                else:
                    self.log_test("Update Budget", False, str(response))
            else:
                self.log_test("Get Budgets", False, str(response))
        else:
            self.log_test("Create Budget", False, str(response))
            return False

    def test_analytics(self):
        """Test analytics endpoint"""
        success, response = self.make_request('GET', 'analytics/dashboard')
        
        if success and 'total_income' in response and 'total_expenses' in response:
            self.log_test("Get Dashboard Analytics", True)
            return True
        else:
            self.log_test("Get Dashboard Analytics", False, str(response))
            return False

    def test_seed_data(self):
        """Test seed data endpoint"""
        success, response = self.make_request('POST', 'seed-data')
        
        if success or (not success and 'already has data' in str(response)):
            self.log_test("Seed Data", True, "Data seeded or already exists")
            return True
        else:
            self.log_test("Seed Data", False, str(response))
            return False

    def run_all_tests(self):
        """Run all API tests"""
        print("🚀 Starting Personal Expense Management System API Tests")
        print("=" * 60)
        
        # Try login first, if fails try signup
        if not self.test_auth_login():
            if not self.test_auth_signup():
                print("❌ Authentication failed completely. Stopping tests.")
                return False
        
        # Test authenticated endpoints
        self.test_auth_me()
        self.test_categories()
        self.test_expenses_crud()
        self.test_income_crud()
        self.test_budgets_crud()
        self.test_analytics()
        self.test_seed_data()
        
        # Print summary
        print("\n" + "=" * 60)
        print(f"📊 Test Summary: {self.tests_passed}/{self.tests_run} tests passed")
        print(f"✅ Success Rate: {(self.tests_passed/self.tests_run*100):.1f}%")
        
        if self.tests_passed == self.tests_run:
            print("🎉 All tests passed!")
            return True
        else:
            print("⚠️  Some tests failed. Check details above.")
            return False

    def get_test_summary(self):
        """Get test summary for reporting"""
        return {
            "total_tests": self.tests_run,
            "passed_tests": self.tests_passed,
            "failed_tests": self.tests_run - self.tests_passed,
            "success_rate": (self.tests_passed/self.tests_run*100) if self.tests_run > 0 else 0,
            "test_results": self.test_results
        }

def main():
    tester = ExpenseTrackerAPITester()
    success = tester.run_all_tests()
    
    # Save detailed results
    summary = tester.get_test_summary()
    with open('/app/backend_test_results.json', 'w') as f:
        json.dump(summary, f, indent=2)
    
    return 0 if success else 1

if __name__ == "__main__":
    sys.exit(main())