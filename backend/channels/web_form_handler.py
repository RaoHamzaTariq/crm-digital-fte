"""
Web Support Form Handler
FastAPI router for customer support form submissions with intelligent priority detection.
"""

import os
import re
import logging
import time
from typing import Optional, Dict, Any, List
from datetime import datetime, timedelta

from fastapi import APIRouter, HTTPException, BackgroundTasks
from pydantic import BaseModel, Field, EmailStr, validator

logger = logging.getLogger(__name__)


# =============================================================================
# Pydantic Models
# =============================================================================


class SupportFormSubmission(BaseModel):
    """
    Customer support form submission model.
    Validates and normalizes incoming form data.
    """

    name: str = Field(..., min_length=1, max_length=255, description="Customer full name")
    email: EmailStr = Field(..., description="Customer email address")
    subject: str = Field(..., min_length=1, max_length=500, description="Issue subject")
    category: str = Field(
        ...,
        description="Issue category",
        examples=["technical", "billing", "account", "feature_request", "other"],
    )
    message: str = Field(..., min_length=1, max_length=5000, description="Detailed message")
    priority: Optional[str] = Field(
        default="normal",
        description="Self-reported priority",
        examples=["low", "normal", "high", "urgent"],
    )
    phone: Optional[str] = Field(default=None, max_length=50, description="Contact phone")
    company: Optional[str] = Field(default=None, max_length=255, description="Company name")
    account_id: Optional[str] = Field(default=None, max_length=100, description="Account ID if known")

    @validator("category")
    def validate_category(cls, value: str) -> str:
        """Normalize category to lowercase."""
        allowed = {"technical", "billing", "account", "feature_request", "other"}
        normalized = value.lower().strip()
        if normalized not in allowed:
            normalized = "other"
        return normalized

    @validator("priority")
    def validate_priority(cls, value: Optional[str]) -> str:
        """Normalize priority to valid values."""
        if not value:
            return "normal"
        allowed = {"low", "normal", "high", "urgent"}
        normalized = value.lower().strip()
        return normalized if normalized in allowed else "normal"


class SupportFormResponse(BaseModel):
    """
    Response model for support form submission.
    Includes ticket ID and estimated response time.
    """

    success: bool = True
    ticket_id: str = Field(..., description="Generated ticket ID")
    estimated_response_time: str = Field(
        ..., description="Human-readable ETA (e.g., '2 hours', '24 hours')"
    )
    priority_level: str = Field(..., description="Final computed priority")
    message: str = Field(default="Your support request has been received.")
    metadata: Dict[str, Any] = Field(default_factory=dict)


# =============================================================================
# Priority Detection Logic
# =============================================================================


class PriorityDetector:
    """
    INNOVATION: Intelligent priority elevation based on message content analysis.
    Scans for urgent keywords, sentiment indicators, and escalation triggers.
    """

    # Urgent keywords that auto-elevate priority
    URGENT_KEYWORDS = {
        "critical": ["down", "outage", "broken", "not working", "crashed", "error", "failed"],
        "legal": ["lawsuit", "legal", "attorney", "lawyer", "compliance", "gdpr", "ccpa"],
        "financial": ["refund", "chargeback", "fraud", "unauthorized", "stolen"],
        "security": ["breach", "hack", "unauthorized access", "password", "compromised"],
        "churn": ["cancel", "churn", "leaving", "switching", "competitor"],
    }

    # Priority weights
    PRIORITY_WEIGHTS = {
        "critical": 3,  # System down
        "legal": 3,  # Legal issues
        "financial": 2,  # Money issues
        "security": 3,  # Security concerns
        "churn": 2,  # Risk of losing customer
    }

    # Estimated response times by priority (in hours)
    RESPONSE_TIMES = {
        "urgent": "1 hour",
        "high": "4 hours",
        "normal": "24 hours",
        "low": "48 hours",
    }

    @classmethod
    def analyze_message(cls, message: str, subject: str = "") -> Dict[str, Any]:
        """
        Analyze message content for priority elevation.
        Returns detected urgency level and reasoning.
        """
        text = f"{subject} {message}".lower()
        detected_categories = []
        total_weight = 0

        for category, keywords in cls.URGENT_KEYWORDS.items():
            for keyword in keywords:
                if keyword in text:
                    detected_categories.append(category)
                    total_weight += cls.PRIORITY_WEIGHTS[category]
                    logger.info(
                        f"Priority detection: Found '{keyword}' in category '{category}'"
                    )

        # Determine final priority
        if total_weight >= 3:
            final_priority = "urgent"
        elif total_weight >= 2:
            final_priority = "high"
        else:
            final_priority = "normal"

        result = {
            "detected_categories": list(set(detected_categories)),
            "urgency_score": total_weight,
            "final_priority": final_priority,
            "estimated_response_time": cls.RESPONSE_TIMES[final_priority],
        }

        logger.info(
            f"Priority analysis: urgency_score={total_weight}, "
            f"priority={final_priority}, categories={detected_categories}"
        )

        return result


# =============================================================================
# FastAPI Router
# =============================================================================

router = APIRouter(prefix="/support", tags=["web_form"])


@router.post("/submit", response_model=SupportFormResponse)
async def submit_support_form(
    submission: SupportFormSubmission,
    background_tasks: BackgroundTasks,
) -> SupportFormResponse:
    """
    INNOVATION: Web support form with intelligent priority detection.

    Analyzes message content for urgent keywords and auto-elevates priority.
    Returns ticket ID and dynamic estimated response time.

    Urgent triggers:
    - "down", "broken", "outage" → System issues
    - "lawsuit", "legal", "compliance" → Legal escalation
    - "refund", "fraud", "chargeback" → Financial urgency
    - "breach", "hack", "compromised" → Security alert
    - "cancel", "churn", "leaving" → Churn risk
    """
    start_time = time.time()

    try:
        # Analyze message for priority elevation
        priority_analysis = PriorityDetector.analyze_message(
            submission.message, submission.subject
        )

        # Use elevated priority if higher than self-reported
        final_priority = submission.priority
        if priority_analysis["final_priority"] in ["urgent", "high"]:
            final_priority = priority_analysis["final_priority"]
            logger.info(
                f"Priority elevated from '{submission.priority}' to '{final_priority}' "
                f"for {submission.email}"
            )

        # Build metadata for Kafka processing
        metadata = {
            "source": "web_form",
            "self_reported_priority": submission.priority,
            "auto_elevated_priority": priority_analysis["final_priority"],
            "urgency_score": priority_analysis["urgency_score"],
            "detected_categories": priority_analysis["detected_categories"],
            "customer_company": submission.company,
            "customer_account_id": submission.account_id,
            "submission_timestamp": datetime.utcnow().isoformat(),
        }

        # Generate temporary ticket ID (actual ID created by worker)
        import uuid

        temp_ticket_id = f"WEB-{uuid.uuid4().hex[:12].upper()}"

        # In production, publish to Kafka here
        # For now, log the submission
        logger.info(
            f"Support form submission from {submission.email}: "
            f"subject='{submission.subject[:50]}...', priority={final_priority}, "
            f"categories={priority_analysis['detected_categories']}"
        )

        # Background task: could send confirmation email, Slack notification, etc.
        background_tasks.add_task(
            process_web_form_async,
            submission.dict(),
            priority_analysis,
            temp_ticket_id,
        )

        return SupportFormResponse(
            success=True,
            ticket_id=temp_ticket_id,
            estimated_response_time=priority_analysis["estimated_response_time"],
            priority_level=final_priority,
            message=f"Thank you, {submission.name}. We've received your request.",
            metadata=metadata,
        )

    except Exception as error:
        logger.exception(f"Failed to process support form: {error}")
        raise HTTPException(status_code=500, detail="Failed to process support request")


async def process_web_form_async(
    submission_data: Dict[str, Any],
    priority_analysis: Dict[str, Any],
    ticket_id: str,
) -> None:
    """
    Background task for async processing of web form submissions.
    In production, this publishes to Kafka for the worker to process.
    """
    try:
        # Simulate Kafka publish (actual implementation in Step 5)
        logger.info(
            f"[Background] Publishing ticket {ticket_id} to Kafka with priority "
            f"'{priority_analysis['final_priority']}'"
        )

        # Could also:
        # - Send confirmation email
        # - Notify Slack channel for urgent tickets
        # - Create CRM record

        if priority_analysis["final_priority"] == "urgent":
            logger.warning(
                f"[URGENT TICKET] {ticket_id} - {submission_data['email']} - "
                f"Categories: {priority_analysis['detected_categories']}"
            )

    except Exception as error:
        logger.error(f"Background processing failed for {ticket_id}: {error}")


@router.get("/status/{ticket_id}")
async def get_ticket_status(ticket_id: str) -> Dict[str, Any]:
    """
    Check ticket status by ID.
    Placeholder - actual implementation queries database.
    """
    # In production: query tickets table by ID
    return {
        "ticket_id": ticket_id,
        "status": "pending",
        "message": "Ticket received. Our team will respond shortly.",
    }


@router.get("/categories")
async def get_support_categories() -> Dict[str, List[str]]:
    """
    Get available support categories for frontend dropdown.
    """
    return {
        "categories": [
            "technical",
            "billing",
            "account",
            "feature_request",
            "other",
        ]
    }
