/**
 * Job Model
 * Represents training jobs in the system
 */

const mongoose = require('mongoose');

const jobSchema = new mongoose.Schema({
    jobId: {
        type: String,
        required: true,
        unique: true,
        index: true
    },
    
    // Job Configuration
    modelType: {
        type: String,
        required: true,
        enum: ['image_classifier', 'linear_regression', 'neural_network', 'custom'],
        index: true
    },
    
    parameters: {
        epochs: {
            type: Number,
            default: 10,
            min: 1,
            max: 1000
        },
        batchSize: {
            type: Number,
            default: 32,
            min: 1,
            max: 1024
        },
        learningRate: {
            type: Number,
            default: 0.001,
            min: 0.00001,
            max: 1.0
        },
        // Additional model-specific parameters
        custom: mongoose.Schema.Types.Mixed
    },
    
    // Dataset Information
    datasetInfo: {
        type: {
            type: String,
            required: true,
            enum: ['cifar10_simulation', 'synthetic_regression', 'custom']
        },
        size: Number, // in MB
        chunkCount: Number,
        description: String
    },
    
    // Resource Requirements
    requirements: {
        minTflops: {
            type: Number,
            required: true,
            min: 0.1
        },
        estimatedDuration: {
            type: Number, // in minutes
            required: true,
            min: 1
        },
        maxContributors: {
            type: Number,
            default: 10,
            min: 1,
            max: 100
        }
    },
    
    // Reward Configuration
    rewards: {
        ratePerTflopHour: {
            type: Number,
            required: true,
            min: 0.1,
            default: 8.0
        },
        totalBudget: {
            type: Number,
            required: true,
            min: 1
        },
        bonusForEarlyCompletion: {
            type: Number,
            default: 0
        }
    },
    
    // Status and Progress
    status: {
        type: String,
        enum: ['pending', 'approved', 'in_progress', 'completed', 'failed', 'cancelled'],
        default: 'pending',
        index: true
    },
    
    progress: {
        percentage: {
            type: Number,
            default: 0,
            min: 0,
            max: 100
        },
        contributorsAssigned: Number,
        contributorsActive: Number,
        chunksCompleted: Number,
        totalChunks: Number
    },
    
    // Timing Information
    timing: {
        submittedAt: {
            type: Date,
            default: Date.now,
            index: true
        },
        approvedAt: Date,
        startedAt: Date,
        completedAt: Date,
        deadline: Date
    },
    
    // Requester Information
    requester: {
        requesterId: {
            type: String,
            required: true,
            index: true
        },
        email: String,
        organization: String
    },
    
    // Assigned Contributors
    contributors: [{
        contributorId: {
            type: String,
            required: true
        },
        assignedAt: {
            type: Date,
            default: Date.now
        },
        status: {
            type: String,
            enum: ['assigned', 'training', 'completed', 'failed'],
            default: 'assigned'
        },
        progress: {
            type: Number,
            default: 0,
            min: 0,
            max: 100
        },
        tflopsUsed: {
            type: Number,
            default: 0
        },
        hoursWorked: {
            type: Number,
            default: 0
        },
        earnings: {
            type: Number,
            default: 0
        },
        lastUpdate: {
            type: Date,
            default: Date.now
        }
    }],
    
    // Training Results
    results: {
        modelWeights: String, // File path or storage reference
        finalMetrics: {
            accuracy: Number,
            loss: Number,
            f1Score: Number,
            custom: mongoose.Schema.Types.Mixed
        },
        trainingHistory: mongoose.Schema.Types.Mixed,
        aggregatedResults: mongoose.Schema.Types.Mixed
    },
    
    // Financial Information
    financial: {
        totalCost: {
            type: Number,
            default: 0
        },
        paidAmount: {
            type: Number,
            default: 0
        },
        pendingPayments: {
            type: Number,
            default: 0
        }
    },
    
    // Quality and Verification
    verification: {
        verified: {
            type: Boolean,
            default: false
        },
        verificationMethod: String,
        qualityScore: {
            type: Number,
            min: 0,
            max: 10
        },
        verifiedBy: String,
        verifiedAt: Date
    },
    
    // Metadata
    metadata: {
        priority: {
            type: Number,
            default: 1,
            min: 1,
            max: 10
        },
        tags: [String],
        description: String,
        notes: String
    }
}, {
    timestamps: true
});

// Indexes for efficient queries
jobSchema.index({ status: 1, 'timing.submittedAt': -1 });
jobSchema.index({ 'requester.requesterId': 1 });
jobSchema.index({ modelType: 1, status: 1 });
jobSchema.index({ 'requirements.minTflops': 1 });
jobSchema.index({ 'rewards.ratePerTflopHour': -1 });

// Virtual for estimated cost
jobSchema.virtual('estimatedCost').get(function() {
    const durationHours = this.requirements.estimatedDuration / 60;
    return this.requirements.minTflops * durationHours * this.rewards.ratePerTflopHour;
});

// Virtual for completion percentage
jobSchema.virtual('completionPercentage').get(function() {
    if (!this.progress.totalChunks || this.progress.totalChunks === 0) {
        return 0;
    }
    return Math.round((this.progress.chunksCompleted / this.progress.totalChunks) * 100);
});

// Methods
jobSchema.methods.canAssignContributor = function(contributor) {
    // Check if job is in progress
    if (this.status !== 'approved' && this.status !== 'in_progress') {
        return false;
    }
    
    // Check if contributor meets requirements
    if (contributor.availableTflops < this.requirements.minTflops) {
        return false;
    }
    
    // Check if contributor is already assigned
    const isAlreadyAssigned = this.contributors.some(c => c.contributorId === contributor.contributorId);
    if (isAlreadyAssigned) {
        return false;
    }
    
    // Check if max contributors reached
    if (this.contributors.length >= this.requirements.maxContributors) {
        return false;
    }
    
    return true;
};

jobSchema.methods.assignContributor = function(contributorId, tflops) {
    if (this.contributors.some(c => c.contributorId === contributorId)) {
        return false; // Already assigned
    }
    
    this.contributors.push({
        contributorId,
        assignedAt: new Date(),
        status: 'assigned'
    });
    
    // Update progress
    this.progress.contributorsAssigned = this.contributors.length;
    
    // Update status if first contributor
    if (this.status === 'approved') {
        this.status = 'in_progress';
        this.timing.startedAt = new Date();
    }
    
    return true;
};

jobSchema.methods.updateContributorProgress = function(contributorId, progress, metrics = {}) {
    const contributor = this.contributors.find(c => c.contributorId === contributorId);
    if (!contributor) {
        return false;
    }
    
    contributor.progress = progress;
    contributor.lastUpdate = new Date();
    
    if (progress >= 100) {
        contributor.status = 'completed';
    } else if (progress > 0) {
        contributor.status = 'training';
    }
    
    // Update overall job progress
    this.updateJobProgress();
    
    return true;
};

jobSchema.methods.updateJobProgress = function() {
    const activeContributors = this.contributors.filter(c => 
        c.status === 'training' || c.status === 'completed'
    );
    
    this.progress.contributorsActive = activeContributors.filter(c => c.status === 'training').length;
    
    if (activeContributors.length > 0) {
        const avgProgress = activeContributors.reduce((sum, c) => sum + c.progress, 0) / activeContributors.length;
        this.progress.percentage = Math.round(avgProgress);
    }
    
    // Check if job is completed
    const completedContributors = this.contributors.filter(c => c.status === 'completed');
    if (completedContributors.length > 0 && completedContributors.length === this.contributors.length) {
        this.status = 'completed';
        this.timing.completedAt = new Date();
        this.progress.percentage = 100;
    }
};

jobSchema.methods.calculateEarnings = function(contributorId) {
    const contributor = this.contributors.find(c => c.contributorId === contributorId);
    if (!contributor) {
        return 0;
    }
    
    const earnings = contributor.tflopsUsed * contributor.hoursWorked * this.rewards.ratePerTflopHour;
    contributor.earnings = earnings;
    
    return earnings;
};

// Static methods
jobSchema.statics.findAvailableJobs = function() {
    return this.find({
        status: { $in: ['approved', 'in_progress'] }
    }).sort({ 
        'metadata.priority': -1,
        'rewards.ratePerTflopHour': -1,
        'timing.submittedAt': 1
    });
};

jobSchema.statics.findByRequester = function(requesterId) {
    return this.find({ 'requester.requesterId': requesterId })
        .sort({ 'timing.submittedAt': -1 });
};

jobSchema.statics.getJobStats = function() {
    return this.aggregate([
        {
            $group: {
                _id: '$status',
                count: { $sum: 1 },
                totalBudget: { $sum: '$rewards.totalBudget' }
            }
        }
    ]);
};

module.exports = mongoose.model('Job', jobSchema);