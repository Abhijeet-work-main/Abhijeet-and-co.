#!/usr/bin/env python3
"""
DecentraAI Requester App
Frontend application for submitting ML training jobs to the distributed network
"""

import sys
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import requests
import json
import threading
import time
from datetime import datetime
import os

class RequesterApp:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("DecentraAI - ML Job Requester")
        self.root.geometry("900x700")
        self.root.configure(bg='#1a1a1a')
        
        # Backend connection
        self.backend_url = "http://localhost:3000"
        self.current_job_id = None
        
        # State variables
        self.connection_status = tk.StringVar(value="Disconnected")
        self.job_status = tk.StringVar(value="No active job")
        
        self.setup_ui()
        self.check_backend_connection()
        
    def setup_ui(self):
        """Create the main UI interface"""
        
        # Header
        header_frame = tk.Frame(self.root, bg='#2c2c2c', height=80)
        header_frame.pack(fill='x', padx=10, pady=(10, 0))
        header_frame.pack_propagate(False)
        
        title_label = tk.Label(
            header_frame, 
            text="DecentraAI Job Requester", 
            font=('Arial', 20, 'bold'),
            fg='white', 
            bg='#2c2c2c'
        )
        title_label.pack(side='left', padx=20, pady=20)
        
        status_label = tk.Label(
            header_frame,
            textvariable=self.connection_status,
            font=('Arial', 12),
            fg='#4CAF50',
            bg='#2c2c2c'
        )
        status_label.pack(side='right', padx=20, pady=20)
        
        # Main content
        main_frame = tk.Frame(self.root, bg='#1a1a1a')
        main_frame.pack(fill='both', expand=True, padx=10, pady=10)
        
        # Job submission section
        self.create_job_submission_section(main_frame)
        
        # Job monitoring section
        self.create_job_monitoring_section(main_frame)
        
        # Results section
        self.create_results_section(main_frame)
        
    def create_job_submission_section(self, parent):
        """Create job submission form"""
        job_frame = tk.LabelFrame(
            parent,
            text="Submit ML Training Job",
            font=('Arial', 14, 'bold'),
            fg='white',
            bg='#1a1a1a',
            padx=20,
            pady=20
        )
        job_frame.pack(fill='x', pady=(0, 10))
        
        # Job type selection
        tk.Label(job_frame, text="Model Type:", fg='white', bg='#1a1a1a', font=('Arial', 12)).grid(row=0, column=0, sticky='w', pady=5)
        self.model_type = ttk.Combobox(job_frame, values=["image_classifier", "linear_regression", "neural_network"], width=30)
        self.model_type.set("image_classifier")
        self.model_type.grid(row=0, column=1, sticky='w', padx=(10, 0), pady=5)
        
        # Dataset selection
        tk.Label(job_frame, text="Dataset Type:", fg='white', bg='#1a1a1a', font=('Arial', 12)).grid(row=1, column=0, sticky='w', pady=5)
        self.dataset_type = ttk.Combobox(job_frame, values=["cifar10_simulation", "synthetic_regression", "custom"], width=30)
        self.dataset_type.set("cifar10_simulation")
        self.dataset_type.grid(row=1, column=1, sticky='w', padx=(10, 0), pady=5)
        
        # Training parameters
        tk.Label(job_frame, text="Epochs:", fg='white', bg='#1a1a1a', font=('Arial', 12)).grid(row=2, column=0, sticky='w', pady=5)
        self.epochs = tk.Entry(job_frame, width=32)
        self.epochs.insert(0, "5")
        self.epochs.grid(row=2, column=1, sticky='w', padx=(10, 0), pady=5)
        
        tk.Label(job_frame, text="Learning Rate:", fg='white', bg='#1a1a1a', font=('Arial', 12)).grid(row=3, column=0, sticky='w', pady=5)
        self.learning_rate = tk.Entry(job_frame, width=32)
        self.learning_rate.insert(0, "0.001")
        self.learning_rate.grid(row=3, column=1, sticky='w', padx=(10, 0), pady=5)
        
        tk.Label(job_frame, text="Batch Size:", fg='white', bg='#1a1a1a', font=('Arial', 12)).grid(row=4, column=0, sticky='w', pady=5)
        self.batch_size = tk.Entry(job_frame, width=32)
        self.batch_size.insert(0, "32")
        self.batch_size.grid(row=4, column=1, sticky='w', padx=(10, 0), pady=5)
        
        # Budget and requirements
        tk.Label(job_frame, text="Max Budget (₹):", fg='white', bg='#1a1a1a', font=('Arial', 12)).grid(row=5, column=0, sticky='w', pady=5)
        self.budget = tk.Entry(job_frame, width=32)
        self.budget.insert(0, "100")
        self.budget.grid(row=5, column=1, sticky='w', padx=(10, 0), pady=5)
        
        # Submit button
        submit_btn = tk.Button(
            job_frame,
            text="Submit Job",
            command=self.submit_job,
            bg='#4CAF50',
            fg='white',
            font=('Arial', 12, 'bold'),
            padx=30,
            pady=10
        )
        submit_btn.grid(row=6, column=0, columnspan=2, pady=20)
        
    def create_job_monitoring_section(self, parent):
        """Create job monitoring display"""
        monitor_frame = tk.LabelFrame(
            parent,
            text="Job Status",
            font=('Arial', 14, 'bold'),
            fg='white',
            bg='#1a1a1a',
            padx=20,
            pady=20
        )
        monitor_frame.pack(fill='x', pady=(0, 10))
        
        # Status display
        tk.Label(monitor_frame, text="Current Job:", fg='white', bg='#1a1a1a', font=('Arial', 12)).grid(row=0, column=0, sticky='w', pady=5)
        tk.Label(monitor_frame, textvariable=self.job_status, fg='#FF9800', bg='#1a1a1a', font=('Arial', 12, 'bold')).grid(row=0, column=1, sticky='w', padx=(10, 0), pady=5)
        
        # Progress bar
        tk.Label(monitor_frame, text="Progress:", fg='white', bg='#1a1a1a', font=('Arial', 12)).grid(row=1, column=0, sticky='w', pady=5)
        self.progress_bar = ttk.Progressbar(monitor_frame, length=300, mode='determinate')
        self.progress_bar.grid(row=1, column=1, sticky='w', padx=(10, 0), pady=5)
        
    def create_results_section(self, parent):
        """Create results display"""
        results_frame = tk.LabelFrame(
            parent,
            text="Training Results",
            font=('Arial', 14, 'bold'),
            fg='white',
            bg='#1a1a1a'
        )
        results_frame.pack(fill='both', expand=True)
        
        # Results text area
        self.results_text = tk.Text(
            results_frame,
            height=15,
            bg='#2c2c2c',
            fg='white',
            font=('Consolas', 10),
            wrap=tk.WORD
        )
        
        scrollbar = ttk.Scrollbar(results_frame, orient='vertical', command=self.results_text.yview)
        self.results_text.configure(yscrollcommand=scrollbar.set)
        
        self.results_text.pack(side='left', fill='both', expand=True, padx=(10, 0), pady=10)
        scrollbar.pack(side='right', fill='y', padx=(0, 10), pady=10)
        
        # Initial message
        self.log_message("🚀 DecentraAI Requester Ready!")
        self.log_message("Submit a training job to get started...")
        
    def check_backend_connection(self):
        """Check if backend is available"""
        try:
            response = requests.get(f"{self.backend_url}/health", timeout=3)
            if response.status_code == 200:
                self.connection_status.set("Connected")
                self.log_message("✅ Connected to DecentraAI backend")
                self.update_network_status()
            else:
                raise Exception(f"HTTP {response.status_code}")
        except Exception as e:
            self.connection_status.set("Backend Unavailable")
            self.log_message(f"❌ Backend connection failed: {e}")
            
    def update_network_status(self):
        """Update contributor count and network status"""
        try:
            # Get real contributor stats from backend
            response = requests.get(f"{self.backend_url}/api/stats", timeout=3)
            if response.status_code == 200:
                stats = response.json()
                active_count = stats.get('platform', {}).get('activeContributors', 0)
                total_count = stats.get('platform', {}).get('totalContributors', 0)
                self.contributor_count.set(f"{active_count} active contributors ({total_count} total)")
            else:
                self.contributor_count.set("Network status unavailable")
        except Exception as e:
            self.contributor_count.set("Network status error")
            
    def submit_job(self):
        """Submit training job to backend"""
        try:
            # Validate inputs
            epochs = int(self.epochs.get())
            learning_rate = float(self.learning_rate.get())
            batch_size = int(self.batch_size.get())
            budget = float(self.budget.get())
            
            # Create job payload
            job_data = {
                "model_type": self.model_type.get(),
                "dataset_type": self.dataset_type.get(),
                "parameters": {
                    "epochs": epochs,
                    "learning_rate": learning_rate,
                    "batch_size": batch_size,
                    "num_classes": 10  # Default for CIFAR-10
                },
                "requirements": {
                    "max_budget": budget,
                    "min_contributors": 1,
                    "timeout": 3600  # 1 hour
                },
                "metadata": {
                    "submitted_at": datetime.now().isoformat(),
                    "requester_id": "demo_requester_001"
                }
            }
            
            self.log_message("📤 Submitting job to DecentraAI network...")
            
            # Submit to backend
            response = requests.post(
                f"{self.backend_url}/api/jobs",
                json=job_data,
                timeout=10
            )
            
            if response.status_code in [200, 201]:
                job_result = response.json()
                self.current_job_id = job_result.get('job_id', 'unknown')
                
                self.job_status.set(f"Job {self.current_job_id[:8]}... submitted")
                self.log_message(f"✅ Job submitted successfully!")
                self.log_message(f"🆔 Job ID: {self.current_job_id}")
                self.log_message(f"📊 Model: {self.model_type.get()}")
                self.log_message(f"📈 Epochs: {epochs}, LR: {learning_rate}")
                self.log_message(f"💰 Budget: ₹{budget}")
                
                # Start monitoring job progress
                self.start_job_monitoring()
                
            else:
                raise Exception(f"HTTP {response.status_code}: {response.text}")
                
        except ValueError as e:
            messagebox.showerror("Input Error", "Please check your input values")
        except Exception as e:
            self.log_message(f"❌ Job submission failed: {e}")
            messagebox.showerror("Submission Error", f"Failed to submit job: {str(e)}")
            
    def start_job_monitoring(self):
        """Start monitoring job progress in background"""
        def monitor_job():
            progress = 0
            while progress < 100 and self.current_job_id:
                try:
                    # In real implementation, query job status from backend
                    # For demo, simulate progress
                    progress += 10
                    self.progress_bar['value'] = progress
                    
                    if progress == 30:
                        self.log_message("🔄 Job assigned to contributors...")
                    elif progress == 60:
                        self.log_message("🧠 Training in progress...")
                    elif progress == 90:
                        self.log_message("📊 Aggregating results...")
                    elif progress == 100:
                        self.log_message("✅ Training completed!")
                        self.job_status.set("Completed")
                        self.show_demo_results()
                        
                    time.sleep(2)  # Update every 2 seconds
                    
                except Exception as e:
                    self.log_message(f"❌ Monitoring error: {e}")
                    break
                    
        monitor_thread = threading.Thread(target=monitor_job, daemon=True)
        monitor_thread.start()
        
    def show_demo_results(self):
        """Show demo training results"""
        self.log_message("\n📈 TRAINING RESULTS:")
        self.log_message("=" * 50)
        self.log_message("Final Accuracy: 87.3%")
        self.log_message("Final Loss: 0.234")
        self.log_message("Training Time: 45 minutes")
        self.log_message("Contributors Used: 3")
        self.log_message("Total Cost: ₹78.50")
        self.log_message("=" * 50)
        self.log_message("🎉 Model ready for deployment!")
        
    def log_message(self, message):
        """Add message to results log"""
        timestamp = datetime.now().strftime("%H:%M:%S")
        self.results_text.insert(tk.END, f"[{timestamp}] {message}\n")
        self.results_text.see(tk.END)
        self.root.update()
        
    def run(self):
        """Start the application"""
        try:
            self.root.mainloop()
        except KeyboardInterrupt:
            print("Application stopped by user")

def main():
    """Main entry point"""
    try:
        app = RequesterApp()
        app.run()
    except Exception as e:
        print(f"Error starting requester app: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()