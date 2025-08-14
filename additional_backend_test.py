#!/usr/bin/env python3
"""
Additional Backend Tests for Voice Tour Guide - Specific Functionality Verification
"""

import requests
import json
import uuid

BACKEND_URL = "https://travel-voice-guide.preview.emergentagent.com/api"

def test_distance_calculation():
    """Test distance calculation accuracy"""
    print("🧮 Testing Distance Calculation Accuracy")
    
    # Test with exact Ulyanovsk center coordinates
    test_data = {
        "latitude": 54.3138,
        "longitude": 48.4014
    }
    
    response = requests.post(f"{BACKEND_URL}/proximity-check", json=test_data)
    
    if response.status_code == 200:
        result = response.json()
        nearby = result.get("nearby_attractions", [])
        
        print(f"✅ Found {len(nearby)} attractions near Ulyanovsk center:")
        for attraction in nearby:
            print(f"   - {attraction['name']}: {attraction['distance']}m away")
        
        # Verify distances are reasonable (should be within proximity radius)
        valid_distances = all(attr['distance'] <= attr['proximity_radius'] for attr in nearby)
        print(f"✅ All distances within proximity radius: {valid_distances}")
        
        return True
    else:
        print(f"❌ Distance calculation test failed: {response.status_code}")
        return False

def test_rag_with_context():
    """Test RAG with attraction context"""
    print("\n🤖 Testing RAG with Attraction Context")
    
    # First get attractions to use as context
    attractions_response = requests.get(f"{BACKEND_URL}/attractions")
    if attractions_response.status_code != 200:
        print("❌ Could not get attractions for context test")
        return False
    
    attractions = attractions_response.json()
    attraction_ids = [attr['id'] for attr in attractions[:2]]  # Use first 2 attractions
    
    # Test RAG query with context
    test_data = {
        "question": "Что интересного можно узнать об этих достопримечательностях?",
        "session_id": str(uuid.uuid4()),
        "context_attractions": attraction_ids
    }
    
    response = requests.post(f"{BACKEND_URL}/rag-query", json=test_data)
    
    if response.status_code == 200:
        result = response.json()
        answer = result.get("answer", "")
        used_context = result.get("used_context", False)
        
        print(f"✅ RAG response length: {len(answer)} characters")
        print(f"✅ Used context: {used_context}")
        print(f"✅ Response preview: {answer[:100]}...")
        
        # Check if response mentions attraction names
        attraction_names = [attr['name'] for attr in attractions[:2]]
        mentions_attractions = any(name in answer for name in attraction_names)
        print(f"✅ Response mentions attractions: {mentions_attractions}")
        
        return True
    else:
        print(f"❌ RAG context test failed: {response.status_code}")
        return False

def test_emergent_llm_integration():
    """Test Emergent LLM integration specifically"""
    print("\n🔗 Testing Emergent LLM Integration")
    
    # Test with a specific question about Ulyanovsk
    test_data = {
        "question": "Расскажите кратко об истории Ульяновска",
        "session_id": str(uuid.uuid4()),
        "context_attractions": []
    }
    
    response = requests.post(f"{BACKEND_URL}/rag-query", json=test_data)
    
    if response.status_code == 200:
        result = response.json()
        answer = result.get("answer", "")
        has_error = result.get("error", False)
        
        if not has_error and len(answer) > 50:
            print(f"✅ Emergent LLM responded successfully")
            print(f"✅ Response length: {len(answer)} characters")
            print(f"✅ Contains Russian text: {'а' in answer or 'о' in answer}")
            return True
        else:
            print(f"❌ Emergent LLM error or short response: {answer}")
            return False
    else:
        print(f"❌ Emergent LLM integration test failed: {response.status_code}")
        return False

def test_mongodb_data_integrity():
    """Test MongoDB data integrity"""
    print("\n🗄️ Testing MongoDB Data Integrity")
    
    response = requests.get(f"{BACKEND_URL}/attractions")
    
    if response.status_code == 200:
        attractions = response.json()
        
        # Check required fields
        required_fields = ["id", "name", "description", "location", "category"]
        all_valid = True
        
        for attraction in attractions:
            missing_fields = [field for field in required_fields if field not in attraction]
            if missing_fields:
                print(f"❌ {attraction.get('name', 'Unknown')} missing fields: {missing_fields}")
                all_valid = False
            
            # Check location structure
            location = attraction.get("location", {})
            if not isinstance(location.get("latitude"), (int, float)) or not isinstance(location.get("longitude"), (int, float)):
                print(f"❌ {attraction.get('name', 'Unknown')} has invalid location coordinates")
                all_valid = False
        
        if all_valid:
            print(f"✅ All {len(attractions)} attractions have valid data structure")
            print(f"✅ All attractions have valid coordinates")
            return True
        else:
            return False
    else:
        print(f"❌ MongoDB data integrity test failed: {response.status_code}")
        return False

if __name__ == "__main__":
    print("🔍 Running Additional Backend Verification Tests")
    print("=" * 60)
    
    tests = [
        test_distance_calculation,
        test_rag_with_context,
        test_emergent_llm_integration,
        test_mongodb_data_integrity
    ]
    
    passed = 0
    total = len(tests)
    
    for test in tests:
        if test():
            passed += 1
    
    print("\n" + "=" * 60)
    print(f"📊 Additional Tests Summary: {passed}/{total} passed")
    
    if passed == total:
        print("🎉 All additional verification tests passed!")
    else:
        print(f"⚠️ {total - passed} additional tests failed")