# Complete Local Deployment Guide

**From Zero to Running in 30 Minutes**

This guide walks you through setting up the Customer Success Digital FTE from scratch on your local machine.

---

## Table of Contents

1. [Prerequisites](#prerequisites)
2. [Step 1: Clone the Repository](#step-1-clone-the-repository)
3. [Step 2: Install Docker](#step-2-install-docker)
4. [Step 3: Configure Environment Variables](#step-3-configure-environment-variables)
5. [Step 4: Start the Services](#step-4-start-the-services)
6. [Step 5: Verify Everything Works](#step-5-verify-everything-works)
7. [Step 6: Test the Web Form](#step-6-test-the-web-form)
8. [Step 7: Set Up Gmail Integration (Optional)](#step-7-set-up-gmail-integration-optional)
9. [Step 8: Set Up Twilio WhatsApp (Optional)](#step-8-set-up-twilio-whatsapp-optional)
10. [Troubleshooting](#troubleshooting)

---

## Prerequisites

| Software | Version | Required | Why |
|----------|---------|----------|-----|
| **Docker Desktop** | 20.10+ | ✅ Yes | Runs all services |
| **Git** | 2.30+ | ✅ Yes | Clone repository |
| **Python** | 3.11+ | ❌ No | Only for local development |
| **Node.js** | 20+ | ❌ No | Only for frontend development |
| **ngrok** | Latest | ❌ No | Only for Gmail/WhatsApp webhooks |

---

## Step 1: Clone the Repository

### 1.1: Open Terminal

**Windows:**
```bash
# Open PowerShell or Command Prompt
Win + R → type "powershell" → Enter
```

**macOS:**
```bash
# Open Terminal
Cmd + Space → type "Terminal" → Enter
```

**Linux:**
```bash
# Open Terminal
Ctrl + Alt + T
```

### 1.2: Clone the Repository

```bash
# Navigate to your projects folder
cd C:\Projects          # Windows
cd ~/Projects           # macOS/Linux

# Clone the repository
git clone https://github.com/your-username/crm-digital-fte.git

# Navigate into the project
cd crm-digital-fte
```

**Expected Output:**
```
Cloning into 'crm-digital-fte'...
remote: Enumerating objects: 152, done.
remote: Total 152 (delta 0), reused 0 (delta 0)
Receiving objects: 100% (152/152), done.
```

---

## Step 2: Install Docker

### 2.1: Download Docker Desktop

**Windows:**
1. Go to https://desktop.docker.com/win/main/amd64/Docker%20Desktop%20Installer.exe
2. Run the installer
3. Follow installation wizard
4. Restart your computer if prompted

**macOS:**
1. Go to https://desktop.docker.com/mac/main/amd64/Docker.dmg
2. Open the DMG file
3. Drag Docker to Applications folder
4. Open Docker from Applications

**Linux (Ubuntu/Debian):**
```bash
# Add Docker's official GPG key
sudo apt-get update
sudo apt-get install ca-certificates curl gnupg

# Add Docker repository
sudo install -m 0755 -d /etc/apt/keyrings
curl -fsSL https://download.docker.com/linux/ubuntu/gpg | sudo gpg --dearmor -o /etc/apt/keyrings/docker.gpg

# Add repository
echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.gpg] https://download.docker.com/linux/ubuntu $(lsb_release -cs) stable" | sudo tee /etc/apt/sources.list.d/docker.list

# Install Docker
sudo apt-get update
sudo apt-get install docker-ce docker-ce-cli containerd.io docker-compose-plugin
```

### 2.2: Start Docker Desktop

**Windows/macOS:**
1. Open Docker Desktop from Start Menu/Applications
2. Wait for Docker to start (whale icon in system tray should be steady)
3. Accept license agreement if prompted

**Linux:**
```bash
# Start Docker service
sudo systemctl start docker

# Enable Docker on boot
sudo systemctl enable docker
```

### 2.3: Verify Docker Installation

```bash
docker --version
docker compose version
```

**Expected Output:**
```
Docker version 24.0.7, build afdd53b
Docker Compose version v2.23.3
```

---

## Step 3: Configure Environment Variables

### 3.1: Get Your OpenAI API Key

1. Go to https://platform.openai.com/api-keys
2. Sign in or create account
3. Click **Create new secret key**
4. Copy the key (starts with `sk-`)
5. **Save it securely** - you can't see it again!

### 3.2: Configure Backend Environment

```bash
# Navigate to backend folder
cd backend

# Copy environment template
cp .env.example .env
```

**Edit `backend/.env`:**

```bash
# Windows (Notepad)
notepad .env

# macOS (TextEdit)
open -a TextEdit .env

# Linux (nano)
nano .env
```

**Add your OpenAI API key:**

```env
# =============================================================================
# Backend Environment Variables
# =============================================================================

# -----------------------------------------------------------------------------
# Database Configuration
# -----------------------------------------------------------------------------
POSTGRES_USER=postgres
POSTGRES_PASSWORD=postgres
POSTGRES_DB=crm_digital_fte
POSTGRES_HOST=postgres
POSTGRES_PORT=5432

# Connection Pool Settings
DB_POOL_MIN_SIZE=5
DB_POOL_MAX_SIZE=20

# -----------------------------------------------------------------------------
# Kafka Configuration
# -----------------------------------------------------------------------------
KAFKA_BOOTSTRAP_SERVERS=kafka:9092
KAFKA_CLUSTER_ID=crm-kafka-cluster

# -----------------------------------------------------------------------------
# OpenAI Configuration (REQUIRED - Add your key here!)
# -----------------------------------------------------------------------------
OPENAI_API_KEY=sk-your-actual-openai-api-key-here
OPENAI_MODEL=gpt-4o

# -----------------------------------------------------------------------------
# Application Settings
# -----------------------------------------------------------------------------
LOG_LEVEL=INFO
ENVIRONMENT=production
```

**Save and close the file.**

### 3.3: Configure Frontend Environment

```bash
# Navigate to frontend folder
cd ../frontend

# Copy environment template
cp .env.example .env.local
```

**Edit `frontend/.env.local`:**

```bash
# Windows
notepad .env.local

# macOS
open -a TextEdit .env.local

# Linux
nano .env.local
```

**Default values work for local development:**

```env
NEXT_PUBLIC_API_URL=http://localhost:8000
NEXT_PUBLIC_APP_NAME=Customer Support
NEXT_PUBLIC_APP_VERSION=1.0.0
```

**Save and close the file.**

### 3.4: Return to Project Root

```bash
cd ..
```

---

## Step 4: Start the Services

### 4.1: Build and Start All Containers

```bash
# From project root directory
docker-compose up --build
```

**What This Does:**
- Downloads PostgreSQL with pgvector
- Downloads Kafka (KRaft mode)
- Builds backend API image
- Builds frontend web image
- Starts all 5 services

**Expected Output:**
```
[+] Running 5/5
 ✔ Network crm-digital-fte_crm-network     Created
 ✔ Container crm-postgres                  Started
 ✔ Container crm-kafka                     Started
 ✔ Container crm-api                       Started
 ✔ Container crm-worker                    Started
 ✔ Container crm-web                       Started
```

### 4.2: Wait for Services to Be Ready

**Wait 2-3 minutes** for all services to initialize.

**Watch the logs:**
```
crm-postgres  | database system is ready to accept connections
crm-kafka     | [KafkaServer id=1] started
crm-api       | Uvicorn running on http://0.0.0.0:8000
crm-worker    | UnifiedMessageProcessor fully initialized
crm-web       | Ready in 2.5s
```

### 4.3: Run in Background (Optional)

If you want to use your terminal for other commands:

```bash
# Stop current run (Ctrl + C)

# Start in detached mode (background)
docker-compose up -d --build

# View logs
docker-compose logs -f
```

---

## Step 5: Verify Everything Works

### 5.1: Check Container Status

```bash
docker-compose ps
```

**Expected Output:**
```
NAME              STATUS         PORTS
crm-api           Up (healthy)   0.0.0.0:8000->8000/tcp
crm-kafka         Up (healthy)   0.0.0.0:9092->9092/tcp
crm-postgres      Up (healthy)   0.0.0.0:5432->5432/tcp
crm-web           Up (healthy)   0.0.0.0:3000->3000/tcp
crm-worker        Up             -
```

### 5.2: Test Health Endpoints

```bash
# Test API health
curl http://localhost:8000/health

# Test advanced health
curl http://localhost:8000/health/advanced
```

**Expected Response:**
```json
{
  "status": "healthy",
  "service": "customer-success-digital-fte",
  "timestamp": "2024-01-15T10:30:00Z"
}
```

### 5.3: Check Service Logs

```bash
# View all logs
docker-compose logs -f

# View specific service logs
docker-compose logs -f api
docker-compose logs -f worker
docker-compose logs -f web
```

---

## Step 6: Test the Web Form

### 6.1: Open the Web Form

Open your browser and go to:

```
http://localhost:3000
```

**You should see:**
- Dark-themed customer support form
- Fields: Name, Email, Subject, Category, Priority, Message
- Submit button

### 6.2: Submit a Test Request

**Fill in the form:**

| Field | Value |
|-------|-------|
| Name | `Test User` |
| Email | `test@example.com` |
| Subject | `Test Support Request` |
| Category | `Technical Issue` |
| Priority | `Normal` |
| Message | `This is a test message to validate the system is working correctly.` |

**Click "Submit Request"**

### 6.3: Verify Success

**Expected Result:**
- ✅ Green checkmark appears
- ✅ Ticket ID displayed (e.g., `WEB-A1B2C3D4E5F6`)
- ✅ Estimated response time shown (e.g., `24 hours`)

### 6.4: Check API Logs

```bash
docker-compose logs api | grep "POST /support/submit"
```

**Expected Output:**
```
INFO: Support form submission from test@example.com: subject='Test Support Request...', priority=normal
```

### 6.5: Test Priority Detection

**Try this message:**

```
URGENT! Our production system is DOWN and broken. We need immediate help!
```

**Expected Result:**
- 🚨 Orange banner appears: "Urgent priority auto-detected"
- Priority automatically changes to "High"
- Estimated response time: `4 hours` (instead of 24 hours)

---

## Step 7: Set Up Gmail Integration (Optional)

### 7.1: Install ngrok

```bash
# Windows (Chocolatey)
choco install ngrok

# macOS (Homebrew)
brew install ngrok

# Or download from: https://ngrok.com/download
```

### 7.2: Create ngrok Account

1. Go to https://ngrok.com/signup
2. Sign up (free)
3. Copy your **authtoken** from dashboard

### 7.3: Authenticate ngrok

```bash
ngrok config add-authtoken YOUR_AUTHTOKEN_HERE
```

### 7.4: Start ngrok Tunnel

```bash
ngrok http 8000
```

**Copy the HTTPS URL** (e.g., `https://abc123.ngrok.io`)

### 7.5: Set Up Google Cloud Pub/Sub

1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Create new project: `customer-success-fte`
3. Enable Gmail API
4. Create Pub/Sub topic: `gmail-tickets`
5. Create subscription:
   - **Topic:** `gmail-tickets`
   - **Push endpoint:** `https://abc123.ngrok.io/webhooks/gmail`

### 7.6: Update Backend Environment

Edit `backend/.env`:

```env
# Gmail Configuration
GMAIL_CREDENTIALS_PATH=/app/credentials/gmail-credentials.json
GMAIL_PUBSUB_TOPIC=gmail-tickets
```

### 7.7: Restart API

```bash
docker-compose restart api
```

**See full Gmail setup:** [`docs/INTEGRATION_GUIDE.md`](docs/INTEGRATION_GUIDE.md#gmail-integration)

---

## Step 8: Set Up Twilio WhatsApp (Optional)

### 8.1: Create Twilio Account

1. Go to https://www.twilio.com/try-twilio
2. Sign up (free $15 credit)
3. Verify your phone number

### 8.2: Get WhatsApp Sandbox

1. Go to **Messaging** → **Try it out** → **WhatsApp**
2. Follow instructions to connect
3. Note sandbox number (e.g., `whatsapp:+14155238886`)

### 8.3: Configure Webhook

In Twilio Console:
- **Webhook URL:** `https://abc123.ngrok.io/webhooks/whatsapp`
- **HTTP Method:** POST

### 8.4: Update Backend Environment

Edit `backend/.env`:

```env
# Twilio Configuration
TWILIO_ACCOUNT_SID=AC-your-account-sid
TWILIO_AUTH_TOKEN=your-auth-token
TWILIO_WHATSAPP_NUMBER=whatsapp:+14155238886
```

### 8.5: Restart API

```bash
docker-compose restart api
```

**See full Twilio setup:** [`docs/INTEGRATION_GUIDE.md`](docs/INTEGRATION_GUIDE.md#twilio-whatsapp-integration)

---

## Troubleshooting

### Containers Won't Start

```bash
# Check Docker is running
docker ps

# If error: "Cannot connect to Docker daemon"
# Windows: Start Docker Desktop
# macOS: Start Docker Desktop
# Linux: sudo systemctl start docker
```

### Port Already in Use

```bash
# Check what's using port 8000
# Windows
netstat -ano | findstr :8000

# macOS/Linux
lsof -i :8000

# Kill the process
# Windows
taskkill /PID <PID> /F

# macOS/Linux
kill -9 <PID>
```

### Database Connection Error

```bash
# Check PostgreSQL is healthy
docker-compose ps postgres

# View PostgreSQL logs
docker-compose logs postgres

# Restart PostgreSQL
docker-compose restart postgres
```

### API Returns 500 Error

```bash
# Check API logs
docker-compose logs api

# Check if OpenAI key is set
docker-compose exec api env | grep OPENAI_API_KEY

# Should show: OPENAI_API_KEY=sk-...
```

### ngrok URL Changes

```bash
# Get current ngrok URL
curl http://localhost:4040/api/tunnels | jq -r '.tunnels[0].public_url'

# Update Pub/Sub subscription with new URL
gcloud pubsub subscriptions modify gmail-webhook-local \
  --push-endpoint=https://NEW-URL.ngrok.io/webhooks/gmail
```

### Frontend Can't Connect to Backend

```bash
# Check .env.local has correct URL
cat frontend/.env.local

# Should show: NEXT_PUBLIC_API_URL=http://localhost:8000

# Restart frontend
docker-compose restart web
```

### Kafka Connection Error

```bash
# Check Kafka is healthy
docker-compose ps kafka

# Wait longer - Kafka takes 30-60 seconds to start
docker-compose logs -f kafka
```

### Out of Disk Space

```bash
# Clean up unused Docker resources
docker system prune -a

# Remove old volumes
docker-compose down -v

# Rebuild
docker-compose up --build
```

---

## Quick Reference Commands

```bash
# Start all services
docker-compose up --build

# Start in background
docker-compose up -d

# Stop all services
docker-compose down

# Stop and remove volumes
docker-compose down -v

# View logs
docker-compose logs -f

# View specific service logs
docker-compose logs -f api
docker-compose logs -f worker
docker-compose logs -f web

# Restart service
docker-compose restart api

# Check container status
docker-compose ps

# Access container shell
docker-compose exec api bash
docker-compose exec worker bash
docker-compose exec web bash

# View database
docker-compose exec postgres psql -U postgres -d crm_digital_fte

# View Kafka topics
docker-compose exec kafka kafka-topics --bootstrap-server localhost:9092 --list
```

---

## Next Steps

✅ **System is running!** Now what?

1. **Test the web form:** http://localhost:3000
2. **View API docs:** http://localhost:8000/docs
3. **Check health:** http://localhost:8000/health/advanced
4. **Set up Gmail:** Follow Step 7
5. **Set up WhatsApp:** Follow Step 8
6. **Deploy to Kubernetes:** See [`docs/DEPLOYMENT.md`](docs/DEPLOYMENT.md#kubernetes-deployment)

---

## Support

| Resource | Link |
|----------|------|
| API Documentation | http://localhost:8000/docs |
| Deployment Guide | [`docs/DEPLOYMENT.md`](docs/DEPLOYMENT.md) |
| Integration Guide | [`docs/INTEGRATION_GUIDE.md`](docs/INTEGRATION_GUIDE.md) |
| Runbook | [`docs/RUNBOOK.md`](docs/RUNBOOK.md) |
| GitHub Issues | https://github.com/your-username/crm-digital-fte/issues |

---

**Congratulations! Your Customer Success Digital FTE is running locally!** 🎉

**Total Setup Time:** ~30 minutes
**Services Running:** 5 (PostgreSQL, Kafka, API, Worker, Web)
**Ready for:** Development, Testing, Demo
