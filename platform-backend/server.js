/**
 * DecentraAI Platform Backend
 * Main server entry point
 */

const express = require('express');
const http = require('http');
const socketIo = require('socket.io');
const mongoose = require('mongoose');
const cors = require('cors');
require('dotenv').config();

// Import routes
const contributorRoutes = require('./routes/contributors');
const jobRoutes = require('./routes/jobs');
const modelRoutes = require('./routes/models');

// Import socket handlers
const socketHandlers = require('./src/socketHandlers');

// Import services
const JobCoordinator = require('./src/jobCoordinator');
const PaymentProcessor = require('./src/paymentProcessor');

const app = express();
const server = http.createServer(app);
const io = socketIo(server, {
    cors: {
        origin: "*",
        methods: ["GET", "POST"]
    }
});

// Initialize services
const jobCoordinator = new JobCoordinator(io);
const paymentProcessor = new PaymentProcessor();

// Middleware
app.use(cors());
app.use(express.json());
app.use(express.urlencoded({ extended: true }));

// Request logging
app.use((req, res, next) => {
    console.log(`${new Date().toISOString()} - ${req.method} ${req.path}`);
    next();
});

// Routes
app.use('/api/contributors', contributorRoutes);
app.use('/api/jobs', jobRoutes);
app.use('/api/models', modelRoutes);

// Health check endpoint
app.get('/health', (req, res) => {
    res.json({
        status: 'healthy',
        timestamp: new Date().toISOString(),
        uptime: process.uptime(),
        version: '1.0.0'
    });
});

// Root endpoint
app.get('/', (req, res) => {
    res.json({
        name: 'DecentraAI Platform API',
        version: '1.0.0',
        description: 'Decentralized AI model training platform',
        endpoints: {
            health: '/health',
            contributors: '/api/contributors',
            jobs: '/api/jobs',
            models: '/api/models'
        }
    });
});

// Database connection
const connectDB = async () => {
    try {
        const mongoURI = process.env.MONGODB_URI || 'mongodb://localhost:27017/decentraai';
        
        await mongoose.connect(mongoURI, {
            useNewUrlParser: true,
            useUnifiedTopology: true
        });
        
        console.log('✅ Connected to MongoDB');
        
        // Initialize database indexes
        await initializeIndexes();
        
    } catch (error) {
        console.error('❌ MongoDB connection error:', error);
        
        // For development, continue without MongoDB
        console.log('⚠️  Continuing without database (development mode)');
    }
};

// Initialize database indexes for performance
const initializeIndexes = async () => {
    try {
        const Contributor = require('./models/Contributor');
        const Job = require('./models/Job');
        
        // Create indexes
        await Contributor.createIndexes();
        await Job.createIndexes();
        
        console.log('✅ Database indexes created');
    } catch (error) {
        console.log('⚠️  Could not create indexes:', error.message);
    }
};

// Socket.IO connection handling
io.on('connection', (socket) => {
    console.log(`🔌 Client connected: ${socket.id}`);
    
    // Setup socket event handlers
    socketHandlers.setupContributorHandlers(socket, jobCoordinator);
    socketHandlers.setupJobHandlers(socket, jobCoordinator);
    socketHandlers.setupRequesterHandlers(socket, jobCoordinator);
    
    socket.on('disconnect', () => {
        console.log(`🔌 Client disconnected: ${socket.id}`);
        // Clean up contributor if they were registered
        jobCoordinator.handleContributorDisconnect(socket.id);
    });
});

// Global error handlers
app.use((err, req, res, next) => {
    console.error('❌ Error:', err);
    res.status(500).json({
        error: 'Internal server error',
        message: process.env.NODE_ENV === 'development' ? err.message : 'Something went wrong'
    });
});

// Handle 404
app.use('*', (req, res) => {
    res.status(404).json({
        error: 'Not found',
        message: `Route ${req.originalUrl} not found`
    });
});

// Graceful shutdown
process.on('SIGTERM', () => {
    console.log('📴 SIGTERM received, shutting down gracefully');
    server.close(() => {
        console.log('📴 Process terminated');
        process.exit(0);
    });
});

process.on('SIGINT', () => {
    console.log('📴 SIGINT received, shutting down gracefully');
    server.close(() => {
        console.log('📴 Process terminated');
        process.exit(0);
    });
});

// Start server
const PORT = process.env.PORT || 3000;

const startServer = async () => {
    // Connect to database
    await connectDB();
    
    // Start the server
    server.listen(PORT, () => {
        console.log('\n' + '='.repeat(50));
        console.log('🚀 DecentraAI Platform Backend Started');
        console.log('='.repeat(50));
        console.log(`📍 Server: http://localhost:${PORT}`);
        console.log(`📊 Health: http://localhost:${PORT}/health`);
        console.log(`🌐 API Base: http://localhost:${PORT}/api`);
        console.log(`🔌 Socket.IO: ws://localhost:${PORT}`);
        console.log('='.repeat(50));
        console.log(`📈 Environment: ${process.env.NODE_ENV || 'development'}`);
        console.log(`🕒 Started at: ${new Date().toISOString()}`);
        console.log('='.repeat(50) + '\n');
        
        // Initialize background services
        jobCoordinator.start();
        paymentProcessor.start();
    });
};

// Start the application
startServer().catch(console.error);

module.exports = app;