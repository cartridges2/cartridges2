#!/usr/bin/env python3
"""
Backend API Tests for Voice Tour Guide - Ulyanovsk Attractions
Testing all endpoints including Emergent LLM integration and MongoDB operations
"""

import requests
import json
import uuid
import time
from typing import Dict, List, Any

# Configuration
BACKEND_URL = "https://travel-voice-guide.preview.emergentagent.com/api"
ULYANOVSK_CENTER = {"latitude": 54.3138, "longitude": 48.4014}

class BackendTester:
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            'Content-Type': 'application/json',
            'Accept': 'application/json'
        })
        self.test_results = []
        
    def log_test(self, test_name: str, success: bool, details: str = "", response_data: Any = None):
        """Log test results"""
        result = {
            "test": test_name,
            "success": success,
            "details": details,
            "timestamp": time.time()
        }
        if response_data:
            result["response_data"] = response_data
        self.test_results.append(result)
        
        status = "✅ PASS" if success else "❌ FAIL"
        print(f"{status} {test_name}")
        if details:
            print(f"   Details: {details}")
        if not success and response_data:
            print(f"   Response: {response_data}")
        print()

    def test_health_check(self):
        """Test GET /api/health endpoint"""
        try:
            response = self.session.get(f"{BACKEND_URL}/health")
            
            if response.status_code == 200:
                data = response.json()
                if data.get("status") == "healthy" and data.get("service") == "voice-tour-guide":
                    self.log_test("Health Check", True, "Service is healthy")
                    return True
                else:
                    self.log_test("Health Check", False, "Invalid health response format", data)
                    return False
            else:
                self.log_test("Health Check", False, f"HTTP {response.status_code}", response.text)
                return False
                
        except Exception as e:
            self.log_test("Health Check", False, f"Connection error: {str(e)}")
            return False

    def test_get_attractions(self):
        """Test GET /api/attractions endpoint"""
        try:
            response = self.session.get(f"{BACKEND_URL}/attractions")
            
            if response.status_code == 200:
                attractions = response.json()
                
                if isinstance(attractions, list) and len(attractions) > 0:
                    # Verify Ulyanovsk attractions are present
                    attraction_names = [attr.get("name", "") for attr in attractions]
                    expected_attractions = [
                        "Памятник В.И. Ленину",
                        "Дом-музей В.И. Ленина", 
                        "Ульяновский краеведческий музей",
                        "Симбирская классическая гимназия",
                        "Площадь Ленина"
                    ]
                    
                    found_attractions = [name for name in expected_attractions if name in attraction_names]
                    
                    if len(found_attractions) >= 3:  # At least 3 out of 5 expected attractions
                        self.log_test("Get Attractions", True, 
                                    f"Found {len(attractions)} attractions, including: {', '.join(found_attractions[:3])}")
                        return attractions
                    else:
                        self.log_test("Get Attractions", False, 
                                    f"Expected Ulyanovsk attractions not found. Got: {attraction_names}")
                        return None
                else:
                    self.log_test("Get Attractions", False, "Empty or invalid attractions list", attractions)
                    return None
            else:
                self.log_test("Get Attractions", False, f"HTTP {response.status_code}", response.text)
                return None
                
        except Exception as e:
            self.log_test("Get Attractions", False, f"Request error: {str(e)}")
            return None

    def test_get_specific_attraction(self, attractions: List[Dict]):
        """Test GET /api/attractions/{id} endpoint"""
        if not attractions:
            self.log_test("Get Specific Attraction", False, "No attractions available for testing")
            return False
            
        try:
            # Test with first attraction
            test_attraction = attractions[0]
            attraction_id = test_attraction.get("id")
            
            if not attraction_id:
                self.log_test("Get Specific Attraction", False, "No ID found in attraction data")
                return False
                
            response = self.session.get(f"{BACKEND_URL}/attractions/{attraction_id}")
            
            if response.status_code == 200:
                attraction = response.json()
                
                # Verify required fields
                required_fields = ["id", "name", "description", "location", "category"]
                missing_fields = [field for field in required_fields if field not in attraction]
                
                if not missing_fields:
                    self.log_test("Get Specific Attraction", True, 
                                f"Retrieved attraction: {attraction.get('name')}")
                    return True
                else:
                    self.log_test("Get Specific Attraction", False, 
                                f"Missing required fields: {missing_fields}", attraction)
                    return False
            else:
                self.log_test("Get Specific Attraction", False, f"HTTP {response.status_code}", response.text)
                return False
                
        except Exception as e:
            self.log_test("Get Specific Attraction", False, f"Request error: {str(e)}")
            return False

    def test_proximity_check(self):
        """Test POST /api/proximity-check endpoint"""
        try:
            # Test with Ulyanovsk center coordinates
            test_data = {
                "latitude": ULYANOVSK_CENTER["latitude"],
                "longitude": ULYANOVSK_CENTER["longitude"]
            }
            
            response = self.session.post(f"{BACKEND_URL}/proximity-check", json=test_data)
            
            if response.status_code == 200:
                result = response.json()
                
                # Verify response structure
                required_keys = ["user_position", "nearby_attractions", "count"]
                missing_keys = [key for key in required_keys if key not in result]
                
                if not missing_keys:
                    nearby_count = result.get("count", 0)
                    attractions = result.get("nearby_attractions", [])
                    
                    # Verify distance calculations
                    valid_distances = True
                    for attraction in attractions:
                        if "distance" not in attraction or not isinstance(attraction["distance"], (int, float)):
                            valid_distances = False
                            break
                    
                    if valid_distances:
                        self.log_test("Proximity Check", True, 
                                    f"Found {nearby_count} nearby attractions with valid distances")
                        return True
                    else:
                        self.log_test("Proximity Check", False, "Invalid distance calculations", result)
                        return False
                else:
                    self.log_test("Proximity Check", False, f"Missing keys: {missing_keys}", result)
                    return False
            else:
                self.log_test("Proximity Check", False, f"HTTP {response.status_code}", response.text)
                return False
                
        except Exception as e:
            self.log_test("Proximity Check", False, f"Request error: {str(e)}")
            return False

    def test_rag_query(self):
        """Test POST /api/rag-query endpoint with Emergent LLM"""
        try:
            # Test RAG query about Ulyanovsk attractions
            test_data = {
                "question": "Расскажите о памятнике Ленину в Ульяновске",
                "session_id": str(uuid.uuid4()),
                "context_attractions": []
            }
            
            response = self.session.post(f"{BACKEND_URL}/rag-query", json=test_data)
            
            if response.status_code == 200:
                result = response.json()
                
                # Check for required fields
                if "answer" in result and "session_id" in result:
                    answer = result.get("answer", "")
                    
                    # Check if we got a meaningful response (not an error)
                    if len(answer) > 10 and "ошибка" not in answer.lower():
                        self.log_test("RAG Query", True, 
                                    f"Received valid RAG response (length: {len(answer)} chars)")
                        return True
                    elif "error" in result:
                        self.log_test("RAG Query", False, 
                                    f"RAG error response: {answer}")
                        return False
                    else:
                        self.log_test("RAG Query", False, 
                                    f"Invalid or too short response: {answer}")
                        return False
                else:
                    self.log_test("RAG Query", False, "Missing required response fields", result)
                    return False
            else:
                self.log_test("RAG Query", False, f"HTTP {response.status_code}", response.text)
                return False
                
        except Exception as e:
            self.log_test("RAG Query", False, f"Request error: {str(e)}")
            return False

    def test_map_config(self):
        """Test GET /api/map-config endpoint"""
        try:
            response = self.session.get(f"{BACKEND_URL}/map-config")
            
            if response.status_code == 200:
                config = response.json()
                
                # Verify required configuration fields
                required_fields = ["map_config", "default_center", "default_zoom"]
                missing_fields = [field for field in required_fields if field not in config]
                
                if not missing_fields:
                    # Verify Ulyanovsk center coordinates
                    center = config.get("default_center", {})
                    if (abs(center.get("latitude", 0) - ULYANOVSK_CENTER["latitude"]) < 0.01 and
                        abs(center.get("longitude", 0) - ULYANOVSK_CENTER["longitude"]) < 0.01):
                        self.log_test("Map Config", True, "Valid map configuration with Ulyanovsk center")
                        return True
                    else:
                        self.log_test("Map Config", False, f"Invalid center coordinates: {center}")
                        return False
                else:
                    self.log_test("Map Config", False, f"Missing fields: {missing_fields}", config)
                    return False
            else:
                self.log_test("Map Config", False, f"HTTP {response.status_code}", response.text)
                return False
                
        except Exception as e:
            self.log_test("Map Config", False, f"Request error: {str(e)}")
            return False

    def test_speech_config(self):
        """Test GET /api/speech-config endpoint"""
        try:
            response = self.session.get(f"{BACKEND_URL}/speech-config")
            
            if response.status_code == 200:
                config = response.json()
                
                # Verify speech configuration
                if "voice_settings" in config and "lang" in config.get("voice_settings", {}):
                    voice_settings = config["voice_settings"]
                    if voice_settings.get("lang") == "ru-RU":
                        self.log_test("Speech Config", True, "Valid Russian speech configuration")
                        return True
                    else:
                        self.log_test("Speech Config", False, f"Invalid language: {voice_settings.get('lang')}")
                        return False
                else:
                    self.log_test("Speech Config", False, "Missing voice_settings or lang", config)
                    return False
            else:
                self.log_test("Speech Config", False, f"HTTP {response.status_code}", response.text)
                return False
                
        except Exception as e:
            self.log_test("Speech Config", False, f"Request error: {str(e)}")
            return False

    def test_telegram_launch(self):
        """Test POST /api/telegram-launch endpoint"""
        try:
            test_data = {
                "user_id": "test_user_123",
                "username": "test_user",
                "start_location": {
                    "latitude": ULYANOVSK_CENTER["latitude"],
                    "longitude": ULYANOVSK_CENTER["longitude"]
                }
            }
            
            response = self.session.post(f"{BACKEND_URL}/telegram-launch", json=test_data)
            
            if response.status_code == 200:
                result = response.json()
                
                # Verify response structure
                if result.get("success") and result.get("session_created"):
                    self.log_test("Telegram Launch", True, "Telegram launch handled successfully")
                    return True
                else:
                    self.log_test("Telegram Launch", False, "Invalid launch response", result)
                    return False
            else:
                self.log_test("Telegram Launch", False, f"HTTP {response.status_code}", response.text)
                return False
                
        except Exception as e:
            self.log_test("Telegram Launch", False, f"Request error: {str(e)}")
            return False

    def test_functions_info(self):
        """Test GET /api/functions-info endpoint"""
        try:
            response = self.session.get(f"{BACKEND_URL}/functions-info")
            
            if response.status_code == 200:
                functions = response.json()
                
                # Verify all expected function modules
                expected_functions = ["geolocation", "map", "speech", "telegram", "rag"]
                missing_functions = [func for func in expected_functions if func not in functions]
                
                if not missing_functions:
                    self.log_test("Functions Info", True, f"All {len(expected_functions)} function modules present")
                    return True
                else:
                    self.log_test("Functions Info", False, f"Missing functions: {missing_functions}", functions)
                    return False
            else:
                self.log_test("Functions Info", False, f"HTTP {response.status_code}", response.text)
                return False
                
        except Exception as e:
            self.log_test("Functions Info", False, f"Request error: {str(e)}")
            return False

    def run_all_tests(self):
        """Run all backend API tests"""
        print("🚀 Starting Backend API Tests for Voice Tour Guide - Ulyanovsk")
        print(f"Backend URL: {BACKEND_URL}")
        print("=" * 60)
        
        # Test basic connectivity first
        if not self.test_health_check():
            print("❌ Health check failed - aborting remaining tests")
            return self.generate_summary()
        
        # Test attractions endpoints
        attractions = self.test_get_attractions()
        if attractions:
            self.test_get_specific_attraction(attractions)
        
        # Test proximity and geolocation
        self.test_proximity_check()
        
        # Test RAG with Emergent LLM
        self.test_rag_query()
        
        # Test configuration endpoints
        self.test_map_config()
        self.test_speech_config()
        
        # Test Telegram integration
        self.test_telegram_launch()
        
        # Test functions info
        self.test_functions_info()
        
        return self.generate_summary()

    def generate_summary(self):
        """Generate test summary"""
        total_tests = len(self.test_results)
        passed_tests = sum(1 for result in self.test_results if result["success"])
        failed_tests = total_tests - passed_tests
        
        print("=" * 60)
        print("📊 TEST SUMMARY")
        print(f"Total Tests: {total_tests}")
        print(f"Passed: {passed_tests}")
        print(f"Failed: {failed_tests}")
        print(f"Success Rate: {(passed_tests/total_tests*100):.1f}%" if total_tests > 0 else "0%")
        
        if failed_tests > 0:
            print("\n❌ FAILED TESTS:")
            for result in self.test_results:
                if not result["success"]:
                    print(f"  - {result['test']}: {result['details']}")
        
        return {
            "total": total_tests,
            "passed": passed_tests,
            "failed": failed_tests,
            "success_rate": (passed_tests/total_tests*100) if total_tests > 0 else 0,
            "results": self.test_results
        }

if __name__ == "__main__":
    tester = BackendTester()
    summary = tester.run_all_tests()
    
    # Exit with appropriate code
    exit(0 if summary["failed"] == 0 else 1)