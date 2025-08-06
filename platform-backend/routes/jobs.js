/**
 * Job API Routes
 * Handles job creation, management, and monitoring
 */

const express = require('express');
const router = express.Router();
const Job = require('../models/Job');
const Contributor = require('../models/Contributor');
const { v4: uuidv4 } = require('uuid');

// @route   POST /api/jobs
// @desc    Create a new training job
// @access  Public
router.post('/', async (req, res) => {
    try {
        const { 
            modelType, 
            parameters, 
            datasetInfo, 
            requirements, 
            rewards, 
            requester,
            metadata 
        } = req.body;
        
        // Validate required fields
        if (!modelType || !requirements || !rewards || !requester) {
            return res.status(400).json({
                error: 'Missing required fields',
                required: ['modelType', 'requirements', 'rewards', 'requester']
            });
        }
        
        // Generate unique job ID
        const jobId = `job_${Date.now()}_${Math.random().toString(36).substr(2, 9)}`;
        
        // Create new job
        const job = new Job({
            jobId,
            modelType,
            parameters: parameters || {},
            datasetInfo: datasetInfo || { type: 'synthetic_regression' },
            requirements: {
                minTflops: requirements.minTflops || 1.0,
                estimatedDuration: requirements.estimatedDuration || 60,
                maxContributors: requirements.maxContributors || 5
            },
            rewards: {
                ratePerTflopHour: rewards.ratePerTflopHour || 8.0,
                totalBudget: rewards.totalBudget,
                bonusForEarlyCompletion: rewards.bonusForEarlyCompletion || 0
            },
            requester: {
                requesterId: requester.requesterId,
                email: requester.email,
                organization: requester.organization
            },
            metadata: metadata || {},
            status: 'approved' // Auto-approve for MVP
        });
        
        await job.save();
        
        res.status(201).json({
            success: true,
            jobId: job.jobId,
            status: job.status,
            estimatedCost: job.estimatedCost,
            message: 'Job created and approved successfully'
        });
        
    } catch (error) {
        console.error('Error creating job:', error);
        res.status(500).json({
            error: 'Failed to create job',
            message: error.message
        });
    }
});

// @route   GET /api/jobs
// @desc    Get all jobs with optional filters
// @access  Public
router.get('/', async (req, res) => {
    try {
        const { 
            status, 
            modelType, 
            requesterId, 
            limit = 20, 
            page = 1, 
            sortBy = 'timing.submittedAt' 
        } = req.query;
        
        const query = {};
        if (status) query.status = status;
        if (modelType) query.modelType = modelType;
        if (requesterId) query['requester.requesterId'] = requesterId;
        
        const jobs = await Job.find(query)
            .sort({ [sortBy]: -1 })
            .limit(parseInt(limit))
            .skip((parseInt(page) - 1) * parseInt(limit))
            .select('-results.modelWeights'); // Exclude large binary data
        
        const total = await Job.countDocuments(query);
        
        res.json({
            jobs,
            pagination: {
                page: parseInt(page),
                limit: parseInt(limit),
                total,
                pages: Math.ceil(total / parseInt(limit))
            }
        });
        
    } catch (error) {
        console.error('Error fetching jobs:', error);
        res.status(500).json({
            error: 'Failed to fetch jobs',
            message: error.message
        });
    }
});

// @route   GET /api/jobs/:id
// @desc    Get specific job details
// @access  Public
router.get('/:id', async (req, res) => {
    try {
        const job = await Job.findOne({ jobId: req.params.id });
        
        if (!job) {
            return res.status(404).json({
                error: 'Job not found'
            });
        }
        
        res.json(job);
        
    } catch (error) {
        console.error('Error fetching job:', error);
        res.status(500).json({
            error: 'Failed to fetch job',
            message: error.message
        });
    }
});

// @route   PUT /api/jobs/:id/status
// @desc    Update job status
// @access  Public
router.put('/:id/status', async (req, res) => {
    try {
        const { status, reason } = req.body;
        
        const validStatuses = ['pending', 'approved', 'in_progress', 'completed', 'failed', 'cancelled'];
        if (!validStatuses.includes(status)) {
            return res.status(400).json({
                error: 'Invalid status',
                validStatuses
            });
        }
        
        const updateData = { status };
        
        // Update timing based on status
        if (status === 'approved') updateData['timing.approvedAt'] = new Date();
        if (status === 'in_progress') updateData['timing.startedAt'] = new Date();
        if (status === 'completed' || status === 'failed') updateData['timing.completedAt'] = new Date();
        
        const job = await Job.findOneAndUpdate(
            { jobId: req.params.id },
            updateData,
            { new: true }
        );
        
        if (!job) {
            return res.status(404).json({
                error: 'Job not found'
            });
        }
        
        res.json({
            success: true,
            jobId: job.jobId,
            status: job.status,
            timing: job.timing
        });
        
    } catch (error) {
        console.error('Error updating job status:', error);
        res.status(500).json({
            error: 'Failed to update status',
            message: error.message
        });
    }
});

// @route   POST /api/jobs/:id/assign
// @desc    Assign contributor to job
// @access  Public
router.post('/:id/assign', async (req, res) => {
    try {
        const { contributorId } = req.body;
        
        if (!contributorId) {
            return res.status(400).json({
                error: 'Contributor ID is required'
            });
        }
        
        // Find job and contributor
        const job = await Job.findOne({ jobId: req.params.id });
        const contributor = await Contributor.findOne({ contributorId });
        
        if (!job) {
            return res.status(404).json({ error: 'Job not found' });
        }
        
        if (!contributor) {
            return res.status(404).json({ error: 'Contributor not found' });
        }
        
        // Check if assignment is possible
        if (!job.canAssignContributor(contributor)) {
            return res.status(400).json({
                error: 'Cannot assign contributor to this job',
                reasons: {
                    jobStatus: job.status,
                    contributorTflops: contributor.availableTflops,
                    requiredTflops: job.requirements.minTflops,
                    maxContributors: job.requirements.maxContributors,
                    currentContributors: job.contributors.length
                }
            });
        }
        
        // Assign contributor
        const assigned = job.assignContributor(contributorId, contributor.availableTflops);
        
        if (!assigned) {
            return res.status(400).json({
                error: 'Contributor already assigned to this job'
            });
        }
        
        // Update contributor status
        contributor.status = 'training';
        contributor.activeJobs.push({
            jobId: job.jobId,
            startTime: new Date(),
            estimatedEndTime: new Date(Date.now() + job.requirements.estimatedDuration * 60000)
        });
        
        await Promise.all([job.save(), contributor.save()]);
        
        res.json({
            success: true,
            jobId: job.jobId,
            contributorId,
            assignmentDetails: {
                assignedAt: new Date(),
                estimatedDuration: job.requirements.estimatedDuration,
                rewardRate: job.rewards.ratePerTflopHour
            }
        });
        
    } catch (error) {
        console.error('Error assigning contributor:', error);
        res.status(500).json({
            error: 'Failed to assign contributor',
            message: error.message
        });
    }
});

// @route   PUT /api/jobs/:id/progress
// @desc    Update job progress
// @access  Public
router.put('/:id/progress', async (req, res) => {
    try {
        const { contributorId, progress, metrics, tflopsUsed, hoursWorked } = req.body;
        
        if (!contributorId || progress === undefined) {
            return res.status(400).json({
                error: 'Contributor ID and progress are required'
            });
        }
        
        const job = await Job.findOne({ jobId: req.params.id });
        
        if (!job) {
            return res.status(404).json({
                error: 'Job not found'
            });
        }
        
        // Update contributor progress
        const updated = job.updateContributorProgress(contributorId, progress, metrics);
        
        if (!updated) {
            return res.status(404).json({
                error: 'Contributor not assigned to this job'
            });
        }
        
        // Update contributor statistics if provided
        if (tflopsUsed !== undefined || hoursWorked !== undefined) {
            const contributor = job.contributors.find(c => c.contributorId === contributorId);
            if (contributor) {
                if (tflopsUsed !== undefined) contributor.tflopsUsed = tflopsUsed;
                if (hoursWorked !== undefined) contributor.hoursWorked = hoursWorked;
                
                // Calculate earnings
                job.calculateEarnings(contributorId);
            }
        }
        
        await job.save();
        
        res.json({
            success: true,
            jobProgress: job.progress,
            contributorProgress: progress,
            jobStatus: job.status
        });
        
    } catch (error) {
        console.error('Error updating job progress:', error);
        res.status(500).json({
            error: 'Failed to update progress',
            message: error.message
        });
    }
});

// @route   POST /api/jobs/:id/results
// @desc    Submit job results
// @access  Public
router.post('/:id/results', async (req, res) => {
    try {
        const { contributorId, trainingMetrics, computationTime, tflopsUsed } = req.body;
        
        if (!contributorId) {
            return res.status(400).json({
                error: 'Contributor ID is required'
            });
        }
        
        const job = await Job.findOne({ jobId: req.params.id });
        
        if (!job) {
            return res.status(404).json({
                error: 'Job not found'
            });
        }
        
        // Find contributor
        const contributorIndex = job.contributors.findIndex(c => c.contributorId === contributorId);
        
        if (contributorIndex === -1) {
            return res.status(404).json({
                error: 'Contributor not assigned to this job'
            });
        }
        
        // Update contributor status
        job.contributors[contributorIndex].status = 'completed';
        job.contributors[contributorIndex].progress = 100;
        job.contributors[contributorIndex].tflopsUsed = tflopsUsed || 0;
        job.contributors[contributorIndex].hoursWorked = computationTime || 0;
        
        // Calculate earnings
        const earnings = job.calculateEarnings(contributorId);
        
        // Store results
        if (!job.results.finalMetrics) {
            job.results.finalMetrics = trainingMetrics;
        }
        
        // Update job progress
        job.updateJobProgress();
        
        await job.save();
        
        // Update contributor statistics
        const contributor = await Contributor.findOne({ contributorId });
        if (contributor) {
            contributor.updateStatistics(tflopsUsed || 0, computationTime || 0, true);
            contributor.updateEarnings(earnings, 'pending');
            
            // Remove from active jobs
            contributor.activeJobs = contributor.activeJobs.filter(j => j.jobId !== job.jobId);
            contributor.status = 'idle';
            
            await contributor.save();
        }
        
        res.json({
            success: true,
            message: 'Results submitted successfully',
            earnings,
            jobStatus: job.status,
            jobProgress: job.progress.percentage
        });
        
    } catch (error) {
        console.error('Error submitting results:', error);
        res.status(500).json({
            error: 'Failed to submit results',
            message: error.message
        });
    }
});

// @route   GET /api/jobs/available
// @desc    Get available jobs for contributors
// @access  Public
router.get('/available', async (req, res) => {
    try {
        const { minTflops = 0, modelTypes, limit = 10 } = req.query;
        
        const query = {
            status: { $in: ['approved', 'in_progress'] }
        };
        
        if (modelTypes) {
            const types = modelTypes.split(',');
            query.modelType = { $in: types };
        }
        
        if (minTflops) {
            query['requirements.minTflops'] = { $lte: parseFloat(minTflops) };
        }
        
        const jobs = await Job.find(query)
            .sort({ 
                'metadata.priority': -1,
                'rewards.ratePerTflopHour': -1,
                'timing.submittedAt': 1
            })
            .limit(parseInt(limit))
            .select('jobId modelType requirements rewards progress status timing');
        
        res.json({
            availableJobs: jobs,
            count: jobs.length
        });
        
    } catch (error) {
        console.error('Error fetching available jobs:', error);
        res.status(500).json({
            error: 'Failed to fetch available jobs',
            message: error.message
        });
    }
});

// @route   GET /api/jobs/stats
// @desc    Get job statistics
// @access  Public
router.get('/stats', async (req, res) => {
    try {
        const stats = await Job.aggregate([
            {
                $group: {
                    _id: '$status',
                    count: { $sum: 1 },
                    totalBudget: { $sum: '$rewards.totalBudget' },
                    avgRate: { $avg: '$rewards.ratePerTflopHour' }
                }
            }
        ]);
        
        const totalJobs = await Job.countDocuments();
        const completedJobs = await Job.countDocuments({ status: 'completed' });
        
        res.json({
            totalJobs,
            completedJobs,
            completionRate: totalJobs > 0 ? (completedJobs / totalJobs) * 100 : 0,
            statusBreakdown: stats,
            timestamp: new Date().toISOString()
        });
        
    } catch (error) {
        console.error('Error fetching job stats:', error);
        res.status(500).json({
            error: 'Failed to fetch statistics',
            message: error.message
        });
    }
});

module.exports = router;