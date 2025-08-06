#!/usr/bin/env python3
"""
Demo Data Generator for DecentraAI Contributor App
Generates sample earnings data for demonstration purposes
"""

import time
import random
from src.earnings_tracker import EarningsTracker

def generate_demo_earnings():
    """Generate sample earnings data for demonstration"""
    
    tracker = EarningsTracker()
    
    # Sample job data
    demo_jobs = [
        {
            'model_type': 'image_classifier',
            'tflops_range': (1.5, 3.0),
            'duration_range': (30, 120),  # minutes
            'rate': 8.0
        },
        {
            'model_type': 'linear_regression', 
            'tflops_range': (0.8, 2.0),
            'duration_range': (15, 60),
            'rate': 8.0
        },
        {
            'model_type': 'neural_network',
            'tflops_range': (2.0, 4.5),
            'duration_range': (45, 180),
            'rate': 8.0
        }
    ]
    
    print("🎭 Generating demo earnings data...")
    
    # Generate 15 sample jobs over the past week
    current_time = time.time()
    week_seconds = 7 * 24 * 3600
    
    total_earnings = 0
    
    for i in range(15):
        job = random.choice(demo_jobs)
        
        # Random time in the past week
        job_start = current_time - random.uniform(0, week_seconds)
        
        # Random duration
        duration_minutes = random.uniform(*job['duration_range'])
        job_end = job_start + (duration_minutes * 60)
        
        # Random TFLOPs used
        tflops_used = random.uniform(*job['tflops_range'])
        
        # Calculate earnings
        duration_hours = duration_minutes / 60
        earnings = tflops_used * job['rate'] * duration_hours
        
        # Record the earning
        job_id = f"demo_job_{i+1:02d}"
        recorded_earnings = tracker.record_job_earnings(
            job_id=job_id,
            start_time=job_start,
            end_time=job_end,
            tflops_used=tflops_used,
            rate_per_tflop_hour=job['rate'],
            model_type=job['model_type']
        )
        
        total_earnings += recorded_earnings
        
        # Randomly mark some as confirmed/paid
        if random.random() < 0.7:  # 70% confirmed
            status = 'confirmed' if random.random() < 0.3 else 'paid'
            transaction_id = f"txn_{random.randint(1000, 9999)}" if status == 'paid' else None
            tracker.update_earning_status(job_id, status, transaction_id)
    
    print(f"✅ Generated 15 demo jobs with total earnings: ₹{total_earnings:.2f}")
    
    # Show summary
    stats = tracker.get_summary_stats()
    print(f"\n📊 Demo Stats:")
    print(f"   Total Earnings: ₹{stats.get('total_earnings', 0):.2f}")
    print(f"   Total Jobs: {stats.get('total_jobs', 0)}")
    print(f"   Total TFLOPs: {stats.get('total_tflops', 0):.1f}")
    print(f"   Avg Rate: ₹{stats.get('average_rate', 0):.2f}/TFLOP-hour")
    
    return True

def clear_demo_data():
    """Clear all demo data"""
    try:
        import os
        if os.path.exists("earnings.db"):
            os.remove("earnings.db")
            print("🗑️ Cleared demo data")
            return True
    except Exception as e:
        print(f"❌ Error clearing data: {e}")
        return False

def main():
    """Demo data management"""
    print("🎭 DecentraAI Demo Data Generator")
    print("=" * 40)
    
    choice = input("\n1. Generate demo data\n2. Clear demo data\n3. View current stats\nChoose (1-3): ").strip()
    
    if choice == "1":
        generate_demo_earnings()
    elif choice == "2":
        clear_demo_data()
    elif choice == "3":
        tracker = EarningsTracker()
        stats = tracker.get_summary_stats()
        print(f"\n📊 Current Stats:")
        print(f"   Total Earnings: ₹{stats.get('total_earnings', 0):.2f}")
        print(f"   Total Jobs: {stats.get('total_jobs', 0)}")
        print(f"   Pending Earnings: ₹{tracker.get_pending_earnings():.2f}")
    else:
        print("Invalid choice")

if __name__ == "__main__":
    main()