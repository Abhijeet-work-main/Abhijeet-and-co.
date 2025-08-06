/**
 * Model API Routes
 * Handles trained model management and inference
 */

const express = require('express');
const router = express.Router();
const Job = require('../models/Job');

// @route   GET /api/models
// @desc    Get all trained models
// @access  Public
router.get('/', async (req, res) => {
    try {
        const { limit = 20, page = 1, modelType } = req.query;
        
        const query = { 
            status: 'completed',
            'verification.verified': true 
        };
        
        if (modelType) {
            query.modelType = modelType;
        }
        
        const models = await Job.find(query)
            .sort({ 'timing.completedAt': -1 })
            .limit(parseInt(limit))
            .skip((parseInt(page) - 1) * parseInt(limit))
            .select('jobId modelType results.finalMetrics timing.completedAt verification')
            .lean();
        
        const total = await Job.countDocuments(query);
        
        // Transform to model format
        const formattedModels = models.map(job => ({
            modelId: job.jobId,
            modelType: job.modelType,
            metrics: job.results?.finalMetrics || {},
            trainedAt: job.timing?.completedAt,
            verified: job.verification?.verified || false,
            qualityScore: job.verification?.qualityScore
        }));
        
        res.json({
            models: formattedModels,
            pagination: {
                page: parseInt(page),
                limit: parseInt(limit),
                total,
                pages: Math.ceil(total / parseInt(limit))
            }
        });
        
    } catch (error) {
        console.error('Error fetching models:', error);
        res.status(500).json({
            error: 'Failed to fetch models',
            message: error.message
        });
    }
});

// @route   GET /api/models/:id
// @desc    Get specific model details
// @access  Public
router.get('/:id', async (req, res) => {
    try {
        const job = await Job.findOne({ 
            jobId: req.params.id,
            status: 'completed'
        }).select('jobId modelType results timing verification contributors');
        
        if (!job) {
            return res.status(404).json({
                error: 'Model not found or not completed'
            });
        }
        
        res.json({
            modelId: job.jobId,
            modelType: job.modelType,
            metrics: job.results?.finalMetrics || {},
            trainingHistory: job.results?.trainingHistory,
            trainedAt: job.timing?.completedAt,
            verification: job.verification,
            contributors: job.contributors?.length || 0
        });
        
    } catch (error) {
        console.error('Error fetching model:', error);
        res.status(500).json({
            error: 'Failed to fetch model',
            message: error.message
        });
    }
});

// @route   POST /api/models/:id/inference
// @desc    Run inference on a model (simulated for MVP)
// @access  Public
router.post('/:id/inference', async (req, res) => {
    try {
        const { input, parameters } = req.body;
        
        if (!input) {
            return res.status(400).json({
                error: 'Input data is required'
            });
        }
        
        const job = await Job.findOne({ 
            jobId: req.params.id,
            status: 'completed'
        }).select('jobId modelType results');
        
        if (!job) {
            return res.status(404).json({
                error: 'Model not found or not available for inference'
            });
        }
        
        // Simulate inference (in production, this would call actual model)
        const simulatedResult = {
            modelId: job.jobId,
            modelType: job.modelType,
            input: input,
            output: generateSimulatedOutput(job.modelType, input),
            confidence: Math.random() * 0.3 + 0.7, // 70-100%
            inferenceTime: Math.random() * 50 + 10, // 10-60ms
            timestamp: new Date().toISOString()
        };
        
        res.json({
            success: true,
            result: simulatedResult
        });
        
    } catch (error) {
        console.error('Error running inference:', error);
        res.status(500).json({
            error: 'Inference failed',
            message: error.message
        });
    }
});

// @route   GET /api/models/:id/download
// @desc    Download model weights (simulated for MVP)
// @access  Public
router.get('/:id/download', async (req, res) => {
    try {
        const job = await Job.findOne({ 
            jobId: req.params.id,
            status: 'completed'
        }).select('jobId modelType results');
        
        if (!job) {
            return res.status(404).json({
                error: 'Model not found or not available for download'
            });
        }
        
        // In production, this would return actual model file
        const modelInfo = {
            modelId: job.jobId,
            modelType: job.modelType,
            downloadUrl: `http://localhost:3000/api/models/${job.jobId}/weights`,
            format: 'pytorch',
            size: '45.2 MB',
            checksum: 'sha256:abc123def456...',
            expires: new Date(Date.now() + 24 * 60 * 60 * 1000).toISOString() // 24 hours
        };
        
        res.json({
            success: true,
            download: modelInfo
        });
        
    } catch (error) {
        console.error('Error preparing download:', error);
        res.status(500).json({
            error: 'Download preparation failed',
            message: error.message
        });
    }
});

// @route   POST /api/models/:id/verify
// @desc    Verify model quality and mark as verified
// @access  Public (should be protected in production)
router.post('/:id/verify', async (req, res) => {
    try {
        const { verificationMethod, qualityScore, notes } = req.body;
        
        const job = await Job.findOne({ 
            jobId: req.params.id,
            status: 'completed'
        });
        
        if (!job) {
            return res.status(404).json({
                error: 'Model not found or not completed'
            });
        }
        
        // Update verification status
        job.verification = {
            verified: true,
            verificationMethod: verificationMethod || 'manual',
            qualityScore: qualityScore || 8.0,
            verifiedBy: 'system', // In production, use actual user ID
            verifiedAt: new Date(),
            notes: notes
        };
        
        await job.save();
        
        res.json({
            success: true,
            message: 'Model verified successfully',
            verification: job.verification
        });
        
    } catch (error) {
        console.error('Error verifying model:', error);
        res.status(500).json({
            error: 'Model verification failed',
            message: error.message
        });
    }
});

// @route   GET /api/models/stats
// @desc    Get model statistics
// @access  Public
router.get('/stats', async (req, res) => {
    try {
        const stats = await Job.aggregate([
            { $match: { status: 'completed' } },
            {
                $group: {
                    _id: '$modelType',
                    count: { $sum: 1 },
                    avgAccuracy: { $avg: '$results.finalMetrics.accuracy' },
                    verified: {
                        $sum: {
                            $cond: ['$verification.verified', 1, 0]
                        }
                    }
                }
            }
        ]);
        
        const totalModels = await Job.countDocuments({ status: 'completed' });
        const verifiedModels = await Job.countDocuments({ 
            status: 'completed', 
            'verification.verified': true 
        });
        
        res.json({
            totalModels,
            verifiedModels,
            verificationRate: totalModels > 0 ? (verifiedModels / totalModels) * 100 : 0,
            modelTypeBreakdown: stats,
            timestamp: new Date().toISOString()
        });
        
    } catch (error) {
        console.error('Error fetching model stats:', error);
        res.status(500).json({
            error: 'Failed to fetch statistics',
            message: error.message
        });
    }
});

// Helper function to generate simulated inference output
function generateSimulatedOutput(modelType, input) {
    switch (modelType) {
        case 'image_classifier':
            const classes = ['cat', 'dog', 'bird', 'car', 'plane', 'ship', 'truck', 'deer', 'horse', 'frog'];
            const probabilities = {};
            classes.forEach(cls => {
                probabilities[cls] = Math.random();
            });
            
            // Normalize probabilities
            const total = Object.values(probabilities).reduce((sum, val) => sum + val, 0);
            Object.keys(probabilities).forEach(key => {
                probabilities[key] = (probabilities[key] / total).toFixed(3);
            });
            
            return {
                predicted_class: classes[Math.floor(Math.random() * classes.length)],
                probabilities: probabilities
            };
            
        case 'linear_regression':
            const features = Array.isArray(input) ? input : [input];
            const prediction = features.reduce((sum, val, idx) => {
                return sum + (val * (0.5 + Math.random() * 0.5)); // Random weights
            }, Math.random() * 10);
            
            return {
                prediction: prediction.toFixed(3),
                confidence_interval: [
                    (prediction - Math.random() * 2).toFixed(3),
                    (prediction + Math.random() * 2).toFixed(3)
                ]
            };
            
        case 'neural_network':
            return {
                output: Array.from({ length: 5 }, () => Math.random().toFixed(3)),
                activation: 'softmax'
            };
            
        default:
            return {
                result: 'Simulated output for ' + modelType,
                input_shape: Array.isArray(input) ? input.length : 1
            };
    }
}

module.exports = router;