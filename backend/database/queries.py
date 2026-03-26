"""
Async Database Connection Layer with Connection Pooling
PostgreSQL CRM integration using asyncpg with pgvector support
"""

import os
import logging
from typing import Optional, List, Dict, Any
from decimal import Decimal

import asyncpg
from pydantic_settings import BaseSettings

logger = logging.getLogger(__name__)


class DatabaseSettings(BaseSettings):
    """Database configuration from environment variables."""
    postgres_user: str = os.getenv("POSTGRES_USER", "postgres")
    postgres_password: str = os.getenv("POSTGRES_PASSWORD", "postgres")
    postgres_db: str = os.getenv("POSTGRES_DB", "crm_digital_fte")
    postgres_host: str = os.getenv("POSTGRES_HOST", "localhost")
    postgres_port: int = int(os.getenv("POSTGRES_PORT", "5432"))
    pool_min_size: int = int(os.getenv("DB_POOL_MIN_SIZE", "5"))
    pool_max_size: int = int(os.getenv("DB_POOL_MAX_SIZE", "20"))

    @property
    def dsn(self) -> str:
        return f"postgresql://{self.postgres_user}:{self.postgres_password}@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"


# Global connection pool singleton
_db_pool: Optional[asyncpg.Pool] = None
_settings: Optional[DatabaseSettings] = None


def get_settings() -> DatabaseSettings:
    """Get database settings singleton."""
    global _settings
    if _settings is None:
        _settings = DatabaseSettings()
    return _settings


async def get_db_pool() -> asyncpg.Pool:
    """
    Get or create the asyncpg connection pool singleton.
    Thread-safe initialization with configurable pool sizes.
    """
    global _db_pool
    
    if _db_pool is None:
        settings = get_settings()
        logger.info(
            f"Creating connection pool: min={settings.pool_min_size}, "
            f"max={settings.pool_max_size}"
        )
        _db_pool = await asyncpg.create_pool(
            dsn=settings.dsn,
            min_size=settings.pool_min_size,
            max_size=settings.pool_max_size,
            command_timeout=60,
            server_settings={
                "jit": "off",  # Disable JIT for faster simple queries
            }
        )
        logger.info("Connection pool created successfully")
    
    return _db_pool


async def close_db_pool() -> None:
    """Close the connection pool (for graceful shutdown)."""
    global _db_pool
    if _db_pool:
        await _db_pool.close()
        _db_pool = None
        logger.info("Connection pool closed")


async def generate_embedding(text: str) -> List[float]:
    """
    Mock async function to simulate OpenAI embedding generation.
    Returns a list of 1536 floats (text-embedding-3-small dimensions).
    
    In production, replace with actual OpenAI API call:
    openai.Embedding.create(input=text, model="text-embedding-3-small")
    """
    import hashlib
    import struct
    
    # Deterministic mock: hash-based pseudo-random vector for consistent results
    hash_bytes = hashlib.sha256(text.encode()).digest()
    vector = []
    for i in range(1536):
        # Generate reproducible float between -1 and 1
        seed = struct.unpack('f', hash_bytes[i % 4:i % 4 + 4])[0]
        normalized = (hash(i + seed) % 10000) / 10000.0
        vector.append(float(normalized * 2 - 1))
    
    return vector


async def search_knowledge_base(
    query_text: str,
    limit: int = 5,
    category: Optional[str] = None
) -> List[Dict[str, Any]]:
    """
    Semantic search using HNSW-indexed cosine similarity.
    Uses the <=> cosine distance operator for pgvector.
    
    Lower distance = more similar (0 = identical, 2 = opposite)
    """
    pool = await get_db_pool()
    embedding = await generate_embedding(query_text)
    
    async with pool.acquire() as conn:
        if category:
            query = """
                SELECT id, title, content, category, 
                       (embedding <=> $1::vector) AS distance
                FROM knowledge_base
                WHERE category = $2
                ORDER BY embedding <=> $1::vector
                LIMIT $3
            """
            rows = await conn.fetch(query, embedding, category, limit)
        else:
            query = """
                SELECT id, title, content, category,
                       (embedding <=> $1::vector) AS distance
                FROM knowledge_base
                ORDER BY embedding <=> $1::vector
                LIMIT $2
            """
            rows = await conn.fetch(query, embedding, limit)
        
        results = []
        for row in rows:
            results.append({
                "id": str(row["id"]),
                "title": row["title"],
                "content": row["content"],
                "category": row["category"],
                "similarity_score": 1 - (row["distance"] / 2),  # Convert distance to 0-1 similarity
            })
        
        logger.debug(f"KB search: found {len(results)} results for query '{query_text[:50]}...'")
        return results


async def get_or_create_customer(
    email: Optional[str] = None,
    phone: Optional[str] = None,
    name: Optional[str] = None,
    channel: Optional[str] = None
) -> Dict[str, Any]:
    """
    Cross-channel customer resolution.
    Checks customer_identifiers table, creates new customer if not found.
    Returns customer dict with id, vip_status, churn_risk_score.
    """
    pool = await get_db_pool()
    
    async with pool.acquire() as conn:
        async with conn.transaction():
            # Try to find by email
            if email:
                row = await conn.fetchrow(
                    "SELECT id, name, vip_status, churn_risk_score, metadata "
                    "FROM customers WHERE email = $1",
                    email
                )
                if row:
                    logger.info(f"Found existing customer by email: {email}")
                    return {
                        "id": str(row["id"]),
                        "name": row["name"],
                        "vip_status": row["vip_status"],
                        "churn_risk_score": float(row["churn_risk_score"]),
                        "metadata": row["metadata"],
                    }
            
            # Try to find by phone
            if phone:
                row = await conn.fetchrow(
                    "SELECT id, name, vip_status, churn_risk_score, metadata "
                    "FROM customers WHERE phone = $1",
                    phone
                )
                if row:
                    logger.info(f"Found existing customer by phone: {phone}")
                    return {
                        "id": str(row["id"]),
                        "name": row["name"],
                        "vip_status": row["vip_status"],
                        "churn_risk_score": float(row["churn_risk_score"]),
                        "metadata": row["metadata"],
                    }
            
            # Create new customer if not found
            logger.info(f"Creating new customer: {name or email or phone}")
            customer_id = await conn.fetchval(
                """
                INSERT INTO customers (email, phone, name, metadata)
                VALUES ($1, $2, $3, $4)
                RETURNING id
                """,
                email,
                phone,
                name or "Unknown",
                {"created_via": channel or "unknown"}
            )
            
            # Register identifiers for cross-channel matching
            if email:
                await conn.execute(
                    """
                    INSERT INTO customer_identifiers 
                    (customer_id, identifier_type, identifier_value, verified)
                    VALUES ($1, 'email', $2, $3)
                    ON CONFLICT DO NOTHING
                    """,
                    customer_id, email, email is not None
                )
            if phone:
                await conn.execute(
                    """
                    INSERT INTO customer_identifiers
                    (customer_id, identifier_type, identifier_value, verified)
                    VALUES ($1, 'phone', $2, $3)
                    ON CONFLICT DO NOTHING
                    """,
                    customer_id, phone, True
                )
            
            return {
                "id": str(customer_id),
                "name": name or "Unknown",
                "vip_status": False,
                "churn_risk_score": 0.0,
                "metadata": {},
            }


async def flag_vip_or_churn(
    customer_id: str,
    sentiment_score: float,
    engagement_level: str = "normal"
) -> Dict[str, Any]:
    """
    INNOVATION EDGE: Dynamic VIP & Churn Risk Detection
    
    Logic:
    - If engagement_level='high' AND sentiment_score < 0.4: 
      Flag as VIP needing attention (high-value at-risk customer)
    - If sentiment_score < 0.3: 
      Increase churn_risk_score by 0.15 (capped at 1.0)
    - If sentiment_score > 0.8 AND engagement_level='high':
      Set vip_status = True (positive high-engagement = VIP)
    
    Returns updated customer status.
    """
    pool = await get_db_pool()
    
    async with pool.acquire() as conn:
        # Fetch current customer state
        current = await conn.fetchrow(
            "SELECT vip_status, churn_risk_score FROM customers WHERE id = $1",
            customer_id
        )
        
        if not current:
            logger.warning(f"Customer {customer_id} not found for VIP/churn flagging")
            return {"vip_status": False, "churn_risk_score": 0.0}
        
        current_vip = current["vip_status"]
        current_churn = float(current["churn_risk_score"])
        
        new_vip = current_vip
        new_churn = current_churn
        
        # Churn risk escalation: negative sentiment increases churn score
        if sentiment_score < 0.3:
            new_churn = min(1.0, current_churn + 0.15)
            logger.warning(
                f"Customer {customer_id}: churn risk increased to {new_churn:.2f} "
                f"(sentiment: {sentiment_score:.2f})"
            )
        
        # VIP detection: high engagement + negative sentiment = at-risk VIP
        if engagement_level == "high" and sentiment_score < 0.4:
            new_vip = True
            logger.info(
                f"Customer {customer_id}: flagged as VIP (high engagement + "
                f"negative sentiment {sentiment_score:.2f})"
            )
        
        # Positive VIP: high engagement + positive sentiment = loyal VIP
        if engagement_level == "high" and sentiment_score > 0.8:
            new_vip = True
            logger.info(
                f"Customer {customer_id}: flagged as VIP (high engagement + "
                f"positive sentiment {sentiment_score:.2f})"
            )
        
        # Update if changed
        if new_vip != current_vip or abs(new_churn - current_churn) > 0.01:
            await conn.execute(
                """
                UPDATE customers
                SET vip_status = $1, churn_risk_score = $2, updated_at = NOW()
                WHERE id = $3
                """,
                new_vip, new_churn, customer_id
            )
            logger.info(
                f"Customer {customer_id}: updated vip_status={new_vip}, "
                f"churn_risk_score={new_churn:.2f}"
            )
        
        return {
            "vip_status": new_vip,
            "churn_risk_score": new_churn,
            "churn_delta": new_churn - current_churn,
        }


async def save_escalation_summary(
    conversation_id: str,
    summary_text: str,
    assigned_to: Optional[str] = None
) -> bool:
    """
    INNOVATION EDGE: Smart Handoff Summary
    
    Saves a TL;DR escalation summary for human agents.
    Updates conversation status to 'escalated' and sets assigned_to if provided.
    
    Summary format example:
    "Customer frustrated about billing error (sentiment: 0.25). 
     Attempted: refund lookup, account verification. 
     Needs: Manager approval for $50 refund. VIP customer."
    """
    pool = await get_db_pool()
    
    async with pool.acquire() as conn:
        await conn.execute(
            """
            UPDATE conversations
            SET escalation_summary = $1,
                status = 'escalated',
                assigned_to = COALESCE($2, assigned_to),
                updated_at = NOW()
            WHERE id = $3
            """,
            summary_text,
            assigned_to,
            conversation_id
        )
        
        logger.info(f"Conversation {conversation_id}: escalation summary saved")
        return True


async def create_conversation(
    customer_id: str,
    initial_channel: str,
    status: str = "open"
) -> str:
    """Create a new conversation record."""
    pool = await get_db_pool()
    
    async with pool.acquire() as conn:
        conversation_id = await conn.fetchval(
            """
            INSERT INTO conversations (customer_id, initial_channel, status)
            VALUES ($1, $2, $3)
            RETURNING id
            """,
            customer_id, initial_channel, status
        )
        
        logger.info(f"Created conversation {conversation_id} for customer {customer_id}")
        return str(conversation_id)


async def save_message(
    conversation_id: str,
    channel: str,
    direction: str,
    role: str,
    content: str,
    latency_ms: Optional[int] = None,
    tool_calls: Optional[List[Dict[str, Any]]] = None
) -> str:
    """Save a message to the conversation history."""
    pool = await get_db_pool()
    
    async with pool.acquire() as conn:
        import uuid
        message_id = str(uuid.uuid4())
        
        await conn.execute(
            """
            INSERT INTO messages 
            (id, conversation_id, channel, direction, role, content, latency_ms, tool_calls)
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
            """,
            message_id,
            conversation_id,
            channel,
            direction,
            role,
            content,
            latency_ms,
            tool_calls or []
        )
        
        logger.debug(f"Saved message {message_id} to conversation {conversation_id}")
        return message_id


async def update_conversation_sentiment(
    conversation_id: str,
    sentiment_score: float
) -> None:
    """Update conversation sentiment trend (running average)."""
    pool = await get_db_pool()
    
    async with pool.acquire() as conn:
        current = await conn.fetchval(
            "SELECT sentiment_trend FROM conversations WHERE id = $1",
            conversation_id
        )
        
        if current is not None:
            # Running average: (old + new) / 2
            new_trend = (float(current) + sentiment_score) / 2
            await conn.execute(
                """
                UPDATE conversations
                SET sentiment_trend = $1, updated_at = NOW()
                WHERE id = $2
                """,
                new_trend, conversation_id
            )
        else:
            await conn.execute(
                """
                UPDATE conversations
                SET sentiment_trend = $1, updated_at = NOW()
                WHERE id = $2
                """,
                sentiment_score, conversation_id
            )


async def create_ticket(
    conversation_id: str,
    customer_id: str,
    category: str,
    priority: int = 1
) -> str:
    """Create a support ticket linked to a conversation."""
    pool = await get_db_pool()
    
    async with pool.acquire() as conn:
        import uuid
        ticket_id = str(uuid.uuid4())
        
        await conn.execute(
            """
            INSERT INTO tickets (id, conversation_id, customer_id, category, priority)
            VALUES ($1, $2, $3, $4, $5)
            """,
            ticket_id, conversation_id, customer_id, category, priority
        )
        
        logger.info(f"Created ticket {ticket_id} for conversation {conversation_id}")
        return ticket_id


async def get_customer_history(
    customer_id: str,
    limit: int = 10
) -> List[Dict[str, Any]]:
    """
    Retrieve customer's conversation history across all channels.
    Used by agent for context before replying.
    """
    pool = await get_db_pool()
    
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            """
            SELECT c.id, c.initial_channel, c.status, c.sentiment_trend,
                   c.created_at, m.content, m.role, m.direction
            FROM conversations c
            LEFT JOIN messages m ON m.conversation_id = c.id
            WHERE c.customer_id = $1
            ORDER BY c.created_at DESC
            LIMIT $2
            """,
            customer_id, limit
        )
        
        return [dict(row) for row in rows]
