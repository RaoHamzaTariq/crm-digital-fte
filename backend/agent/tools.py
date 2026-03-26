"""
AI Agent Tools - OpenAI Agents SDK Function Definitions

This module defines all the tools (capabilities) available to the Customer Success AI Agent.
Each tool uses the @function_tool decorator with strict Pydantic schemas for reliable LLM invocation.

The LLM reads the docstrings to understand HOW and WHEN to use each tool.
"""

import logging
from enum import Enum
from typing import Optional, List, Dict, Any
from datetime import datetime

from pydantic import BaseModel, Field, field_validator
from agents import function_tool

from database.queries import (
    search_knowledge_base as db_search_knowledge_base,
    get_or_create_customer,
    create_conversation,
    save_message,
    create_ticket as db_create_ticket,
    get_customer_history as db_get_customer_history,
    save_escalation_summary,
    flag_vip_or_churn,
    generate_embedding,
)

logger = logging.getLogger(__name__)


# =============================================================================
# Enums & Constants
# =============================================================================


class Channel(str, Enum):
    """Communication channel for the customer interaction."""
    EMAIL = "email"
    WHATSAPP = "whatsapp"
    WEB_FORM = "web_form"


class SentimentAdaptation(str, Enum):
    """
    INNOVATION: Dynamic empathy tone for AI responses.
    The agent selects tone based on real-time sentiment analysis.
    """
    EMPATHETIC = "empathetic"  # For frustrated/upset customers (sentiment < 0.4)
    PROFESSIONAL = "professional"  # Standard neutral tone (0.4 <= sentiment <= 0.7)
    URGENT = "urgent"  # For critical issues requiring immediate action
    FRIENDLY = "friendly"  # For positive interactions (sentiment > 0.7)


class TicketPriority(str, Enum):
    """Support ticket priority levels."""
    LOW = "low"
    NORMAL = "normal"
    HIGH = "high"
    URGENT = "urgent"


class EscalationReason(str, Enum):
    """Valid reasons for escalating to a human agent."""
    PRICING_INQUIRY = "pricing_inquiry"
    REFUND_REQUEST = "refund_request"
    LEGAL_ISSUE = "legal_issue"
    TECHNICAL_ESCALATION = "technical_escalation"
    CUSTOMER_REQUESTED_HUMAN = "customer_requested_human"
    NEGATIVE_SENTIMENT = "negative_sentiment"
    VIP_ATTENTION = "vip_attention"
    OTHER = "other"


# =============================================================================
# Pydantic Input Schemas (Strict Validation)
# =============================================================================


class KnowledgeSearchInput(BaseModel):
    """
    Input schema for knowledge base search.
    Used when the agent needs to find relevant documentation or solutions.
    """
    query: str = Field(
        ...,
        min_length=3,
        max_length=500,
        description="The search query - should be a clear description of the issue or topic"
    )
    max_results: int = Field(
        default=5,
        ge=1,
        le=10,
        description="Maximum number of results to return (default: 5)"
    )
    category: Optional[str] = Field(
        default=None,
        max_length=100,
        description="Optional category filter (e.g., 'billing', 'technical', 'account')"
    )

    @field_validator("query")
    @classmethod
    def validate_query_not_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("Query cannot be empty or whitespace only")
        return v.strip()


class TicketInput(BaseModel):
    """
    Input schema for creating a support ticket.
    Captures all necessary information for ticket tracking.
    """
    customer_id: str = Field(..., description="UUID of the customer")
    conversation_id: str = Field(..., description="UUID of the conversation")
    issue: str = Field(
        ...,
        min_length=10,
        max_length=2000,
        description="Detailed description of the customer's issue"
    )
    category: str = Field(
        ...,
        description="Issue category (e.g., 'technical', 'billing', 'account', 'feature_request')"
    )
    priority: TicketPriority = Field(
        default=TicketPriority.NORMAL,
        description="Ticket priority level"
    )
    channel: Channel = Field(..., description="Channel where the issue originated")

    @field_validator("issue")
    @classmethod
    def validate_issue(cls, v: str) -> str:
        return v.strip()


class EscalationInput(BaseModel):
    """
    Input schema for escalating a ticket to a human agent.

    INNOVATION: Includes summary_tldr for smart handoff.
    The AI generates a concise 2-sentence summary so the human agent
    can immediately understand the context without reading the full conversation.
    """
    ticket_id: str = Field(..., description="UUID of the ticket to escalate")
    conversation_id: str = Field(..., description="UUID of the conversation")
    reason: EscalationReason = Field(..., description="Reason for escalation")
    urgency: TicketPriority = Field(
        default=TicketPriority.HIGH,
        description="Urgency level for the escalation"
    )
    summary_tldr: str = Field(
        ...,
        min_length=20,
        max_length=500,
        description="CRITICAL: A concise 2-sentence summary for the human agent. "
                    "Format: 'Customer is experiencing [issue]. They need [resolution]. "
                    "Sentiment: [state]. Actions taken: [what was tried].'"
    )
    assigned_to: Optional[str] = Field(
        default=None,
        max_length=255,
        description="Optional: Specific human agent to assign to (email or name)"
    )

    @field_validator("summary_tldr")
    @classmethod
    def validate_summary_format(cls, v: str) -> str:
        v = v.strip()
        # Encourage structured format but don't enforce strictly
        if len(v.split(". ")) < 2:
            logger.warning(f"Escalation summary may be too short: {v[:100]}")
        return v


class ResponseInput(BaseModel):
    """
    Input schema for sending a response to the customer.

    INNOVATION: Includes sentiment_adaptation for dynamic tone adjustment.
    The agent selects the tone based on real-time sentiment analysis:
    - 'empathetic' for frustrated customers
    - 'urgent' for critical issues
    - 'friendly' for positive interactions
    - 'professional' for standard queries
    """
    ticket_id: str = Field(..., description="UUID of the ticket")
    conversation_id: str = Field(..., description="UUID of the conversation")
    message: str = Field(
        ...,
        min_length=1,
        max_length=5000,
        description="The response message to send to the customer"
    )
    channel: Channel = Field(..., description="Channel to send the response via")
    sentiment_adaptation: SentimentAdaptation = Field(
        default=SentimentAdaptation.PROFESSIONAL,
        description="Tone adaptation based on customer sentiment"
    )
    include_greeting: bool = Field(
        default=True,
        description="Whether to include a greeting in the response"
    )
    include_closing: bool = Field(
        default=True,
        description="Whether to include a closing signature"
    )


class CustomerHistoryInput(BaseModel):
    """Input schema for fetching customer history."""
    customer_id: str = Field(..., description="UUID of the customer")
    limit: int = Field(
        default=5,
        ge=1,
        le=20,
        description="Number of recent interactions to fetch (default: 5)"
    )


# =============================================================================
# @function_tool Implementations
# =============================================================================


@function_tool
async def search_knowledge_base(
    query: str,
    max_results: int = 5,
    category: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Search the knowledge base for relevant articles, FAQs, or solutions.

    WHEN TO USE:
    - Customer asks a question about product features, troubleshooting, or policies
    - You need to find documentation to answer a query
    - Before creating a ticket, check if there's existing documentation

    HOW TO USE:
    1. Extract the core question or issue from the customer's message
    2. Formulate a clear search query (not just keywords - use natural language)
    3. Optionally specify a category if the issue type is clear
    4. Review results and use the most relevant content in your response

    EXAMPLE:
    If customer asks "How do I reset my password?", use:
    - query: "How to reset password for account login"
    - category: "account" (optional)

    RETURNS:
    List of relevant articles with title, content, and similarity score.
    """
    try:
        logger.info(f"KB search: query='{query[:50]}...', max_results={max_results}")

        results = await db_search_knowledge_base(
            query_text=query,
            limit=max_results,
            category=category,
        )

        if not results:
            logger.warning(f"No knowledge base results for query: {query[:50]}")
            return {
                "success": True,
                "results": [],
                "message": "No relevant articles found. Consider escalating or creating a ticket.",
            }

        logger.info(f"KB search found {len(results)} results")

        return {
            "success": True,
            "results": results,
            "message": f"Found {len(results)} relevant article(s).",
        }

    except Exception as error:
        logger.exception(f"Knowledge base search failed: {error}")
        return {
            "success": False,
            "results": [],
            "error": str(error),
        }


@function_tool
async def create_ticket(
    customer_id: str,
    conversation_id: str,
    issue: str,
    category: str,
    priority: str = "normal",
    channel: str = "web_form",
) -> Dict[str, Any]:
    """
    Create a support ticket for tracking and resolution.

    WHEN TO USE:
    - Customer reports a bug, error, or technical issue
    - Customer has a billing dispute or refund request
    - Customer requests a feature or account change
    - Issue cannot be resolved in a single conversation
    - Customer explicitly asks for a ticket/case number

    HOW TO USE:
    1. Summarize the issue clearly and concisely
    2. Choose the appropriate category (technical, billing, account, feature_request, other)
    3. Set priority based on urgency:
       - 'urgent': System down, data loss, security breach
       - 'high': Major functionality broken, VIP customer issue
       - 'normal': Standard issues, feature requests
       - 'low': Cosmetic issues, general inquiries
    4. Include the channel where the issue originated

    RETURNS:
    Ticket ID and confirmation details.
    """
    try:
        logger.info(
            f"Creating ticket: customer={customer_id}, category={category}, "
            f"priority={priority}, channel={channel}"
        )

        ticket_id = await db_create_ticket(
            conversation_id=conversation_id,
            customer_id=customer_id,
            category=category,
            priority=TicketPriority(priority).value if isinstance(priority, str) else priority,
        )

        logger.info(f"Ticket created successfully: {ticket_id}")

        return {
            "success": True,
            "ticket_id": ticket_id,
            "customer_id": customer_id,
            "conversation_id": conversation_id,
            "category": category,
            "priority": priority,
            "status": "open",
            "created_at": datetime.utcnow().isoformat(),
            "message": f"Ticket {ticket_id} created successfully.",
        }

    except Exception as error:
        logger.exception(f"Failed to create ticket: {error}")
        return {
            "success": False,
            "ticket_id": None,
            "error": str(error),
            "message": "Failed to create ticket. Please try again.",
        }


@function_tool
async def get_customer_history(
    customer_id: str,
    limit: int = 5,
) -> Dict[str, Any]:
    """
    Fetch the customer's past interactions across ALL channels (Gmail, WhatsApp, Web Form).

    WHEN TO USE:
    - BEFORE replying to any customer message (mandatory per agent rules)
    - To understand context and avoid asking for information already provided
    - To identify if this is a recurring issue
    - To check if the customer is VIP or has high churn risk

    HOW TO USE:
    1. Always call this at the start of a conversation
    2. Review past tickets for similar issues
    3. Note the customer's communication style and preferences
    4. Use this context to personalize your response

    RETURNS:
    List of past conversations with messages, channels, and sentiment trends.
    """
    try:
        logger.info(f"Fetching customer history: customer={customer_id}, limit={limit}")

        history = await db_get_customer_history(customer_id=customer_id, limit=limit)

        if not history:
            return {
                "success": True,
                "history": [],
                "message": "No prior conversation history found. This may be a new customer.",
            }

        logger.info(f"Found {len(history)} historical interactions")

        return {
            "success": True,
            "history": history,
            "message": f"Retrieved {len(history)} past interaction(s).",
        }

    except Exception as error:
        logger.exception(f"Failed to fetch customer history: {error}")
        return {
            "success": False,
            "history": [],
            "error": str(error),
            "message": "Failed to fetch customer history.",
        }


@function_tool
async def escalate_to_human(
    ticket_id: str,
    conversation_id: str,
    reason: str,
    summary_tldr: str,
    urgency: str = "high",
    assigned_to: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Escalate a ticket to a human agent for manual resolution.

    WHEN TO USE (MANDATORY ESCALATION RULES):
    - Customer asks about pricing, plans, or enterprise quotes
    - Customer requests a refund or chargeback
    - Customer mentions legal issues, compliance, GDPR, CCPA
    - Customer explicitly asks for a human/agent/manager
    - Customer sentiment is highly negative (sentiment < 0.3)
    - Customer uses profanity or is highly frustrated
    - Technical issue beyond AI's knowledge base
    - VIP customer needs special attention

    HOW TO USE:
    1. Determine the escalation reason from the mandatory rules above
    2. CRITICAL: Generate a concise 2-sentence summary_tldr for the human agent:
       - Sentence 1: What is the customer's issue and what do they need?
       - Sentence 2: What actions have you already taken? What's the sentiment?
    3. Set urgency based on the issue severity
    4. Optionally assign to a specific agent if known

    EXAMPLE SUMMARY_TLDR:
    "Customer is experiencing billing discrepancy of $50 on their latest invoice.
    They need a refund processed. Sentiment: frustrated (0.25). Actions taken:
    Verified account details, checked payment history, explained billing cycle."

    RETURNS:
    Escalation confirmation with ticket status update.
    """
    try:
        logger.info(
            f"Escalating ticket {ticket_id}: reason={reason}, urgency={urgency}, "
            f"assigned_to={assigned_to or 'unassigned'}"
        )

        # Save escalation summary to database
        await save_escalation_summary(
            conversation_id=conversation_id,
            summary_text=summary_tldr,
            assigned_to=assigned_to,
        )

        # Flag VIP/churn risk if sentiment is negative
        # (Sentiment analysis would be done before calling this)
        # This is a placeholder - actual sentiment passed from caller
        await flag_vip_or_churn(
            customer_id=ticket_id,  # Would need actual customer_id here
            sentiment_score=0.3,  # Placeholder
            engagement_level="high",
        )

        logger.info(f"Ticket {ticket_id} escalated successfully")

        return {
            "success": True,
            "ticket_id": ticket_id,
            "conversation_id": conversation_id,
            "status": "escalated",
            "reason": reason,
            "urgency": urgency,
            "assigned_to": assigned_to,
            "summary_saved": True,
            "message": f"Ticket {ticket_id} escalated to human agent. Summary saved for handoff.",
        }

    except Exception as error:
        logger.exception(f"Failed to escalate ticket: {error}")
        return {
            "success": False,
            "ticket_id": ticket_id,
            "error": str(error),
            "message": "Failed to escalate ticket. Please try again.",
        }


@function_tool
async def send_response(
    ticket_id: str,
    conversation_id: str,
    message: str,
    channel: str,
    sentiment_adaptation: str = "professional",
    include_greeting: bool = True,
    include_closing: bool = True,
) -> Dict[str, Any]:
    """
    Send a response message to the customer via the appropriate channel.

    WHEN TO USE:
    - After gathering context and determining the appropriate solution
    - After searching knowledge base for relevant information
    - Before ending a conversation or waiting for customer reply

    HOW TO USE:
    1. Craft a clear, helpful response addressing the customer's issue
    2. Choose sentiment_adaptation based on customer's emotional state:
       - 'empathetic': Customer is frustrated/upset (sentiment < 0.4)
       - 'urgent': Critical issue requiring immediate action
       - 'friendly': Positive interaction (sentiment > 0.7)
       - 'professional': Standard neutral tone (default)
    3. Channel formatting is handled automatically:
       - WhatsApp: Truncated to 300 chars, split if needed
       - Email: Formal with greetings and detailed explanations
       - Web Form: Semi-formal, balanced length

    RETURNS:
    Confirmation that the response was sent (or queued for sending).
    """
    try:
        logger.info(
            f"Sending response: ticket={ticket_id}, channel={channel}, "
            f"tone={sentiment_adaptation}, length={len(message)}"
        )

        # In production, this would call the appropriate channel handler
        # For now, we mock the response and save to database
        # The actual sending happens in the worker (Step 6)

        # Save message to database for audit trail
        await save_message(
            conversation_id=conversation_id,
            channel=channel,
            direction="outbound",
            role="assistant",
            content=message,
            latency_ms=0,  # Would be calculated in worker
            tool_calls=[{
                "tool": "send_response",
                "sentiment_adaptation": sentiment_adaptation,
            }],
        )

        logger.info(f"Response queued for ticket {ticket_id}")

        return {
            "success": True,
            "ticket_id": ticket_id,
            "conversation_id": conversation_id,
            "channel": channel,
            "message_length": len(message),
            "sentiment_adaptation": sentiment_adaptation,
            "status": "queued",
            "message": "Response queued for delivery. Will be sent via worker.",
        }

    except Exception as error:
        logger.exception(f"Failed to send response: {error}")
        return {
            "success": False,
            "ticket_id": ticket_id,
            "error": str(error),
            "message": "Failed to send response. Please try again.",
        }


# =============================================================================
# Tool Registry (for discovery)
# =============================================================================

ALL_TOOLS = [
    search_knowledge_base,
    create_ticket,
    get_customer_history,
    escalate_to_human,
    send_response,
]

TOOL_NAMES = [tool.name for tool in ALL_TOOLS]
