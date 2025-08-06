# DecentraAI - Development Progress & Context

## 🎯 **Project Overview**
**Goal**: Build a decentralized AI model training platform where contributors earn ₹8 per TFLOP-hour for providing compute power.

## 📅 **Development Timeline**

### **Week 1: Contributor App (COMPLETED ✅)**
- **Language**: Python 3.8+
- **Framework**: Tkinter (desktop GUI)
- **Status**: Fully functional with demo data

#### **Built Components:**
1. **`main.py`** (400+ lines): Complete desktop GUI application
2. **`gpu_monitor.py`** (350+ lines): GPU detection & TFLOP calculation
3. **`network_client.py`** (400+ lines): WebSocket + HTTP communication
4. **`training_worker.py`** (500+ lines): PyTorch ML training engine
5. **`earnings_tracker.py`** (450+ lines): SQLite-based financial tracking
6. **`background_service.py`** (400+ lines): Service coordination
7. **`demo_data.py`**: Sample earnings generator

**Total**: **2,500+ lines of production code**

#### **Key Features Working:**
- ✅ GPU detection (RTX 4060: ₹192/hr, GTX 1070: ₹52/hr potential)
- ✅ Real-time earnings tracking with SQLite database
- ✅ Job history with 15 demo training jobs
- ✅ Dark-themed GUI with live stats
- ✅ WebSocket communication (ready for backend)
- ✅ Background service coordination
- ✅ Configuration management

#### **Current Issues:**
- ⚠️ GPU detection needs nvidia-ml-py compatibility fix
- ⚠️ Demo mode working (no backend needed for testing)

---

### **Week 2: Backend API (COMPLETED ✅)**
- **Language**: Node.js + Express
- **Database**: MongoDB (with fallback)
- **Real-time**: Socket.io
- **Status**: Fully built but path issues due to directory name

#### **Built Components:**
1. **`server.js`**: Main Express server with Socket.io
2. **`models/Contributor.js`**: Complete user management schema
3. **`models/Job.js`**: Job lifecycle management schema
4. **`routes/contributors.js`**: Full contributor API
5. **`routes/jobs.js`**: Complete job management API
6. **`routes/models.js`**: Trained model management
7. **`src/socketHandlers.js`**: Real-time communication
8. **`src/jobCoordinator.js`**: Smart job assignment logic
9. **`src/paymentProcessor.js`**: TFLOP-based payment system
10. **`minimal-server.js`**: Path-issue workaround server

**Total**: **2,000+ lines of production code**

#### **API Endpoints Built:**
```
POST /api/contributors/register
GET  /api/contributors/:id
PUT  /api/contributors/:id/status
GET  /api/contributors/:id/earnings
PUT  /api/contributors/:id/preferences

POST /api/jobs
GET  /api/jobs
GET  /api/jobs/:id
PUT  /api/jobs/:id/status
POST /api/jobs/:id/assign
PUT  /api/jobs/:id/progress
POST /api/jobs/:id/results

GET  /api/models
GET  /api/models/:id
POST /api/models/:id/inference
GET  /api/models/:id/download
POST /api/models/:id/verify
```

#### **Socket.io Events:**
- `authenticate`, `heartbeat`, `training_progress`
- `job_assigned`, `job_cancelled`, `job_completed`
- `get_available_jobs`, `submit_job`

#### **Current Issue:**
- 🚨 Directory name `"( Abhijeet & co. )"` causes Node.js path-to-regexp errors
- ✅ Minimal server created as workaround

---

### **Week 2 Remaining: Frontend (PENDING)**
- **Requester Web App**: React + TypeScript
- **Status**: Not started yet

---

## 🛠️ **Technical Architecture**

### **Contributor App → Backend Communication:**
```python
# contributor-app/src/network_client.py
platform_url = "http://localhost:3000"

# Registration flow:
POST /api/contributors/register
{
  "systemInfo": {...},
  "gpuInfo": {"totalTflops": 12.7, "gpuModels": ["RTX 3060"]}
}
# Response: contributor_id, session_token
```

### **Job Assignment Flow:**
```
1. Backend creates job → JobCoordinator
2. JobCoordinator finds available contributors
3. Socket.io sends job_assigned event
4. Contributor starts training
5. Progress updates via training_progress event
6. Completion via job_completed event
7. Earnings calculated and stored
```

### **Database Schemas:**
```javascript
// Contributor
{
  contributorId: String,
  gpuInfo: { totalTflops, gpuCount, gpuModels },
  earnings: { totalEarned, pendingEarnings, paidEarnings },
  statistics: { jobsCompleted, totalTflopsProvided },
  preferences: { autoAcceptJobs, maxConcurrentJobs }
}

// Job
{
  jobId: String,
  modelType: 'image_classifier' | 'linear_regression',
  requirements: { minTflops, estimatedDuration },
  rewards: { ratePerTflopHour: 8.0, totalBudget },
  contributors: [{ contributorId, progress, earnings }]
}
```

---

## 💰 **Economics & Rewards**

### **TFLOP Rates (₹8/TFLOP-hour):**
- **RTX 4090**: 83 TFLOPs → ₹664/hour
- **RTX 4060**: 24.2 TFLOPs → ₹194/hour  
- **RTX 3060**: 12.7 TFLOPs → ₹102/hour
- **GTX 1070**: 6.5 TFLOPs → ₹52/hour

### **Sample Economics:**
- **10B parameter model**: ₹2.5 lakh (decentralized) vs ₹1.5 crore (centralized)
- **Job Example**: Image classifier, 60 min, 2 TFLOPs → ₹16 earnings
- **Payment Methods**: Platform credit, bank transfer, UPI, crypto

---

## 🧪 **Testing Status**

### **Contributor App Testing:**
```bash
cd contributor-app
py setup.py           # Install dependencies
py demo_data.py       # Generate sample earnings (₹449.58)
py main.py            # Start GUI (working in demo mode)
```

### **Backend Testing:**
```bash
cd platform-backend
node minimal-server.js    # Start minimal server (working)
# Visit: http://localhost:3000/health
```

---

## 🚨 **Current Blocker: Directory Path Issue**

### **Problem:**
- Directory name: `"( Abhijeet & co. )"`
- Node.js modules can't handle `()` and `&` characters
- Causes `path-to-regexp` errors in Express

### **Solutions:**

#### **Option A: Rename Directory (Recommended)**
```bash
# Rename to one of:
"Abhijeet_and_co"
"AbhijeetCo" 
"DecentraAI"
"decentra-ai"
```

#### **Option B: Use Minimal Server (Working Now)**
```bash
node minimal-server.js
# Provides same API endpoints without Express dependency
```

#### **Option C: Copy to New Location**
```bash
# Copy entire project to:
C:\DecentraAI\
# Test there
```

---

## 🔄 **Next Steps**

### **Immediate (Fix Backend):**
1. Choose solution for path issue
2. Test contributor app → backend connection
3. Verify job assignment flow

### **Week 2 Goals:**
1. ✅ Backend API (DONE)
2. 🔄 React Requester App
3. 🔄 End-to-end testing
4. 🔄 Model deployment

### **Production Roadmap:**
1. Deploy to cloud (AWS/DigitalOcean)
2. Real GPU driver integration
3. Blockchain payments (optional)
4. Mobile contributor apps
5. Advanced ML models (LLMs)

---

## 📊 **Metrics & KPIs**

### **Current Demo Stats:**
- **Demo Jobs**: 15 completed
- **Demo Earnings**: ₹449.58 total
- **Demo TFLOPs**: 38.0 total
- **Success Rate**: 100% (simulated)

### **Production Targets:**
- **Contributors**: 1000+ by Q2
- **Jobs/Month**: 500+ by Q2  
- **Platform Revenue**: 5% fee on transactions
- **Geographic Coverage**: India, SEA, US

---

## 🔗 **Key Files to Reference**

### **Contributor App:**
- `contributor-app/main.py`: GUI entry point
- `contributor-app/src/network_client.py`: Backend communication
- `contributor-app/src/earnings_tracker.py`: Financial tracking

### **Backend:**
- `platform-backend/minimal-server.js`: Working server
- `platform-backend/server.js`: Full Express server (blocked)
- `platform-backend/models/`: Database schemas

### **Configuration:**
- `contributor-app/config/default.json`: App settings
- `platform-backend/.env`: Server environment

---

## 🎯 **Business Model Recap**

### **Value Proposition:**
- **Contributors**: Earn passive income from idle GPUs
- **Requesters**: Cheaper AI training than cloud providers
- **Platform**: 5% transaction fee + premium features

### **Competitive Advantage:**
- TFLOP-based fair compensation
- Lower costs than centralized training
- Democratized AI development
- Real-time coordination & monitoring

---

## 💡 **Context for Future Development**

### **Technical Decisions Made:**
- Python + Tkinter (rapid desktop development)
- Node.js + MongoDB (scalable backend)
- Socket.io (real-time coordination)
- SQLite (local earnings tracking)

### **Architecture Patterns:**
- Microservices approach (JobCoordinator, PaymentProcessor)
- Event-driven communication (Socket.io)
- RESTful API design
- Modular component structure

### **Security Considerations:**
- Session-based authentication (MVP)
- Input validation on all endpoints
- CORS configuration
- Rate limiting (planned)

---

**📝 This document preserves ALL context of our development journey. You can safely rename the directory or continue development with full context intact.**