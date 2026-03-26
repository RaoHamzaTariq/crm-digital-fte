# API Reference - Customer Success Digital FTE

Complete API documentation for the FastAPI backend.

---

## Base URL

```
Local:     http://localhost:8000
Production: https://api.yourcompany.com
```

## Authentication

Most endpoints are public. Webhook endpoints use signature-based authentication:

- **Gmail**: Pub/Sub push notification verification
- **WhatsApp**: Twilio signature validation (`X-Twilio-Signature` header)

---

## Endpoints

### `POST /support/submit`

Submit a new support request via the web form.

**Request:**

```http
POST /support/submit HTTP/1.1
Host: localhost:8000
Content-Type: application/json
```

```json
{
  "name": "John Doe",
  "email": "john@example.com",
  "subject": "Cannot access my account",
  "category": "technical",
  "priority": "normal",
  "message": "I've tried resetting my password multiple times but I'm not receiving the reset email. Please help.",
  "phone": "+1234567890",
  "company": "Acme Inc",
  "account_id": "ACC-12345"
}
```

**Response (200 OK):**

```json
{
  "success": true,
  "ticket_id": "WEB-A1B2C3D4E5F6",
  "estimated_response_time": "24 hours",
  "priority_level": "normal",
  "message": "Thank you, John Doe. We've received your request.",
  "metadata": {
    "source": "web_form",
    "self_reported_priority": "normal",
    "auto_elevated_priority": "normal",
    "urgency_score": 0,
    "detected_categories": [],
    "customer_company": "Acme Inc",
    "customer_account_id": "ACC-12345",
    "submission_timestamp": "2024-01-15T10:30:00Z"
  }
}
```

**Response (422 Validation Error):**

```json
{
  "detail": [
    {
      "loc": ["body", "email"],
      "msg": "value is not a valid email address",
      "type": "value_error.email"
    }
  ]
}
```

**Auto-Elevation Example:**

If the message contains urgent keywords (`"urgent"`, `"broken"`, `"lawsuit"`, etc.):

```json
{
  "success": true,
  "ticket_id": "WEB-B2C3D4E5F6G7",
  "estimated_response_time": "4 hours",
  "priority_level": "high",
  "metadata": {
    "auto_elevated_priority": "high",
    "urgency_score": 6,
    "detected_categories": ["critical", "legal"]
  }
}
```

---

### `POST /webhooks/gmail`

Receive Gmail Pub/Sub push notifications for new emails.

**Request:**

```http
POST /webhooks/gmail HTTP/1.1
Host: localhost:8000
Content-Type: application/json
X-Goog-PubSub-Message-ID: msg-123456
```

```json
{
  "message": {
    "data": "eyJlbWFpbEFkZHJlc3MiOiJ1c2VyQGV4YW1wbGUuY29tIiwiaGlzdG9yeUlkIjoiMTIzNDU2In0=",
    "messageId": "msg-123456",
    "attributes": {}
  },
  "subscription": "projects/your-project/subscriptions/gmail-sub"
}
```

**Response (200 OK):**

```
(empty body)
```

**Notes:**

- Returns 200 OK immediately (processing happens asynchronously via BackgroundTasks)
- Gmail expects empty response within 3 seconds
- Actual email processing happens in the background worker

---

### `POST /webhooks/whatsapp`

Receive WhatsApp messages via Twilio webhook.

**Request:**

```http
POST /webhooks/whatsapp HTTP/1.1
Host: localhost:8000
Content-Type: application/x-www-form-urlencoded
X-Twilio-Signature: abc123signature
```

```
From=whatsapp:+14155238886
To=whatsapp:+19995551234
Body=Hello, I need help with my account
MessageSid=SM1234567890
```

**Response (200 OK):**

```xml
<?xml version="1.0" encoding="UTF-8"?>
<Response></Response>
```

**Notes:**

- Returns empty TwiML response (tells Twilio we received the message)
- Actual processing happens asynchronously
- Signature validation ensures webhook authenticity

---

### `GET /health`

Basic health check endpoint.

**Request:**

```http
GET /health HTTP/1.1
Host: localhost:8000
```

**Response (200 OK):**

```json
{
  "status": "healthy",
  "service": "customer-success-digital-fte",
  "timestamp": "2024-01-15T10:30:00Z"
}
```

---

### `GET /health/advanced`

Advanced health check with full system diagnostics.

**Request:**

```http
GET /health/advanced HTTP/1.1
Host: localhost:8000
```

**Response (200 OK):**

```json
{
  "status": "healthy",
  "service": "customer-success-digital-fte",
  "version": "1.0.0",
  "uptime": {
    "seconds": 7200,
    "human_readable": "2 hours"
  },
  "channels": {
    "gmail": {
      "active": true,
      "status": "operational"
    },
    "whatsapp": {
      "active": true,
      "status": "operational"
    },
    "web_form": {
      "active": true,
      "status": "operational"
    }
  },
  "kafka": {
    "status": "connected",
    "topic": "tickets_incoming"
  },
  "database": {
    "status": "connected"
  },
  "timestamp": "2024-01-15T10:30:00Z"
}
```

**Response (503 Service Unavailable):**

```json
{
  "status": "unhealthy",
  "service": "customer-success-digital-fte",
  "uptime": {
    "seconds": 300,
    "human_readable": "5 minutes"
  },
  "channels": {
    "gmail": {
      "active": true,
      "status": "degraded"
    }
  },
  "kafka": {
    "status": "disconnected",
    "error": "Connection refused"
  },
  "timestamp": "2024-01-15T10:30:00Z"
}
```

---

### `GET /customers/lookup`

Look up a customer by email or phone to view their conversation history.

**Request:**

```http
GET /customers/lookup?email=john@example.com HTTP/1.1
Host: localhost:8000
```

**Query Parameters:**

| Parameter | Type | Description |
|-----------|------|-------------|
| `email` | string | Customer email address (optional) |
| `phone` | string | Customer phone number (optional) |
| `limit` | integer | Max conversations to return (default: 10) |

**Response (200 OK):**

```json
{
  "success": true,
  "customer": {
    "id": "cust-123456",
    "name": "John Doe",
    "email": "john@example.com",
    "phone": "+1234567890",
    "vip_status": false,
    "churn_risk_score": 0.15,
    "created_at": "2024-01-01T00:00:00Z"
  },
  "conversations": [
    {
      "id": "conv-abc123",
      "initial_channel": "web_form",
      "status": "open",
      "sentiment_trend": 0.45,
      "created_at": "2024-01-15T10:30:00Z",
      "message_count": 3
    },
    {
      "id": "conv-def456",
      "initial_channel": "gmail",
      "status": "resolved",
      "sentiment_trend": 0.75,
      "created_at": "2024-01-10T08:00:00Z",
      "message_count": 5
    }
  ],
  "total_conversations": 2
}
```

**Response (404 Not Found):**

```json
{
  "success": false,
  "error": "Customer not found"
}
```

---

## Error Codes

| Status Code | Description |
|-------------|-------------|
| 200 | Success |
| 400 | Bad Request (invalid payload) |
| 401 | Unauthorized (invalid signature) |
| 404 | Not Found |
| 422 | Validation Error (Pydantic) |
| 500 | Internal Server Error |
| 503 | Service Unavailable |

---

## Rate Limiting

| Endpoint | Limit |
|----------|-------|
| `/support/submit` | 100 requests/minute |
| `/webhooks/*` | 1000 requests/minute |
| `/health/*` | No limit |
| `/customers/lookup` | 60 requests/minute |

---

## Webhook Payload Examples

### Gmail Pub/Sub Message

```json
{
  "message": {
    "data": "eyJlbWFpbEFkZHJlc3MiOiJ1c2VyQGV4YW1wbGUuY29tIiwiaGlzdG9yeUlkIjoiMTIzNDU2In0=",
    "messageId": "msg-123456",
    "attributes": {
      "historyId": "123456"
    }
  },
  "subscription": "projects/your-project/subscriptions/gmail-sub"
}
```

### Twilio WhatsApp Message

```
From=whatsapp:+14155238886
To=whatsapp:+19995551234
Body=Hi, I need help with billing
MediaUrl0=https://media.twilio.com/image.jpg
MediaContentType0=image/jpeg
MessageSid=SM1234567890
AccountSid=AC1234567890
```

---

## OpenAPI Documentation

Interactive API documentation is available at:

```
http://localhost:8000/docs     (Swagger UI)
http://localhost:8000/redoc    (ReDoc)
```

---

## Support

For API issues or questions:
- Email: api-support@yourcompany.com
- Documentation: https://docs.yourcompany.com/api
