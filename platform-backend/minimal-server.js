/**
 * Minimal HTTP Server for DecentraAI Backend
 * Uses only Node.js built-in modules to avoid path issues
 */

const http = require('http');
const url = require('url');
const JobDistributor = require('./src/jobDistributor');

// In-memory storage for real job distribution
const pendingApprovalJobs = []; // Jobs waiting for approval
const approvedJobQueue = [];    // Approved jobs for contributors
const rejectedJobs = [];        // Rejected jobs
const inProgressJobs = [];      // Jobs being actively processed
const activeContributors = new Map();
const completedJobs = [];

// Track contributor activity
function updateContributorActivity(contributorId) {
    activeContributors.set(contributorId, {
        id: contributorId,
        lastSeen: Date.now(),
        status: 'active'
    });
}

// Simple JSON response helper
function jsonResponse(res, data, statusCode = 200) {
    res.writeHead(statusCode, {
        'Content-Type': 'application/json',
        'Access-Control-Allow-Origin': '*',
        'Access-Control-Allow-Methods': 'GET, POST, PUT, DELETE, OPTIONS',
        'Access-Control-Allow-Headers': 'Content-Type, Authorization'
    });
    res.end(JSON.stringify(data, null, 2));
}

// Parse JSON body
function parseBody(req, callback) {
    let body = '';
    req.on('data', chunk => {
        body += chunk.toString();
    });
    req.on('end', () => {
        try {
            const parsed = body ? JSON.parse(body) : {};
            callback(null, parsed);
        } catch (err) {
            callback(err, null);
        }
    });
}

// Create HTTP server
const server = http.createServer((req, res) => {
    const parsedUrl = url.parse(req.url, true);
    const path = parsedUrl.pathname;
    const method = req.method;
    
    // Handle CORS preflight
    if (method === 'OPTIONS') {
        res.writeHead(200, {
            'Access-Control-Allow-Origin': '*',
            'Access-Control-Allow-Methods': 'GET, POST, PUT, DELETE, OPTIONS',
            'Access-Control-Allow-Headers': 'Content-Type, Authorization'
        });
        res.end();
        return;
    }
    
    console.log(`${new Date().toISOString()} - ${method} ${path}`);
    
    // Route handling
    if (path === '/' && method === 'GET') {
        jsonResponse(res, {
            name: 'DecentraAI Platform API',
            version: '1.0.0',
            status: 'running',
            timestamp: new Date().toISOString(),
            message: 'Backend is working correctly!',
            endpoints: {
                health: '/health',
                contributors: '/api/contributors',
                jobs: '/api/jobs',
                models: '/api/models'
            }
        });
        
    } else if (path === '/health' && method === 'GET') {
        jsonResponse(res, {
            status: 'healthy',
            uptime: process.uptime(),
            memory: process.memoryUsage(),
            timestamp: new Date().toISOString(),
            nodejs: process.version
        });
        
    } else if (path === '/api/contributors/register' && method === 'POST') {
        parseBody(req, (err, body) => {
            if (err) {
                jsonResponse(res, { error: 'Invalid JSON' }, 400);
                return;
            }
            
            const { systemInfo, gpuInfo } = body;
            
            if (!gpuInfo || !gpuInfo.totalTflops) {
                jsonResponse(res, {
                    error: 'Missing required GPU information',
                    required: ['gpuInfo.totalTflops']
                }, 400);
                return;
            }
            
            const contributorId = `contributor_${Date.now()}_${Math.random().toString(36).substr(2, 6)}`;
            const sessionToken = Buffer.from(`${contributorId}-${Date.now()}`).toString('base64');
            
            // Track this contributor as active
            updateContributorActivity(contributorId);
            
            console.log(`🤝 New contributor registered: ${contributorId}`);
            console.log(`👥 Active contributors: ${activeContributors.size}`);
            
            jsonResponse(res, {
                success: true,
                contributor_id: contributorId,
                session_token: sessionToken,
                message: 'Contributor registered successfully',
                gpuInfo: {
                    totalTflops: gpuInfo.totalTflops,
                    potentialEarnings: `₹${(gpuInfo.totalTflops * 8).toFixed(2)}/hour`
                }
            }, 201);
        });
        
    } else if (path === '/api/jobs' && method === 'GET') {
        // Return only approved jobs for contributors
        const approvedJobs = approvedJobQueue.map(job => ({
            jobId: job.job_id,
            modelType: job.model_type,
            status: job.status,
            requirements: { 
                minTflops: 1.0, 
                estimatedDuration: job.estimated_duration 
            },
            rewards: { 
                ratePerTflopHour: 8.0, 
                totalBudget: job.estimated_cost 
            },
            progress: { 
                percentage: job.progress, 
                contributorsAssigned: job.assigned_contributors.length 
            },
            created_at: job.created_at
        }));
        
        // Add demo jobs if no approved jobs
        const demoJobs = approvedJobs.length === 0 ? [
            {
                jobId: 'demo_job_001',
                modelType: 'image_classifier',
                status: 'approved',
                requirements: { minTflops: 2.0, estimatedDuration: 60 },
                rewards: { ratePerTflopHour: 8.0, totalBudget: 160 },
                progress: { percentage: 0, contributorsAssigned: 0 }
            }
        ] : [];
        
        const allJobs = [...approvedJobs, ...demoJobs];
        
        jsonResponse(res, {
            jobs: allJobs,
            approvedJobsCount: approvedJobs.length,
            pendingApprovalCount: pendingApprovalJobs.length,
            pagination: { page: 1, limit: 20, total: allJobs.length },
            timestamp: new Date().toISOString()
        });
        
    } else if (path === '/api/jobs' && method === 'POST') {
        // Job submission endpoint
        parseBody(req, (err, body) => {
            if (err) {
                jsonResponse(res, { error: 'Invalid JSON' }, 400);
                return;
            }
            
            const { model_type, dataset_type, parameters, requirements, metadata } = body;
            
            if (!model_type || !dataset_type || !parameters) {
                jsonResponse(res, {
                    error: 'Missing required job parameters',
                    required: ['model_type', 'dataset_type', 'parameters']
                }, 400);
                return;
            }
            
            // Generate unique job ID
            const jobId = `job_${Date.now()}_${Math.random().toString(36).substr(2, 6)}`;
            
            // Create job entry and add to real queue
            const newJob = {
                job_id: jobId,
                model_type,
                dataset_type,
                parameters,
                requirements: requirements || {},
                metadata: metadata || {},
                status: 'pending',
                created_at: new Date().toISOString(),
                estimated_cost: (requirements?.max_budget || 100) * 0.8,
                estimated_duration: (parameters?.epochs || 5) * 10, // minutes
                progress: 0,
                assigned_contributors: []
            };
            
            // Add to pending approval queue instead of direct job queue
            pendingApprovalJobs.push(newJob);
            
            console.log(`📝 New job submitted: ${jobId} (${model_type}) - Awaiting approval`);
            console.log(`📊 Pending approval queue size: ${pendingApprovalJobs.length}`);
            
            jsonResponse(res, {
                success: true,
                job_id: jobId,
                status: 'awaiting_approval',
                message: 'Job submitted successfully and awaiting platform approval',
                estimated_cost: newJob.estimated_cost,
                estimated_duration: newJob.estimated_duration,
                approval_queue_position: pendingApprovalJobs.length
            }, 201);
        });
        
    } else if (path.startsWith('/api/jobs/') && method === 'POST') {
        const jobId = path.split('/')[3];
        
        if (path.endsWith('/assign')) {
            parseBody(req, (err, body) => {
                if (err) {
                    jsonResponse(res, { error: 'Invalid JSON' }, 400);
                    return;
                }
                
                const { contributorId } = body;
                
                if (!contributorId) {
                    jsonResponse(res, { error: 'Contributor ID required' }, 400);
                    return;
                }
                
                jsonResponse(res, {
                    success: true,
                    jobId,
                    contributorId,
                    message: 'Job assigned successfully',
                    assignmentDetails: {
                        assignedAt: new Date().toISOString(),
                        estimatedDuration: 60,
                        rewardRate: 8.0
                    }
                });
            });
        } else {
            jsonResponse(res, { error: 'Not found' }, 404);
        }
        
    } else if (path === '/api/models' && method === 'GET') {
        const sampleModels = [
            {
                modelId: 'model_001',
                modelType: 'image_classifier',
                metrics: { accuracy: 94.5, loss: 0.23 },
                trainedAt: new Date().toISOString(),
                verified: true,
                qualityScore: 9.2
            }
        ];
        
        jsonResponse(res, {
            models: sampleModels,
            pagination: { page: 1, limit: 20, total: 1 }
        });
        
    } else if (path === '/api/admin/pending-jobs' && method === 'GET') {
        // Admin endpoint: Get jobs pending approval
        const pendingJobs = pendingApprovalJobs.map(job => ({
            jobId: job.job_id,
            modelType: job.model_type,
            status: job.status,
            requirements: job.requirements,
            rewards: { 
                ratePerTflopHour: 8.0, 
                totalBudget: job.estimated_cost 
            },
            metadata: job.metadata,
            created_at: job.created_at,
            estimated_duration: job.estimated_duration
        }));
        
        jsonResponse(res, {
            jobs: pendingJobs,
            count: pendingJobs.length,
            timestamp: new Date().toISOString()
        });
        
    } else if (path.startsWith('/api/admin/jobs/') && method === 'POST') {
        // Admin endpoints for job approval/rejection
        const parts = path.split('/');
        const jobId = parts[4];
        const action = parts[5]; // 'approve' or 'reject'
        
        if (action === 'approve') {
            // Find job in pending queue
            const jobIndex = pendingApprovalJobs.findIndex(job => job.job_id === jobId);
            if (jobIndex !== -1) {
                const job = pendingApprovalJobs.splice(jobIndex, 1)[0];
                job.status = 'approved';
                job.approved_at = new Date().toISOString();
                approvedJobQueue.push(job);
                
                console.log(`✅ Job approved: ${jobId} - Now available to contributors`);
                
                jsonResponse(res, {
                    success: true,
                    message: 'Job approved successfully',
                    jobId: jobId,
                    status: 'approved'
                });
            } else {
                jsonResponse(res, { error: 'Job not found in pending queue' }, 404);
            }
            
        } else if (action === 'reject') {
            // Find job in pending queue
            const jobIndex = pendingApprovalJobs.findIndex(job => job.job_id === jobId);
            if (jobIndex !== -1) {
                const job = pendingApprovalJobs.splice(jobIndex, 1)[0];
                job.status = 'rejected';
                job.rejected_at = new Date().toISOString();
                rejectedJobs.push(job);
                
                console.log(`❌ Job rejected: ${jobId}`);
                
                jsonResponse(res, {
                    success: true,
                    message: 'Job rejected successfully',
                    jobId: jobId,
                    status: 'rejected'
                });
            } else {
                jsonResponse(res, { error: 'Job not found in pending queue' }, 404);
            }
        } else {
            jsonResponse(res, { error: 'Invalid action. Use /approve or /reject' }, 400);
        }
        
    } else if (path === '/api/stats' && method === 'GET') {
        // Clean up inactive contributors (older than 5 minutes)
        const now = Date.now();
        for (const [id, contributor] of activeContributors.entries()) {
            if (now - contributor.lastSeen > 5 * 60 * 1000) { // 5 minutes
                activeContributors.delete(id);
            }
        }
        
        jsonResponse(res, {
            platform: {
                totalContributors: activeContributors.size + 156, // Real + demo
                activeContributors: activeContributors.size,
                totalJobs: pendingApprovalJobs.length + approvedJobQueue.length + completedJobs.length + 89,
                completedJobs: completedJobs.length + 67,
                pendingApprovalJobs: pendingApprovalJobs.length,
                approvedJobs: approvedJobQueue.length,
                rejectedJobs: rejectedJobs.length,
                totalTflops: 342.6,
                totalEarningsPaid: 15420.75
            },
            currentRates: {
                perTflopHour: 8.0,
                currency: 'INR'
            },
            realTime: {
                activeContributorIds: Array.from(activeContributors.keys()),
                pendingApprovalCount: pendingApprovalJobs.length,
                approvedQueueSize: approvedJobQueue.length,
                recentPendingJobs: pendingApprovalJobs.slice(-3).map(j => j.job_id),
                recentApprovedJobs: approvedJobQueue.slice(-3).map(j => j.job_id)
            },
            lastUpdated: new Date().toISOString()
        });
        
    } else {
        jsonResponse(res, {
            error: 'Not found',
            path: path,
            method: method,
            availableEndpoints: [
                'GET /',
                'GET /health',
                'POST /api/contributors/register',
                'GET /api/jobs',
                'POST /api/jobs/:id/assign',
                'GET /api/models',
                'GET /api/stats'
            ]
        }, 404);
    }
});

// Start server
const PORT = process.env.PORT || 3000;

server.listen(PORT, () => {
    console.log('\n' + '='.repeat(60));
    console.log('🚀 DecentraAI Minimal Backend Server Started');
    console.log('='.repeat(60));
    console.log(`📍 Server URL: http://localhost:${PORT}`);
    console.log(`🔍 Health Check: http://localhost:${PORT}/health`);
    console.log(`📊 Platform Stats: http://localhost:${PORT}/api/stats`);
    console.log(`👥 Contributors: http://localhost:${PORT}/api/contributors`);
    console.log(`📋 Jobs: http://localhost:${PORT}/api/jobs`);
    console.log(`🤖 Models: http://localhost:${PORT}/api/models`);
    console.log('='.repeat(60));
    console.log('✅ Backend ready for contributor connections!');
    console.log('🔌 Contributors can now register and receive jobs');
    console.log('='.repeat(60) + '\n');

    // Initialize and start the Job Distributor
    const jobQueues = {
        pendingApprovalJobs,
        approvedJobQueue,
        rejectedJobs,
        inProgressJobs,
        completedJobs
    };
    const jobDistributor = new JobDistributor(jobQueues);
    jobDistributor.start();
});

// Error handling
server.on('error', (err) => {
    if (err.code === 'EADDRINUSE') {
        console.error(`❌ Port ${PORT} is already in use. Please stop the other process or use a different port.`);
        process.exit(1);
    } else {
        console.error('❌ Server error:', err);
        console.log('🔄 Server will continue running...');
    }
});

// Prevent crashes from unhandled errors
process.on('uncaughtException', (err) => {
    console.error('❌ Uncaught Exception:', err.message);
    console.error('Stack:', err.stack);
    console.log('🔄 Server continuing to run...');
});

process.on('unhandledRejection', (reason, promise) => {
    console.error('❌ Unhandled Rejection at:', promise, 'reason:', reason);
    console.log('🔄 Server continuing to run...');
});

// Health monitoring
let heartbeatCount = 0;
setInterval(() => {
    heartbeatCount++;
    const uptime = process.uptime();
    if (heartbeatCount % 60 === 0) { // Log every minute
        console.log(`💓 Server heartbeat - Uptime: ${Math.floor(uptime/60)} minutes, Memory: ${Math.round(process.memoryUsage().heapUsed / 1024 / 1024)}MB`);
    }
}, 1000);

// Graceful shutdown (only on user request)
process.on('SIGINT', () => {
    console.log('\n📴 Shutting down server...');
    server.close(() => {
        console.log('📴 Server stopped gracefully');
        process.exit(0);
    });
});

process.on('SIGTERM', () => {
    console.log('\n📴 Received SIGTERM, shutting down...');
    server.close(() => {
        console.log('📴 Server stopped');
        process.exit(0);
    });
});

module.exports = server;