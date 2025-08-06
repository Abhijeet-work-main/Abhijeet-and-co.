/**
 * Simple test server to verify backend functionality
 * without the path issues
 */

const express = require('express');
const http = require('http');
const cors = require('cors');

const app = express();
const server = http.createServer(app);

// Basic middleware
app.use(cors());
app.use(express.json());

// Test routes
app.get('/', (req, res) => {
    res.json({
        name: 'DecentraAI Platform API',
        version: '1.0.0',
        status: 'running',
        timestamp: new Date().toISOString(),
        message: 'Backend is working correctly!'
    });
});

app.get('/health', (req, res) => {
    res.json({
        status: 'healthy',
        uptime: process.uptime(),
        memory: process.memoryUsage(),
        timestamp: new Date().toISOString()
    });
});

// Test API endpoints
app.get('/api/test', (req, res) => {
    res.json({
        message: 'API routes are working',
        endpoints: [
            'GET /',
            'GET /health', 
            'GET /api/test',
            'POST /api/contributors/register',
            'GET /api/jobs',
            'GET /api/models'
        ]
    });
});

// Contributors test endpoint
app.post('/api/contributors/register', (req, res) => {
    const { systemInfo, gpuInfo } = req.body;
    
    // Simple validation
    if (!gpuInfo || !gpuInfo.totalTflops) {
        return res.status(400).json({
            error: 'Missing GPU information'
        });
    }
    
    // Simulate registration
    const contributorId = `test_contributor_${Date.now()}`;
    
    res.status(201).json({
        success: true,
        contributor_id: contributorId,
        session_token: 'test_token_123',
        message: 'Test registration successful'
    });
});

// Jobs test endpoint
app.get('/api/jobs', (req, res) => {
    res.json({
        jobs: [
            {
                jobId: 'test_job_1',
                modelType: 'image_classifier',
                status: 'approved',
                requirements: {
                    minTflops: 2.0,
                    estimatedDuration: 60
                },
                rewards: {
                    ratePerTflopHour: 8.0,
                    totalBudget: 100
                }
            }
        ],
        pagination: {
            page: 1,
            limit: 20,
            total: 1
        }
    });
});

// Error handling
app.use((err, req, res, next) => {
    console.error('Error:', err);
    res.status(500).json({
        error: 'Internal server error',
        message: err.message
    });
});

// 404 handler
app.use('*', (req, res) => {
    res.status(404).json({
        error: 'Not found',
        path: req.originalUrl
    });
});

// Start server
const PORT = 3000;

server.listen(PORT, () => {
    console.log('\n' + '='.repeat(50));
    console.log('🧪 DecentraAI Test Backend Started');
    console.log('='.repeat(50));
    console.log(`📍 Server: http://localhost:${PORT}`);
    console.log(`🔍 Health: http://localhost:${PORT}/health`);
    console.log(`🧪 Test API: http://localhost:${PORT}/api/test`);
    console.log('='.repeat(50));
    console.log('✅ Backend is ready for testing!');
    console.log('🔌 Contributor apps can now connect');
    console.log('='.repeat(50) + '\n');
});

// Graceful shutdown
process.on('SIGINT', () => {
    console.log('\n📴 Shutting down test server...');
    server.close(() => {
        console.log('📴 Test server stopped');
        process.exit(0);
    });
});

module.exports = app;