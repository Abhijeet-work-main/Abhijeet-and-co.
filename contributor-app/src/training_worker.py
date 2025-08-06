"""
Training Worker - Handles actual ML model training
Supports distributed training for various model types
"""

import logging
import time
import pickle
import tempfile
import os
from typing import Dict, Any, Optional, Callable, Tuple
from dataclasses import dataclass
import threading
import hashlib

# Lazy imports for heavy dependencies
torch = None
torch_nn = None
torch_optim = None
torchvision = None
transforms = None
np = None

def _load_ml_dependencies():
    """Load ML dependencies only when needed"""
    global torch, torch_nn, torch_optim, torchvision, transforms, np
    
    if torch is None:
        try:
            import importlib
            
            _torch = importlib.import_module('torch')
            _torch_nn = importlib.import_module('torch.nn')
            _torch_optim = importlib.import_module('torch.optim')
            _torchvision = importlib.import_module('torchvision')
            _transforms = importlib.import_module('torchvision.transforms')
            _np = importlib.import_module('numpy')
            
            torch = _torch
            torch_nn = _torch_nn
            torch_optim = _torch_optim
            torchvision = _torchvision
            transforms = _transforms
            np = _np
            
            logging.info("ML dependencies loaded successfully")
        except ImportError as e:
            logging.warning(f"ML dependencies not available: {e}")
            raise

@dataclass
class TrainingConfig:
    model_type: str
    dataset_type: str
    epochs: int
    batch_size: int
    learning_rate: float
    parameters: Dict[str, Any]

@dataclass
class TrainingResult:
    model_state: bytes
    final_metrics: Dict[str, float]
    training_history: Dict[str, list]
    computation_time: float
    epochs_completed: int

def _create_image_classifier(num_classes=10):
    """Create image classifier dynamically when needed"""
    _load_ml_dependencies()
    
    class SimpleImageClassifier(torch_nn.Module):
        """Simple CNN for image classification (CIFAR-10 style)"""
        
        def __init__(self, num_classes=10):
            super(SimpleImageClassifier, self).__init__()
            self.conv1 = torch_nn.Conv2d(3, 32, 3, padding=1)
            self.conv2 = torch_nn.Conv2d(32, 64, 3, padding=1)
            self.conv3 = torch_nn.Conv2d(64, 128, 3, padding=1)
            
            self.pool = torch_nn.MaxPool2d(2, 2)
            self.dropout = torch_nn.Dropout(0.5)
            
            self.fc1 = torch_nn.Linear(128 * 4 * 4, 512)
            self.fc2 = torch_nn.Linear(512, num_classes)
            
        def forward(self, x):
            x = self.pool(torch.relu(self.conv1(x)))
            x = self.pool(torch.relu(self.conv2(x)))
            x = self.pool(torch.relu(self.conv3(x)))
            
            x = x.view(-1, 128 * 4 * 4)
            x = self.dropout(torch.relu(self.fc1(x)))
            x = self.fc2(x)
            return x
    
    return SimpleImageClassifier(num_classes)

def _create_linear_model(input_size, hidden_size=128, output_size=1):
    """Create linear model dynamically when needed"""
    _load_ml_dependencies()
    
    class SimpleLinearModel(torch_nn.Module):
        """Simple linear regression/classification model"""
        
        def __init__(self, input_size, hidden_size=128, output_size=1):
            super(SimpleLinearModel, self).__init__()
            self.linear1 = torch_nn.Linear(input_size, hidden_size)
            self.linear2 = torch_nn.Linear(hidden_size, hidden_size)
            self.linear3 = torch_nn.Linear(hidden_size, output_size)
            self.dropout = torch_nn.Dropout(0.2)
            
        def forward(self, x):
            x = torch.relu(self.linear1(x))
            x = self.dropout(x)
            x = torch.relu(self.linear2(x))
            x = self.dropout(x)
            x = self.linear3(x)
            return x
    
    return SimpleLinearModel(input_size, hidden_size, output_size)

class TrainingWorker:
    """Handles ML model training tasks"""
    
    def __init__(self):
        self.logger = logging.getLogger(__name__)
        self.device = None  # Will be set when ML dependencies are loaded
        self.current_job = None
        self.is_training = False
        self.training_thread = None
        
        # Progress tracking
        self.progress_callback: Optional[Callable[[float, Dict[str, float]], None]] = None
        self.training_metrics = {
            'loss': [],
            'accuracy': [],
            'epochs': [],
            'learning_rate': []
        }
        
        self.logger.info("Training worker initialized (ML dependencies will load when needed)")
        
    def _get_device(self):
        """Determine the best available device"""
        _load_ml_dependencies()  # Ensure torch is loaded
        
        if torch.cuda.is_available():
            device = torch.device('cuda')
            self.logger.info(f"CUDA available: {torch.cuda.get_device_name()}")
            return device
        elif hasattr(torch.backends, 'mps') and torch.backends.mps.is_available():
            device = torch.device('mps')
            self.logger.info("Apple MPS available")
            return device
        else:
            device = torch.device('cpu')
            self.logger.info("Using CPU")
            return device
            
    def start_training(self, config: TrainingConfig, dataset_chunk: bytes) -> bool:
        """Start training with given configuration and data"""
        if self.is_training:
            self.logger.warning("Training already in progress")
            return False
            
        try:
            # Load ML dependencies when training starts
            _load_ml_dependencies()
            if self.device is None:
                self.device = self._get_device()
            
            self.current_job = config
            self.is_training = True
            self.training_metrics = {'loss': [], 'accuracy': [], 'epochs': [], 'learning_rate': []}
            
            # Start training in separate thread
            self.training_thread = threading.Thread(
                target=self._train_model,
                args=(config, dataset_chunk),
                daemon=True
            )
            self.training_thread.start()
            
            self.logger.info(f"Started training job: {config.model_type}")
            return True
            
        except Exception as e:
            self.logger.error(f"Error starting training: {e}")
            self.is_training = False
            return False
            
    def stop_training(self):
        """Stop current training"""
        self.is_training = False
        if self.training_thread and self.training_thread.is_alive():
            self.training_thread.join(timeout=30)
        self.logger.info("Training stopped")
        
    def _train_model(self, config: TrainingConfig, dataset_chunk: bytes) -> TrainingResult:
        """Main training loop"""
        start_time = time.time()
        
        try:
            # Load and prepare data
            train_loader, test_loader = self._prepare_data(config, dataset_chunk)
            
            # Create model
            model = self._create_model(config)
            model = model.to(self.device)
            
            # Setup training components
            criterion = self._get_criterion(config)
            optimizer = self._get_optimizer(model, config)
            scheduler = optim.lr_scheduler.StepLR(optimizer, step_size=10, gamma=0.1)
            
            self.logger.info(f"Training {config.model_type} for {config.epochs} epochs")
            
            # Training loop
            best_accuracy = 0.0
            epochs_completed = 0
            
            for epoch in range(config.epochs):
                if not self.is_training:
                    break
                    
                # Training phase
                model.train()
                running_loss = 0.0
                correct = 0
                total = 0
                
                for batch_idx, (data, targets) in enumerate(train_loader):
                    if not self.is_training:
                        break
                        
                    data, targets = data.to(self.device), targets.to(self.device)
                    
                    optimizer.zero_grad()
                    outputs = model(data)
                    loss = criterion(outputs, targets)
                    loss.backward()
                    optimizer.step()
                    
                    running_loss += loss.item()
                    _, predicted = outputs.max(1)
                    total += targets.size(0)
                    correct += predicted.eq(targets).sum().item()
                    
                    # Report progress every 10 batches
                    if batch_idx % 10 == 0:
                        batch_progress = (epoch + batch_idx / len(train_loader)) / config.epochs
                        current_metrics = {
                            'loss': loss.item(),
                            'accuracy': 100. * correct / total,
                            'epoch': epoch,
                            'batch': batch_idx
                        }
                        
                        if self.progress_callback:
                            self.progress_callback(batch_progress, current_metrics)
                
                # Epoch validation
                if self.is_training:
                    val_loss, val_accuracy = self._validate(model, test_loader, criterion)
                    
                    # Update learning rate
                    scheduler.step()
                    
                    # Store metrics
                    self.training_metrics['loss'].append(running_loss / len(train_loader))
                    self.training_metrics['accuracy'].append(val_accuracy)
                    self.training_metrics['epochs'].append(epoch)
                    self.training_metrics['learning_rate'].append(optimizer.param_groups[0]['lr'])
                    
                    epochs_completed = epoch + 1
                    
                    if val_accuracy > best_accuracy:
                        best_accuracy = val_accuracy
                        
                    self.logger.info(
                        f"Epoch {epoch+1}/{config.epochs}: "
                        f"Loss={running_loss/len(train_loader):.4f}, "
                        f"Val Acc={val_accuracy:.2f}%"
                    )
                    
                    # Final progress report
                    epoch_progress = (epoch + 1) / config.epochs
                    final_metrics = {
                        'loss': running_loss / len(train_loader),
                        'accuracy': val_accuracy,
                        'best_accuracy': best_accuracy,
                        'epoch': epoch + 1
                    }
                    
                    if self.progress_callback:
                        self.progress_callback(epoch_progress, final_metrics)
                        
            # Prepare final result
            computation_time = (time.time() - start_time) / 3600  # Convert to hours
            
            # Serialize model
            model_state = self._serialize_model(model)
            
            final_metrics = {
                'final_accuracy': best_accuracy,
                'final_loss': self.training_metrics['loss'][-1] if self.training_metrics['loss'] else 0,
                'epochs_completed': epochs_completed,
                'computation_time_hours': computation_time
            }
            
            result = TrainingResult(
                model_state=model_state,
                final_metrics=final_metrics,
                training_history=self.training_metrics,
                computation_time=computation_time,
                epochs_completed=epochs_completed
            )
            
            self.logger.info(f"Training completed: {final_metrics}")
            return result
            
        except Exception as e:
            self.logger.error(f"Training error: {e}")
            raise
        finally:
            self.is_training = False
            
    def _prepare_data(self, config: TrainingConfig, dataset_chunk: bytes):
        """Prepare training and validation data"""
        _load_ml_dependencies()  # Ensure torch and torchvision are loaded
        
        if config.dataset_type == "cifar10_simulation":
            # For MVP, use actual CIFAR-10 to simulate distributed training
            transform_train = transforms.Compose([
                transforms.RandomCrop(32, padding=4),
                transforms.RandomHorizontalFlip(),
                transforms.ToTensor(),
                transforms.Normalize((0.4914, 0.4822, 0.4465), (0.2023, 0.1994, 0.2010)),
            ])
            
            transform_test = transforms.Compose([
                transforms.ToTensor(),
                transforms.Normalize((0.4914, 0.4822, 0.4465), (0.2023, 0.1994, 0.2010)),
            ])
            
            # Download CIFAR-10 (in production, this would be the distributed chunk)
            trainset = torchvision.datasets.CIFAR10(
                root='./data', train=True, download=True, transform=transform_train
            )
            
            testset = torchvision.datasets.CIFAR10(
                root='./data', train=False, download=True, transform=transform_test
            )
            
            # For simulation, use subset to represent distributed chunk
            subset_size = min(5000, len(trainset))  # Simulate 5K samples per contributor
            indices = torch.randperm(len(trainset))[:subset_size]
            trainset = torch.utils.data.Subset(trainset, indices)
            
            train_loader = torch.utils.data.DataLoader(
                trainset, batch_size=config.batch_size, shuffle=True, num_workers=2
            )
            
            test_loader = torch.utils.data.DataLoader(
                testset, batch_size=config.batch_size, shuffle=False, num_workers=2
            )
            
            return train_loader, test_loader
            
        elif config.dataset_type == "synthetic_regression":
            # Generate synthetic regression data
            n_samples = 10000
            n_features = config.parameters.get('input_size', 20)
            
            X = torch.randn(n_samples, n_features)
            y = torch.sum(X * torch.randn(n_features), dim=1) + 0.1 * torch.randn(n_samples)
            
            # Split into train/test
            split_idx = int(0.8 * n_samples)
            
            train_dataset = torch.utils.data.TensorDataset(X[:split_idx], y[:split_idx])
            test_dataset = torch.utils.data.TensorDataset(X[split_idx:], y[split_idx:])
            
            train_loader = torch.utils.data.DataLoader(
                train_dataset, batch_size=config.batch_size, shuffle=True
            )
            test_loader = torch.utils.data.DataLoader(
                test_dataset, batch_size=config.batch_size, shuffle=False
            )
            
            return train_loader, test_loader
            
        else:
            raise ValueError(f"Unsupported dataset type: {config.dataset_type}")
            
    def _create_model(self, config: TrainingConfig):
        """Create model based on configuration"""
        
        if config.model_type == "image_classifier":
            num_classes = config.parameters.get('num_classes', 10)
            return _create_image_classifier(num_classes)
            
        elif config.model_type == "linear_regression":
            input_size = config.parameters.get('input_size', 20)
            hidden_size = config.parameters.get('hidden_size', 128)
            output_size = config.parameters.get('output_size', 1)
            return _create_linear_model(input_size, hidden_size, output_size)
            
        else:
            raise ValueError(f"Unsupported model type: {config.model_type}")
            
    def _get_criterion(self, config: TrainingConfig):
        """Get loss function"""
        _load_ml_dependencies()
        if config.model_type == "image_classifier":
            return torch_nn.CrossEntropyLoss()
        elif config.model_type == "linear_regression":
            return torch_nn.MSELoss()
        else:
            return torch_nn.CrossEntropyLoss()
            
    def _get_optimizer(self, model, config: TrainingConfig):
        """Get optimizer"""
        _load_ml_dependencies()
        return torch_optim.Adam(model.parameters(), lr=config.learning_rate)
        
    def _validate(self, model, test_loader, criterion) -> Tuple[float, float]:
        """Validate model performance"""
        model.eval()
        val_loss = 0
        correct = 0
        total = 0
        
        with torch.no_grad():
            for data, targets in test_loader:
                data, targets = data.to(self.device), targets.to(self.device)
                outputs = model(data)
                loss = criterion(outputs, targets)
                
                val_loss += loss.item()
                _, predicted = outputs.max(1)
                total += targets.size(0)
                correct += predicted.eq(targets).sum().item()
                
        accuracy = 100. * correct / total
        return val_loss / len(test_loader), accuracy
        
    def _serialize_model(self, model) -> bytes:
        """Serialize model state to bytes"""
        with tempfile.NamedTemporaryFile() as tmp_file:
            torch.save(model.state_dict(), tmp_file.name)
            tmp_file.seek(0)
            return tmp_file.read()
            
    def calculate_tflops_used(self, config: TrainingConfig, computation_time: float) -> float:
        """Estimate TFLOPs consumed during training"""
        # This is a simplified estimation
        # In practice, you'd want more sophisticated FLOP counting
        
        base_tflops_per_hour = 1.0  # Conservative base estimate
        
        if config.model_type == "image_classifier":
            # CNN operations are FLOP-intensive
            base_tflops_per_hour *= 2.0
            
        if self.device.type == 'cuda':
            # GPU acceleration factor
            base_tflops_per_hour *= 5.0
            
        return base_tflops_per_hour * computation_time
        
    def get_training_progress(self) -> Dict[str, Any]:
        """Get current training progress"""
        return {
            'is_training': self.is_training,
            'current_job': self.current_job.model_type if self.current_job else None,
            'metrics': self.training_metrics,
            'device': str(self.device)
        }

def main():
    """Test the training worker"""
    logging.basicConfig(level=logging.INFO)
    
    worker = TrainingWorker()
    
    # Test image classification
    config = TrainingConfig(
        model_type="image_classifier",
        dataset_type="cifar10_simulation", 
        epochs=2,
        batch_size=32,
        learning_rate=0.001,
        parameters={'num_classes': 10}
    )
    
    def progress_callback(progress, metrics):
        print(f"Progress: {progress:.2%}, Metrics: {metrics}")
        
    worker.progress_callback = progress_callback
    
    print("Starting training test...")
    if worker.start_training(config, b"dummy_data"):
        # Wait for training to complete
        while worker.is_training:
            time.sleep(5)
            progress = worker.get_training_progress()
            print(f"Training status: {progress['is_training']}")
            
        print("Training completed!")
    else:
        print("Failed to start training")

if __name__ == "__main__":
    main()