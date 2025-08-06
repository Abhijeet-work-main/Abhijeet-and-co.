"""
Earnings Tracker - Tracks contributor earnings and payment history
Manages TFLOP-based reward calculations
"""

import logging
import sqlite3
import json
import time
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, asdict
from datetime import datetime, timedelta
import threading

@dataclass
class EarningRecord:
    job_id: str
    start_time: float
    end_time: float
    tflops_used: float
    rate_per_tflop_hour: float
    earnings: float
    model_type: str
    status: str  # 'pending', 'confirmed', 'paid'
    transaction_id: Optional[str] = None

@dataclass
class PaymentRecord:
    payment_id: str
    amount: float
    payment_method: str  # 'bank_transfer', 'crypto', 'platform_credit'
    timestamp: float
    status: str  # 'pending', 'processing', 'completed', 'failed'
    earnings_included: List[str]  # List of job IDs included in this payment

class EarningsTracker:
    """Track and manage contributor earnings"""
    
    def __init__(self, db_path: str = "earnings.db"):
        self.logger = logging.getLogger(__name__)
        self.db_path = db_path
        self.lock = threading.Lock()
        
        # Initialize database
        self._init_database()
        
        # Current session tracking
        self.session_start = time.time()
        self.session_earnings = 0.0
        self.session_tflops = 0.0
        
        self.logger.info("Earnings tracker initialized")
        
    def _init_database(self):
        """Initialize SQLite database for earnings tracking"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            # Earnings table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS earnings (
                    job_id TEXT PRIMARY KEY,
                    start_time REAL NOT NULL,
                    end_time REAL NOT NULL,
                    tflops_used REAL NOT NULL,
                    rate_per_tflop_hour REAL NOT NULL,
                    earnings REAL NOT NULL,
                    model_type TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'pending',
                    transaction_id TEXT,
                    created_at REAL NOT NULL DEFAULT (strftime('%s', 'now'))
                )
            """)
            
            # Payments table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS payments (
                    payment_id TEXT PRIMARY KEY,
                    amount REAL NOT NULL,
                    payment_method TEXT NOT NULL,
                    timestamp REAL NOT NULL,
                    status TEXT NOT NULL DEFAULT 'pending',
                    earnings_included TEXT NOT NULL,  -- JSON array of job IDs
                    created_at REAL NOT NULL DEFAULT (strftime('%s', 'now'))
                )
            """)
            
            # Session stats table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS session_stats (
                    date TEXT PRIMARY KEY,
                    total_earnings REAL NOT NULL DEFAULT 0,
                    total_tflops REAL NOT NULL DEFAULT 0,
                    total_hours REAL NOT NULL DEFAULT 0,
                    jobs_completed INTEGER NOT NULL DEFAULT 0
                )
            """)
            
            conn.commit()
            
    def record_job_earnings(self, 
                          job_id: str,
                          start_time: float,
                          end_time: float,
                          tflops_used: float,
                          rate_per_tflop_hour: float,
                          model_type: str) -> float:
        """Record earnings for a completed job"""
        
        # Calculate earnings
        duration_hours = (end_time - start_time) / 3600
        earnings = tflops_used * rate_per_tflop_hour * duration_hours
        
        with self.lock:
            try:
                with sqlite3.connect(self.db_path) as conn:
                    cursor = conn.cursor()
                    
                    cursor.execute("""
                        INSERT OR REPLACE INTO earnings 
                        (job_id, start_time, end_time, tflops_used, rate_per_tflop_hour, 
                         earnings, model_type, status)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """, (job_id, start_time, end_time, tflops_used, rate_per_tflop_hour,
                          earnings, model_type, 'pending'))
                    
                    conn.commit()
                    
                # Update session stats
                self.session_earnings += earnings
                self.session_tflops += tflops_used
                
                self.logger.info(f"Recorded earnings: ₹{earnings:.2f} for job {job_id}")
                return earnings
                
            except Exception as e:
                self.logger.error(f"Error recording earnings: {e}")
                return 0.0
                
    def get_current_earnings(self) -> float:
        """Get current session earnings"""
        with self.lock:
            try:
                with sqlite3.connect(self.db_path) as conn:
                    cursor = conn.cursor()
                    
                    # Get today's earnings
                    today = datetime.now().strftime('%Y-%m-%d')
                    cursor.execute("""
                        SELECT SUM(earnings) FROM earnings 
                        WHERE date(start_time, 'unixepoch') = ?
                    """, (today,))
                    
                    result = cursor.fetchone()
                    return result[0] or 0.0
                    
            except Exception as e:
                self.logger.error(f"Error getting current earnings: {e}")
                return 0.0
                
    def get_total_earnings(self) -> float:
        """Get total lifetime earnings"""
        with self.lock:
            try:
                with sqlite3.connect(self.db_path) as conn:
                    cursor = conn.cursor()
                    
                    cursor.execute("SELECT SUM(earnings) FROM earnings")
                    result = cursor.fetchone()
                    return result[0] or 0.0
                    
            except Exception as e:
                self.logger.error(f"Error getting total earnings: {e}")
                return 0.0
                
    def get_pending_earnings(self) -> float:
        """Get earnings not yet paid out"""
        with self.lock:
            try:
                with sqlite3.connect(self.db_path) as conn:
                    cursor = conn.cursor()
                    
                    cursor.execute("""
                        SELECT SUM(earnings) FROM earnings 
                        WHERE status IN ('pending', 'confirmed')
                    """)
                    result = cursor.fetchone()
                    return result[0] or 0.0
                    
            except Exception as e:
                self.logger.error(f"Error getting pending earnings: {e}")
                return 0.0
                
    def get_earnings_history(self, days: int = 30) -> List[EarningRecord]:
        """Get earnings history for specified number of days"""
        with self.lock:
            try:
                cutoff_time = time.time() - (days * 24 * 3600)
                
                with sqlite3.connect(self.db_path) as conn:
                    cursor = conn.cursor()
                    
                    cursor.execute("""
                        SELECT job_id, start_time, end_time, tflops_used, 
                               rate_per_tflop_hour, earnings, model_type, 
                               status, transaction_id
                        FROM earnings 
                        WHERE start_time >= ?
                        ORDER BY start_time DESC
                    """, (cutoff_time,))
                    
                    records = []
                    for row in cursor.fetchall():
                        record = EarningRecord(
                            job_id=row[0],
                            start_time=row[1],
                            end_time=row[2],
                            tflops_used=row[3],
                            rate_per_tflop_hour=row[4],
                            earnings=row[5],
                            model_type=row[6],
                            status=row[7],
                            transaction_id=row[8]
                        )
                        records.append(record)
                        
                    return records
                    
            except Exception as e:
                self.logger.error(f"Error getting earnings history: {e}")
                return []
                
    def get_daily_stats(self, days: int = 7) -> Dict[str, List]:
        """Get daily earnings statistics"""
        with self.lock:
            try:
                cutoff_time = time.time() - (days * 24 * 3600)
                
                with sqlite3.connect(self.db_path) as conn:
                    cursor = conn.cursor()
                    
                    cursor.execute("""
                        SELECT date(start_time, 'unixepoch') as date,
                               SUM(earnings) as daily_earnings,
                               SUM(tflops_used) as daily_tflops,
                               COUNT(*) as jobs_count,
                               AVG(rate_per_tflop_hour) as avg_rate
                        FROM earnings 
                        WHERE start_time >= ?
                        GROUP BY date(start_time, 'unixepoch')
                        ORDER BY date
                    """, (cutoff_time,))
                    
                    dates = []
                    earnings = []
                    tflops = []
                    jobs = []
                    rates = []
                    
                    for row in cursor.fetchall():
                        dates.append(row[0])
                        earnings.append(row[1] or 0)
                        tflops.append(row[2] or 0)
                        jobs.append(row[3] or 0)
                        rates.append(row[4] or 0)
                        
                    return {
                        'dates': dates,
                        'earnings': earnings,
                        'tflops': tflops,
                        'jobs': jobs,
                        'rates': rates
                    }
                    
            except Exception as e:
                self.logger.error(f"Error getting daily stats: {e}")
                return {'dates': [], 'earnings': [], 'tflops': [], 'jobs': [], 'rates': []}
                
    def update_earning_status(self, job_id: str, status: str, transaction_id: Optional[str] = None):
        """Update the status of an earning record"""
        with self.lock:
            try:
                with sqlite3.connect(self.db_path) as conn:
                    cursor = conn.cursor()
                    
                    if transaction_id:
                        cursor.execute("""
                            UPDATE earnings 
                            SET status = ?, transaction_id = ?
                            WHERE job_id = ?
                        """, (status, transaction_id, job_id))
                    else:
                        cursor.execute("""
                            UPDATE earnings 
                            SET status = ?
                            WHERE job_id = ?
                        """, (status, job_id))
                        
                    conn.commit()
                    self.logger.info(f"Updated earning status for {job_id}: {status}")
                    
            except Exception as e:
                self.logger.error(f"Error updating earning status: {e}")
                
    def record_payment(self, 
                      payment_id: str,
                      amount: float,
                      payment_method: str,
                      job_ids: List[str]) -> bool:
        """Record a payment transaction"""
        with self.lock:
            try:
                with sqlite3.connect(self.db_path) as conn:
                    cursor = conn.cursor()
                    
                    # Record payment
                    cursor.execute("""
                        INSERT INTO payments 
                        (payment_id, amount, payment_method, timestamp, 
                         status, earnings_included)
                        VALUES (?, ?, ?, ?, ?, ?)
                    """, (payment_id, amount, payment_method, time.time(),
                          'pending', json.dumps(job_ids)))
                    
                    # Update earning records
                    for job_id in job_ids:
                        cursor.execute("""
                            UPDATE earnings 
                            SET status = 'paid', transaction_id = ?
                            WHERE job_id = ?
                        """, (payment_id, job_id))
                        
                    conn.commit()
                    self.logger.info(f"Recorded payment: ₹{amount:.2f} ({payment_id})")
                    return True
                    
            except Exception as e:
                self.logger.error(f"Error recording payment: {e}")
                return False
                
    def get_payment_history(self) -> List[PaymentRecord]:
        """Get payment history"""
        with self.lock:
            try:
                with sqlite3.connect(self.db_path) as conn:
                    cursor = conn.cursor()
                    
                    cursor.execute("""
                        SELECT payment_id, amount, payment_method, timestamp,
                               status, earnings_included
                        FROM payments 
                        ORDER BY timestamp DESC
                    """)
                    
                    payments = []
                    for row in cursor.fetchall():
                        payment = PaymentRecord(
                            payment_id=row[0],
                            amount=row[1],
                            payment_method=row[2],
                            timestamp=row[3],
                            status=row[4],
                            earnings_included=json.loads(row[5])
                        )
                        payments.append(payment)
                        
                    return payments
                    
            except Exception as e:
                self.logger.error(f"Error getting payment history: {e}")
                return []
                
    def get_summary_stats(self) -> Dict[str, Any]:
        """Get comprehensive earnings summary"""
        try:
            total_earnings = self.get_total_earnings()
            pending_earnings = self.get_pending_earnings()
            current_earnings = self.get_current_earnings()
            
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                
                # Get job counts
                cursor.execute("SELECT COUNT(*) FROM earnings")
                total_jobs = cursor.fetchone()[0]
                
                cursor.execute("SELECT COUNT(*) FROM earnings WHERE status = 'pending'")
                pending_jobs = cursor.fetchone()[0]
                
                # Get total TFLOPs
                cursor.execute("SELECT SUM(tflops_used) FROM earnings")
                total_tflops = cursor.fetchone()[0] or 0
                
                # Get average rate
                cursor.execute("SELECT AVG(rate_per_tflop_hour) FROM earnings")
                avg_rate = cursor.fetchone()[0] or 0
                
                # Get total hours
                cursor.execute("""
                    SELECT SUM((end_time - start_time) / 3600.0) FROM earnings
                """)
                total_hours = cursor.fetchone()[0] or 0
                
            return {
                'total_earnings': total_earnings,
                'pending_earnings': pending_earnings,
                'current_earnings': current_earnings,
                'total_jobs': total_jobs,
                'pending_jobs': pending_jobs,
                'total_tflops': total_tflops,
                'total_hours': total_hours,
                'average_rate': avg_rate,
                'average_earnings_per_hour': total_earnings / max(total_hours, 1)
            }
            
        except Exception as e:
            self.logger.error(f"Error getting summary stats: {e}")
            return {}
            
    def export_earnings_csv(self, filename: str = None) -> str:
        """Export earnings to CSV file"""
        if not filename:
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            filename = f"earnings_export_{timestamp}.csv"
            
        try:
            import csv
            
            records = self.get_earnings_history(365)  # Last year
            
            with open(filename, 'w', newline='', encoding='utf-8') as csvfile:
                fieldnames = [
                    'job_id', 'start_time', 'end_time', 'duration_hours',
                    'tflops_used', 'rate_per_tflop_hour', 'earnings',
                    'model_type', 'status', 'transaction_id'
                ]
                
                writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
                writer.writeheader()
                
                for record in records:
                    duration_hours = (record.end_time - record.start_time) / 3600
                    writer.writerow({
                        'job_id': record.job_id,
                        'start_time': datetime.fromtimestamp(record.start_time).isoformat(),
                        'end_time': datetime.fromtimestamp(record.end_time).isoformat(),
                        'duration_hours': f"{duration_hours:.2f}",
                        'tflops_used': f"{record.tflops_used:.2f}",
                        'rate_per_tflop_hour': f"{record.rate_per_tflop_hour:.2f}",
                        'earnings': f"{record.earnings:.2f}",
                        'model_type': record.model_type,
                        'status': record.status,
                        'transaction_id': record.transaction_id or ''
                    })
                    
            self.logger.info(f"Earnings exported to {filename}")
            return filename
            
        except Exception as e:
            self.logger.error(f"Error exporting earnings: {e}")
            return ""

def main():
    """Test the earnings tracker"""
    logging.basicConfig(level=logging.INFO)
    
    tracker = EarningsTracker("test_earnings.db")
    
    # Test recording earnings
    job_id = f"test_job_{int(time.time())}"
    start_time = time.time() - 3600  # 1 hour ago
    end_time = time.time()
    tflops_used = 2.5
    rate = 8.0
    
    earnings = tracker.record_job_earnings(
        job_id=job_id,
        start_time=start_time,
        end_time=end_time,
        tflops_used=tflops_used,
        rate_per_tflop_hour=rate,
        model_type="image_classifier"
    )
    
    print(f"Recorded earnings: ₹{earnings:.2f}")
    
    # Test getting stats
    stats = tracker.get_summary_stats()
    print(f"Summary stats: {stats}")
    
    # Test history
    history = tracker.get_earnings_history(7)
    print(f"Found {len(history)} earnings records")
    
    # Clean up test database
    import os
    if os.path.exists("test_earnings.db"):
        os.remove("test_earnings.db")

if __name__ == "__main__":
    main()