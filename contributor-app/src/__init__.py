"""
DecentraAI Contributor App
Decentralized AI model training contributor software
"""

__version__ = "0.1.0"
__author__ = "DecentraAI Team"

# Import main components
from .gpu_monitor import GPUMonitor
from .network_client import NetworkClient
from .training_worker import TrainingWorker
from .earnings_tracker import EarningsTracker
from .background_service import BackgroundService

__all__ = [
    'GPUMonitor',
    'NetworkClient', 
    'TrainingWorker',
    'EarningsTracker',
    'BackgroundService'
]