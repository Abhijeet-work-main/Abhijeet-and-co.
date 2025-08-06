"""
Background Service - Coordinates the contributor app components
Manages job lifecycle, GPU monitoring, and network communication
"""

import logging
import asyncio
import threading
import time
import signal
import sys
from typing import Optional, Dict, Any
from enum import Enum

from .gpu_monitor import GPUMonitor
from .network_client import NetworkClient, TrainingJob, JobResult, ConnectionStatus
from .training_worker import TrainingWorker, TrainingConfig, TrainingResult
from .earnings_tracker import EarningsTracker

class ServiceStatus(Enum):
    STOPPED = "stopped"
    STARTING = "starting"
    RUNNING = "running"
    STOPPING = "stopping"
    ERROR = "error"

class BackgroundService:
    """Background service that coordinates all contributor components"""
    
    def __init__(self):
        self.logger = logging.getLogger(__name__)
        
        # Initialize components
        self.gpu_monitor = GPUMonitor()
        self.network_client = NetworkClient()
        self.training_worker = TrainingWorker()
        self.earnings_tracker = EarningsTracker()
        
        # Service state
        self.status = ServiceStatus.STOPPED
        self.service_thread: Optional[threading.Thread] = None
        self.event_loop: Optional[asyncio.AbstractEventLoop] = None
        self.shutdown_event = threading.Event()
        
        # Job management
        self.active_jobs: Dict[str, TrainingJob] = {}
        self.job_start_times: Dict[str, float] = {}
        
        # Statistics
        self.stats = {
            'jobs_completed': 0,
            'jobs_failed': 0,
            'total_earnings': 0.0,
            'total_tflops': 0.0,
            'uptime_start': None
        }
        
        # Setup callbacks
        self._setup_callbacks()
        
        self.logger.info("Background service initialized")
        
    def _setup_callbacks(self):
        """Setup callbacks between components"""
        
        # Network client callbacks
        self.network_client.on_job_assigned = self._handle_job_assigned
        self.network_client.on_job_cancelled = self._handle_job_cancelled
        self.network_client.on_status_update = self._handle_connection_status
        
        # Training worker callbacks
        self.training_worker.progress_callback = self._handle_training_progress
        
    def start(self) -> bool:
        """Start the background service"""
        if self.status != ServiceStatus.STOPPED:
            self.logger.warning("Service is already running or starting")
            return False
            
        try:
            self.status = ServiceStatus.STARTING
            self.shutdown_event.clear()
            
            # Start service thread
            self.service_thread = threading.Thread(
                target=self._service_main_loop,
                daemon=True,
                name="BackgroundService"
            )
            self.service_thread.start()
            
            # Wait for startup
            time.sleep(2)
            
            if self.status == ServiceStatus.RUNNING:
                self.stats['uptime_start'] = time.time()
                self.logger.info("Background service started successfully")
                return True
            else:
                self.logger.error("Failed to start background service")
                return False
                
        except Exception as e:
            self.logger.error(f"Error starting service: {e}")
            self.status = ServiceStatus.ERROR
            return False
            
    def stop(self) -> bool:
        """Stop the background service"""
        if self.status == ServiceStatus.STOPPED:
            return True
            
        try:
            self.logger.info("Stopping background service...")
            self.status = ServiceStatus.STOPPING
            
            # Signal shutdown
            self.shutdown_event.set()
            
            # Stop training if active
            if self.training_worker.is_training:
                self.training_worker.stop_training()
                
            # Wait for service thread to finish
            if self.service_thread and self.service_thread.is_alive():
                self.service_thread.join(timeout=30)
                
            self.status = ServiceStatus.STOPPED
            self.logger.info("Background service stopped")
            return True
            
        except Exception as e:
            self.logger.error(f"Error stopping service: {e}")
            return False
            
    def _service_main_loop(self):
        """Main service loop running in background thread"""
        try:
            # Create new event loop for this thread
            self.event_loop = asyncio.new_event_loop()
            asyncio.set_event_loop(self.event_loop)
            
            # Start GPU monitoring
            self.gpu_monitor.start_monitoring()
            
            # Connect to network
            self.event_loop.run_until_complete(self._connect_to_network())
            
            if self.network_client.status == ConnectionStatus.CONNECTED:
                self.status = ServiceStatus.RUNNING
                self.logger.info("Service is now running")
                
                # Main service loop
                self.event_loop.run_until_complete(self._main_service_loop())
            else:
                self.status = ServiceStatus.ERROR
                self.logger.error("Failed to connect to network")
                
        except Exception as e:
            self.logger.error(f"Service loop error: {e}")
            self.status = ServiceStatus.ERROR
        finally:
            # Cleanup
            self._cleanup()
            
    async def _connect_to_network(self):
        """Connect to the platform network"""
        try:
            connected = await self.network_client.connect()
            if connected:
                self.logger.info("Connected to DecentraAI network")
            else:
                self.logger.error("Failed to connect to network")
                
        except Exception as e:
            self.logger.error(f"Network connection error: {e}")
            
    async def _main_service_loop(self):
        """Main service coordination loop"""
        last_heartbeat = 0
        last_stats_update = 0
        
        while not self.shutdown_event.is_set() and self.status == ServiceStatus.RUNNING:
            try:
                current_time = time.time()
                
                # Send heartbeat every 30 seconds
                if current_time - last_heartbeat > 30:
                    await self._send_heartbeat()
                    last_heartbeat = current_time
                    
                # Update stats every 60 seconds
                if current_time - last_stats_update > 60:
                    self._update_stats()
                    last_stats_update = current_time
                    
                # Check for completed training jobs
                self._check_training_completion()
                
                # Small delay to prevent busy waiting
                await asyncio.sleep(5)
                
            except Exception as e:
                self.logger.error(f"Error in main service loop: {e}")
                await asyncio.sleep(10)
                
    async def _send_heartbeat(self):
        """Send heartbeat to platform (HTTP-only mode for MVP)"""
        try:
            # In HTTP-only mode, the network client handles heartbeats
            # Just log that we're active
            self.logger.debug(f"Service heartbeat - Active jobs: {len(self.active_jobs)}, "
                            f"Available TFLOPs: {self.gpu_monitor.get_available_tflops():.1f}")
            
        except Exception as e:
            self.logger.error(f"Heartbeat error: {e}")
            
    def _handle_job_assigned(self, job: TrainingJob):
        """Handle new job assignment from network"""
        try:
            self.logger.info(f"Received job assignment: {job.job_id}")
            
            # Check if we can accept the job
            if self.training_worker.is_training:
                self.logger.warning(f"Already training, rejecting job: {job.job_id}")
                # TODO: Send rejection to platform
                return
                
            available_tflops = self.gpu_monitor.get_available_tflops()
            if available_tflops < 1.0:  # Minimum requirement
                self.logger.warning(f"Insufficient resources for job: {job.job_id}")
                return
                
            # Accept and start job
            self.active_jobs[job.job_id] = job
            self.job_start_times[job.job_id] = time.time()
            
            # Convert to training config
            config = TrainingConfig(
                model_type=job.model_type,
                dataset_type="cifar10_simulation",  # For MVP
                epochs=job.parameters.get('epochs', 5),
                batch_size=job.parameters.get('batch_size', 32),
                learning_rate=job.parameters.get('learning_rate', 0.001),
                parameters=job.parameters
            )
            
            # Start training
            if self.training_worker.start_training(config, job.dataset_chunk.encode()):
                self.logger.info(f"Started training job: {job.job_id}")
            else:
                self.logger.error(f"Failed to start training for job: {job.job_id}")
                self._cleanup_job(job.job_id)
                
        except Exception as e:
            self.logger.error(f"Error handling job assignment: {e}")
            
    def _handle_job_cancelled(self, job_id: str):
        """Handle job cancellation"""
        try:
            self.logger.info(f"Job cancelled: {job_id}")
            
            if job_id in self.active_jobs:
                # Stop training if this job is active
                if self.training_worker.is_training and self.training_worker.current_job:
                    if hasattr(self.training_worker.current_job, 'job_id'):
                        # In a real implementation, we'd check if this is the current job
                        self.training_worker.stop_training()
                        
                self._cleanup_job(job_id)
                
        except Exception as e:
            self.logger.error(f"Error handling job cancellation: {e}")
            
    def _handle_connection_status(self, status: ConnectionStatus):
        """Handle network connection status changes"""
        self.logger.info(f"Network status changed: {status.value}")
        
        if status == ConnectionStatus.DISCONNECTED and self.status == ServiceStatus.RUNNING:
            # Try to reconnect
            self.logger.info("Attempting to reconnect...")
            
    async def _handle_training_progress(self, progress: float, metrics: Dict[str, float]):
        """Handle training progress updates"""
        try:
            # Find the current job
            current_job_id = None
            for job_id in self.active_jobs:
                if self.training_worker.is_training:
                    current_job_id = job_id
                    break
                    
            if current_job_id:
                # Report progress to platform
                await self.network_client.report_progress(
                    current_job_id, progress, metrics
                )
                
        except Exception as e:
            self.logger.error(f"Error handling training progress: {e}")
            
    def _check_training_completion(self):
        """Check if any training jobs have completed"""
        try:
            if not self.training_worker.is_training and self.active_jobs:
                # Training completed, handle results
                completed_jobs = list(self.active_jobs.keys())
                
                for job_id in completed_jobs:
                    self._handle_training_completion(job_id)
                    
        except Exception as e:
            self.logger.error(f"Error checking training completion: {e}")
            
    def _handle_training_completion(self, job_id: str):
        """Handle completion of a training job"""
        try:
            if job_id not in self.active_jobs:
                return
                
            job = self.active_jobs[job_id]
            start_time = self.job_start_times[job_id]
            end_time = time.time()
            
            self.logger.info(f"Training completed for job: {job_id}")
            
            # Calculate TFLOPs used
            duration_hours = (end_time - start_time) / 3600
            available_tflops = self.gpu_monitor.get_available_tflops()
            tflops_used = min(available_tflops * duration_hours, 
                            job.estimated_duration / 60 * available_tflops)
            
            # Record earnings
            earnings = self.earnings_tracker.record_job_earnings(
                job_id=job_id,
                start_time=start_time,
                end_time=end_time,
                tflops_used=tflops_used,
                rate_per_tflop_hour=job.reward_rate,
                model_type=job.model_type
            )
            
            # Update stats
            self.stats['jobs_completed'] += 1
            self.stats['total_earnings'] += earnings
            self.stats['total_tflops'] += tflops_used
            
            # TODO: Submit results to platform
            # For now, just log completion
            self.logger.info(f"Job {job_id} completed. Earned: ₹{earnings:.2f}")
            
            # Cleanup
            self._cleanup_job(job_id)
            
        except Exception as e:
            self.logger.error(f"Error handling training completion: {e}")
            self.stats['jobs_failed'] += 1
            
    def _cleanup_job(self, job_id: str):
        """Clean up job data"""
        if job_id in self.active_jobs:
            del self.active_jobs[job_id]
        if job_id in self.job_start_times:
            del self.job_start_times[job_id]
            
    def _update_stats(self):
        """Update service statistics"""
        try:
            # Update earnings stats
            summary = self.earnings_tracker.get_summary_stats()
            self.stats['total_earnings'] = summary.get('total_earnings', 0)
            self.stats['total_tflops'] = summary.get('total_tflops', 0)
            
        except Exception as e:
            self.logger.error(f"Error updating stats: {e}")
            
    def _cleanup(self):
        """Cleanup service resources"""
        try:
            # Stop GPU monitoring
            self.gpu_monitor.stop_monitoring()
            
            # Disconnect from network
            if self.event_loop and not self.event_loop.is_closed():
                self.event_loop.run_until_complete(
                    self.network_client.disconnect()
                )
                self.event_loop.close()
                
        except Exception as e:
            self.logger.error(f"Cleanup error: {e}")
            
    def get_service_stats(self) -> Dict[str, Any]:
        """Get current service statistics"""
        uptime = 0
        if self.stats['uptime_start']:
            uptime = time.time() - self.stats['uptime_start']
            
        return {
            'status': self.status.value,
            'uptime_seconds': uptime,
            'jobs_completed': self.stats['jobs_completed'],
            'jobs_failed': self.stats['jobs_failed'],
            'active_jobs': len(self.active_jobs),
            'total_earnings': self.stats['total_earnings'],
            'total_tflops': self.stats['total_tflops'],
            'available_tflops': self.gpu_monitor.get_available_tflops() if self.gpu_monitor else 0,
            'connection_status': self.network_client.status.value if self.network_client else 'unknown'
        }
        
    def get_detailed_status(self) -> Dict[str, Any]:
        """Get detailed service status"""
        return {
            'service': self.get_service_stats(),
            'gpu': self.gpu_monitor.get_performance_report() if self.gpu_monitor else {},
            'earnings': self.earnings_tracker.get_summary_stats() if self.earnings_tracker else {},
            'network': {
                'status': self.network_client.status.value,
                'contributor_id': self.network_client.contributor_id,
                'active_jobs': len(self.active_jobs)
            }
        }

def main():
    """Test the background service"""
    logging.basicConfig(level=logging.INFO, 
                       format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    
    service = BackgroundService()
    
    def signal_handler(signum, frame):
        print("\nShutdown signal received...")
        service.stop()
        sys.exit(0)
        
    # Setup signal handlers
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    print("Starting background service...")
    if service.start():
        print("Service started successfully")
        
        try:
            # Keep main thread alive
            while service.status == ServiceStatus.RUNNING:
                time.sleep(10)
                stats = service.get_service_stats()
                print(f"Status: {stats}")
                
        except KeyboardInterrupt:
            print("\nShutting down...")
            
        service.stop()
    else:
        print("Failed to start service")

if __name__ == "__main__":
    main()