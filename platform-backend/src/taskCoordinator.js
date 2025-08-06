/**
 * DecentraAI Task Coordinator
 *
 * This module is the tactical core of the job processing pipeline. It receives a single, approved job
 * from the Job Distributor and is responsible for its complete execution lifecycle.
 *
 * Responsibilities:
 * 1.  **Task Decomposition:** Breaks down a high-level ML job (e.g., "train a model for 10 epochs")
 *     into small, independent tasks (e.g., "process data chunk #53 for epoch 2").
 * 2.  **Contributor Assignment:** Intelligently assigns these tasks to available and qualified
 *     contributors based on their capabilities (TFLOPs), reputation, and current status.
 * 3.  **Real-time Monitoring:** Tracks the progress of each individual task, handling timeouts,
 *     failures, and disconnections.
 * 4.  **Failure Handling:** Re-queues tasks if a contributor fails to complete them, ensuring job resilience.
 * 5.  **Interaction with Verifiers:** Submits completed task results to the verification system before
 *     marking them as complete.
 */

class TaskCoordinator {
    constructor(job, contributors, jobQueues) {
        this.job = job; // The specific job this coordinator instance is managing
        this.contributors = contributors; // A map of all active contributors
        this.jobQueues = jobQueues; // Access to global job queues for state changes

        this.taskQueue = [];
        this.completedTasks = [];
        this.isRunning = false;

        console.log(`🚀 Task Coordinator created for Job ID: ${this.job.job_id}`);
        this.decomposeJobIntoTasks();
    }

    /**
     * Breaks the main job into smaller, assignable tasks.
     * The nature of tasks depends on the job type (e.g., training epochs, data processing).
     */
    decomposeJobIntoTasks() {
        console.log(`[${this.job.job_id}] Decomposing job into tasks...`);
        const epochs = this.job.parameters.epochs || 5;
        const numDataChunks = 10; // Simulate splitting the dataset into 10 chunks

        for (let epoch = 1; epoch <= epochs; epoch++) {
            for (let chunkId = 1; chunkId <= numDataChunks; chunkId++) {
                const taskId = `task_${this.job.job_id}_e${epoch}_c${chunkId}`;
                this.taskQueue.push({
                    id: taskId,
                    jobId: this.job.job_id,
                    epoch: epoch,
                    chunkId: chunkId,
                    status: 'pending',
                    attempts: 0
                });
            }
        }
        console.log(`[${this.job.job_id}] Created ${this.taskQueue.length} tasks.`);
    }

    /**
     * Starts the task assignment loop for this job.
     */
    start() {
        this.isRunning = true;
        this.assignTasks();
        console.log(`[${this.job.job_id}] Task Coordinator started.`);
    }

    /**
     * Stops the task assignment loop.
     */
    stop() {
        this.isRunning = false;
        console.log(`[${this.job.job_id}] Task Coordinator stopped.`);
    }

    /**
     * The core loop that assigns pending tasks to available contributors.
     */
    assignTasks() {
        if (!this.isRunning) return;

        // Simple assignment logic: find a pending task and an available contributor
        const pendingTask = this.taskQueue.find(t => t.status === 'pending');
        if (!pendingTask) {
            if (this.completedTasks.length === (this.job.parameters.epochs || 5) * 10) {
                this.finishJob();
            }
            // No pending tasks, wait and check again
            setTimeout(() => this.assignTasks(), 2000);
            return;
        }

        // Find an available contributor (simplified for now)
        const availableContributor = this.findAvailableContributor();

        if (availableContributor) {
            pendingTask.status = 'assigned';
            pendingTask.contributorId = availableContributor.id;
            pendingTask.assignedAt = Date.now();
            pendingTask.attempts++;

            console.log(`[${this.job.job_id}] Assigning task ${pendingTask.id} to contributor ${availableContributor.id}`);

            // Simulate the contributor working on the task
            this.simulateTaskExecution(pendingTask);
        }

        // Continue the assignment loop
        setTimeout(() => this.assignTasks(), 500); // Check for new tasks/contributors every 0.5s
    }

    /**
     * Finds a contributor who is not currently assigned a task for this job.
     * In a real system, this would be much more complex, checking load, reputation, etc.
     */
    findAvailableContributor() {
        // This is a placeholder. A real implementation would need a way to see which contributors are busy.
        // For now, just pick a random active one.
        const activeContributorIds = Array.from(this.contributors.keys());
        if (activeContributorIds.length > 0) {
            const randomId = activeContributorIds[Math.floor(Math.random() * activeContributorIds.length)];
            return this.contributors.get(randomId);
        }
        return null;
    }

    /**
     * Simulates a contributor executing a task and reporting back.
     * @param {object} task - The task being executed.
     */
    simulateTaskExecution(task) {
        const executionTime = 2000 + Math.random() * 3000; // Simulate 2-5 seconds of work
        setTimeout(() => {
            // Simulate success/failure
            const isSuccess = Math.random() > 0.1; // 90% success rate

            if (isSuccess) {
                console.log(`[${this.job.job_id}] ✅ Task ${task.id} completed successfully by ${task.contributorId}.`);
                task.status = 'completed';
                this.completedTasks.push(task);
            } else {
                console.log(`[${this.job.job_id}] ❌ Task ${task.id} failed by ${task.contributorId}. Re-queuing.`);
                task.status = 'pending'; // Re-queue the task
                task.contributorId = null;
            }
        }, executionTime);
    }

    /**
     * Finalizes the job once all tasks are complete.
     */
    finishJob() {
        this.stop();
        this.job.status = 'completed';
        this.job.completed_at = new Date().toISOString();

        // Move from in-progress to completed
        const jobIndex = this.jobQueues.inProgressJobs.findIndex(j => j.job_id === this.job.job_id);
        if (jobIndex > -1) {
            this.jobQueues.inProgressJobs.splice(jobIndex, 1);
        }
        this.jobQueues.completedJobs.push(this.job);

        console.log(`🎉 Job ${this.job.job_id} finished! All ${this.completedTasks.length} tasks completed.`);
    }
}

module.exports = TaskCoordinator;
