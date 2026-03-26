-- Customer Success Digital FTE - PostgreSQL CRM Schema
-- Enables pgvector extension for semantic knowledge base search with HNSW indexing

-- Enable required extensions
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pgvector";

-- Configure vector dimensions for OpenAI embeddings (text-embedding-3-small/large)
SELECT vector_set_dimension(1536);

-- ============================================================================
-- TABLE: customers
-- Core CRM table with VIP status and churn risk detection for priority routing
-- ============================================================================
CREATE TABLE customers (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    email VARCHAR(255),
    phone VARCHAR(50),
    name VARCHAR(255) NOT NULL,
    vip_status BOOLEAN DEFAULT FALSE,
    churn_risk_score DECIMAL(5,4) DEFAULT 0.0000 CHECK (churn_risk_score >= 0.0 AND churn_risk_score <= 1.0),
    metadata JSONB DEFAULT '{}'::jsonb,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Indexes for frequent lookups
CREATE INDEX idx_customers_email ON customers(email) WHERE email IS NOT NULL;
CREATE INDEX idx_customers_phone ON customers(phone) WHERE phone IS NOT NULL;
CREATE INDEX idx_customers_vip_status ON customers(vip_status) WHERE vip_status = TRUE;
CREATE INDEX idx_customers_churn_risk ON customers(churn_risk_score) WHERE churn_risk_score > 0.7;
CREATE INDEX idx_customers_metadata ON customers USING GIN(metadata);

-- ============================================================================
-- TABLE: customer_identifiers
-- Cross-channel identity resolution: link email, phone, WhatsApp ID to customer
-- ============================================================================
CREATE TABLE customer_identifiers (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    customer_id UUID NOT NULL REFERENCES customers(id) ON DELETE CASCADE,
    identifier_type VARCHAR(50) NOT NULL CHECK (identifier_type IN ('email', 'phone', 'whatsapp_id', 'gmail_id')),
    identifier_value VARCHAR(255) NOT NULL,
    verified BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    UNIQUE(customer_id, identifier_type, identifier_value)
);

CREATE INDEX idx_customer_identifiers_value ON customer_identifiers(identifier_value);
CREATE INDEX idx_customer_identifiers_type_value ON customer_identifiers(identifier_type, identifier_value);

-- ============================================================================
-- TABLE: conversations
-- Thread tracking with sentiment trend and escalation summary for smart handoff
-- ============================================================================
CREATE TABLE conversations (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    customer_id UUID NOT NULL REFERENCES customers(id) ON DELETE CASCADE,
    initial_channel VARCHAR(50) NOT NULL CHECK (initial_channel IN ('gmail', 'whatsapp', 'web_form')),
    status VARCHAR(50) DEFAULT 'open' CHECK (status IN ('open', 'pending', 'resolved', 'escalated', 'closed')),
    sentiment_trend DECIMAL(5,4) DEFAULT 0.5000 CHECK (sentiment_trend >= 0.0 AND sentiment_trend <= 1.0),
    escalation_summary TEXT,
    assigned_to VARCHAR(255),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    resolved_at TIMESTAMP WITH TIME ZONE
);

CREATE INDEX idx_conversations_customer_id ON conversations(customer_id);
CREATE INDEX idx_conversations_status ON conversations(status) WHERE status IN ('open', 'escalated');
CREATE INDEX idx_conversations_initial_channel ON conversations(initial_channel);
CREATE INDEX idx_conversations_escalation_summary ON conversations(escalation_summary) WHERE escalation_summary IS NOT NULL;

-- ============================================================================
-- TABLE: messages
-- Immutable message log with tool call tracking for agent audit trail
-- ============================================================================
CREATE TABLE messages (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    conversation_id UUID NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
    channel VARCHAR(50) NOT NULL CHECK (channel IN ('gmail', 'whatsapp', 'web_form')),
    direction VARCHAR(20) NOT NULL CHECK (direction IN ('inbound', 'outbound')),
    role VARCHAR(50) NOT NULL CHECK (role IN ('user', 'assistant', 'system')),
    content TEXT NOT NULL,
    latency_ms INTEGER,
    tool_calls JSONB DEFAULT '[]'::jsonb,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

CREATE INDEX idx_messages_conversation_id ON messages(conversation_id);
CREATE INDEX idx_messages_channel ON messages(channel);
CREATE INDEX idx_messages_direction ON messages(direction);
CREATE INDEX idx_messages_created_at ON messages(created_at DESC);
CREATE INDEX idx_messages_tool_calls ON messages USING GIN(tool_calls);

-- ============================================================================
-- TABLE: tickets
-- Structured ticket tracking with priority for VIP/churn risk customers
-- ============================================================================
CREATE TABLE tickets (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    conversation_id UUID NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
    customer_id UUID NOT NULL REFERENCES customers(id) ON DELETE CASCADE,
    category VARCHAR(100) NOT NULL,
    priority INTEGER DEFAULT 1 CHECK (priority BETWEEN 1 AND 5),
    status VARCHAR(50) DEFAULT 'open' CHECK (status IN ('open', 'in_progress', 'waiting_on_customer', 'resolved', 'closed')),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

CREATE INDEX idx_tickets_conversation_id ON tickets(conversation_id);
CREATE INDEX idx_tickets_customer_id ON tickets(customer_id);
CREATE INDEX idx_tickets_status ON tickets(status) WHERE status IN ('open', 'in_progress');
CREATE INDEX idx_tickets_priority ON tickets(priority DESC);

-- ============================================================================
-- TABLE: knowledge_base
-- Semantic search with HNSW index for fast approximate nearest neighbor search
-- ============================================================================
CREATE TABLE knowledge_base (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    title VARCHAR(255) NOT NULL,
    content TEXT NOT NULL,
    category VARCHAR(100),
    embedding VECTOR(1536) NOT NULL,
    metadata JSONB DEFAULT '{}'::jsonb,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- HNSW index for cosine similarity search (state-of-the-art vector indexing)
-- m=16: number of connections per layer, ef_construction=64: build-time search depth
CREATE INDEX idx_knowledge_base_embedding ON knowledge_base USING hnsw (embedding vector_cosine_ops) WITH (m = 16, ef_construction = 64);

CREATE INDEX idx_knowledge_base_category ON knowledge_base(category);
CREATE INDEX idx_knowledge_base_metadata ON knowledge_base USING GIN(metadata);

-- ============================================================================
-- TABLE: channel_configs
-- Channel-specific templates, webhook configs, and formatting rules
-- ============================================================================
CREATE TABLE channel_configs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    channel_name VARCHAR(50) NOT NULL UNIQUE CHECK (channel_name IN ('gmail', 'whatsapp', 'web_form')),
    config JSONB NOT NULL DEFAULT '{}'::jsonb,
    templates JSONB DEFAULT '{}'::jsonb,
    active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

CREATE INDEX idx_channel_configs_active ON channel_configs(active) WHERE active = TRUE;

-- ============================================================================
-- TABLE: agent_metrics
-- Real-time agent performance tracking per channel
-- ============================================================================
CREATE TABLE agent_metrics (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    metric_name VARCHAR(100) NOT NULL,
    metric_value DECIMAL(10,4) NOT NULL,
    channel VARCHAR(50) CHECK (channel IN ('gmail', 'whatsapp', 'web_form', 'all')),
    recorded_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    metadata JSONB DEFAULT '{}'::jsonb
);

CREATE INDEX idx_agent_metrics_name ON agent_metrics(metric_name);
CREATE INDEX idx_agent_metrics_channel ON agent_metrics(channel);
CREATE INDEX idx_agent_metrics_recorded_at ON agent_metrics(recorded_at DESC);
CREATE INDEX idx_agent_metrics_composite ON agent_metrics(metric_name, channel, recorded_at DESC);

-- ============================================================================
-- TRIGGER: Auto-update updated_at timestamps
-- ============================================================================
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_customers_updated_at
    BEFORE UPDATE ON customers
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER trg_conversations_updated_at
    BEFORE UPDATE ON conversations
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER trg_tickets_updated_at
    BEFORE UPDATE ON tickets
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER trg_knowledge_base_updated_at
    BEFORE UPDATE ON knowledge_base
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER trg_channel_configs_updated_at
    BEFORE UPDATE ON channel_configs
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

-- ============================================================================
-- SEED DATA: Default channel configurations
-- ============================================================================
INSERT INTO channel_configs (channel_name, config, templates) VALUES
('gmail', 
 '{"webhook_endpoint": "/api/channels/gmail", "max_attachment_size_mb": 10, "polling_interval_seconds": 60}'::jsonb,
 '{"greeting": "Dear {customer_name},", "closing": "Best regards,\nCustomer Success Team"}'::jsonb),
('whatsapp', 
 '{"webhook_endpoint": "/api/channels/whatsapp", "max_message_length": 300, "business_phone_id": ""}'::jsonb,
 '{"greeting": "Hi {customer_name}! 👋", "closing": "Thanks,\nSupport Team"}'::jsonb),
('web_form', 
 '{"webhook_endpoint": "/api/channels/web", "require_email": true, "require_name": true}'::jsonb,
 '{"greeting": "Hello {customer_name},", "closing": "Best,\nCustomer Support"}'::jsonb);
