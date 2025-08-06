"""
GPU Monitor - Detects and monitors GPU performance
Calculates TFLOPs for fair contributor compensation
"""

import logging
import psutil
import time
import threading
from typing import Dict, Optional, List

try:
    import pynvml
    NVIDIA_AVAILABLE = True
except ImportError:
    NVIDIA_AVAILABLE = False
    logging.warning("NVIDIA-ML-PY not available. NVIDIA GPU monitoring disabled.")

try:
    import pyamdgpuinfo
    AMD_AVAILABLE = True
except ImportError:
    AMD_AVAILABLE = False
    logging.warning("AMD GPU monitoring not available.")

class GPUMonitor:
    """Monitor GPU performance and calculate TFLOPs"""
    
    def __init__(self):
        self.logger = logging.getLogger(__name__)
        self.gpus = []
        self.monitoring = False
        self.stats_history = []
        
        # TFLOP rates for common GPUs (theoretical peak)
        self.gpu_tflops = {
            # NVIDIA RTX Series
            'RTX 4090': 83.0,
            'RTX 4080': 55.0,
            'RTX 4070': 35.6,
            'RTX 4060': 24.2,
            'RTX 3090': 35.6,
            'RTX 3080': 29.8,
            'RTX 3070': 20.3,
            'RTX 3060': 12.7,
            'RTX 2080 Ti': 13.4,
            'RTX 2070': 7.5,
            'GTX 1080 Ti': 11.3,
            'GTX 1070': 6.5,
            'GTX 1060': 4.4,
            
            # AMD RX Series
            'RX 7900 XTX': 61.4,
            'RX 7800 XT': 37.3,
            'RX 6900 XT': 23.0,
            'RX 6800 XT': 20.7,
            'RX 6700 XT': 13.2,
            'RX 5700 XT': 9.8,
        }
        
        self.initialize_gpus()
        
    def initialize_gpus(self):
        """Initialize GPU monitoring"""
        self.gpus = []
        
        # Initialize NVIDIA GPUs
        if NVIDIA_AVAILABLE:
            try:
                pynvml.nvmlInit()
                device_count = pynvml.nvmlDeviceGetCount()
                
                for i in range(device_count):
                    handle = pynvml.nvmlDeviceGetHandleByIndex(i)
                    name = pynvml.nvmlDeviceGetName(handle)
                    
                    # Handle both string and bytes return types
                    if isinstance(name, bytes):
                        name = name.decode('utf-8')
                    elif not isinstance(name, str):
                        name = str(name)
                    
                    gpu_info = {
                        'id': f'nvidia_{i}',
                        'name': name,
                        'vendor': 'NVIDIA',
                        'handle': handle,
                        'tflops': self.estimate_tflops(name)
                    }
                    self.gpus.append(gpu_info)
                    self.logger.info(f"Detected NVIDIA GPU: {name} ({gpu_info['tflops']} TFLOPs)")
                    
            except Exception as e:
                self.logger.error(f"Error initializing NVIDIA GPUs: {e}")
        
        # Initialize AMD GPUs
        if AMD_AVAILABLE:
            try:
                # AMD GPU detection would go here
                # Note: pyamdgpuinfo is just an example, actual implementation may vary
                pass
            except Exception as e:
                self.logger.error(f"Error initializing AMD GPUs: {e}")
                
        if not self.gpus:
            self.logger.warning("No compatible GPUs detected")
            
    def estimate_tflops(self, gpu_name: str) -> float:
        """Estimate TFLOP rating based on GPU name"""
        gpu_name_clean = gpu_name.upper()
        
        # Try exact matches first
        for known_gpu, tflops in self.gpu_tflops.items():
            if known_gpu.upper() in gpu_name_clean:
                return tflops
                
        # Fallback estimation based on GPU series
        if 'RTX 40' in gpu_name_clean:
            return 30.0  # Conservative estimate for RTX 40 series
        elif 'RTX 30' in gpu_name_clean:
            return 20.0  # Conservative estimate for RTX 30 series
        elif 'RTX 20' in gpu_name_clean:
            return 10.0  # Conservative estimate for RTX 20 series
        elif 'GTX 16' in gpu_name_clean:
            return 5.0   # Conservative estimate for GTX 16 series
        elif 'GTX 10' in gpu_name_clean:
            return 6.0   # Conservative estimate for GTX 10 series
        elif 'RX 7' in gpu_name_clean:
            return 25.0  # Conservative estimate for RX 7000 series
        elif 'RX 6' in gpu_name_clean:
            return 15.0  # Conservative estimate for RX 6000 series
        else:
            return 2.0   # Very conservative fallback
            
    def get_gpu_info(self) -> Optional[Dict]:
        """Get current GPU information"""
        if not self.gpus:
            return None
            
        # For now, return info for the first GPU
        gpu = self.gpus[0]
        
        try:
            if gpu['vendor'] == 'NVIDIA' and NVIDIA_AVAILABLE:
                handle = gpu['handle']
                
                # Get memory info
                memory_info = pynvml.nvmlDeviceGetMemoryInfo(handle)
                memory_total = memory_info.total / (1024**3)  # Convert to GB
                memory_used = memory_info.used / (1024**3)
                
                # Get temperature
                try:
                    temperature = pynvml.nvmlDeviceGetTemperature(handle, pynvml.NVML_TEMPERATURE_GPU)
                except:
                    temperature = 0
                    
                # Get utilization
                try:
                    utilization = pynvml.nvmlDeviceGetUtilizationRates(handle)
                    gpu_utilization = utilization.gpu
                except:
                    gpu_utilization = 0
                
                return {
                    'name': gpu['name'],
                    'memory_total': memory_total,
                    'memory_used': memory_used,
                    'temperature': temperature,
                    'utilization': gpu_utilization,
                    'tflops': gpu['tflops']
                }
                
        except Exception as e:
            self.logger.error(f"Error getting GPU info: {e}")
            
        return {
            'name': gpu['name'],
            'memory_total': 0,
            'memory_used': 0,
            'temperature': 0,
            'utilization': 0,
            'tflops': gpu['tflops']
        }
        
    def get_total_tflops(self) -> float:
        """Get total TFLOP capacity of all GPUs"""
        return sum(gpu['tflops'] for gpu in self.gpus)
        
    def get_available_tflops(self) -> float:
        """Get currently available TFLOPs based on utilization"""
        total_available = 0
        
        for gpu in self.gpus:
            gpu_info = self.get_gpu_info()
            if gpu_info:
                utilization = gpu_info.get('utilization', 0) / 100
                available = gpu['tflops'] * (1 - utilization)
                total_available += available
                
        return total_available
        
    def calculate_earnings_rate(self, rate_per_tflop_hour: float = 8.0) -> float:
        """Calculate potential earnings per hour in rupees"""
        available_tflops = self.get_available_tflops()
        return available_tflops * rate_per_tflop_hour
        
    def start_monitoring(self):
        """Start continuous GPU monitoring"""
        if self.monitoring:
            return
            
        self.monitoring = True
        monitor_thread = threading.Thread(target=self._monitor_loop, daemon=True)
        monitor_thread.start()
        self.logger.info("Started GPU monitoring")
        
    def stop_monitoring(self):
        """Stop GPU monitoring"""
        self.monitoring = False
        self.logger.info("Stopped GPU monitoring")
        
    def _monitor_loop(self):
        """Background monitoring loop"""
        while self.monitoring:
            try:
                # Collect GPU stats
                stats = {
                    'timestamp': time.time(),
                    'gpus': []
                }
                
                for gpu in self.gpus:
                    gpu_info = self.get_gpu_info()
                    if gpu_info:
                        stats['gpus'].append({
                            'id': gpu['id'],
                            'name': gpu['name'],
                            'utilization': gpu_info.get('utilization', 0),
                            'temperature': gpu_info.get('temperature', 0),
                            'memory_used': gpu_info.get('memory_used', 0),
                            'available_tflops': gpu['tflops'] * (1 - gpu_info.get('utilization', 0) / 100)
                        })
                
                # Store stats (keep last 1000 entries)
                self.stats_history.append(stats)
                if len(self.stats_history) > 1000:
                    self.stats_history.pop(0)
                    
            except Exception as e:
                self.logger.error(f"Error in monitoring loop: {e}")
                
            time.sleep(10)  # Monitor every 10 seconds
            
    def get_performance_report(self) -> Dict:
        """Generate performance report"""
        if not self.stats_history:
            return {}
            
        recent_stats = self.stats_history[-60:]  # Last 10 minutes
        
        total_tflops = 0
        avg_utilization = 0
        avg_temperature = 0
        
        if recent_stats:
            for stat in recent_stats:
                for gpu_stat in stat['gpus']:
                    total_tflops += gpu_stat['available_tflops']
                    avg_utilization += gpu_stat['utilization']
                    avg_temperature += gpu_stat['temperature']
                    
            count = len(recent_stats) * len(self.gpus)
            if count > 0:
                avg_utilization /= count
                avg_temperature /= count
                total_tflops /= len(recent_stats)
                
        return {
            'average_available_tflops': total_tflops,
            'average_utilization': avg_utilization,
            'average_temperature': avg_temperature,
            'total_gpu_count': len(self.gpus),
            'monitoring_duration': len(self.stats_history) * 10 / 60  # minutes
        }

def main():
    """Test the GPU monitor"""
    logging.basicConfig(level=logging.INFO)
    
    monitor = GPUMonitor()
    
    print("=== GPU Monitor Test ===")
    print(f"Detected {len(monitor.gpus)} GPU(s)")
    
    for gpu in monitor.gpus:
        print(f"- {gpu['name']}: {gpu['tflops']} TFLOPs")
        
    print(f"\nTotal TFLOPs: {monitor.get_total_tflops()}")
    print(f"Available TFLOPs: {monitor.get_available_tflops():.1f}")
    print(f"Potential earnings: ₹{monitor.calculate_earnings_rate():.2f}/hour")
    
    # Test monitoring
    monitor.start_monitoring()
    time.sleep(5)
    monitor.stop_monitoring()
    
    report = monitor.get_performance_report()
    print(f"\nPerformance Report: {report}")

if __name__ == "__main__":
    main()