#!/usr/bin/env python3
"""
Quick GPU detection test
"""

from src.gpu_monitor import GPUMonitor

def test_gpu():
    print("🔍 Testing GPU detection...")
    
    monitor = GPUMonitor()
    
    print(f"GPUs detected: {len(monitor.gpus)}")
    
    if monitor.gpus:
        for gpu in monitor.gpus:
            print(f"- {gpu['name']}: {gpu['tflops']} TFLOPs")
            
        print(f"\nTotal TFLOPs available: {monitor.get_total_tflops()}")
        print(f"Potential earnings: ₹{monitor.calculate_earnings_rate():.2f}/hour")
    else:
        print("No GPUs detected")
        print("Possible reasons:")
        print("- No NVIDIA GPU installed")
        print("- GPU drivers not installed")
        print("- GPU drivers need update")

if __name__ == "__main__":
    test_gpu()