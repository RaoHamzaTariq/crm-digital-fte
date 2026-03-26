# Incident Response Runbook

**24-Hour Multi-Channel Chaos Test**

Customer Success Digital FTE

---

## Document Information

| Field | Value |
|-------|-------|
| **Version** | 1.0 |
| **Last Updated** | 2024-01-15 |
| **Owner** | Platform Engineering |
| **Severity Levels** | P1 (Critical), P2 (High), P3 (Medium), P4 (Low) |

---

## Overview

This runbook provides step-by-step incident response procedures for the Customer Success Digital FTE system during the 24-hour multi-channel chaos test.

### System Architecture Summary

```
Customer Message → Webhook/API (FastAPI) → Kafka → Worker → AI Agent → PostgreSQL → Reply
                                              ↓
                                           DLQ (on failure)
```

### Key Components

| Component | Purpose | Failure Impact |
|-----------|---------|----------------|
| FastAPI | Webhook intake | Cannot receive new messages |
| Kafka | Event streaming | Message queue backlog |
| Worker | AI processing | No responses sent |
| PostgreSQL | Data storage | Cannot save/load state |
| OpenAI API | AI agent | Cannot generate responses |

---

## Monitoring Dashboard

### Health Check Endpoints

```bash
# Basic health
curl http://localhost:8000/health

# Advanced diagnostics
curl http://localhost:8000/health/advanced
```

### Kubernetes Monitoring

```bash
# Pod status
kubectl get pods -n customer-success-fte

# Check HPA
kubectl get hpa -n customer-success-fte

# View logs
kubectl logs -f deployment/crm-worker -n customer-success-fte
```

### Kafka Monitoring

```bash
# Check consumer lag
kubectl exec -it crm-kafka -n customer-success-fte -- \
  kafka-consumer-groups --bootstrap-server localhost:9092 --describe

# Check topic status
kubectl exec -it crm-kafka -n customer-success-fte -- \
  kafka-topics --bootstrap-server localhost:9092 --describe
```

---

## Scenario 1: Kafka Broker Goes Down

### Detection

**Symptoms:**
- API returns 500 errors on `/support/submit`
- Worker logs show `KafkaTimeoutError` or `ConnectionRefused`
- Health endpoint shows `kafka.status: disconnected`

**Alerts:**
- Prometheus: `kafka_broker_down`
- Datadog: `Kafka connection failed`

### Impact Analysis

| Severity | Impact |
|----------|--------|
| **Inbound Messages** | ✅ Still accepted (BackgroundTasks queue in memory) |
| **Outbound Responses** | ❌ Delayed until Kafka recovers |
| **Data Loss** | ❌ None (messages queued for DLQ) |

### Response Procedure

#### Step 1: Verify Kafka Status (T+0-2 minutes)

```bash
# Check Kafka pod
kubectl get pod crm-kafka -n customer-success-fte

# Check Kafka logs
kubectl logs crm-kafka -n customer-success-fte

# Test connection
kubectl exec -it crm-api -n customer-success-fte -- \
  python -c "from kafka_client import FTEKafkaProducer; import asyncio; asyncio.run(FTEKafkaProducer().start())"
```

#### Step 2: Check DLQ Queue (T+2-5 minutes)

Messages that fail to publish to Kafka are sent to DLQ:

```bash
# Check API logs for DLQ messages
kubectl logs deployment/crm-api -n customer-success-fte | grep "DLQ"

# Count DLQ messages (if PostgreSQL accessible)
kubectl exec -it crm-postgres -n customer-success-fte -- \
  psql -U postgres -c "SELECT COUNT(*) FROM messages WHERE status = 'dlq'"
```

#### Step 3: Restart Kafka (T+5-10 minutes)

```bash
# Delete Kafka pod (Kubernetes will recreate)
kubectl delete pod crm-kafka -n customer-success-fte

# Wait for new pod
kubectl get pod crm-kafka -n customer-success-fte -w
```

#### Step 4: Verify Recovery (T+10-15 minutes)

```bash
# Check health endpoint
curl http://localhost:8000/health/advanced | jq .kafka

# Test message submission
curl -X POST http://localhost:8000/support/submit \
  -H "Content-Type: application/json" \
  -d '{"name":"Test","email":"test@test.com","subject":"Test","category":"technical","priority":"normal","message":"Test message"}'
```

### How BackgroundTasks Handle This

```python
# api/main.py
@app.post("/webhooks/gmail")
async def gmail_webhook(request: Request, background_tasks: BackgroundTasks):
    # 1. Receive webhook (returns 200 OK in <100ms)
    body = await request.json()
    
    # 2. Schedule async processing (doesn't block response)
    background_tasks.add_task(process_gmail_message_async, body)
    
    # 3. Return immediately (Google/Twilio don't retry)
    return Response(status_code=200)

# If Kafka is down, the background task catches the error:
async def process_gmail_message_async(pubsub_payload):
    try:
        await kafka_producer.send_message(topic="tickets_incoming", value=data)
    except KafkaError:
        # Message sent to DLQ for later retry
        await kafka_producer._send_to_dlq(data, "Kafka down", "tickets_incoming")
```

**Key Point:** Webhooks are acknowledged immediately. Processing failures are isolated to background tasks and DLQ.

---

## Scenario 2: OpenAI API Rate Limits / Timeout

### Detection

**Symptoms:**
- Worker logs show `RateLimitError` or `APITimeoutError`
- Response times increase (>5 seconds)
- Customer messages stuck in "processing" state

**Alerts:**
- OpenAI: `rate_limit_exceeded`
- Worker: `OpenAI API error`

### Impact Analysis

| Severity | Impact |
|----------|--------|
| **Inbound Messages** | ✅ Still accepted and queued |
| **Outbound Responses** | ❌ Delayed until retry succeeds |
| **Data Loss** | ❌ None (message saved to DB, retried via DLQ) |

### Response Procedure

#### Step 1: Verify OpenAI Status (T+0-2 minutes)

```bash
# Check worker logs
kubectl logs deployment/crm-worker -n customer-success-fte | grep "OpenAI"

# Check OpenAI status page
curl https://status.openai.com/api/v2/status.json
```

#### Step 2: Check DLQ for Failed Messages (T+2-5 minutes)

```bash
# Query DLQ topic
kubectl exec -it crm-kafka -n customer-success-fte -- \
  kafka-console-consumer --bootstrap-server localhost:9092 \
  --topic dlq --from-beginning --max-messages 10
```

#### Step 3: Implement Exponential Backoff (T+5-10 minutes)

The worker already implements retry logic:

```python
# workers/message_processor.py
WORKER_CONFIG = {
    "max_retries": 3,
    "retry_delay_seconds": 5,  # Exponential: 5s, 25s, 125s
}
```

If retries exhausted, message goes to DLQ for manual retry.

#### Step 4: Manual DLQ Replay (T+10-20 minutes)

```bash
# Export DLQ messages
kubectl exec -it crm-kafka -n customer-success-fte -- \
  kafka-console-consumer --bootstrap-server localhost:9092 \
  --topic dlq --from-beginning > dlq_messages.json

# After OpenAI recovers, replay messages
cat dlq_messages.json | kubectl exec -it crm-kafka -n customer-success-fte -- \
  kafka-console-producer --bootstrap-server localhost:9092 --topic tickets_incoming
```

### How DLQ Handles This

```python
# workers/message_processor.py
async def process_message(topic, event_dict):
    try:
        # Execute AI agent
        agent_result = await run_agent(user_message, context)
        
    except OpenAIError as error:
        logger.exception(f"OpenAI error: {error}")
        
        # Send to DLQ for later retry
        await self._send_to_dlq(
            original_event=event_dict,
            error_message=str(error),
            error_type="OpenAIError",
        )
        # Worker continues processing other messages
```

**Key Point:** OpenAI failures are caught, logged, and sent to DLQ. Worker continues processing other messages without crashing.

---

## Scenario 3: Kubernetes Pod Killed

### Detection

**Symptoms:**
- `kubectl get pods` shows `Terminating` or `CrashLoopBackOff`
- HPA shows reduced replica count
- Increased latency on health checks

**Alerts:**
- Kubernetes: `PodTerminated`
- Prometheus: `kube_pod_status_phase{phase="Failed"}`

### Impact Analysis

| Severity | Impact |
|----------|--------|
| **Inbound Messages** | ✅ No impact (other pods handle load) |
| **Outbound Responses** | ✅ No impact (HPA auto-scales) |
| **Data Loss** | ❌ None (state in PostgreSQL) |

### Response Procedure

#### Step 1: Check Pod Status (T+0-2 minutes)

```bash
# Get all pods
kubectl get pods -n customer-success-fte

# Describe failed pod
kubectl describe pod crm-worker-abc123 -n customer-success-fte

# Check events
kubectl get events -n customer-success-fte --sort-by='.lastTimestamp'
```

#### Step 2: Verify ReplicaSet Auto-Healing (T+2-5 minutes)

```bash
# Watch new pod spin up
kubectl get pods -n customer-success-fte -w

# Check ReplicaSet status
kubectl get replicaset -n customer-success-fte
```

**Expected Behavior:**
```
NAME                         DESIRED   CURRENT   READY
crm-worker-7d4f8b6c9         3         3         3
crm-worker-7d4f8b6c9-new     3         4         3  ← New pod starting
```

#### Step 3: Check HPA Auto-Scaling (T+5-10 minutes)

```bash
# Check HPA status
kubectl get hpa -n customer-success-fte

# If load is high, HPA should scale up
kubectl get hpa crm-worker-hpa -n customer-success-fte -o yaml
```

**Expected Behavior:**
```
NAME             REFERENCE               TARGETS   MINPODS   MAXPODS   REPLICAS
crm-worker-hpa   Deployment/crm-worker   75%/70%   3         30        5  ← Scaled up
```

#### Step 4: Verify Service Health (T+10-15 minutes)

```bash
# Check all pods healthy
kubectl get pods -n customer-success-fte

# Verify health endpoint
curl http://localhost:8000/health/advanced | jq .
```

### How Kubernetes Handles This

```yaml
# k8s/06-deployment-worker.yaml
spec:
  replicas: 3  # Desired state
  
  # Pod Anti-Affinity spreads pods across nodes
  affinity:
    podAntiAffinity:
      preferredDuringSchedulingIgnoredDuringExecution:
        - weight: 100
          podAffinityTerm:
            labelSelector:
              matchLabels:
                app: crm-worker
            topologyKey: kubernetes.io/hostname
  
  # Liveness Probe detects failures
  containers:
    - livenessProbe:
        httpGet:
          path: /health
          port: 8000
        periodSeconds: 10
        failureThreshold: 3  # Restart after 3 failures
```

**Key Point:** Kubernetes maintains desired state. If a pod dies, ReplicaSet creates a new one. HPA scales based on load. Pod Anti-Affinity ensures pods are spread across nodes.

---

## Escalation Matrix

| Incident Type | P1 Contact | P2 Contact | P3 Contact |
|---------------|------------|------------|------------|
| Kafka Down | Platform Lead | On-Call Engineer | Platform Team |
| OpenAI Errors | AI Team Lead | On-Call Engineer | AI Team |
| Pod Failures | Platform Lead | On-Call Engineer | Platform Team |
| Database Down | DBA Lead | On-Call Engineer | DBA Team |

---

## Post-Incident Checklist

After any incident:

- [ ] Document timeline (T+0 to resolution)
- [ ] Capture logs and metrics
- [ ] Identify root cause
- [ ] Create JIRA ticket for follow-up
- [ ] Update runbook if needed
- [ ] Schedule post-mortem (for P1/P2 incidents)

---

## Contact Information

| Role | Name | Contact |
|------|------|---------|
| On-Call Engineer | TBD | oncall@company.com |
| Platform Lead | TBD | platform-lead@company.com |
| AI Team Lead | TBD | ai-lead@company.com |

---

## Appendix: Useful Commands

```bash
# Quick health check
kubectl get all -n customer-success-fte

# View recent events
kubectl get events -n customer-success-fte --sort-by='.lastTimestamp'

# Restart all pods
kubectl rollout restart deployment -n customer-success-fte

# Check resource usage
kubectl top pods -n customer-success-fte

# Export logs
kubectl logs deployment/crm-worker -n customer-success-fte > worker-logs.txt
```

---

**End of Runbook**

For questions or updates, contact: platform-team@company.com
