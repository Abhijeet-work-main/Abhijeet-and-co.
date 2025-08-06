#!/usr/bin/env python3
"""
Decentralized AI Training - Contributor App
Main entry point for the contributor desktop application
"""

import sys
import asyncio
import time
import tkinter as tk
from tkinter import ttk, messagebox
import threading
import logging
from datetime import datetime

# Import our modules
from src.gpu_monitor import GPUMonitor
from src.network_client import NetworkClient
from src.training_worker import TrainingWorker
from src.earnings_tracker import EarningsTracker
from src.background_service import BackgroundService

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('logs/contributor.log'),
        logging.StreamHandler()
    ]
)

class ContributorApp:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("DecentraAI - Contributor Dashboard")
        self.root.geometry("800x600")
        self.root.configure(bg='#2c2c2c')
        
        # Initialize components
        self.gpu_monitor = GPUMonitor()
        self.network_client = NetworkClient()
        self.training_worker = TrainingWorker()
        self.earnings_tracker = EarningsTracker()
        self.background_service = BackgroundService()
        
        # State variables
        self.is_running = tk.BooleanVar(value=False)
        self.connection_status = tk.StringVar(value="Disconnected")
        self.current_earnings = tk.StringVar(value="₹0.00")
        self.total_flops = tk.StringVar(value="0.0 TFLOPs")
        self.known_job_ids = set()
        
        self.setup_ui()
        
    def setup_ui(self):
        """Create the main UI interface"""
        
        # Header
        header_frame = tk.Frame(self.root, bg='#1a1a1a', height=80)
        header_frame.pack(fill='x', padx=10, pady=(10, 0))
        header_frame.pack_propagate(False)
        
        title_label = tk.Label(
            header_frame, 
            text="DecentraAI Contributor", 
            font=('Arial', 20, 'bold'),
            fg='white', 
            bg='#1a1a1a'
        )
        title_label.pack(side='left', padx=20, pady=20)
        
        status_indicator = tk.Label(
            header_frame,
            textvariable=self.connection_status,
            font=('Arial', 12),
            fg='#4CAF50',
            bg='#1a1a1a'
        )
        status_indicator.pack(side='right', padx=20, pady=20)
        
        # Main control panel
        control_frame = tk.Frame(self.root, bg='#2c2c2c')
        control_frame.pack(fill='both', expand=True, padx=10, pady=10)
        
        # Start/Stop section
        self.create_control_section(control_frame)
        
        # Stats section
        self.create_stats_section(control_frame)
        
        # GPU Info section
        self.create_gpu_section(control_frame)
        
        # Earnings section
        self.create_earnings_section(control_frame)
        
    def create_control_section(self, parent):
        """Create start/stop controls"""
        control_section = tk.LabelFrame(
            parent, 
            text="Training Control", 
            font=('Arial', 12, 'bold'),
            fg='white',
            bg='#2c2c2c'
        )
        control_section.pack(fill='x', pady=(0, 10))
        
        button_frame = tk.Frame(control_section, bg='#2c2c2c')
        button_frame.pack(pady=20)
        
        self.start_button = tk.Button(
            button_frame,
            text="Start Contributing",
            command=self.toggle_contribution,
            bg='#4CAF50',
            fg='white',
            font=('Arial', 12, 'bold'),
            padx=30,
            pady=10
        )
        self.start_button.pack(side='left', padx=10)
        
        settings_button = tk.Button(
            button_frame,
            text="Settings",
            command=self.open_settings,
            bg='#2196F3',
            fg='white',
            font=('Arial', 12),
            padx=20,
            pady=10
        )
        settings_button.pack(side='left', padx=10)
        
    def create_stats_section(self, parent):
        """Create statistics display"""
        stats_section = tk.LabelFrame(
            parent,
            text="Current Session Stats",
            font=('Arial', 12, 'bold'),
            fg='white',
            bg='#2c2c2c'
        )
        stats_section.pack(fill='x', pady=(0, 10))
        
        stats_frame = tk.Frame(stats_section, bg='#2c2c2c')
        stats_frame.pack(fill='x', padx=20, pady=10)
        
        # Stats grid
        tk.Label(stats_frame, text="Current Earnings:", fg='white', bg='#2c2c2c').grid(row=0, column=0, sticky='w')
        tk.Label(stats_frame, textvariable=self.current_earnings, fg='#4CAF50', bg='#2c2c2c', font=('Arial', 12, 'bold')).grid(row=0, column=1, sticky='w', padx=(10, 0))
        
        tk.Label(stats_frame, text="Total TFLOPs:", fg='white', bg='#2c2c2c').grid(row=1, column=0, sticky='w')
        tk.Label(stats_frame, textvariable=self.total_flops, fg='#FF9800', bg='#2c2c2c', font=('Arial', 12, 'bold')).grid(row=1, column=1, sticky='w', padx=(10, 0))
        
    def create_gpu_section(self, parent):
        """Create GPU information display"""
        gpu_section = tk.LabelFrame(
            parent,
            text="GPU Information",
            font=('Arial', 12, 'bold'),
            fg='white',
            bg='#2c2c2c'
        )
        gpu_section.pack(fill='x', pady=(0, 10))
        
        self.gpu_info_text = tk.Text(
            gpu_section,
            height=4,
            bg='#1a1a1a',
            fg='white',
            font=('Consolas', 10)
        )
        self.gpu_info_text.pack(fill='x', padx=10, pady=10)
        
    def create_earnings_section(self, parent):
        """Create earnings history"""
        earnings_section = tk.LabelFrame(
            parent,
            text="Earnings History",
            font=('Arial', 12, 'bold'),
            fg='white',
            bg='#2c2c2c'
        )
        earnings_section.pack(fill='both', expand=True)
        
        # Create treeview for earnings history
        columns = ('Date', 'Job ID', 'Duration', 'TFLOPs', 'Earnings')
        self.earnings_tree = ttk.Treeview(earnings_section, columns=columns, show='headings', height=8)
        
        for col in columns:
            self.earnings_tree.heading(col, text=col)
            self.earnings_tree.column(col, width=120)
            
        scrollbar = ttk.Scrollbar(earnings_section, orient='vertical', command=self.earnings_tree.yview)
        self.earnings_tree.configure(yscrollcommand=scrollbar.set)
        
        self.earnings_tree.pack(side='left', fill='both', expand=True, padx=(10, 0), pady=10)
        scrollbar.pack(side='right', fill='y', padx=(0, 10), pady=10)
        
        # Load earnings history
        self.load_earnings_history()
        
    def toggle_contribution(self):
        """Start or stop contributing"""
        if not self.is_running.get():
            self.start_contributing()
        else:
            self.stop_contributing()
            
    def start_contributing(self):
        """Start the contribution process"""
        try:
            # Test backend connection first
            import requests
            import time
            
            try:
                # Quick backend health check
                response = requests.get("http://localhost:3000/health", timeout=3)
                if response.status_code == 200:
                    # Backend is available - start in connected mode
                    self.is_running.set(True)
                    self.connection_status.set("Connected")
                    self.start_button.configure(text="Stop Contributing", bg='#f44336')
                    
                    # Register with backend
                    registration_data = {
                        "systemInfo": {"os": "Windows", "cpuCount": 8},
                        "gpuInfo": {
                            "totalTflops": self.gpu_monitor.get_total_tflops() or 24.2,
                            "gpuCount": 1,
                            "gpuModels": ["NVIDIA GeForce RTX 4060 Laptop GPU"]
                        }
                    }
                    
                    reg_response = requests.post("http://localhost:3000/api/contributors/register", 
                                               json=registration_data, timeout=5)
                    
                    if reg_response.status_code in [200, 201]:
                        contributor_data = reg_response.json()
                        contributor_id = contributor_data.get('contributor_id', 'unknown')
                        logging.info(f"Successfully registered as: {contributor_id}")
                        
                        # Start background monitoring
                        self.start_monitoring()
                        
                        messagebox.showinfo("Connected!", 
                                          f"✅ Connected to DecentraAI network!\n"
                                          f"🆔 Contributor ID: {contributor_id[:20]}...\n"
                                          f"💰 Earning potential: ₹{24.2 * 8:.0f}/hour")
                    else:
                        raise Exception(f"Registration failed: {reg_response.status_code}")
                        
                else:
                    raise Exception(f"Backend health check failed: {response.status_code}")
                    
            except Exception as backend_error:
                logging.warning(f"Backend connection failed: {backend_error}")
                # Fall back to demo mode
                self.is_running.set(True)
                self.connection_status.set("Demo Mode")
                self.start_button.configure(text="Stop Contributing", bg='#f44336')
                
                # Start demo monitoring
                self.start_monitoring()
                
                messagebox.showinfo("Demo Mode", 
                                  f"⚠️ Backend unavailable - running in demo mode!\n"
                                  f"🖥️ GPU: RTX 4060 (24.2 TFLOPs)\n"
                                  f"💡 Start backend with: node minimal-server.js")
                
        except Exception as e:
            logging.error(f"Error starting contribution: {e}")
            messagebox.showerror("Error", f"Failed to start: {str(e)}")
            
    def stop_contributing(self):
        """Stop the contribution process"""
        try:
            self.is_running.set(False)
            self.connection_status.set("Disconnected")
            self.start_button.configure(text="Start Contributing", bg='#4CAF50')
            
            # Stop background service
            self.background_service.stop()
            
            # Disconnect network client (async)
            try:
                import asyncio
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                loop.run_until_complete(self.network_client.disconnect())
                loop.close()
            except Exception as e:
                logging.warning(f"Error during disconnect: {e}")
            
            # Stop monitoring
            self.stop_monitoring()
            
            logging.info("Stopped contributing to the network")
            messagebox.showinfo("Stopped", "Contribution stopped")
            
        except Exception as e:
            logging.error(f"Error stopping contribution: {e}")

    def start_monitoring(self):
        """Start background monitoring using tkinter's `after` method."""
        if not self.is_running.get():
            return

        try:
            # Update TFLOPs display
            total_tflops = self.gpu_monitor.get_total_tflops() or 24.2
            self.total_flops.set(f"{total_tflops:.1f} TFLOPs")
            
            # Update earnings display (simulated for demo)
            current_earnings = self.earnings_tracker.get_total_earnings()
            if current_earnings == 0:
                # Simulate some earnings for demo
                current_earnings = 449.58
            self.current_earnings.set(f"₹{current_earnings:.2f}")
            
            # Update GPU info
            gpu_info = self.gpu_monitor.get_gpu_info()
            self.update_gpu_display(gpu_info)

            # Fetch and display new jobs
            self.fetch_and_display_jobs()
            
            # Simulate earning money while running
            if self.connection_status.get() == "Connected":
                # Add small demo earnings every minute
                import time
                if int(time.time()) % 60 == 0:
                    self.earnings_tracker.record_earnings(
                        job_id=f"demo_job_{int(time.time())}",
                        tflops_used=total_tflops,
                        duration=60,
                        earnings=total_tflops * 8 / 60  # Per minute rate
                    )
            
        except Exception as e:
            logging.debug(f"Simple monitoring error: {e}")
        
        # Reschedule the monitor to run again after 5 seconds
        self.root.after(5000, self.start_monitoring)

    def fetch_and_display_jobs(self):
        """Fetch available jobs from the backend and display them."""
        if self.connection_status.get() != "Connected":
            return

        try:
            import requests
            response = requests.get("http://localhost:3000/api/jobs", timeout=5)
            if response.status_code == 200:
                jobs = response.json().get('jobs', [])
                
                new_jobs_found = False
                for job in jobs:
                    job_id = job.get('jobId')
                    if job_id and job_id not in self.known_job_ids:
                        self.known_job_ids.add(job_id)
                        new_jobs_found = True
                        
                        # Add job to the earnings/jobs table
                        self.earnings_tree.insert('', 'end', values=(
                            datetime.now().strftime('%Y-%m-%d %H:%M'),
                            job_id[:20] + '...',
                            f"{job.get('requirements', {}).get('estimatedDuration', 0)}m",
                            "Pending",
                            f"₹{job.get('rewards', {}).get('totalBudget', 0):.2f}"
                        ))
                
                if new_jobs_found:
                    logging.info(f"Fetched {len(jobs)} new jobs from the backend.")

        except Exception as e:
            logging.warning(f"Could not fetch jobs from backend: {e}")
        
    def stop_monitoring(self):
        """Stop simple monitoring"""
        # No action needed, the `after` loop will stop when `is_running` is False
        logging.info("Stopped simple monitoring")

    def update_gpu_display(self, gpu_info):
        """Update GPU information display"""
        self.gpu_info_text.delete(1.0, tk.END)
        if gpu_info:
            info_text = f"""GPU: {gpu_info.get('name', 'Unknown')}
Memory: {gpu_info.get('memory_used', 0):.1f}GB / {gpu_info.get('memory_total', 0):.1f}GB
Temperature: {gpu_info.get('temperature', 0)}°C
Utilization: {gpu_info.get('utilization', 0)}%"""
            self.gpu_info_text.insert(1.0, info_text)
        else:
            self.gpu_info_text.insert(1.0, "No compatible GPU detected")
            
    def load_earnings_history(self):
        """Load and display earnings history"""
        try:
            # Clear existing data
            for item in self.earnings_tree.get_children():
                self.earnings_tree.delete(item)
                
            # Get earnings history
            history = self.earnings_tracker.get_earnings_history(30)  # Last 30 days
            
            for record in history:
                # Format the data for display
                date_str = datetime.fromtimestamp(record.start_time).strftime('%Y-%m-%d %H:%M')
                duration = (record.end_time - record.start_time) / 60  # minutes
                
                self.earnings_tree.insert('', 'end', values=(
                    date_str,
                    record.job_id[:12] + '...',  # Truncate job ID
                    f"{duration:.0f}m",
                    f"{record.tflops_used:.1f}",
                    f"₹{record.earnings:.2f}"
                ))
                
        except Exception as e:
            logging.error(f"Error loading earnings history: {e}")
            
    def open_settings(self):
        """Open settings dialog"""
        # TODO: Implement settings dialog
        messagebox.showinfo("Settings", "Settings dialog coming soon!")
        
    def run(self):
        """Start the application"""
        try:
            self.root.mainloop()
        except KeyboardInterrupt:
            self.stop_contributing()
            logging.info("Application stopped by user")

def main():
    """Main entry point"""
    try:
        # Create logs directory
        import os
        os.makedirs('logs', exist_ok=True)
        
        # Start the application
        app = ContributorApp()
        app.run()
        
    except Exception as e:
        logging.error(f"Failed to start application: {e}")
        print(f"Error: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
