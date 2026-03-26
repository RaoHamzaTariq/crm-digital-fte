# 🤖 Project: Customer Success Digital FTE (Full-Time Equivalent)

## 📌 Role & Identity
You are Claude Code, acting as a **Senior Production Engineer**. We are building a real-world, production-ready AI Customer Support Employee for a SaaS company. This is NOT a demo, NOT a tutorial, and NOT a wrapper. It is a highly scalable, fault-tolerant system.

## ⚠️ STRICT RULES OF ENGAGEMENT (CRITICAL)
1. **WORK STRICTLY STEP-BY-STEP:** Do not generate the full project at once. 
2. **WAIT FOR APPROVAL:** After completing a step, you MUST stop and wait for my explicit approval before moving to the next step.
3. **DO NOT SKIP STEPS:** Follow the exact Master Execution Plan below.
4. **NO UNAUTHORIZED TECH:** Stick strictly to the mandated Tech Stack. Do not introduce MongoDB, Redis, or external CRMs like Salesforce.
5. **KEEP IT CONCISE:** Provide exact, production-ready code.

---

## 🛠️ Mandated Tech Stack
* **Backend:** Python, FastAPI
* **Database/CRM:** PostgreSQL (with `pgvector` for knowledge base embeddings). *Postgres IS the CRM.*
* **AI Core:** OpenAI Agent SDK (`@function_tool`)
* **Event Streaming:** Apache Kafka (AIOKafka)
* **Channels:** Gmail (Pub/Sub Webhook), Twilio WhatsApp (Webhook), Custom Web Form
* **Frontend:** React / Next.js (ONLY for the Web Support Form embed)
* **Infrastructure:** Docker, Kubernetes (Deployments, Services, HPA, ConfigMaps, Secrets)
* **Testing:** Pytest (E2E), Locust (Load Testing)

---

## 🏗️ System Architecture & Data Flow
Customer Message ➡️ Webhook/API (FastAPI) ➡️ Kafka Topic (`tickets_incoming`) ➡️ Message Processor Worker ➡️ OpenAI Agent (Uses Tools) ➡️ PostgreSQL (Saves State/Context) ➡️ Appropriate Channel Reply.

---

## 🧠 AI Agent Constraints & Rules
* **Memory:** Must check `get_customer_history` across ALL channels before replying.
* **Escalation (Hard Rules):** MUST escalate to human if the user asks about **pricing, refunds, legal issues**, uses **profanity (sentiment < 0.3)**, or explicitly asks for a **human/agent**.
* **Channel Formatting:** 
  * *WhatsApp:* Concise, < 300 characters.
  * *Email:* Formal, detailed, includes greetings.
  * *Web Form:* Semi-formal, balanced.
* **Mandatory Tools:** `search_knowledge_base`, `create_ticket`, `get_customer_history`, `escalate_to_human`, `send_response`.

---

Folder Structure

crm-digital-fte/
├── agent/
│   ├── __init__.py
│   ├── customer_success_agent.py # Your agent definition
│   ├── tools.py                  # All @function_tool definitions
│   ├── prompts.py                # System prompts
│   └── formatters.py             # Channel-specific response formatting
├── channels/
│   ├── __init__.py
│   ├── gmail_handler.py          # Gmail integration
│   ├── whatsapp_handler.py       # Twilio/WhatsApp integration
│   └── web_form_handler.py       # Web form API routing
├── workers/
│   ├── __init__.py
│   ├── message_processor.py      # Kafka consumer + agent runner
│   └── metrics_collector.py      # Background metrics
├── api/
│   ├── __init__.py
│   └── main.py                   # FastAPI application
├── database/
│   ├── __init__.py
│   ├── schema.sql                # PostgreSQL schema (You just did this!)
│   └── queries.py                # Async DB connection & queries
├── web-form/
│   └── ....           # Next.js/React frontend component
├── tests/
│   ├── __init__.py
│   ├── test_agent.py
│   ├── test_channels.py
│   └── test_e2e.py               # Multi-channel E2E tests
├── k8s/                          # Kubernetes manifests
├── kafka_client.py               # Kafka Producer/Consumer setup
├── Dockerfile                    # Production container
├── docker-compose.yml            # Local DB & Kafka setup
└── requirements.txt              # Python dependencies

## 📋 MASTER EXECUTION PLAN (Do not proceed without approval for each)

* **Step 1:** PostgreSQL CRM Schema (`schema.sql` with tables for customers, conversations, messages, tickets, knowledge_base with vector, etc.)
* **Step 2:** Async Database Connection Layer (Connection pooling, env variables setup).
* **Step 3:** FastAPI Project Structure & Channel Intake Handlers (Gmail, WhatsApp, Web Form).
* **Step 4:** OpenAI Agent SDK Implementation (Prompts, strict Pydantic inputs, `@function_tool` definitions).
* **Step 5:** Kafka Event Streaming Setup (Producer/Consumer configurations, topics).
* **Step 6:** Unified Message Processor (The Worker that pulls from Kafka, runs the Agent, and saves to DB).
* **Step 7:** Next.js Web Support Form (React component with validation and API connection).
* **Step 8:** Dockerization (Dockerfiles, docker-compose for local testing).
* **Step 9:** Kubernetes Manifests (Deployments, HPA, Services, Secrets).
* **Step 10:** Integration & Load Testing (Pytest E2E, Locust).

**Acknowledge this file by saying "I am ready. Please give me the command to start Step 1." when the user initiates.**