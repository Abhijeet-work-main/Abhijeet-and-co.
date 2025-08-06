#!/usr/bin/env python3
"""
Test script for DecentraAI contributor app connection
"""

import requests
import json

def test_backend_connection():
    """Test if backend is running and responding"""
    try:
        print("🔍 Testing backend connection...")
        
        # Test health endpoint
        response = requests.get("http://localhost:3000/health", timeout=5)
        if response.status_code == 200:
            print("✅ Backend health check: PASSED")
            health_data = response.json()
            print(f"   Server uptime: {health_data.get('uptime', 0):.1f} seconds")
        else:
            print(f"❌ Backend health check failed: {response.status_code}")
            return False
            
        # Test registration endpoint
        test_registration = {
            "systemInfo": {"os": "Windows", "cpuCount": 8},
            "gpuInfo": {"totalTflops": 2.0, "gpuCount": 1, "gpuModels": ["Test GPU"]}
        }
        
        response = requests.post(
            "http://localhost:3000/api/contributors/register", 
            json=test_registration,
            timeout=5
        )
        
        if response.status_code == 201:
            print("✅ Registration endpoint: PASSED")
            reg_data = response.json()
            print(f"   Test contributor ID: {reg_data.get('contributor_id', '')[:20]}...")
        else:
            print(f"❌ Registration endpoint failed: {response.status_code}")
            print(f"   Response: {response.text}")
            return False
            
        # Test jobs endpoint
        response = requests.get("http://localhost:3000/api/jobs", timeout=5)
        if response.status_code == 200:
            print("✅ Jobs endpoint: PASSED")
            jobs_data = response.json()
            print(f"   Available jobs: {len(jobs_data.get('jobs', []))}")
        else:
            print(f"❌ Jobs endpoint failed: {response.status_code}")
            
        return True
        
    except requests.exceptions.ConnectionError:
        print("❌ Cannot connect to backend - is it running?")
        print("   Start with: node minimal-server.js")
        return False
    except Exception as e:
        print(f"❌ Connection test failed: {e}")
        return False

def test_gpu_detection():
    """Test GPU detection"""
    try:
        print("\n🖥️ Testing GPU detection...")
        from src.gpu_monitor import GPUMonitor
        
        monitor = GPUMonitor()
        print(f"   GPUs detected: {len(monitor.gpus)}")
        print(f"   Total TFLOPs: {monitor.get_total_tflops()}")
        
        if len(monitor.gpus) > 0:
            for gpu in monitor.gpus:
                print(f"   - {gpu['name']}: {gpu['tflops']} TFLOPs")
        else:
            print("   No GPUs detected - will use demo mode")
            
        return True
        
    except Exception as e:
        print(f"❌ GPU detection failed: {e}")
        return False

def test_earnings_tracker():
    """Test earnings tracker"""
    try:
        print("\n💰 Testing earnings tracker...")
        from src.earnings_tracker import EarningsTracker
        
        tracker = EarningsTracker()
        stats = tracker.get_summary_stats()
        
        print(f"   Total earnings: ₹{stats.get('total_earnings', 0):.2f}")
        print(f"   Total jobs: {stats.get('total_jobs', 0)}")
        print(f"   Total TFLOPs: {stats.get('total_tflops', 0):.1f}")
        
        return True
        
    except Exception as e:
        print(f"❌ Earnings tracker failed: {e}")
        return False

def main():
    """Run all tests"""
    print("🧪 DecentraAI Connection Test")
    print("=" * 40)
    
    tests_passed = 0
    total_tests = 3
    
    if test_backend_connection():
        tests_passed += 1
        
    if test_gpu_detection():
        tests_passed += 1
        
    if test_earnings_tracker():
        tests_passed += 1
        
    print("\n" + "=" * 40)
    print(f"📊 Test Results: {tests_passed}/{total_tests} passed")
    
    if tests_passed == total_tests:
        print("✅ All systems ready! You can now run: py main.py")
    else:
        print("⚠️  Some tests failed - check the issues above")
        
    print("\n🚀 To start the full app:")
    print("   1. Ensure backend is running: node minimal-server.js")
    print("   2. Start contributor app: py main.py")
    print("   3. Click 'Start Contributing' in the GUI")

if __name__ == "__main__":
    main()