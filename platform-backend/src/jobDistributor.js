/**
 * DecentraAI Job Distributor
 * 
 * This module is responsible for the high-level management of approved ML training jobs.
 * It acts as the "strategist" in the pipeline, deciding which job to process next
 * and handing it off to the tactical components (Task Coordinator and Dataset Handler).
 * 
 * Responsibilities:
 * 1. Monitors the queue of approved jobs.
 * 2. Selects the next job to be processed based on a prioritization scheme (e.g., FIFO, budget, requester reputation).
 * 3. Initiates the job processing by notifying other services.
 * 4. Moves the job from the 'approved' state to 'in_progress'.
 */

class JobDistributor {
    constructor(jobQueues) {
        this.jobQueues = jobQueues; // { approvedJobQueue, inProgressJobs, ... }
        this.isRunning = false;
        this.intervalId = null;
        console.log("🚀 Job Distributor initialized.");
    }

    /**
     * Starts the job distribution service, periodically checking for new jobs.
     * @param {number} interval - The interval in milliseconds to check for new jobs.
     */
    start(interval = 5000) { // Check every 5 seconds
        if (this.isRunning) {
            console.log("Job Distributor is already running.");
            return;
        }
        this.isRunning = true;
        this.intervalId = setInterval(() => this.processNextJob(), interval);
        console.log(`✅ Job Distributor started. Checking for approved jobs every ${interval / 1000} seconds.`);
    }

    /**
     * Stops the job distribution service.
     */
    stop() {
        if (!this.isRunning) {
            console.log("Job Distributor is not running.");
            return;
        }
        clearInterval(this.intervalId);
        this.isRunning = false;
        console.log("🛑 Job Distributor stopped.");
    }

    /**
     * The core logic of the distributor. It checks the approved queue and processes one job.
     */
    processNextJob() {
        if (this.jobQueues.approvedJobQueue.length === 0) {
            // No jobs to process
            return;
        }

        console.log(`🧠 Job Distributor checking queue. Found ${this.jobQueues.approvedJobQueue.length} approved jobs.`);

        // 1. Select the next job (using a simple FIFO strategy for now)
        const jobToProcess = this.jobQueues.approvedJobQueue.shift(); // Takes the first job from the queue

        // 2. Update the job's status and move it to the in-progress queue
        jobToProcess.status = 'in_progress';
        jobToProcess.started_at = new Date().toISOString();
        this.jobQueues.inProgressJobs.push(jobToProcess);

        console.log(`🚀 Distributing job ${jobToProcess.job_id}. Status changed to 'in_progress'.`);

        // 3. Hand off to other components (simulation for now)
        this.initiateTaskCoordination(jobToProcess);
        this.initiateDatasetHandling(jobToProcess);
    }

    /**
     * Simulates handing off the job to the Task Coordinator.
     * In a real system, this would likely be an event emission or an API call.
     * @param {object} job - The job to be coordinated.
     */
    initiateTaskCoordination(job) {
        console.log(`  -> 📞 Notifying Task Coordinator for job ${job.job_id}.`);
        // TODO: Implement actual call to TaskCoordinator module
    }

    /**
     * Simulates handing off the job to the Dataset Handler.
     * @param {object} job - The job whose dataset needs handling.
     */
    initiateDatasetHandling(job) {
        console.log(`  -> 🚚 Notifying Dataset Handler for job ${job.job_id}.`);
        // TODO: Implement actual call to DatasetHandler module
    }
}

module.exports = JobDistributor;
