/**
 * Dummy Payment Processor for MVP Testing
 * Simulates payment processing without real transactions
 */

class DummyPaymentProcessor {
    constructor() {
        this.transactions = new Map();
        this.walletBalances = new Map();
    }

    /**
     * Process a dummy payment to contributor
     * @param {string} contributorId 
     * @param {number} amount 
     * @param {string} currency 
     * @returns {Object} Transaction result
     */
    async processPayment(contributorId, amount, currency = 'INR') {
        const transactionId = `txn_${Date.now()}_${contributorId.slice(-8)}`;
        
        // Simulate processing delay
        await new Promise(resolve => setTimeout(resolve, 100));
        
        const transaction = {
            id: transactionId,
            contributorId,
            amount,
            currency,
            status: 'completed',
            timestamp: new Date().toISOString(),
            method: 'dummy_wallet'
        };
        
        // Store transaction
        this.transactions.set(transactionId, transaction);
        
        // Update wallet balance
        const currentBalance = this.walletBalances.get(contributorId) || 0;
        this.walletBalances.set(contributorId, currentBalance + amount);
        
        console.log(`💰 Dummy Payment: ₹${amount} sent to ${contributorId}`);
        
        return {
            success: true,
            transactionId,
            newBalance: this.walletBalances.get(contributorId)
        };
    }

    /**
     * Get contributor's wallet balance
     * @param {string} contributorId 
     * @returns {number} Balance
     */
    getBalance(contributorId) {
        return this.walletBalances.get(contributorId) || 0;
    }

    /**
     * Get transaction history for contributor
     * @param {string} contributorId 
     * @returns {Array} Transactions
     */
    getTransactionHistory(contributorId) {
        return Array.from(this.transactions.values())
            .filter(tx => tx.contributorId === contributorId)
            .sort((a, b) => new Date(b.timestamp) - new Date(a.timestamp));
    }

    /**
     * Simulate daily payout processing
     */
    async processDailyPayouts() {
        console.log('🏦 Processing daily dummy payouts...');
        
        // In real implementation, this would:
        // 1. Calculate earnings for each contributor
        // 2. Batch process payments
        // 3. Update contributor balances
        // 4. Send notifications
        
        return {
            processed: this.walletBalances.size,
            totalAmount: Array.from(this.walletBalances.values()).reduce((sum, balance) => sum + balance, 0)
        };
    }
}

module.exports = DummyPaymentProcessor;