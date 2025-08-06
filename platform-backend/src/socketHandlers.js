/**
 * Socket.IO Event Handlers
 * Manages real-time communication with contributors and requesters
 */

const Contributor = require('../models/Contributor');
const Job = require('../models/Job');

class SocketHandlers {
    
    /**
     * Setup contributor-related socket event handlers
     */
    static setupContributorHandlers(socket, jobCoordinator) {
        
        // Contributor authentication
        socket.on('authenticate', async (data) => {
            try {
                const { contributor_id, gpu_info, system_info } = data;
                
                if (!contributor_id) {
                    socket.emit('auth_error', { message: 'Contributor ID required' });
                    return;
                }
                
                // Find or update contributor
                let contributor = await Contributor.findOne({ contributorId: contributor_id });
                
                if (!contributor) {
                    // Create new contributor if not exists
                    contributor = new Contributor({
                        contributorId: contributor_id,
                        gpuInfo: gpu_info || { totalTflops: 0, gpuCount: 0, gpuModels: [] },
                        systemInfo: system_info || {},
                        status: 'online',
                        socketId: socket.id
                    });
                } else {
                    // Update existing contributor
                    contributor.status = 'online';
                    contributor.socketId = socket.id;
                    contributor.lastSeen = new Date();
                    
                    if (gpu_info) {
                        contributor.gpuInfo = gpu_info;
                        contributor.availableTflops = gpu_info.available_tflops || gpu_info.total_tflops || 0;
                    }
                    
                    if (system_info) {
                        contributor.systemInfo = system_info;
                    }
                }
                
                await contributor.save();
                
                // Store contributor ID in socket
                socket.contributorId = contributor_id;
                
                // Notify successful authentication
                socket.emit('authenticated', {
                    contributor_id: contributor_id,
                    status: 'online',
                    available_tflops: contributor.availableTflops
                });
                
                // Register with job coordinator
                jobCoordinator.registerContributor(contributor_id, socket);
                
                console.log(`✅ Contributor authenticated: ${contributor_id}`);
                
            } catch (error) {
                console.error('Authentication error:', error);
                socket.emit('auth_error', { message: 'Authentication failed' });
            }
        });
        
        // Heartbeat from contributor
        socket.on('heartbeat', async (data) => {
            try {
                const { contributor_id, available_tflops, active_jobs } = data;
                
                if (!contributor_id) return;
                
                // Update contributor status
                await Contributor.updateOne(
                    { contributorId: contributor_id },
                    {
                        lastSeen: new Date(),
                        availableTflops: available_tflops || 0,
                        status: active_jobs && active_jobs.length > 0 ? 'training' : 'idle'
                    }
                );
                
                // Update job coordinator
                jobCoordinator.updateContributorStatus(contributor_id, {
                    available_tflops,
                    active_jobs,
                    last_seen: new Date()
                });
                
            } catch (error) {
                console.error('Heartbeat error:', error);
            }
        });
        
        // Training progress updates
        socket.on('training_progress', async (data) => {
            try {
                const { job_id, progress, metrics, contributor_id } = data;
                
                if (!job_id || !contributor_id) return;
                
                // Update job progress
                const job = await Job.findOne({ jobId: job_id });
                if (job) {
                    job.updateContributorProgress(contributor_id, progress, metrics);
                    await job.save();
                    
                    // Broadcast progress to interested parties
                    socket.broadcast.emit('job_progress_update', {
                        job_id,
                        contributor_id,
                        progress,
                        metrics,
                        overall_progress: job.progress.percentage
                    });
                }
                
            } catch (error) {
                console.error('Progress update error:', error);
            }
        });
        
        // Job completion notification
        socket.on('job_completed', async (data) => {
            try {
                const { job_id, contributor_id, results, computation_time, tflops_used } = data;
                
                if (!job_id || !contributor_id) return;
                
                // Handle job completion
                const success = await jobCoordinator.handleJobCompletion(
                    job_id, 
                    contributor_id, 
                    results, 
                    computation_time, 
                    tflops_used
                );
                
                if (success) {
                    socket.emit('job_completion_acknowledged', {
                        job_id,
                        status: 'completed',
                        message: 'Job completed successfully'
                    });
                } else {
                    socket.emit('job_completion_error', {
                        job_id,
                        message: 'Failed to process job completion'
                    });
                }
                
            } catch (error) {
                console.error('Job completion error:', error);
                socket.emit('job_completion_error', {
                    job_id: data.job_id,
                    message: 'Internal error processing completion'
                });
            }
        });
        
        // Job failure notification
        socket.on('job_failed', async (data) => {
            try {
                const { job_id, contributor_id, error_message, partial_results } = data;
                
                if (!job_id || !contributor_id) return;
                
                // Handle job failure
                await jobCoordinator.handleJobFailure(
                    job_id,
                    contributor_id,
                    error_message,
                    partial_results
                );
                
                socket.emit('job_failure_acknowledged', {
                    job_id,
                    message: 'Job failure recorded'
                });
                
            } catch (error) {
                console.error('Job failure handling error:', error);
            }
        });
    }
    
    /**
     * Setup job-related socket event handlers
     */
    static setupJobHandlers(socket, jobCoordinator) {
        
        // Job status requests
        socket.on('get_job_status', async (data) => {
            try {
                const { job_id } = data;
                
                const job = await Job.findOne({ jobId: job_id });
                
                if (!job) {
                    socket.emit('job_status_response', {
                        job_id,
                        error: 'Job not found'
                    });
                    return;
                }
                
                socket.emit('job_status_response', {
                    job_id,
                    status: job.status,
                    progress: job.progress,
                    contributors: job.contributors.length,
                    estimated_completion: job.timing.completedAt || 'In progress'
                });
                
            } catch (error) {
                console.error('Job status request error:', error);
                socket.emit('job_status_response', {
                    job_id: data.job_id,
                    error: 'Failed to fetch job status'
                });
            }
        });
        
        // Available jobs request (for contributors)
        socket.on('get_available_jobs', async (data) => {
            try {
                const { contributor_id, min_tflops, preferred_types } = data;
                
                const query = {
                    status: { $in: ['approved', 'in_progress'] },
                    'requirements.minTflops': { $lte: min_tflops || 999 }
                };
                
                if (preferred_types && preferred_types.length > 0) {
                    query.modelType = { $in: preferred_types };
                }
                
                const jobs = await Job.find(query)
                    .sort({ 
                        'metadata.priority': -1,
                        'rewards.ratePerTflopHour': -1 
                    })
                    .limit(10)
                    .select('jobId modelType requirements rewards progress timing');
                
                socket.emit('available_jobs_response', {
                    jobs: jobs.map(job => ({
                        job_id: job.jobId,
                        model_type: job.modelType,
                        min_tflops: job.requirements.minTflops,
                        estimated_duration: job.requirements.estimatedDuration,
                        reward_rate: job.rewards.ratePerTflopHour,
                        progress: job.progress.percentage
                    }))
                });
                
            } catch (error) {
                console.error('Available jobs request error:', error);
                socket.emit('available_jobs_response', {
                    jobs: [],
                    error: 'Failed to fetch available jobs'
                });
            }
        });
    }
    
    /**
     * Setup requester-related socket event handlers
     */
    static setupRequesterHandlers(socket, jobCoordinator) {
        
        // Requester authentication
        socket.on('requester_auth', async (data) => {
            try {
                const { requester_id, api_key } = data;
                
                // Simple authentication for MVP (should be more secure in production)
                if (!requester_id) {
                    socket.emit('requester_auth_error', { message: 'Requester ID required' });
                    return;
                }
                
                socket.requesterId = requester_id;
                
                socket.emit('requester_authenticated', {
                    requester_id,
                    status: 'authenticated'
                });
                
                console.log(`✅ Requester authenticated: ${requester_id}`);
                
            } catch (error) {
                console.error('Requester authentication error:', error);
                socket.emit('requester_auth_error', { message: 'Authentication failed' });
            }
        });
        
        // Job submission via socket
        socket.on('submit_job', async (data) => {
            try {
                const jobData = {
                    ...data,
                    requester: {
                        requesterId: socket.requesterId || 'anonymous',
                        ...data.requester
                    }
                };
                
                // Create job through job coordinator
                const job = await jobCoordinator.createJob(jobData);
                
                if (job) {
                    socket.emit('job_submitted', {
                        job_id: job.jobId,
                        status: job.status,
                        estimated_cost: job.estimatedCost
                    });
                    
                    // Try to assign contributors immediately
                    jobCoordinator.assignContributorsToJob(job.jobId);
                } else {
                    socket.emit('job_submission_error', {
                        message: 'Failed to create job'
                    });
                }
                
            } catch (error) {
                console.error('Job submission error:', error);
                socket.emit('job_submission_error', {
                    message: 'Job submission failed',
                    error: error.message
                });
            }
        });
        
        // Subscribe to job updates
        socket.on('subscribe_job_updates', (data) => {
            const { job_id } = data;
            
            if (job_id) {
                socket.join(`job_${job_id}`);
                socket.emit('subscribed_to_job', { job_id });
            }
        });
        
        // Unsubscribe from job updates
        socket.on('unsubscribe_job_updates', (data) => {
            const { job_id } = data;
            
            if (job_id) {
                socket.leave(`job_${job_id}`);
                socket.emit('unsubscribed_from_job', { job_id });
            }
        });
    }
}

module.exports = SocketHandlers;