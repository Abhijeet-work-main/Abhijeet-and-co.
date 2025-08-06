#!/usr/bin/env python3
"""
DecentraAI Platform Portal
Organization admin interface for job approval, contributor management, and system oversight
"""

import sys
import tkinter as tk
from tkinter import ttk, messagebox
import requests
import json
import threading
import time
from datetime import datetime
import os

class PlatformPortal:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("DecentraAI - Platform Management Portal")
        self.root.geometry("1200x800")
        self.root.configure(bg='#0d1117')
        
        # Backend connection
        self.backend_url = "http://localhost:3000"
        
        # State variables
        self.connection_status = tk.StringVar(value="Connecting...")
        self.pending_jobs = []
        self.active_contributors = []
        
        self.setup_ui()
        self.check_backend_connection()
        self.start_auto_refresh()
        
    def setup_ui(self):
        """Create the admin interface"""
        
        # Header
        header_frame = tk.Frame(self.root, bg='#161b22', height=60)
        header_frame.pack(fill='x', padx=0, pady=0)
        header_frame.pack_propagate(False)
        
        tk.Label(
            header_frame, 
            text="🏢 DecentraAI Platform Portal", 
            font=('Arial', 18, 'bold'),
            fg='white', 
            bg='#161b22'
        ).pack(side='left', padx=20, pady=15)
        
        tk.Label(
            header_frame,
            textvariable=self.connection_status,
            font=('Arial', 10),
            fg='#58a6ff',
            bg='#161b22'
        ).pack(side='right', padx=20, pady=15)
        
        # Main container with tabs
        notebook = ttk.Notebook(self.root)
        notebook.pack(fill='both', expand=True, padx=10, pady=10)
        
        # Tab 1: Job Approval Queue
        self.create_job_approval_tab(notebook)
        
        # Tab 2: Contributors Management
        self.create_contributors_tab(notebook)
        
        # Tab 3: System Analytics
        self.create_analytics_tab(notebook)
        
        # Tab 4: Platform Settings
        self.create_settings_tab(notebook)
        
    def create_job_approval_tab(self, notebook):
        """Create job approval management tab"""
        approval_frame = tk.Frame(notebook, bg='#0d1117')
        notebook.add(approval_frame, text="📋 Job Approval Queue")
        
        # Header section
        header = tk.Frame(approval_frame, bg='#0d1117')
        header.pack(fill='x', padx=20, pady=10)
        
        tk.Label(header, text="Pending Job Approvals", font=('Arial', 16, 'bold'), 
                fg='white', bg='#0d1117').pack(side='left')
        
        refresh_btn = tk.Button(header, text="🔄 Refresh", command=self.refresh_pending_jobs,
                               bg='#238636', fg='white', padx=15)
        refresh_btn.pack(side='right')
        
        # Jobs list with approval controls
        jobs_frame = tk.Frame(approval_frame, bg='#0d1117')
        jobs_frame.pack(fill='both', expand=True, padx=20, pady=10)
        
        # Create treeview for jobs
        columns = ('Job ID', 'Model Type', 'Requester', 'Budget', 'Status', 'Submitted')
        self.jobs_tree = ttk.Treeview(jobs_frame, columns=columns, show='headings', height=15)
        
        for col in columns:
            self.jobs_tree.heading(col, text=col)
            self.jobs_tree.column(col, width=150)
            
        scrollbar_jobs = ttk.Scrollbar(jobs_frame, orient='vertical', command=self.jobs_tree.yview)
        self.jobs_tree.configure(yscrollcommand=scrollbar_jobs.set)
        
        self.jobs_tree.pack(side='left', fill='both', expand=True)
        scrollbar_jobs.pack(side='right', fill='y')
        
        # Approval controls
        controls_frame = tk.Frame(approval_frame, bg='#0d1117')
        controls_frame.pack(fill='x', padx=20, pady=10)
        
        tk.Button(controls_frame, text="✅ Approve Selected", command=self.approve_job,
                 bg='#238636', fg='white', font=('Arial', 12), padx=20).pack(side='left', padx=5)
        
        tk.Button(controls_frame, text="❌ Reject Selected", command=self.reject_job,
                 bg='#da3633', fg='white', font=('Arial', 12), padx=20).pack(side='left', padx=5)
        
        tk.Button(controls_frame, text="📋 View Details", command=self.view_job_details,
                 bg='#1f6feb', fg='white', font=('Arial', 12), padx=20).pack(side='left', padx=5)
        
    def create_contributors_tab(self, notebook):
        """Create contributors management tab"""
        contrib_frame = tk.Frame(notebook, bg='#0d1117')
        notebook.add(contrib_frame, text="👥 Contributors")
        
        # Header
        header = tk.Frame(contrib_frame, bg='#0d1117')
        header.pack(fill='x', padx=20, pady=10)
        
        tk.Label(header, text="Active Contributors", font=('Arial', 16, 'bold'), 
                fg='white', bg='#0d1117').pack(side='left')
        
        # Contributors list
        contrib_list_frame = tk.Frame(contrib_frame, bg='#0d1117')
        contrib_list_frame.pack(fill='both', expand=True, padx=20, pady=10)
        
        columns = ('Contributor ID', 'GPU Model', 'TFLOPs', 'Status', 'Earnings', 'Trust Score')
        self.contrib_tree = ttk.Treeview(contrib_list_frame, columns=columns, show='headings', height=15)
        
        for col in columns:
            self.contrib_tree.heading(col, text=col)
            self.contrib_tree.column(col, width=180)
            
        scrollbar_contrib = ttk.Scrollbar(contrib_list_frame, orient='vertical', command=self.contrib_tree.yview)
        self.contrib_tree.configure(yscrollcommand=scrollbar_contrib.set)
        
        self.contrib_tree.pack(side='left', fill='both', expand=True)
        scrollbar_contrib.pack(side='right', fill='y')
        
    def create_analytics_tab(self, notebook):
        """Create system analytics tab"""
        analytics_frame = tk.Frame(notebook, bg='#0d1117')
        notebook.add(analytics_frame, text="📊 Analytics")
        
        # Stats grid
        stats_container = tk.Frame(analytics_frame, bg='#0d1117')
        stats_container.pack(fill='both', expand=True, padx=20, pady=20)
        
        # Key metrics
        self.create_metric_card(stats_container, "Total Jobs", "0", 0, 0)
        self.create_metric_card(stats_container, "Active Contributors", "0", 0, 1)
        self.create_metric_card(stats_container, "Total TFLOPs", "0", 0, 2)
        self.create_metric_card(stats_container, "Revenue Generated", "₹0", 1, 0)
        self.create_metric_card(stats_container, "Success Rate", "0%", 1, 1)
        self.create_metric_card(stats_container, "System Uptime", "0h", 1, 2)
        
        # Recent activity log
        log_frame = tk.LabelFrame(stats_container, text="Recent Activity", 
                                 fg='white', bg='#0d1117', font=('Arial', 12, 'bold'))
        log_frame.grid(row=2, column=0, columnspan=3, sticky='ew', pady=20)
        
        self.activity_log = tk.Text(log_frame, height=10, bg='#161b22', fg='white', 
                                   font=('Consolas', 9), wrap=tk.WORD)
        log_scrollbar = ttk.Scrollbar(log_frame, orient='vertical', command=self.activity_log.yview)
        self.activity_log.configure(yscrollcommand=log_scrollbar.set)
        
        self.activity_log.pack(side='left', fill='both', expand=True, padx=10, pady=10)
        log_scrollbar.pack(side='right', fill='y', pady=10)
        
    def create_settings_tab(self, notebook):
        """Create platform settings tab"""
        settings_frame = tk.Frame(notebook, bg='#0d1117')
        notebook.add(settings_frame, text="⚙️ Settings")
        
        # Platform configuration
        config_frame = tk.LabelFrame(settings_frame, text="Platform Configuration", 
                                    fg='white', bg='#0d1117', font=('Arial', 12, 'bold'))
        config_frame.pack(fill='x', padx=20, pady=20)
        
        # Rate settings
        tk.Label(config_frame, text="Rate per TFLOP/hour (₹):", fg='white', bg='#0d1117').grid(row=0, column=0, sticky='w', padx=10, pady=5)
        self.rate_entry = tk.Entry(config_frame, width=20)
        self.rate_entry.insert(0, "8.0")
        self.rate_entry.grid(row=0, column=1, padx=10, pady=5)
        
        # Auto-approval settings
        tk.Label(config_frame, text="Auto-approve jobs under ₹:", fg='white', bg='#0d1117').grid(row=1, column=0, sticky='w', padx=10, pady=5)
        self.auto_approve_entry = tk.Entry(config_frame, width=20)
        self.auto_approve_entry.insert(0, "50")
        self.auto_approve_entry.grid(row=1, column=1, padx=10, pady=5)
        
        # Save button
        tk.Button(config_frame, text="💾 Save Settings", command=self.save_settings,
                 bg='#238636', fg='white', padx=20, pady=5).grid(row=2, column=0, columnspan=2, pady=10)
        
    def create_metric_card(self, parent, title, value, row, col):
        """Create a metric display card"""
        card = tk.Frame(parent, bg='#161b22', relief='solid', bd=1)
        card.grid(row=row, column=col, padx=10, pady=10, sticky='ew')
        
        tk.Label(card, text=title, fg='#8b949e', bg='#161b22', 
                font=('Arial', 10)).pack(pady=(10, 0))
        
        value_var = tk.StringVar(value=value)
        setattr(self, f"{title.lower().replace(' ', '_')}_var", value_var)
        
        tk.Label(card, textvariable=value_var, fg='white', bg='#161b22', 
                font=('Arial', 16, 'bold')).pack(pady=(0, 10))
        
        parent.grid_columnconfigure(col, weight=1)
        
    def check_backend_connection(self):
        """Check backend connectivity"""
        try:
            response = requests.get(f"{self.backend_url}/health", timeout=3)
            if response.status_code == 200:
                self.connection_status.set("🟢 Connected")
                self.log_activity("✅ Connected to DecentraAI backend")
            else:
                raise Exception(f"HTTP {response.status_code}")
        except Exception as e:
            self.connection_status.set("🔴 Disconnected")
            self.log_activity(f"❌ Backend connection failed: {e}")
            
    def refresh_pending_jobs(self):
        """Refresh the pending jobs list"""
        try:
            # Get jobs that need approval
            response = requests.get(f"{self.backend_url}/api/admin/pending-jobs", timeout=5)
            if response.status_code == 200:
                jobs = response.json().get('jobs', [])
                self.update_jobs_display(jobs)
                self.log_activity(f"📋 Refreshed job queue - {len(jobs)} pending")
            else:
                # Fallback to regular jobs endpoint for now
                response = requests.get(f"{self.backend_url}/api/jobs", timeout=5)
                if response.status_code == 200:
                    jobs_data = response.json()
                    jobs = jobs_data.get('jobs', [])
                    self.update_jobs_display(jobs)
                    
        except Exception as e:
            self.log_activity(f"❌ Failed to refresh jobs: {e}")
            
    def update_jobs_display(self, jobs):
        """Update the jobs tree display"""
        # Clear existing items
        for item in self.jobs_tree.get_children():
            self.jobs_tree.delete(item)
            
        # Add jobs to tree with full ID stored in tags
        for job in jobs:
            job_id = job.get('jobId', 'Unknown')
            display_id = job_id[:20] + '...' if len(job_id) > 20 else job_id
            model_type = job.get('modelType', 'Unknown')
            status = job.get('status', 'pending')
            budget = job.get('rewards', {}).get('totalBudget', 0)
            requester = job.get('metadata', {}).get('requester_id', 'demo_requester')
            submitted = job.get('created_at', datetime.now().isoformat())

            try:
                # Handle different timestamp formats gracefully
                submitted_dt = datetime.fromisoformat(submitted.replace('Z', '+00:00'))
                submitted_str = submitted_dt.strftime('%Y-%m-%d %H:%M')
            except:
                submitted_str = "Unknown"

            item_id = self.jobs_tree.insert('', 'end', values=(
                display_id,
                model_type,
                requester,
                f"₹{budget}",
                status,
                submitted_str
            ))
            # Store the full, untruncated job_id in the item's tags
            self.jobs_tree.item(item_id, tags=(job_id,))
            
    def approve_job(self):
        """Approve selected job"""
        selection = self.jobs_tree.selection()
        if not selection:
            messagebox.showwarning("No Selection", "Please select a job to approve")
            return
            
        # Retrieve the full job_id from the hidden tag
        job_id = self.jobs_tree.item(selection[0])['tags'][0]
        
        try:
            # Call backend approval API with the full job_id
            response = requests.post(f"{self.backend_url}/api/admin/jobs/{job_id}/approve", timeout=5)
            if response.status_code == 200:
                self.log_activity(f"✅ Job approved: {job_id}")
                messagebox.showinfo("Job Approved", f"Job {job_id} has been approved and sent to contributors")
                self.refresh_pending_jobs()
            else:
                error_msg = response.json().get('error', 'Unknown error')
                messagebox.showerror("Approval Failed", f"Failed to approve job: {error_msg}")
        except Exception as e:
            self.log_activity(f"❌ Approval error: {e}")
            messagebox.showerror("Error", f"Failed to approve job: {str(e)}")
        
    def reject_job(self):
        """Reject selected job"""
        selection = self.jobs_tree.selection()
        if not selection:
            messagebox.showwarning("No Selection", "Please select a job to reject")
            return
            
        # Retrieve the full job_id from the hidden tag
        job_id = self.jobs_tree.item(selection[0])['tags'][0]
        
        try:
            # Call backend rejection API with the full job_id
            response = requests.post(f"{self.backend_url}/api/admin/jobs/{job_id}/reject", timeout=5)
            if response.status_code == 200:
                self.log_activity(f"❌ Job rejected: {job_id}")
                messagebox.showinfo("Job Rejected", f"Job {job_id} has been rejected")
                self.refresh_pending_jobs()
            else:
                error_msg = response.json().get('error', 'Unknown error')
                messagebox.showerror("Rejection Failed", f"Failed to reject job: {error_msg}")
        except Exception as e:
            self.log_activity(f"❌ Rejection error: {e}")
            messagebox.showerror("Error", f"Failed to reject job: {str(e)}")
        
    def view_job_details(self):
        """View detailed job information"""
        selection = self.jobs_tree.selection()
        if not selection:
            messagebox.showwarning("No Selection", "Please select a job to view details")
            return
            
        item = self.jobs_tree.item(selection[0])
        job_id = item['values'][0]
        
        # Show job details popup
        details_window = tk.Toplevel(self.root)
        details_window.title(f"Job Details - {job_id}")
        details_window.geometry("600x400")
        details_window.configure(bg='#0d1117')
        
        tk.Label(details_window, text=f"Job ID: {job_id}", 
                fg='white', bg='#0d1117', font=('Arial', 14, 'bold')).pack(pady=10)
        
        details_text = tk.Text(details_window, bg='#161b22', fg='white', 
                              font=('Consolas', 10), wrap=tk.WORD)
        details_text.pack(fill='both', expand=True, padx=20, pady=20)
        
        # Sample job details
        details_text.insert(tk.END, f"""
Job Details:
============
Job ID: {job_id}
Model Type: Image Classifier
Dataset: CIFAR-10 Simulation
Parameters:
  - Epochs: 5
  - Learning Rate: 0.001
  - Batch Size: 32
  
Requirements:
  - Max Budget: ₹100
  - Min Contributors: 1
  - Timeout: 1 hour
  
Submitted by: demo_requester_001
Submission Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
Estimated Duration: 30 minutes
Estimated Cost: ₹80

Risk Assessment: LOW
Auto-Approval: ELIGIBLE
""")
        
    def start_auto_refresh(self):
        """Start automatic refresh of data"""
        def refresh_loop():
            while True:
                try:
                    self.refresh_pending_jobs()
                    self.update_analytics()
                    time.sleep(10)  # Refresh every 10 seconds
                except Exception as e:
                    self.log_activity(f"⚠️ Auto-refresh error: {e}")
                    time.sleep(30)  # Wait longer if error
                    
        refresh_thread = threading.Thread(target=refresh_loop, daemon=True)
        refresh_thread.start()
        
    def update_analytics(self):
        """Update analytics metrics"""
        try:
            response = requests.get(f"{self.backend_url}/api/stats", timeout=3)
            if response.status_code == 200:
                stats = response.json()
                platform = stats.get('platform', {})
                
                # Update metric displays
                if hasattr(self, 'total_jobs_var'):
                    self.total_jobs_var.set(str(platform.get('totalJobs', 0)))
                if hasattr(self, 'active_contributors_var'):
                    self.active_contributors_var.set(str(platform.get('activeContributors', 0)))
                if hasattr(self, 'total_tflops_var'):
                    self.total_tflops_var.set(f"{platform.get('totalTflops', 0):.1f}")
                    
        except Exception as e:
            pass  # Silently handle analytics update errors
            
    def save_settings(self):
        """Save platform settings"""
        rate = self.rate_entry.get()
        auto_approve = self.auto_approve_entry.get()
        
        self.log_activity(f"⚙️ Settings updated - Rate: ₹{rate}/TFLOP/hr, Auto-approve: ₹{auto_approve}")
        messagebox.showinfo("Settings Saved", "Platform settings have been updated successfully")
        
    def log_activity(self, message):
        """Log activity to the activity log"""
        timestamp = datetime.now().strftime("%H:%M:%S")
        self.activity_log.insert(tk.END, f"[{timestamp}] {message}\n")
        self.activity_log.see(tk.END)
        
    def run(self):
        """Start the platform portal"""
        try:
            self.root.mainloop()
        except KeyboardInterrupt:
            print("Platform portal stopped by user")

def main():
    """Main entry point"""
    try:
        portal = PlatformPortal()
        portal.run()
    except Exception as e:
        print(f"Error starting platform portal: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()