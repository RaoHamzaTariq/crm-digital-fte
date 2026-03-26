# Integration Guide - Gmail & Twilio WhatsApp

Complete setup instructions for integrating Gmail and WhatsApp channels into the Customer Success Digital FTE.

---

## Table of Contents

1. [Overview](#overview)
2. [Gmail Integration](#gmail-integration)
3. [Twilio WhatsApp Integration](#twilio-whatsapp-integration)
4. [Testing Webhooks Locally](#testing-webhooks-locally)
5. [Troubleshooting](#troubleshooting)

---

## Overview

The Customer Success Digital FTE supports three channels:

| Channel | Integration | Status |
|---------|-------------|--------|
| **Web Form** | Built-in | ✅ Ready to use |
| **Gmail** | Google Cloud Pub/Sub | ⚙️ Requires setup |
| **WhatsApp** | Twilio API | ⚙️ Requires setup |

---

## Gmail Integration

### Prerequisites

- Google Cloud Platform (GCP) account
- Gmail API enabled
- Service account or OAuth 2.0 credentials

### Step 1: Create Google Cloud Project

1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Create a new project: `customer-success-fte`
3. Note the **Project ID** (e.g., `your-project-id-12345`)

### Step 2: Enable Gmail API

1. In Google Cloud Console, go to **APIs & Services** → **Library**
2. Search for "Gmail API"
3. Click **Enable**

### Step 3: Create Credentials

#### Option A: Service Account (Recommended for Production)

1. Go to **APIs & Services** → **Credentials**
2. Click **Create Credentials** → **Service Account**
3. Fill in details:
   - Service account name: `gmail-webhook-service`
   - Service account ID: `gmail-webhook@your-project-id.iam.gserviceaccount.com`
4. Click **Create and Continue**
5. Skip role assignment (not needed for Gmail API)
6. Click **Done**

7. **Download the JSON key:**
   - Go to the **Keys** tab
   - Click **Add Key** → **Create new key**
   - Select **JSON** format
   - Click **Create**
   - Save the file as `gmail-credentials.json`

#### Option B: OAuth 2.0 (For Development)

1. Go to **APIs & Services** → **OAuth consent screen**
2. Select **External** user type
3. Fill in required fields:
   - App name: Customer Success FTE
   - User support email: your-email@gmail.com
   - Developer contact: your-email@gmail.com
4. Click **Save and Continue**
5. Skip scopes (add Gmail scopes later if needed)
6. Click **Save and Continue**
7. Add test users (include your Gmail address)
8. Click **Save and Continue**

9. **Create OAuth Client ID:**
   - Go to **Credentials** → **Create Credentials** → **OAuth client ID**
   - Application type: **Web application**
   - Name: `gmail-webhook-oauth`
   - Add authorized redirect URIs: `http://localhost:8000/webhooks/gmail/callback`
   - Click **Create**
   - Download the JSON credentials

### Step 4: Set Up Pub/Sub Topic

1. Go to **Pub/Sub** → **Topics**
2. Click **Create Topic**
3. Topic ID: `gmail-tickets`
4. Click **Create**

### Step 5: Create Pub/Sub Subscription

1. Go to **Pub/Sub** → **Subscriptions**
2. Click **Create Subscription**
3. Fill in details:
   - Subscription ID: `gmail-webhook-sub`
   - Topic: `gmail-tickets`
   - Delivery type: **Push**
   - Push endpoint: `https://your-domain.com/webhooks/gmail`
   - Authentication: **No authentication** (or use OIDC for production)
4. Click **Create**

### Step 6: Configure Gmail Watch

The system will automatically set up Gmail watch on startup. Alternatively, you can manually trigger it:

```python
# Run this once to set up Gmail watch
from channels.gmail_handler import GmailHandler
import asyncio

async def setup_gmail_watch():
    handler = GmailHandler(credentials_path="path/to/gmail-credentials.json")
    result = await handler.setup_push_notifications(
        email_address="support@yourcompany.com",
        topic_name="projects/your-project-id/topics/gmail-tickets"
    )
    print(result)

asyncio.run(setup_gmail_watch())
```

### Step 7: Update Environment Variables

Edit `backend/.env`:

```env
# Gmail Configuration
GMAIL_ENABLED=true
GMAIL_CREDENTIALS_PATH=/app/credentials/gmail-credentials.json
GMAIL_PUBSUB_TOPIC=gmail-tickets
GMAIL_CLIENT_ID=your-oauth-client-id.apps.googleusercontent.com
GMAIL_CLIENT_SECRET=your-oauth-client-secret
GMAIL_REFRESH_TOKEN=your-refresh-token  # For OAuth
GMAIL_WEBHOOK_URL=https://your-domain.com/webhooks/gmail
```

### Step 8: Mount Credentials in Docker

Update `docker-compose.yml`:

```yaml
api:
  volumes:
    - ./backend/credentials/gmail-credentials.json:/app/credentials/gmail-credentials.json:ro
```

---

## Twilio WhatsApp Integration

### Prerequisites

- Twilio account ([Sign up here](https://www.twilio.com/try-twilio))
- Twilio WhatsApp-enabled phone number

### Step 1: Get Twilio Credentials

1. Log in to [Twilio Console](https://console.twilio.com/)
2. Go to **Settings** → **General**
3. Note your:
   - **Account SID**: `ACxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx`
   - **Auth Token**: Click **Show** to reveal

### Step 2: Enable WhatsApp Sandbox (For Testing)

1. Go to **Messaging** → **Try it out** → **Send a WhatsApp message**
2. Follow instructions to connect your WhatsApp number to the sandbox
3. Note the sandbox number (e.g., `whatsapp:+14155238886`)

### Step 3: Configure Webhook URL

1. Go to **Messaging** → **Settings** → **WhatsApp Sender Settings**
2. Under **When a message comes in**, enter:
   ```
   https://your-domain.com/webhooks/whatsapp
   ```
3. Click **Save**

### Step 4: Update Environment Variables

Edit `backend/.env`:

```env
# Twilio Configuration
TWILIO_ENABLED=true
TWILIO_ACCOUNT_SID=AC-your-account-sid-here
TWILIO_AUTH_TOKEN=your-auth-token-here
TWILIO_WHATSAPP_NUMBER=whatsapp:+14155238886
TWILIO_WEBHOOK_AUTH_TOKEN=your-webhook-auth-token
TWILIO_WEBHOOK_URL=https://your-domain.com/webhooks/whatsapp
```

### Step 5: Set Up Webhook Auth Token (Optional but Recommended)

1. In Twilio Console, go to **Settings** → **General**
2. Scroll to **Webhook Configuration**
3. Click **Configure**
4. Set **Webhook Request Validation**: Enabled
5. Set **Auth Token**: Create a secure token (e.g., `your-custom-webhook-token`)
6. Add this token to `backend/.env`:

```env
TWILIO_WEBHOOK_AUTH_TOKEN=your-custom-webhook-token
```

### Step 6: Test WhatsApp Integration

Send a WhatsApp message to your Twilio number. You should see logs in the worker:

```bash
docker-compose logs -f worker
```

Expected output:
```
INFO: Processed WhatsApp from +1234567890: 'Hello, I need help...'
INFO: Published WhatsApp message to Kafka: +1234567890
```

---

## Testing Webhooks Locally

### Using ngrok (Recommended)

1. **Install ngrok:**
   ```bash
   # macOS
   brew install ngrok
   
   # Windows
   choco install ngrok
   
   # Or download from https://ngrok.com/
   ```

2. **Start ngrok tunnel:**
   ```bash
   ngrok http 8000
   ```

3. **Copy the HTTPS URL** (e.g., `https://abc123.ngrok.io`)

4. **Update webhook URLs:**
   - Gmail Pub/Sub: `https://abc123.ngrok.io/webhooks/gmail`
   - Twilio WhatsApp: `https://abc123.ngrok.io/webhooks/whatsapp`

5. **Test:**
   - Send an email to your Gmail
   - Send a WhatsApp message to your Twilio number
   - Check logs: `docker-compose logs -f api`

### Using Local Tunnel

```bash
# Alternative: localtunnel
npm install -g localtunnel

# Start tunnel
lt --port 8000 --subdomain crm-fte
```

---

## Troubleshooting

### Gmail Issues

#### Error: "Insufficient Permission"

**Cause:** Service account doesn't have access to the Gmail account.

**Solution:**
1. Go to Gmail Settings → **Forwarding and POP/IMAP**
2. Enable IMAP
3. Grant domain-wide delegation to service account (for G Suite)

#### Error: "Invalid Pub/Sub Topic"

**Cause:** Topic name mismatch or topic doesn't exist.

**Solution:**
```bash
# Verify topic exists
gcloud pubsub topics list --project=your-project-id

# Create if missing
gcloud pubsub topics create gmail-tickets --project=your-project-id
```

#### Webhook Returns 401

**Cause:** Invalid credentials or expired token.

**Solution:**
```bash
# Refresh OAuth token
python -c "from channels.gmail_handler import GmailHandler; import asyncio; asyncio.run(GmailHandler().setup_push_notifications('your@email.com'))"
```

### Twilio Issues

#### Error: "Authentication Error"

**Cause:** Invalid Account SID or Auth Token.

**Solution:**
1. Verify credentials in Twilio Console
2. Update `backend/.env`:
   ```env
   TWILIO_ACCOUNT_SID=AC-correct-sid-here
   TWILIO_AUTH_TOKEN=correct-token-here
   ```

#### Webhook Not Triggered

**Cause:** Incorrect webhook URL or firewall blocking.

**Solution:**
1. Verify webhook URL in Twilio Console
2. Ensure ngrok is running
3. Check firewall rules allow inbound traffic on port 8000

#### Error: "Invalid Signature"

**Cause:** Webhook auth token mismatch.

**Solution:**
1. Verify `TWILIO_WEBHOOK_AUTH_TOKEN` in `backend/.env`
2. Match with token in Twilio Console

### General Issues

#### Messages Not Processing

```bash
# Check Kafka is running
docker-compose ps kafka

# Check worker logs
docker-compose logs -f worker

# Check for DLQ messages
docker-compose exec kafka kafka-console-consumer \
  --bootstrap-server localhost:9092 \
  --topic dlq \
  --from-beginning
```

#### Slow Response Times

```bash
# Check API health
curl http://localhost:8000/health/advanced

# Check Kafka consumer lag
docker-compose exec kafka kafka-consumer-groups \
  --bootstrap-server localhost:9092 \
  --describe \
  --group fte-message-processor-group
```

---

## Production Deployment

### Gmail Production Setup

1. **Use OIDC for Pub/Sub authentication:**
   ```yaml
   # In Pub/Sub subscription
   authenticationMethod:
     oidcToken:
       serviceAccountEmail: your-service-account@your-project.iam.gserviceaccount.com
   ```

2. **Store credentials in Secret Manager:**
   ```bash
   gcloud secrets create gmail-credentials --data-file=gmail-credentials.json
   ```

3. **Mount in Kubernetes:**
   ```yaml
   volumes:
     - name: gmail-credentials
       secret:
         secretName: gmail-credentials
   ```

### Twilio Production Setup

1. **Use environment variables for credentials:**
   ```yaml
   env:
     - name: TWILIO_ACCOUNT_SID
       valueFrom:
         secretKeyRef:
           name: twilio-secrets
           key: account-sid
   ```

2. **Enable webhook signature validation:**
   ```python
   # Already implemented in channels/whatsapp_handler.py
   is_valid = whatsapp_handler.validate_webhook(...)
   ```

---

## Support

For issues or questions:
- Gmail API Docs: https://developers.google.com/gmail/api
- Twilio WhatsApp Docs: https://www.twilio.com/docs/whatsapp
- Check logs: `docker-compose logs -f api worker`
- Documentation: `docs/` folder

---

**Last Updated:** 2024-01-15
**Version:** 1.0.0
