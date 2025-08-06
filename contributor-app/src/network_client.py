"""
Network Client - Handles communication with the DecentraAI platform
Manages job assignments, result submissions, and real-time coordination
"""

import logging
import json
import asyncio
import aiohttp
import socketio
import threading
import time
from typing import Dict, Optional, Callable, Any
from dataclasses import dataclass
from enum import Enum

class ConnectionStatus(Enum):
    DISCONNECTED = "disconnected"
    CONNECTING = "connecting"
    CONNECTED = "connected"
    RECONNECTING = "reconnecting"
    ERROR = "error"

@dataclass
class TrainingJob:
    job_id: str
    model_type: str
    dataset_chunk: str
    parameters: Dict[str, Any]
    estimated_duration: int  # minutes
    reward_rate: float      # rupees per TFLOP-hour

@dataclass
class JobResult:
    job_id: str
    model_weights: bytes
    training_metrics: Dict[str, float]
    computation_time: float  # hours
    tflops_used: float

class NetworkClient:
    """Client for communicating with DecentraAI platform"""
    
    def __init__(self, platform_url: str = "http://localhost:3000"):
        self.logger = logging.getLogger(__name__)
        self.platform_url = platform_url
        self.api_url = f"{platform_url}/api"
        
        # Connection state
        self.status = ConnectionStatus.DISCONNECTED
        self.contributor_id: Optional[str] = None
        self.session_token: Optional[str] = None
        
        # Socket.IO client for real-time communication
        self.sio = socketio.AsyncClient(
            reconnection=True,
            reconnection_attempts=10,
            reconnection_delay=1,
            reconnection_delay_max=30
        )
        
        # HTTP session for API calls
        self.http_session: Optional[aiohttp.ClientSession] = None
        
        # Event callbacks
        self.on_job_assigned: Optional[Callable[[TrainingJob], None]] = None
        self.on_job_cancelled: Optional[Callable[[str], None]] = None
        self.on_status_update: Optional[Callable[[ConnectionStatus], None]] = None
        
        # Internal state
        self.current_jobs: Dict[str, TrainingJob] = {}
        self.heartbeat_task: Optional[asyncio.Task] = None
        
        self._setup_socket_handlers()
        
    def _setup_socket_handlers(self):
        """Setup Socket.IO event handlers"""
        
        @self.sio.event
        async def connect():
            self.logger.info("Connected to platform")
            self.status = ConnectionStatus.CONNECTED
            if self.on_status_update:
                self.on_status_update(self.status)
                
            # Authenticate
            await self._authenticate()
            
        @self.sio.event
        async def disconnect():
            self.logger.info("Disconnected from platform")
            self.status = ConnectionStatus.DISCONNECTED
            if self.on_status_update:
                self.on_status_update(self.status)
                
        @self.sio.event
        async def connect_error(data):
            self.logger.error(f"Connection error: {data}")
            self.status = ConnectionStatus.ERROR
            if self.on_status_update:
                self.on_status_update(self.status)
                
        @self.sio.event
        async def job_assigned(data):
            """Handle new job assignment"""
            try:
                job = TrainingJob(
                    job_id=data['job_id'],
                    model_type=data['model_type'],
                    dataset_chunk=data['dataset_chunk'],
                    parameters=data['parameters'],
                    estimated_duration=data['estimated_duration'],
                    reward_rate=data['reward_rate']
                )
                
                self.current_jobs[job.job_id] = job
                self.logger.info(f"Received job assignment: {job.job_id}")
                
                if self.on_job_assigned:
                    self.on_job_assigned(job)
                    
            except Exception as e:
                self.logger.error(f"Error handling job assignment: {e}")
                
        @self.sio.event
        async def job_cancelled(data):
            """Handle job cancellation"""
            job_id = data.get('job_id')
            if job_id in self.current_jobs:
                del self.current_jobs[job_id]
                self.logger.info(f"Job cancelled: {job_id}")
                
                if self.on_job_cancelled:
                    self.on_job_cancelled(job_id)
                    
        @self.sio.event
        async def platform_message(data):
            """Handle general platform messages"""
            self.logger.info(f"Platform message: {data.get('message', '')}")
            
    async def _authenticate(self):
        """Authenticate with the platform"""
        try:
            # Send contributor information
            from .gpu_monitor import GPUMonitor
            gpu_monitor = GPUMonitor()
            
            auth_data = {
                'contributor_id': self.contributor_id,
                'gpu_info': {
                    'total_tflops': gpu_monitor.get_total_tflops() if gpu_monitor.get_total_tflops() > 0 else 2.0,
                    'available_tflops': gpu_monitor.get_available_tflops() if gpu_monitor.get_available_tflops() > 0 else 2.0,
                    'gpu_count': len(gpu_monitor.gpus) if len(gpu_monitor.gpus) > 0 else 1,
                    'gpu_models': [gpu['name'] for gpu in gpu_monitor.gpus] if gpu_monitor.gpus else ['Demo GPU (RTX 3060)']
                },
                'system_info': self._get_system_info()
            }
            
            await self.sio.emit('authenticate', auth_data)
            self.logger.info("Authentication sent")
            
        except Exception as e:
            self.logger.error(f"Authentication failed: {e}")
            
    def _get_system_info(self) -> Dict[str, Any]:
        """Get system information"""
        import platform
        import psutil
        
        return {
            'os': platform.system(),
            'os_version': platform.version(),
            'cpu_count': psutil.cpu_count(),
            'memory_gb': psutil.virtual_memory().total / (1024**3),
            'python_version': platform.python_version()
        }
        
    async def connect(self) -> bool:
        """Connect to the platform"""
        try:
            self.status = ConnectionStatus.CONNECTING
            if self.on_status_update:
                self.on_status_update(self.status)
                
            # Create HTTP session
            self.http_session = aiohttp.ClientSession()
            
            # Register as contributor if not already registered
            if not self.contributor_id:
                await self._register_contributor()
                
            # HTTP-only mode for MVP (skip Socket.IO)
            self.logger.info("Using HTTP-only mode (Socket.IO disabled for MVP)")
            self.status = ConnectionStatus.CONNECTED
            if self.on_status_update:
                self.on_status_update(self.status)
                
            # Start HTTP polling instead of Socket.IO heartbeat
            self.heartbeat_task = asyncio.create_task(self._http_heartbeat_loop())
            
            return True
            
        except Exception as e:
            self.logger.error(f"Connection failed: {e}")
            self.status = ConnectionStatus.ERROR
            if self.on_status_update:
                self.on_status_update(self.status)
            return False
            
    async def disconnect(self):
        """Disconnect from platform"""
        try:
            # Cancel heartbeat
            if self.heartbeat_task:
                self.heartbeat_task.cancel()
                
            # Disconnect socket
            await self.sio.disconnect()
            
            # Close HTTP session
            if self.http_session:
                await self.http_session.close()
                
            self.status = ConnectionStatus.DISCONNECTED
            if self.on_status_update:
                self.on_status_update(self.status)
                
        except Exception as e:
            self.logger.error(f"Disconnect error: {e}")
            
    async def _register_contributor(self):
        """Register as a new contributor"""
        try:
            registration_data = {
                'systemInfo': self._get_system_info(),
                'gpuInfo': self._get_gpu_info()
            }
            
            async with self.http_session.post(
                f"{self.api_url}/contributors/register",
                json=registration_data
            ) as response:
                if response.status in [200, 201]:  # Accept both OK and Created
                    data = await response.json()
                    self.contributor_id = data['contributor_id']
                    self.session_token = data['session_token']
                    self.logger.info(f"Registered as contributor: {self.contributor_id}")
                else:
                    response_text = await response.text()
                    raise Exception(f"Registration failed: {response.status} - {response_text}")
                    
        except Exception as e:
            self.logger.error(f"Registration error: {e}")
            raise
            
    def _get_gpu_info(self) -> Dict:
        """Get GPU information for registration"""
        try:
            from .gpu_monitor import GPUMonitor
            monitor = GPUMonitor()
            total_tflops = monitor.get_total_tflops()
            return {
                'totalTflops': total_tflops if total_tflops > 0 else 2.0,  # Fallback for demo
                'gpuCount': len(monitor.gpus) if len(monitor.gpus) > 0 else 1,
                'gpuModels': [gpu['name'] for gpu in monitor.gpus] if monitor.gpus else ['Demo GPU (RTX 3060)']
            }
        except:
            return {'totalTflops': 2.0, 'gpuCount': 1, 'gpuModels': ['Demo GPU (RTX 3060)']}
            
    async def submit_job_result(self, result: JobResult) -> bool:
        """Submit completed job result"""
        try:
            # Prepare result data
            result_data = {
                'job_id': result.job_id,
                'training_metrics': result.training_metrics,
                'computation_time': result.computation_time,
                'tflops_used': result.tflops_used,
                'contributor_id': self.contributor_id
            }
            
            # Upload model weights separately (large file)
            async with self.http_session.post(
                f"{self.api_url}/jobs/{result.job_id}/results",
                json=result_data
            ) as response:
                if response.status == 200:
                    self.logger.info(f"Result submitted for job: {result.job_id}")
                    
                    # Remove from current jobs
                    if result.job_id in self.current_jobs:
                        del self.current_jobs[result.job_id]
                        
                    return True
                else:
                    self.logger.error(f"Result submission failed: {response.status}")
                    return False
                    
        except Exception as e:
            self.logger.error(f"Error submitting result: {e}")
            return False
            
    async def report_progress(self, job_id: str, progress: float, metrics: Dict[str, float]):
        """Report training progress"""
        try:
            progress_data = {
                'job_id': job_id,
                'progress': progress,
                'metrics': metrics,
                'timestamp': time.time()
            }
            
            await self.sio.emit('training_progress', progress_data)
            
        except Exception as e:
            self.logger.error(f"Error reporting progress: {e}")
            
    async def request_dataset_chunk(self, job_id: str, chunk_id: str) -> Optional[bytes]:
        """Download dataset chunk for training"""
        try:
            async with self.http_session.get(
                f"{self.api_url}/datasets/{job_id}/chunks/{chunk_id}"
            ) as response:
                if response.status == 200:
                    return await response.read()
                else:
                    self.logger.error(f"Dataset download failed: {response.status}")
                    return None
                    
        except Exception as e:
            self.logger.error(f"Error downloading dataset: {e}")
            return None
            
    async def _heartbeat_loop(self):
        """Send periodic heartbeat to maintain connection"""
        while True:
            try:
                await asyncio.sleep(30)  # Every 30 seconds
                
                if self.status == ConnectionStatus.CONNECTED:
                    # Send status update
                    from .gpu_monitor import GPUMonitor
                    monitor = GPUMonitor()
                    
                    heartbeat_data = {
                        'contributor_id': self.contributor_id,
                        'available_tflops': monitor.get_available_tflops(),
                        'active_jobs': list(self.current_jobs.keys()),
                        'timestamp': time.time()
                    }
                    
                    await self.sio.emit('heartbeat', heartbeat_data)
                    
            except asyncio.CancelledError:
                break
            except Exception as e:
                self.logger.error(f"Heartbeat error: {e}")
                
    async def _http_heartbeat_loop(self):
        """HTTP-only heartbeat for MVP mode"""
        while True:
            try:
                await asyncio.sleep(30)  # Every 30 seconds
                
                if self.status == ConnectionStatus.CONNECTED:
                    # Check for available jobs via HTTP
                    async with self.http_session.get(f"{self.api_url}/jobs") as response:
                        if response.status == 200:
                            jobs_data = await response.json()
                            available_jobs = jobs_data.get('jobs', [])
                            
                            # Log available jobs
                            if available_jobs:
                                self.logger.info(f"Found {len(available_jobs)} available jobs")
                            
                    self.logger.debug("HTTP heartbeat completed")
                    
            except asyncio.CancelledError:
                break
            except Exception as e:
                self.logger.error(f"HTTP heartbeat error: {e}")
                await asyncio.sleep(60)  # Wait longer on error
                
    # Synchronous wrapper methods for the main thread
    def connect_sync(self) -> bool:
        """Synchronous version of connect"""
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            return loop.run_until_complete(self.connect())
        finally:
            loop.close()
            
    def disconnect_sync(self):
        """Synchronous version of disconnect"""
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            loop.run_until_complete(self.disconnect())
        finally:
            loop.close()

def main():
    """Test the network client"""
    logging.basicConfig(level=logging.INFO)
    
    client = NetworkClient()
    
    def on_job_assigned(job):
        print(f"Job assigned: {job.job_id} - {job.model_type}")
        
    def on_status_update(status):
        print(f"Status: {status.value}")
        
    client.on_job_assigned = on_job_assigned
    client.on_status_update = on_status_update
    
    # Test connection
    if client.connect_sync():
        print("Connected successfully")
        time.sleep(10)
        client.disconnect_sync()
    else:
        print("Connection failed")

if __name__ == "__main__":
    main()