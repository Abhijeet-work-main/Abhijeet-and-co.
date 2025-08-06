/**
 * Contributor API Routes
 * Handles contributor registration, status, and management
 */

const express = require('express');
const router = express.Router();
const Contributor = require('../models/Contributor');
const { v4: uuidv4 } = require('uuid');

// Install uuid if not present: npm install uuid

// @route   POST /api/contributors/register
// @desc    Register a new contributor
// @access  Public
router.post('/register', async (req, res) => {
    try {
        const { systemInfo, gpuInfo } = req.body;
        
        // Validate required fields
        if (!gpuInfo || !gpuInfo.totalTflops) {
            return res.status(400).json({
                error: 'Missing required GPU information'
            });
        }
        
        // Generate unique contributor ID
        const contributorId = uuidv4();
        
        // Create new contributor
        const contributor = new Contributor({
            contributorId,
            systemInfo: systemInfo || {},
            gpuInfo: {
                totalTflops: gpuInfo.totalTflops,
                gpuCount: gpuInfo.gpuCount || 0,
                gpuModels: gpuInfo.gpuModels || []
            },
            availableTflops: gpuInfo.totalTflops,
            status: 'online'
        });
        
        await contributor.save();
        
        // Generate session token (simple for MVP)
        const sessionToken = Buffer.from(`${contributorId}-${Date.now()}`).toString('base64');
        
        res.status(201).json({
            success: true,
            contributor_id: contributorId,
            session_token: sessionToken,
            message: 'Contributor registered successfully'
        });
        
    } catch (error) {
        console.error('Error registering contributor:', error);
        res.status(500).json({
            error: 'Registration failed',
            message: error.message
        });
    }
});

// @route   GET /api/contributors/:id
// @desc    Get contributor information
// @access  Public
router.get('/:id', async (req, res) => {
    try {
        const contributor = await Contributor.findOne({ contributorId: req.params.id });
        
        if (!contributor) {
            return res.status(404).json({
                error: 'Contributor not found'
            });
        }
        
        res.json({
            contributorId: contributor.contributorId,
            status: contributor.status,
            gpuInfo: contributor.gpuInfo,
            earnings: contributor.earnings,
            statistics: contributor.statistics,
            lastSeen: contributor.lastSeen
        });
        
    } catch (error) {
        console.error('Error fetching contributor:', error);
        res.status(500).json({
            error: 'Failed to fetch contributor',
            message: error.message
        });
    }
});

// @route   PUT /api/contributors/:id/status
// @desc    Update contributor status
// @access  Public
router.put('/:id/status', async (req, res) => {
    try {
        const { status, availableTflops } = req.body;
        
        const validStatuses = ['offline', 'online', 'training', 'idle'];
        if (status && !validStatuses.includes(status)) {
            return res.status(400).json({
                error: 'Invalid status',
                validStatuses
            });
        }
        
        const updateData = { lastSeen: new Date() };
        if (status) updateData.status = status;
        if (availableTflops !== undefined) updateData.availableTflops = availableTflops;
        
        const contributor = await Contributor.findOneAndUpdate(
            { contributorId: req.params.id },
            updateData,
            { new: true }
        );
        
        if (!contributor) {
            return res.status(404).json({
                error: 'Contributor not found'
            });
        }
        
        res.json({
            success: true,
            status: contributor.status,
            availableTflops: contributor.availableTflops
        });
        
    } catch (error) {
        console.error('Error updating contributor status:', error);
        res.status(500).json({
            error: 'Failed to update status',
            message: error.message
        });
    }
});

// @route   GET /api/contributors/:id/earnings
// @desc    Get contributor earnings history
// @access  Public
router.get('/:id/earnings', async (req, res) => {
    try {
        const contributor = await Contributor.findOne({ contributorId: req.params.id });
        
        if (!contributor) {
            return res.status(404).json({
                error: 'Contributor not found'
            });
        }
        
        res.json({
            contributorId: contributor.contributorId,
            earnings: contributor.earnings,
            statistics: {
                jobsCompleted: contributor.statistics.jobsCompleted,
                totalTflopsProvided: contributor.statistics.totalTflopsProvided,
                totalHoursTrained: contributor.statistics.totalHoursTrained
            }
        });
        
    } catch (error) {
        console.error('Error fetching earnings:', error);
        res.status(500).json({
            error: 'Failed to fetch earnings',
            message: error.message
        });
    }
});

// @route   PUT /api/contributors/:id/preferences
// @desc    Update contributor preferences
// @access  Public
router.put('/:id/preferences', async (req, res) => {
    try {
        const { autoAcceptJobs, preferredModelTypes, maxConcurrentJobs, maxTrainingHours } = req.body;
        
        const updateData = {};
        if (autoAcceptJobs !== undefined) updateData['preferences.autoAcceptJobs'] = autoAcceptJobs;
        if (preferredModelTypes) updateData['preferences.preferredModelTypes'] = preferredModelTypes;
        if (maxConcurrentJobs) updateData['preferences.maxConcurrentJobs'] = maxConcurrentJobs;
        if (maxTrainingHours) updateData['preferences.maxTrainingHours'] = maxTrainingHours;
        
        const contributor = await Contributor.findOneAndUpdate(
            { contributorId: req.params.id },
            updateData,
            { new: true }
        );
        
        if (!contributor) {
            return res.status(404).json({
                error: 'Contributor not found'
            });
        }
        
        res.json({
            success: true,
            preferences: contributor.preferences
        });
        
    } catch (error) {
        console.error('Error updating preferences:', error);
        res.status(500).json({
            error: 'Failed to update preferences',
            message: error.message
        });
    }
});

// @route   GET /api/contributors
// @desc    Get all contributors (for admin/monitoring)
// @access  Public (should be protected in production)
router.get('/', async (req, res) => {
    try {
        const { status, limit = 50, page = 1, sortBy = 'lastSeen' } = req.query;
        
        const query = {};
        if (status) query.status = status;
        
        const contributors = await Contributor.find(query)
            .sort({ [sortBy]: -1 })
            .limit(parseInt(limit))
            .skip((parseInt(page) - 1) * parseInt(limit))
            .select('contributorId status gpuInfo earnings statistics lastSeen');
        
        const total = await Contributor.countDocuments(query);
        
        res.json({
            contributors,
            pagination: {
                page: parseInt(page),
                limit: parseInt(limit),
                total,
                pages: Math.ceil(total / parseInt(limit))
            }
        });
        
    } catch (error) {
        console.error('Error fetching contributors:', error);
        res.status(500).json({
            error: 'Failed to fetch contributors',
            message: error.message
        });
    }
});

// @route   GET /api/contributors/stats
// @desc    Get contributor statistics
// @access  Public
router.get('/stats', async (req, res) => {
    try {
        const stats = await Contributor.aggregate([
            {
                $group: {
                    _id: '$status',
                    count: { $sum: 1 },
                    totalTflops: { $sum: '$gpuInfo.totalTflops' },
                    totalEarnings: { $sum: '$earnings.totalEarned' }
                }
            }
        ]);
        
        const totalContributors = await Contributor.countDocuments();
        const totalTflops = await Contributor.aggregate([
            { $group: { _id: null, total: { $sum: '$gpuInfo.totalTflops' } } }
        ]);
        
        res.json({
            totalContributors,
            totalTflops: totalTflops[0]?.total || 0,
            statusBreakdown: stats,
            timestamp: new Date().toISOString()
        });
        
    } catch (error) {
        console.error('Error fetching contributor stats:', error);
        res.status(500).json({
            error: 'Failed to fetch statistics',
            message: error.message
        });
    }
});

module.exports = router;