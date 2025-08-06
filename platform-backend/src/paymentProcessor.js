/**
 * Payment Processor Service
 * Handles contributor payments and financial transactions
 */

const Contributor = require('../models/Contributor');
const Job = require('../models/Job');

class PaymentProcessor {
    constructor() {
        this.isRunning = false;
        this.paymentQueue = [];
        this.processingPayments = new Set();
    }
    
    /**
     * Start the payment processor service
     */
    start() {
        if (this.isRunning) return;
        
        this.isRunning = true;
        console.log('💳 Payment Processor started');
        
        // Start background payment processing
        this.startPaymentProcessing();
        this.startEarningsAggregation();
    }
    
    /**
     * Stop the payment processor service
     */
    stop() {
        this.isRunning = false;
        console.log('💳 Payment Processor stopped');
    }
    
    /**
     * Calculate earnings for a completed job
     */
    async calculateJobEarnings(jobId, contributorId, tflopsUsed, hoursWorked) {
        try {
            const job = await Job.findOne({ jobId });
            if (!job) {
                throw new Error('Job not found');
            }
            
            // Base calculation: TFLOPs * Hours * Rate
            const baseEarnings = tflopsUsed * hoursWorked * job.rewards.ratePerTflopHour;
            
            // Apply bonuses
            let bonus = 0;
            
            // Early completion bonus
            if (job.rewards.bonusForEarlyCompletion > 0 && job.status === 'completed') {
                const estimatedHours = job.requirements.estimatedDuration / 60;
                const actualHours = (job.timing.completedAt - job.timing.startedAt) / (1000 * 60 * 60);
                
                if (actualHours < estimatedHours) {
                    const timeSavingRatio = (estimatedHours - actualHours) / estimatedHours;
                    bonus = baseEarnings * timeSavingRatio * (job.rewards.bonusForEarlyCompletion / 100);
                }
            }
            
            // Quality bonus (based on contribution quality)
            const contributor = await Contributor.findOne({ contributorId });
            if (contributor && contributor.statistics.averageRating > 4.5) {
                bonus += baseEarnings * 0.05; // 5% quality bonus
            }
            
            const totalEarnings = baseEarnings + bonus;
            
            return {
                baseEarnings,
                bonus,
                totalEarnings,
                breakdown: {
                    tflopsUsed,
                    hoursWorked,
                    ratePerTflopHour: job.rewards.ratePerTflopHour,
                    qualityBonus: contributor?.statistics.averageRating > 4.5 ? 0.05 : 0,
                    earlyCompletionBonus: job.rewards.bonusForEarlyCompletion
                }
            };
            
        } catch (error) {
            console.error('Error calculating job earnings:', error);
            return {
                baseEarnings: 0,
                bonus: 0,
                totalEarnings: 0,
                breakdown: {}
            };
        }
    }
    
    /**
     * Process pending earnings for a contributor
     */
    async processPendingEarnings(contributorId) {
        try {
            if (this.processingPayments.has(contributorId)) {
                return false; // Already processing
            }
            
            this.processingPayments.add(contributorId);
            
            const contributor = await Contributor.findOne({ contributorId });
            if (!contributor) {
                throw new Error('Contributor not found');
            }
            
            // Check if earnings meet minimum payout threshold
            const minPayout = 100; // ₹100 minimum
            if (contributor.earnings.pendingEarnings < minPayout) {
                return false;
            }
            
            // Get preferred payment method
            const paymentMethod = contributor.paymentInfo?.preferredMethod || 'platform_credit';
            
            // Create payment transaction
            const paymentId = `pay_${Date.now()}_${Math.random().toString(36).substr(2, 9)}`;
            const amount = contributor.earnings.pendingEarnings;
            
            // Process payment based on method
            const paymentResult = await this.executePayment(
                paymentId,
                contributorId,
                amount,
                paymentMethod,
                contributor.paymentInfo
            );
            
            if (paymentResult.success) {
                // Update contributor earnings
                contributor.earnings.pendingEarnings = 0;
                contributor.earnings.paidEarnings += amount;
                await contributor.save();
                
                console.log(`💰 Payment processed: ${paymentId} - ₹${amount} to ${contributorId}`);
                return true;
            } else {
                console.error(`❌ Payment failed: ${paymentId} - ${paymentResult.error}`);
                return false;
            }
            
        } catch (error) {
            console.error('Error processing pending earnings:', error);
            return false;
        } finally {
            this.processingPayments.delete(contributorId);
        }
    }
    
    /**
     * Execute payment based on method
     */
    async executePayment(paymentId, contributorId, amount, method, paymentInfo) {
        try {
            switch (method) {
                case 'platform_credit':
                    return await this.processPlatformCredit(paymentId, contributorId, amount);
                    
                case 'bank_transfer':
                    return await this.processBankTransfer(paymentId, contributorId, amount, paymentInfo);
                    
                case 'upi':
                    return await this.processUpiTransfer(paymentId, contributorId, amount, paymentInfo);
                    
                case 'crypto':
                    return await this.processCryptoTransfer(paymentId, contributorId, amount, paymentInfo);
                    
                default:
                    return { success: false, error: 'Unsupported payment method' };
            }
            
        } catch (error) {
            console.error('Payment execution error:', error);
            return { success: false, error: error.message };
        }
    }
    
    /**
     * Process platform credit payment (immediate)
     */
    async processPlatformCredit(paymentId, contributorId, amount) {
        // Platform credits are instant
        return {
            success: true,
            transactionId: paymentId,
            method: 'platform_credit',
            processedAt: new Date(),
            message: 'Credited to platform wallet'
        };
    }
    
    /**
     * Process bank transfer (simulated for MVP)
     */
    async processBankTransfer(paymentId, contributorId, amount, paymentInfo) {
        // Simulate bank transfer processing
        const { accountNumber, ifscCode, accountHolder } = paymentInfo?.bankDetails || {};
        
        if (!accountNumber || !ifscCode) {
            return { success: false, error: 'Bank details incomplete' };
        }
        
        // In production, integrate with payment gateway
        console.log(`🏦 Bank transfer initiated: ₹${amount} to ${accountNumber}`);
        
        return {
            success: true,
            transactionId: paymentId,
            method: 'bank_transfer',
            processedAt: new Date(),
            estimatedSettlement: new Date(Date.now() + 24 * 60 * 60 * 1000), // 24 hours
            message: `Transfer initiated to ${accountNumber}`
        };
    }
    
    /**
     * Process UPI transfer (simulated for MVP)
     */
    async processUpiTransfer(paymentId, contributorId, amount, paymentInfo) {
        const { upiId } = paymentInfo || {};
        
        if (!upiId) {
            return { success: false, error: 'UPI ID not provided' };
        }
        
        // In production, integrate with UPI payment gateway
        console.log(`📱 UPI transfer initiated: ₹${amount} to ${upiId}`);
        
        return {
            success: true,
            transactionId: paymentId,
            method: 'upi',
            processedAt: new Date(),
            estimatedSettlement: new Date(Date.now() + 5 * 60 * 1000), // 5 minutes
            message: `UPI transfer to ${upiId}`
        };
    }
    
    /**
     * Process crypto transfer (simulated for MVP)
     */
    async processCryptoTransfer(paymentId, contributorId, amount, paymentInfo) {
        const { cryptoWallet } = paymentInfo || {};
        
        if (!cryptoWallet) {
            return { success: false, error: 'Crypto wallet address not provided' };
        }
        
        // Convert INR to crypto (simulate)
        const cryptoAmount = amount / 85000; // Assuming 1 BTC = ₹85,00,000
        
        console.log(`₿ Crypto transfer initiated: ${cryptoAmount.toFixed(8)} BTC to ${cryptoWallet}`);
        
        return {
            success: true,
            transactionId: paymentId,
            method: 'crypto',
            processedAt: new Date(),
            cryptoAmount: cryptoAmount.toFixed(8),
            cryptoCurrency: 'BTC',
            message: `${cryptoAmount.toFixed(8)} BTC to ${cryptoWallet}`
        };
    }
    
    /**
     * Get payment statistics
     */
    async getPaymentStats() {
        try {
            const totalPaid = await Contributor.aggregate([
                {
                    $group: {
                        _id: null,
                        totalPaidEarnings: { $sum: '$earnings.paidEarnings' },
                        totalPendingEarnings: { $sum: '$earnings.pendingEarnings' },
                        totalContributors: { $sum: 1 }
                    }
                }
            ]);
            
            const paymentMethods = await Contributor.aggregate([
                {
                    $group: {
                        _id: '$paymentInfo.preferredMethod',
                        count: { $sum: 1 }
                    }
                }
            ]);
            
            return {
                totalPaid: totalPaid[0]?.totalPaidEarnings || 0,
                totalPending: totalPaid[0]?.totalPendingEarnings || 0,
                totalContributors: totalPaid[0]?.totalContributors || 0,
                paymentMethodBreakdown: paymentMethods,
                lastUpdated: new Date()
            };
            
        } catch (error) {
            console.error('Error getting payment stats:', error);
            return {};
        }
    }
    
    /**
     * Background payment processing
     */
    startPaymentProcessing() {
        setInterval(async () => {
            if (!this.isRunning) return;
            
            try {
                // Find contributors with pending earnings above threshold
                const contributorsWithPendingPayments = await Contributor.find({
                    'earnings.pendingEarnings': { $gte: 100 }, // ₹100 minimum
                    'paymentInfo.preferredMethod': { $exists: true }
                }).limit(10); // Process 10 at a time
                
                for (const contributor of contributorsWithPendingPayments) {
                    if (!this.processingPayments.has(contributor.contributorId)) {
                        await this.processPendingEarnings(contributor.contributorId);
                    }
                }
                
            } catch (error) {
                console.error('Payment processing error:', error);
            }
        }, 5 * 60 * 1000); // Every 5 minutes
    }
    
    /**
     * Background earnings aggregation
     */
    startEarningsAggregation() {
        setInterval(async () => {
            if (!this.isRunning) return;
            
            try {
                // Find completed jobs that haven't had earnings processed
                const completedJobs = await Job.find({
                    status: 'completed',
                    'financial.totalCost': 0 // Not yet processed
                }).limit(20);
                
                for (const job of completedJobs) {
                    let totalJobCost = 0;
                    
                    // Process each contributor's earnings for this job
                    for (const contributor of job.contributors) {
                        if (contributor.status === 'completed' && contributor.earnings === 0) {
                            const earnings = await this.calculateJobEarnings(
                                job.jobId,
                                contributor.contributorId,
                                contributor.tflopsUsed,
                                contributor.hoursWorked
                            );
                            
                            // Update job contributor earnings
                            contributor.earnings = earnings.totalEarnings;
                            totalJobCost += earnings.totalEarnings;
                            
                            // Update contributor's pending earnings
                            const contributorDoc = await Contributor.findOne({ 
                                contributorId: contributor.contributorId 
                            });
                            
                            if (contributorDoc) {
                                contributorDoc.updateEarnings(earnings.totalEarnings, 'pending');
                                await contributorDoc.save();
                            }
                        }
                    }
                    
                    // Update job financial information
                    job.financial.totalCost = totalJobCost;
                    job.financial.pendingPayments = totalJobCost;
                    await job.save();
                    
                    console.log(`💰 Processed earnings for job ${job.jobId}: ₹${totalJobCost}`);
                }
                
            } catch (error) {
                console.error('Earnings aggregation error:', error);
            }
        }, 2 * 60 * 1000); // Every 2 minutes
    }
    
    /**
     * Manual payment processing for specific contributor
     */
    async processManualPayment(contributorId, amount, method = 'platform_credit') {
        try {
            const contributor = await Contributor.findOne({ contributorId });
            if (!contributor) {
                throw new Error('Contributor not found');
            }
            
            const paymentId = `manual_pay_${Date.now()}_${Math.random().toString(36).substr(2, 9)}`;
            
            const paymentResult = await this.executePayment(
                paymentId,
                contributorId,
                amount,
                method,
                contributor.paymentInfo
            );
            
            if (paymentResult.success) {
                contributor.earnings.pendingEarnings = Math.max(0, contributor.earnings.pendingEarnings - amount);
                contributor.earnings.paidEarnings += amount;
                await contributor.save();
                
                return {
                    success: true,
                    paymentId,
                    amount,
                    transactionDetails: paymentResult
                };
            } else {
                return {
                    success: false,
                    error: paymentResult.error
                };
            }
            
        } catch (error) {
            console.error('Manual payment error:', error);
            return {
                success: false,
                error: error.message
            };
        }
    }
}

module.exports = PaymentProcessor;