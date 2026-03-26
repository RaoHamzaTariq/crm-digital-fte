# Deployment Guide - Customer Success Digital FTE

Complete deployment instructions for local testing and production Kubernetes deployment.

---

## 🚀 Quick Start: Local Deployment

**First time setting up?** Start here:

👉 **[`LOCAL_DEPLOYMENT.md`](LOCAL_DEPLOYMENT.md)** - Complete step-by-step guide from scratch (30 minutes)

This guide covers:
- Installing Docker
- Cloning the repository
- Configuring environment variables
- Starting all services
- Testing the web form
- Setting up Gmail/Twilio (optional)

---

## Table of Contents

1. [Local Deployment](LOCAL_DEPLOYMENT.md) - **Start Here!**
2. [Production Kubernetes Deployment](#kubernetes-deployment)
3. [Environment Configuration](#environment-configuration)
4. [Troubleshooting](#troubleshooting)

---

## Project Structure

```
crm-digital-fte/
├── backend/                    # Python FastAPI Backend
│   ├── .env.example            # Backend env template
│   ├── Dockerfile              # Backend Docker image
│   └── ... (source code)
│
├── frontend/                   # Next.js Frontend
│   ├── .env.example            # Frontend env template
│   ├── Dockerfile              # Frontend Docker image
│   └── ... (source code)
│
├── k8s/                        # Kubernetes manifests
├── docs/                       # Documentation
└── docker-compose.yml          # Local development
```

---

## Quick Start (Local Testing)

### Step 1: Configure Backend Environment

```bash
cd backend
cp .env.example .env
```

Edit `backend/.env` and add your OpenAI API key:

```env
OPENAI_API_KEY=sk-your-openai-api-key-here
```

### Step 2: Configure Frontend Environment

```bash
cd frontend
cp .env.example .env.local
```

The default `.env.local` works for local development:

```env
NEXT_PUBLIC_API_URL=http://localhost:8000
```

### Step 3: Start All Services

```bash
# From project root
docker-compose up --build
```

### Step 4: Verify Services

```bash
# Check container status
docker-compose ps

# View logs
docker-compose logs -f

# Check health
curl http://localhost:8000/health
curl http://localhost:3000
```

### Step 5: Access the Application

| Service | URL | Description |
|---------|-----|-------------|
| Web Form | http://localhost:3000 | Customer support form |
| API | http://localhost:8000 | FastAPI backend |
| API Docs | http://localhost:8000/docs | Swagger/OpenAPI docs |

### Step 6: Test the System

```bash
# Submit a test support request
curl -X POST http://localhost:8000/support/submit \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Test User",
    "email": "test@example.com",
    "subject": "Test Issue",
    "category": "technical",
    "priority": "normal",
    "message": "This is a test message."
  }'
```

### Step 7: Stop Services

```bash
# Stop all containers
docker-compose down

# Stop and remove volumes (fresh start)
docker-compose down -v
```

---

## Kubernetes Deployment

### Prerequisites

- Kubernetes cluster (EKS, GKE, AKS, or on-prem)
- kubectl configured
- NGINX Ingress Controller
- cert-manager (for TLS)
- Container registry (Docker Hub, ECR, GCR)

### Step 1: Build and Push Images

```bash
# Build backend image
docker build -t your-registry/crm-api:latest ./backend

# Build frontend image
docker build -t your-registry/crm-web:latest ./frontend

# Push to registry
docker push your-registry/crm-api:latest
docker push your-registry/crm-web:latest
```

### Step 2: Update Kubernetes Manifests

Edit `k8s/04-deployment-api.yaml` and `k8s/05-deployment-web.yaml`:

```yaml
spec:
  containers:
    - name: api
      image: your-registry/crm-api:latest  # Update this
```

### Step 3: Configure Secrets

Edit `k8s/03-secrets.yaml`:

```yaml
stringData:
  OPENAI_API_KEY: "sk-your-actual-key"
  POSTGRES_PASSWORD: "secure-password"
  TWILIO_ACCOUNT_SID: "AC-your-sid"
```

### Step 4: Apply Manifests

```bash
# Apply all manifests
kubectl apply -f k8s/

# Check status
kubectl get pods -n customer-success-fte
```

---

## Environment Configuration

### Backend Environment Variables

| Variable | Required | Description | Default |
|----------|----------|-------------|---------|
| `OPENAI_API_KEY` | ✅ | OpenAI API key | - |
| `POSTGRES_USER` | ❌ | Database user | `postgres` |
| `POSTGRES_PASSWORD` | ❌ | Database password | `postgres` |
| `POSTGRES_DB` | ❌ | Database name | `crm_digital_fte` |
| `POSTGRES_HOST` | ❌ | Database host | `postgres` |
| `KAFKA_BOOTSTRAP_SERVERS` | ❌ | Kafka servers | `kafka:9092` |
| `TWILIO_ACCOUNT_SID` | ❌ | Twilio account SID | - |
| `TWILIO_AUTH_TOKEN` | ❌ | Twilio auth token | - |

### Frontend Environment Variables

| Variable | Required | Description | Default |
|----------|----------|-------------|---------|
| `NEXT_PUBLIC_API_URL` | ❌ | Backend API URL | `http://localhost:8000` |
| `NEXT_PUBLIC_APP_NAME` | ❌ | App name | `Customer Support` |

---

## Troubleshooting

### Containers Won't Start

```bash
# Check logs
docker-compose logs postgres
docker-compose logs kafka
docker-compose logs api
docker-compose logs web
```

### Database Connection Errors

```bash
# Verify postgres is healthy
docker-compose ps postgres

# Check connection
docker-compose exec postgres pg_isready
```

### API Returns 500 Errors

```bash
# Check API logs
docker-compose logs api

# Verify dependencies
docker-compose ps
```

### Frontend Can't Connect to Backend

```bash
# Check .env.local
cat frontend/.env.local

# Should have:
# NEXT_PUBLIC_API_URL=http://localhost:8000
```

### Health Check Endpoints

```bash
# Basic health
curl http://localhost:8000/health

# Advanced health
curl http://localhost:8000/health/advanced
```

---

## Support

For issues or questions:
- Check logs: `docker-compose logs -f`
- API docs: http://localhost:8000/docs
- Documentation: `docs/` folder
