/**
 * Job Coordinator Service
 * Manages job assignment, monitoring, and coordination between contributors
 */

const Job = require('../models/Job');
const Contributor = require('../models/Contributor');
const { v4: uuidv4 } = require('uuid');

class JobCoordinator {
    constructor(io) {
        this.io = io;
        this.activeContributors = new Map(); // contributorId -> socket info
        this.jobAssignments = new Map(); // jobId -> contributor assignments
        this.isRunning = false;
    }
    
    /**
     * Start the job coordinator service
     */
    start() {
        if (this.isRunning) return;
        
        this.isRunning = true;
        console.log('🎯 Job Coordinator started');
        
        // Start background tasks
        this.startJobMonitoring();
        this.startContributorMonitoring();
        this.startJobAssignment();
    }
    
    /**
     * Stop the job coordinator service
     */
    stop() {
        this.isRunning = false;
        console.log('🎯 Job Coordinator stopped');
    }
    
    /**
     * Register a contributor with their socket connection
     */
    registerContributor(contributorId, socket) {
        this.activeContributors.set(contributorId, {
            socket,
            lastSeen: new Date(),
            status: 'online'
        });
        
        console.log(`👤 Contributor registered: ${contributorId}`);
        
        // Try to assign available jobs
        this.tryAssignJobsToContributor(contributorId);
    }
    
    /**
     * Handle contributor disconnection
     */
    handleContributorDisconnect(socketId) {
        // Find contributor by socket ID
        for (const [contributorId, info] of this.activeContributors.entries()) {
            if (info.socket.id === socketId) {
                this.activeContributors.delete(contributorId);
                
                // Update contributor status in database
                Contributor.updateOne(
                    { contributorId },
                    { status: 'offline', lastSeen: new Date() }
                ).catch(console.error);
                
                console.log(`👤 Contributor disconnected: ${contributorId}`);
                break;
            }
        }
    }
    
    /**
     * Update contributor status
     */
    updateContributorStatus(contributorId, statusData) {
        const contributor = this.activeContributors.get(contributorId);
        if (contributor) {
            contributor.lastSeen = new Date();
            contributor.status = statusData.active_jobs?.length > 0 ? 'training' : 'idle';
            contributor.availableTflops = statusData.available_tflops;
        }
    }
    
    /**
     * Create a new job
     */
    async createJob(jobData) {
        try {
            const jobId = `job_${Date.now()}_${Math.random().toString(36).substr(2, 9)}`;
            
            const job = new Job({
                jobId,
                modelType: jobData.modelType,
                parameters: jobData.parameters || {},
                datasetInfo: jobData.datasetInfo || { type: 'synthetic_regression' },
                requirements: {
                    minTflops: jobData.requirements?.minTflops || 1.0,
                    estimatedDuration: jobData.requirements?.estimatedDuration || 60,
                    maxContributors: jobData.requirements?.maxContributors || 5
                },
                rewards: {
                    ratePerTflopHour: jobData.rewards?.ratePerTflopHour || 8.0,
                    totalBudget: jobData.rewards?.totalBudget || 100,
                    bonusForEarlyCompletion: jobData.rewards?.bonusForEarlyCompletion || 0
                },
                requester: jobData.requester,
                metadata: jobData.metadata || {},
                status: 'approved' // Auto-approve for MVP
            });
            
            await job.save();
            
            console.log(`📋 Job created: ${jobId} (${job.modelType})`);
            return job;
            
        } catch (error) {
            console.error('Error creating job:', error);
            return null;
        }
    }
    
    /**
     * Try to assign jobs to a specific contributor
     */
    async tryAssignJobsToContributor(contributorId) {
        try {
            const contributor = await Contributor.findOne({ contributorId });
            if (!contributor || !contributor.isAvailable()) {
                return;
            }
            
            // Find suitable jobs
            const availableJobs = await Job.findAvailableJobs();
            
            for (const job of availableJobs) {
                if (job.canAssignContributor(contributor) && 
                    contributor.canAcceptJob(job.requirements.minTflops)) {
                    
                    // Check contributor preferences
                    if (contributor.preferences.autoAcceptJobs) {
                        await this.assignJobToContributor(job.jobId, contributorId);
                        break; // Only assign one job at a time
                    } else {
                        // Send job offer to contributor
                        this.sendJobOffer(contributorId, job);
                    }
                }
            }
            
        } catch (error) {
            console.error('Error assigning jobs to contributor:', error);
        }
    }
    
    /**
     * Assign contributors to a specific job
     */
    async assignContributorsToJob(jobId) {
        try {
            const job = await Job.findOne({ jobId });
            if (!job || job.status !== 'approved') {
                return;
            }
            
            // Find available contributors
            const availableContributors = await Contributor.findAvailable(job.requirements.minTflops);
            
            let assignedCount = 0;
            const maxToAssign = Math.min(
                job.requirements.maxContributors - job.contributors.length,
                3 // Don't assign too many at once
            );
            
            for (const contributor of availableContributors) {
                if (assignedCount >= maxToAssign) break;
                
                if (job.canAssignContributor(contributor) && 
                    contributor.canAcceptJob(job.requirements.minTflops)) {
                    
                    if (contributor.preferences.autoAcceptJobs) {
                        await this.assignJobToContributor(jobId, contributor.contributorId);
                        assignedCount++;
                    } else {
                        this.sendJobOffer(contributor.contributorId, job);
                    }
                }
            }
            
            console.log(`📋 Assigned ${assignedCount} contributors to job ${jobId}`);
            
        } catch (error) {
            console.error('Error assigning contributors to job:', error);
        }
    }
    
    /**
     * Assign a specific job to a specific contributor
     */
    async assignJobToContributor(jobId, contributorId) {
        try {
            const job = await Job.findOne({ jobId });
            const contributor = await Contributor.findOne({ contributorId });
            
            if (!job || !contributor) {
                return false;
            }
            
            // Assign contributor to job
            const assigned = job.assignContributor(contributorId, contributor.availableTflops);
            if (!assigned) {
                return false;
            }
            
            // Update contributor status
            contributor.status = 'training';
            contributor.activeJobs.push({
                jobId: job.jobId,
                startTime: new Date(),
                estimatedEndTime: new Date(Date.now() + job.requirements.estimatedDuration * 60000)
            });
            
            await Promise.all([job.save(), contributor.save()]);
            
            // Send job assignment to contributor
            const contributorInfo = this.activeContributors.get(contributorId);
            if (contributorInfo) {
                contributorInfo.socket.emit('job_assigned', {
                    job_id: job.jobId,
                    model_type: job.modelType,
                    dataset_chunk: 'simulated_data', // In production, provide actual data
                    parameters: job.parameters,
                    estimated_duration: job.requirements.estimatedDuration,
                    reward_rate: job.rewards.ratePerTflopHour
                });
            }
            
            // Notify requester if subscribed
            this.io.to(`job_${jobId}`).emit('job_update', {
                job_id: jobId,
                event: 'contributor_assigned',
                contributor_id: contributorId,
                contributors_count: job.contributors.length
            });
            
            console.log(`✅ Assigned job ${jobId} to contributor ${contributorId}`);
            return true;
            
        } catch (error) {
            console.error('Error in job assignment:', error);
            return false;
        }
    }
    
    /**
     * Send job offer to contributor
     */
    sendJobOffer(contributorId, job) {
        const contributorInfo = this.activeContributors.get(contributorId);
        if (contributorInfo) {
            contributorInfo.socket.emit('job_offer', {
                job_id: job.jobId,
                model_type: job.modelType,
                estimated_duration: job.requirements.estimatedDuration,
                reward_rate: job.rewards.ratePerTflopHour,
                min_tflops: job.requirements.minTflops,
                expires_at: new Date(Date.now() + 5 * 60 * 1000).toISOString() // 5 minutes
            });
        }
    }
    
    /**
     * Handle job completion
     */
    async handleJobCompletion(jobId, contributorId, results, computationTime, tflopsUsed) {
        try {
            const job = await Job.findOne({ jobId });
            const contributor = await Contributor.findOne({ contributorId });
            
            if (!job || !contributor) {
                return false;
            }
            
            // Update contributor progress to 100%
            job.updateContributorProgress(contributorId, 100, results.training_metrics || {});
            
            // Update contributor statistics
            const contributorIndex = job.contributors.findIndex(c => c.contributorId === contributorId);
            if (contributorIndex !== -1) {
                job.contributors[contributorIndex].status = 'completed';
                job.contributors[contributorIndex].tflopsUsed = tflopsUsed || 0;
                job.contributors[contributorIndex].hoursWorked = computationTime || 0;
                
                // Calculate earnings
                const earnings = job.calculateEarnings(contributorId);
                
                // Update contributor
                contributor.updateStatistics(tflopsUsed || 0, computationTime || 0, true);
                contributor.updateEarnings(earnings, 'pending');
                contributor.activeJobs = contributor.activeJobs.filter(j => j.jobId !== jobId);
                contributor.status = 'idle';
            }
            
            // Store results
            if (results) {
                job.results.finalMetrics = results.final_metrics || {};
                job.results.trainingHistory = results.training_history || {};
            }
            
            // Update overall job progress
            job.updateJobProgress();
            
            await Promise.all([job.save(), contributor.save()]);
            
            // Notify about job completion
            this.io.to(`job_${jobId}`).emit('job_update', {
                job_id: jobId,
                event: 'job_completed',
                contributor_id: contributorId,
                progress: job.progress.percentage,
                status: job.status
            });
            
            console.log(`✅ Job ${jobId} completed by contributor ${contributorId}`);
            return true;
            
        } catch (error) {
            console.error('Error handling job completion:', error);
            return false;
        }
    }
    
    /**
     * Handle job failure
     */
    async handleJobFailure(jobId, contributorId, errorMessage, partialResults) {
        try {
            const job = await Job.findOne({ jobId });
            const contributor = await Contributor.findOne({ contributorId });
            
            if (!job || !contributor) {
                return false;
            }
            
            // Update contributor status
            const contributorIndex = job.contributors.findIndex(c => c.contributorId === contributorId);
            if (contributorIndex !== -1) {
                job.contributors[contributorIndex].status = 'failed';
            }
            
            // Update contributor statistics
            contributor.updateStatistics(0, 0, false); // Failed job
            contributor.activeJobs = contributor.activeJobs.filter(j => j.jobId !== jobId);
            contributor.status = 'idle';
            
            await Promise.all([job.save(), contributor.save()]);
            
            // Try to reassign to another contributor
            this.assignContributorsToJob(jobId);
            
            // Notify about failure
            this.io.to(`job_${jobId}`).emit('job_update', {
                job_id: jobId,
                event: 'contributor_failed',
                contributor_id: contributorId,
                error: errorMessage
            });
            
            console.log(`❌ Job ${jobId} failed for contributor ${contributorId}: ${errorMessage}`);
            return true;
            
        } catch (error) {
            console.error('Error handling job failure:', error);
            return false;
        }
    }
    
    /**
     * Background job monitoring
     */
    startJobMonitoring() {
        setInterval(async () => {
            if (!this.isRunning) return;
            
            try {
                // Check for stuck jobs
                const stuckJobs = await Job.find({
                    status: 'in_progress',
                    'timing.startedAt': { 
                        $lt: new Date(Date.now() - 2 * 60 * 60 * 1000) // 2 hours ago
                    }
                });
                
                for (const job of stuckJobs) {
                    console.log(`⚠️  Stuck job detected: ${job.jobId}`);
                    // Could implement recovery logic here
                }
                
                // Check for completed jobs that need cleanup
                const completedJobs = await Job.find({
                    status: 'completed',
                    'timing.completedAt': {
                        $lt: new Date(Date.now() - 24 * 60 * 60 * 1000) // 24 hours ago
                    }
                });
                
                // Could implement cleanup logic here
                
            } catch (error) {
                console.error('Job monitoring error:', error);
            }
        }, 60000); // Every minute
    }
    
    /**
     * Background contributor monitoring
     */
    startContributorMonitoring() {
        setInterval(async () => {
            if (!this.isRunning) return;
            
            try {
                // Check for offline contributors
                const now = new Date();
                const offlineThreshold = new Date(now.getTime() - 5 * 60 * 1000); // 5 minutes
                
                await Contributor.updateMany(
                    { 
                        lastSeen: { $lt: offlineThreshold },
                        status: { $ne: 'offline' }
                    },
                    { status: 'offline' }
                );
                
                // Clean up active contributors map
                for (const [contributorId, info] of this.activeContributors.entries()) {
                    if (info.lastSeen < offlineThreshold) {
                        this.activeContributors.delete(contributorId);
                    }
                }
                
            } catch (error) {
                console.error('Contributor monitoring error:', error);
            }
        }, 30000); // Every 30 seconds
    }
    
    /**
     * Background job assignment
     */
    startJobAssignment() {
        setInterval(async () => {
            if (!this.isRunning) return;
            
            try {
                // Find approved jobs that need contributors
                const jobsNeedingContributors = await Job.find({
                    status: 'approved',
                    $expr: { 
                        $lt: [{ $size: '$contributors' }, '$requirements.maxContributors']
                    }
                });
                
                for (const job of jobsNeedingContributors) {
                    await this.assignContributorsToJob(job.jobId);
                }
                
            } catch (error) {
                console.error('Job assignment error:', error);
            }
        }, 30000); // Every 30 seconds
    }
}

module.exports = JobCoordinator;