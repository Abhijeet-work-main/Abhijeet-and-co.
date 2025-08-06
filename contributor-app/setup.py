#!/usr/bin/env python3
"""
Setup script for DecentraAI Contributor App
"""

import sys
import subprocess
import os
from pathlib import Path

def check_python_version():
    """Check if Python version is compatible"""
    if sys.version_info < (3, 8):
        print("❌ Python 3.8 or higher is required")
        print(f"Current version: {sys.version}")
        return False
    print(f"✅ Python version: {sys.version}")
    return True

def install_dependencies():
    """Install required dependencies"""
    print("\n📦 Installing dependencies...")
    
    try:
        # Install PyTorch first (CPU version for compatibility)
        print("Installing PyTorch...")
        subprocess.run([
            sys.executable, "-m", "pip", "install", 
            "torch", "torchvision", "--index-url", "https://download.pytorch.org/whl/cpu"
        ], check=True)
        
        # Install other requirements
        print("Installing other dependencies...")
        subprocess.run([
            sys.executable, "-m", "pip", "install", "-r", "requirements.txt"
        ], check=True)
        
        print("✅ Dependencies installed successfully")
        return True
        
    except subprocess.CalledProcessError as e:
        print(f"❌ Failed to install dependencies: {e}")
        return False

def create_directories():
    """Create necessary directories"""
    print("\n📁 Creating directories...")
    
    dirs = ["logs", "data", "models", "temp"]
    for dir_name in dirs:
        Path(dir_name).mkdir(exist_ok=True)
        print(f"✅ Created {dir_name}/")
    
    return True

def test_gpu_detection():
    """Test GPU detection"""
    print("\n🔍 Testing GPU detection...")
    
    try:
        from src.gpu_monitor import GPUMonitor
        monitor = GPUMonitor()
        
        if monitor.gpus:
            print(f"✅ Detected {len(monitor.gpus)} GPU(s):")
            for gpu in monitor.gpus:
                print(f"  - {gpu['name']}: {gpu['tflops']} TFLOPs")
        else:
            print("⚠️  No GPUs detected - CPU training will be used")
        
        return True
        
    except Exception as e:
        print(f"❌ GPU detection failed: {e}")
        return False

def test_training_worker():
    """Test training worker"""
    print("\n🧠 Testing training worker...")
    
    try:
        from src.training_worker import TrainingWorker
        worker = TrainingWorker()
        
        print(f"✅ Training worker initialized with device: {worker.device}")
        return True
        
    except Exception as e:
        print(f"❌ Training worker test failed: {e}")
        return False

def test_earnings_tracker():
    """Test earnings tracker"""
    print("\n💰 Testing earnings tracker...")
    
    try:
        from src.earnings_tracker import EarningsTracker
        tracker = EarningsTracker("test_earnings.db")
        
        # Test recording earnings
        earnings = tracker.record_job_earnings(
            job_id="test_job",
            start_time=1000000,
            end_time=1003600,  # 1 hour later
            tflops_used=2.0,
            rate_per_tflop_hour=8.0,
            model_type="test"
        )
        
        print(f"✅ Earnings tracker working - recorded ₹{earnings:.2f}")
        
        # Cleanup
        if os.path.exists("test_earnings.db"):
            os.remove("test_earnings.db")
            
        return True
        
    except Exception as e:
        print(f"❌ Earnings tracker test failed: {e}")
        return False

def create_run_script():
    """Create a simple run script"""
    print("\n📝 Creating run script...")
    
    run_script = '''#!/usr/bin/env python3
"""
Run script for DecentraAI Contributor App
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from main import main

if __name__ == "__main__":
    main()
'''
    
    with open("run.py", "w") as f:
        f.write(run_script)
    
    print("✅ Created run.py")
    return True

def main():
    """Main setup function"""
    print("🚀 DecentraAI Contributor App Setup")
    print("=" * 40)
    
    # Check prerequisites
    if not check_python_version():
        sys.exit(1)
    
    # Install dependencies
    if not install_dependencies():
        print("❌ Setup failed during dependency installation")
        sys.exit(1)
    
    # Create directories
    if not create_directories():
        print("❌ Setup failed during directory creation")
        sys.exit(1)
    
    # Run tests
    print("\n🧪 Running component tests...")
    tests = [
        test_gpu_detection,
        test_training_worker,
        test_earnings_tracker
    ]
    
    for test in tests:
        if not test():
            print("⚠️  Some tests failed, but setup can continue")
            break
    
    # Create run script
    create_run_script()
    
    print("\n" + "=" * 40)
    print("✅ Setup completed successfully!")
    print("\nNext steps:")
    print("1. Run the app: python run.py")
    print("2. Or run main: python main.py")
    print("3. Check logs in logs/ directory")
    print("\nFor GPU support:")
    print("- NVIDIA: pip install nvidia-ml-py")
    print("- AMD: pip install pyamdgpuinfo (if available)")

if __name__ == "__main__":
    main()