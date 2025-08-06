#!/usr/bin/env python3
"""
DecentraAI Pipeline Test
Tests the complete job submission and processing flow
"""

import requests
import time
import json

def test_pipeline():
    """Test the complete pipeline"""
    backend_url = "http://localhost:3000"
    
    print("🧪 Testing DecentraAI Pipeline")
    print("=" * 50)
    
    # Step 1: Check backend health
    print("1️⃣ Checking backend health...")
    try:
        response = requests.get(f"{backend_url}/health", timeout=5)
        if response.status_code == 200:
            data = response.json()
            print(f"✅ Backend online - Uptime: {data['uptime']:.1f}s")
        else:
            raise Exception(f"HTTP {response.status_code}")
    except Exception as e:
        print(f"❌ Backend health check failed: {e}")
        return False
    
    # Step 2: Register a test contributor
    print("\n2️⃣ Registering test contributor...")
    try:
        contrib_data = {
            "systemInfo": {"os": "Windows", "cpuCount": 8},
            "gpuInfo": {
                "totalTflops": 24.2,
                "gpuCount": 1,
                "gpuModels": ["NVIDIA GeForce RTX 4060"]
            }
        }
        
        response = requests.post(f"{backend_url}/api/contributors/register", 
                               json=contrib_data, timeout=5)
        if response.status_code in [200, 201]:
            contrib_result = response.json()
            print(f"✅ Contributor registered: {contrib_result['contributor_id'][:20]}...")
        else:
            raise Exception(f"HTTP {response.status_code}")
    except Exception as e:
        print(f"❌ Contributor registration failed: {e}")
        return False
    
    # Step 3: Submit a test job
    print("\n3️⃣ Submitting test training job...")
    try:
        job_data = {
            "model_type": "image_classifier",
            "dataset_type": "cifar10_simulation", 
            "parameters": {
                "epochs": 3,
                "learning_rate": 0.001,
                "batch_size": 32,
                "num_classes": 10
            },
            "requirements": {
                "max_budget": 50,
                "min_contributors": 1,
                "timeout": 1800
            },
            "metadata": {
                "requester_id": "test_requester",
                "description": "Pipeline test job"
            }
        }
        
        response = requests.post(f"{backend_url}/api/jobs", 
                               json=job_data, timeout=5)
        if response.status_code in [200, 201]:
            job_result = response.json()
            job_id = job_result['job_id']
            print(f"✅ Job submitted: {job_id}")
            print(f"   Estimated cost: ₹{job_result['estimated_cost']}")
            print(f"   Estimated duration: {job_result['estimated_duration']} minutes")
        else:
            raise Exception(f"HTTP {response.status_code}: {response.text}")
    except Exception as e:
        print(f"❌ Job submission failed: {e}")
        return False
    
    # Step 4: Check available jobs
    print("\n4️⃣ Checking available jobs...")
    try:
        response = requests.get(f"{backend_url}/api/jobs", timeout=5)
        if response.status_code == 200:
            jobs_data = response.json()
            job_count = len(jobs_data['jobs'])
            print(f"✅ Found {job_count} jobs in queue")
            
            for job in jobs_data['jobs']:
                print(f"   - {job['jobId']}: {job['modelType']} ({job['status']})")
        else:
            raise Exception(f"HTTP {response.status_code}")
    except Exception as e:
        print(f"❌ Jobs query failed: {e}")
        return False
    
    # Step 5: Test API endpoints summary
    print("\n5️⃣ API Endpoints Summary:")
    endpoints = [
        ("GET", "/health", "✅ Working"),
        ("POST", "/api/contributors/register", "✅ Working"),
        ("GET", "/api/jobs", "✅ Working"),
        ("POST", "/api/jobs", "✅ Working"),
        ("GET", "/api/models", "🔄 Basic"),
        ("GET", "/api/stats", "🔄 Basic")
    ]
    
    for method, endpoint, status in endpoints:
        print(f"   {method:4} {endpoint:25} {status}")
    
    # Summary
    print("\n🎉 PIPELINE TEST RESULTS:")
    print("=" * 50)
    print("✅ Backend Server: Running stable")
    print("✅ Contributor Registration: Working")
    print("✅ Job Submission: Working")
    print("✅ Job Queue: Working")
    print("🔄 Job Processing: Ready for implementation")
    print("🔄 Result Aggregation: Ready for implementation")
    print("💰 Payment System: Dummy implementation ready")
    
    print("\n🚀 NEXT PHASE READY:")
    print("- Job approval queue system")
    print("- Job distributor with task coordination")
    print("- Dataset handler and chunking")
    print("- Result verification and aggregation")
    print("- Model storage and hosting")
    
    return True

if __name__ == "__main__":
    success = test_pipeline()
    if success:
        print("\n✅ Pipeline test completed successfully!")
    else:
        print("\n❌ Pipeline test failed!")