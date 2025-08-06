/**
 * Contributor Model
 * Represents contributors who provide compute power
 */

const mongoose = require('mongoose');

const contributorSchema = new mongoose.Schema({
    contributorId: {
        type: String,
        required: true,
        unique: true,
        index: true
    },
    
    // System Information
    systemInfo: {
        os: String,
        osVersion: String,
        cpuCount: Number,
        memoryGb: Number,
        pythonVersion: String
    },
    
    // GPU Information
    gpuInfo: {
        totalTflops: {
            type: Number,
            required: true,
            min: 0
        },
        gpuCount: {
            type: Number,
            default: 0
        },
        gpuModels: [String]
    },
    
    // Status and Availability
    status: {
        type: String,
        enum: ['offline', 'online', 'training', 'idle'],
        default: 'offline',
        index: true
    },
    
    availableTflops: {
        type: Number,
        default: 0,
        min: 0
    },
    
    // Connection Information
    socketId: String,
    lastSeen: {
        type: Date,
        default: Date.now,
        index: true
    },
    
    // Earnings and Statistics
    earnings: {
        totalEarned: {
            type: Number,
            default: 0,
            min: 0
        },
        pendingEarnings: {
            type: Number,
            default: 0,
            min: 0
        },
        paidEarnings: {
            type: Number,
            default: 0,
            min: 0
        }
    },
    
    statistics: {
        jobsCompleted: {
            type: Number,
            default: 0,
            min: 0
        },
        jobsFailed: {
            type: Number,
            default: 0,
            min: 0
        },
        totalTflopsProvided: {
            type: Number,
            default: 0,
            min: 0
        },
        totalHoursTrained: {
            type: Number,
            default: 0,
            min: 0
        },
        averageRating: {
            type: Number,
            default: 5.0,
            min: 1.0,
            max: 5.0
        }
    },
    
    // Preferences and Settings
    preferences: {
        autoAcceptJobs: {
            type: Boolean,
            default: true
        },
        preferredModelTypes: [String],
        maxConcurrentJobs: {
            type: Number,
            default: 1,
            min: 1,
            max: 5
        },
        maxTrainingHours: {
            type: Number,
            default: 24,
            min: 1
        }
    },
    
    // Payment Information
    paymentInfo: {
        preferredMethod: {
            type: String,
            enum: ['bank_transfer', 'upi', 'crypto', 'platform_credit'],
            default: 'platform_credit'
        },
        bankDetails: {
            accountNumber: String,
            ifscCode: String,
            accountHolder: String
        },
        upiId: String,
        cryptoWallet: String
    },
    
    // Active Jobs
    activeJobs: [{
        jobId: String,
        startTime: Date,
        estimatedEndTime: Date
    }],
    
    // Performance Metrics (last 30 days)
    performanceMetrics: {
        avgTflopsPerHour: Number,
        uptimePercentage: Number,
        successRate: Number,
        avgResponseTime: Number
    }
}, {
    timestamps: true
});

// Indexes for efficient queries
contributorSchema.index({ status: 1, availableTflops: -1 });
contributorSchema.index({ 'statistics.averageRating': -1 });
contributorSchema.index({ lastSeen: 1 });
contributorSchema.index({ 'earnings.totalEarned': -1 });

// Virtual for total earnings
contributorSchema.virtual('totalEarnings').get(function() {
    return this.earnings.totalEarned + this.earnings.pendingEarnings;
});

// Methods
contributorSchema.methods.updateEarnings = function(amount, type = 'pending') {
    if (type === 'pending') {
        this.earnings.pendingEarnings += amount;
    } else if (type === 'paid') {
        this.earnings.pendingEarnings -= amount;
        this.earnings.paidEarnings += amount;
    }
    this.earnings.totalEarned = this.earnings.pendingEarnings + this.earnings.paidEarnings;
};

contributorSchema.methods.updateStatistics = function(tflopsUsed, hoursWorked, success = true) {
    if (success) {
        this.statistics.jobsCompleted += 1;
    } else {
        this.statistics.jobsFailed += 1;
    }
    
    this.statistics.totalTflopsProvided += tflopsUsed;
    this.statistics.totalHoursTrained += hoursWorked;
    
    // Update success rate
    const totalJobs = this.statistics.jobsCompleted + this.statistics.jobsFailed;
    this.statistics.successRate = totalJobs > 0 ? (this.statistics.jobsCompleted / totalJobs) * 100 : 100;
};

contributorSchema.methods.isAvailable = function() {
    return this.status === 'online' || this.status === 'idle';
};

contributorSchema.methods.canAcceptJob = function(requiredTflops) {
    return this.isAvailable() && 
           this.availableTflops >= requiredTflops &&
           this.activeJobs.length < this.preferences.maxConcurrentJobs;
};

// Static methods
contributorSchema.statics.findAvailable = function(minTflops = 0) {
    return this.find({
        status: { $in: ['online', 'idle'] },
        availableTflops: { $gte: minTflops }
    }).sort({ 
        'statistics.averageRating': -1,
        availableTflops: -1 
    });
};

contributorSchema.statics.updateLastSeen = function(contributorId) {
    return this.updateOne(
        { contributorId },
        { lastSeen: new Date() }
    );
};

// Pre-save middleware
contributorSchema.pre('save', function(next) {
    // Update total earnings
    this.earnings.totalEarned = this.earnings.pendingEarnings + this.earnings.paidEarnings;
    next();
});

module.exports = mongoose.model('Contributor', contributorSchema);