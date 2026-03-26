"""
FastAPI Main Application
Channel intake layer with webhook handlers and Kafka integration.
"""

import os
import logging
import time
from datetime import datetime
from typing import Optional, Dict, Any

from fastapi import FastAPI, Request, HTTPException, BackgroundTasks, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from channels.gmail_handler import GmailHandler
from channels.whatsapp_handler import WhatsAppHandler
from channels.web_form_handler import router as web_form_router

logger = logging.getLogger(__name__)


# =============================================================================
# FastAPI Application Initialization
# =============================================================================


def create_app() -> FastAPI:
    """
    Create and configure FastAPI application.
    Sets up CORS, middleware, and route registration.
    """
    app = FastAPI(
        title="Customer Success Digital FTE",
        description="Omnichannel AI Customer Support Employee",
        version="1.0.0",
        docs_url="/docs",
        redoc_url="/redoc",
    )

    # CORS middleware - allow all origins for hackathon demo
    # In production, restrict to specific domains
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],  # HACKATHON: Restrict in production
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Include web form router
    app.include_router(web_form_router)

    # Store app state for handlers
    app.state.startup_time = datetime.utcnow()
    app.state.gmail_handler = GmailHandler()
    app.state.whatsapp_handler = WhatsAppHandler()
    app.state.kafka_producer = None  # Initialized in Step 5
    app.state.channels_active = {
        "gmail": True,
        "whatsapp": True,
        "web_form": True,
    }

    # Register event handlers
    @app.on_event("startup")
    async def startup_event():
        logger.info("Customer Success Digital FTE starting up...")
        # Initialize Kafka producer in Step 5
        # app.state.kafka_producer = await get_kafka_producer()

    @app.on_event("shutdown")
    async def shutdown_event():
        logger.info("Shutting down Customer Success Digital FTE...")
        # Cleanup Kafka, DB connections, etc.

    return app


app = create_app()


# =============================================================================
# Health Check Endpoints
# =============================================================================


@app.get("/health", tags=["health"])
async def health_check() -> Dict[str, Any]:
    """
    Basic health check endpoint.
    Returns 200 OK if service is running.
    """
    return {
        "status": "healthy",
        "service": "customer-success-digital-fte",
        "timestamp": datetime.utcnow().isoformat(),
    }


@app.get("/health/advanced", tags=["health"])
async def advanced_health_check() -> Dict[str, Any]:
    """
    INNOVATION: Advanced health check with system diagnostics.
    Returns uptime, channel status, and Kafka connection health.

    Used by Kubernetes liveness/readiness probes and monitoring dashboards.
    """
    startup_time = app.state.startup_time
    uptime_seconds = (datetime.utcnow() - startup_time).total_seconds()

    # Check Kafka connection status
    kafka_status = "connected" if app.state.kafka_producer else "not_initialized"

    # Channel status
    channels = app.state.channels_active

    # Determine overall health
    is_healthy = uptime_seconds > 0  # Could add more checks here

    return {
        "status": "healthy" if is_healthy else "unhealthy",
        "service": "customer-success-digital-fte",
        "version": "1.0.0",
        "uptime": {
            "seconds": uptime_seconds,
            "human_readable": format_uptime(uptime_seconds),
        },
        "channels": {
            "gmail": {"active": channels.get("gmail", False), "status": "operational"},
            "whatsapp": {"active": channels.get("whatsapp", False), "status": "operational"},
            "web_form": {"active": channels.get("web_form", False), "status": "operational"},
        },
        "kafka": {
            "status": kafka_status,
            "topic": "tickets_incoming",
        },
        "database": {
            "status": "not_checked",  # Could add asyncpg health check
        },
        "timestamp": datetime.utcnow().isoformat(),
    }


def format_uptime(seconds: float) -> str:
    """Format uptime seconds into human-readable string."""
    if seconds < 60:
        return f"{int(seconds)} seconds"
    elif seconds < 3600:
        return f"{int(seconds / 60)} minutes"
    elif seconds < 86400:
        return f"{int(seconds / 3600)} hours"
    else:
        return f"{int(seconds / 86400)} days"


# =============================================================================
# Webhook Endpoints
# =============================================================================


@app.post("/webhooks/gmail", tags=["webhooks"])
async def gmail_webhook(
    request: Request,
    background_tasks: BackgroundTasks,
) -> Response:
    """
    Gmail Pub/Sub push notification webhook.
    Receives notifications from Google Cloud Pub/Sub when new emails arrive.

    CRITICAL: Must return 200 OK within 3 seconds to prevent Google from retrying.
    Processing happens asynchronously via background tasks.
    """
    start_time = time.time()

    try:
        # Parse Pub/Sub message format
        body = await request.json()

        # Pub/Sub sends messages in this format:
        # {"message": {"data": "base64_encoded_json", "messageId": "...", "attributes": {...}}}
        logger.info(f"Received Gmail Pub/Sub webhook: {body.get('message', {}).get('messageId', 'unknown')}")

        # Schedule async processing (must complete within 3 seconds total)
        background_tasks.add_task(
            process_gmail_message_async,
            body,
        )

        elapsed = time.time() - start_time
        logger.info(f"Gmail webhook processed in {elapsed * 1000:.2f}ms")

        # Return 200 OK immediately (Google expects empty response)
        return Response(status_code=200)

    except Exception as error:
        logger.exception(f"Failed to process Gmail webhook: {error}")
        # Still return 200 to prevent retry loops - errors logged for debugging
        return Response(status_code=200)


async def process_gmail_message_async(pubsub_payload: Dict[str, Any]) -> None:
    """
    Background task: Process Gmail Pub/Sub message and publish to Kafka.
    This runs asynchronously so the webhook can return immediately.
    """
    try:
        gmail_handler = app.state.gmail_handler

        # Parse the Pub/Sub message and fetch full email content
        email_data = await gmail_handler.process_pubsub_message(pubsub_payload)

        if not email_data:
            logger.warning("Failed to extract email data from Pub/Sub message")
            return

        # Enrich with metadata
        enriched_data = {
            "channel": "gmail",
            "customer_email": email_data.get("customer_email"),
            "customer_name": email_data.get("customer_name"),
            "subject": email_data.get("subject"),
            "message": email_data.get("body"),
            "thread_id": email_data.get("thread_id"),  # For conversation continuity
            "message_id": email_data.get("message_id"),
            "is_important": email_data.get("is_important", False),
            "is_starred": email_data.get("is_starred", False),
            "labels": email_data.get("labels", []),
            "timestamp": datetime.utcnow().isoformat(),
        }

        # Publish to Kafka (Step 5 implementation)
        kafka_producer = app.state.kafka_producer
        if kafka_producer:
            await kafka_producer.send_message(
                topic="tickets_incoming",
                value=enriched_data,
            )
            logger.info(
                f"Published Gmail message to Kafka: thread_id={enriched_data['thread_id']}"
            )
        else:
            # Mock mode for development
            logger.info(
                f"[MOCK KAFKA] Would publish Gmail message: {enriched_data['customer_email']}"
            )

    except Exception as error:
        logger.exception(f"Background Gmail processing failed: {error}")


@app.post("/webhooks/whatsapp", tags=["webhooks"])
async def whatsapp_webhook(
    request: Request,
    background_tasks: BackgroundTasks,
) -> Response:
    """
    WhatsApp webhook via Twilio.
    Receives incoming WhatsApp messages and media notifications.

    CRITICAL: Must return 200 OK with empty TwiML within 3 seconds.
    Twilio will retry if no response within timeout.
    """
    start_time = time.time()

    try:
        # Get Twilio signature from headers
        twilio_signature = request.headers.get("X-Twilio-Signature", "")

        # Parse form data (Twilio sends application/x-www-form-urlencoded)
        form_data = await request.form()
        request_params = dict(form_data)

        # Validate webhook signature (security check)
        whatsapp_handler = app.state.whatsapp_handler

        # Get request URL for signature validation
        request_url = str(request.url)

        is_valid = whatsapp_handler.validate_webhook(
            request_url=request_url,
            request_params=request_params,
            request_body="",  # Twilio doesn't sign body for WhatsApp
            twilio_signature=twilio_signature,
        )

        if not is_valid:
            logger.warning("Invalid Twilio signature - rejecting webhook")
            raise HTTPException(status_code=403, detail="Invalid signature")

        logger.info(
            f"Received WhatsApp webhook from {request_params.get('From', 'unknown')}"
        )

        # Schedule async processing
        background_tasks.add_task(
            process_whatsapp_message_async,
            request_params,
        )

        elapsed = time.time() - start_time
        logger.info(f"WhatsApp webhook processed in {elapsed * 1000:.2f}ms")

        # Return empty TwiML response (Twilio expects this)
        # This tells Twilio we received the message but will reply asynchronously
        twiml_response = '<?xml version="1.0" encoding="UTF-8"?><Response></Response>'

        return Response(
            content=twiml_response,
            media_type="application/xml",
            status_code=200,
        )

    except HTTPException:
        raise
    except Exception as error:
        logger.exception(f"Failed to process WhatsApp webhook: {error}")
        # Return empty TwiML anyway to prevent retry loops
        twiml_response = '<?xml version="1.0" encoding="UTF-8"?><Response></Response>'
        return Response(
            content=twiml_response,
            media_type="application/xml",
            status_code=200,
        )


async def process_whatsapp_message_async(webhook_data: Dict[str, Any]) -> None:
    """
    Background task: Process WhatsApp webhook and publish to Kafka.
    Runs asynchronously to meet Twilio's 3-second timeout requirement.
    """
    try:
        whatsapp_handler = app.state.whatsapp_handler

        # Parse webhook data
        message_data = await whatsapp_handler.process_webhook(webhook_data)

        if not message_data:
            logger.warning("Failed to extract WhatsApp message data")
            return

        # Enrich with metadata
        enriched_data = {
            "channel": "whatsapp",
            "customer_phone": message_data.get("customer_phone"),
            "customer_name": message_data.get("customer_name"),
            "message": message_data.get("message"),
            "media_urls": message_data.get("media_urls", []),
            "media_content_type": message_data.get("media_content_type"),
            "twilio_message_sid": message_data.get("twilio_message_sid"),
            "timestamp": datetime.utcnow().isoformat(),
        }

        # Publish to Kafka (Step 5 implementation)
        kafka_producer = app.state.kafka_producer
        if kafka_producer:
            await kafka_producer.send_message(
                topic="tickets_incoming",
                value=enriched_data,
            )
            logger.info(
                f"Published WhatsApp message to Kafka: {enriched_data['customer_phone']}"
            )
        else:
            # Mock mode for development
            logger.info(
                f"[MOCK KAFKA] Would publish WhatsApp message: {enriched_data['customer_phone']}"
            )

    except Exception as error:
        logger.exception(f"Background WhatsApp processing failed: {error}")


# =============================================================================
# Utility Endpoints
# =============================================================================


@app.get("/", tags=["root"])
async def root() -> Dict[str, str]:
    """Root endpoint with API information."""
    return {
        "service": "Customer Success Digital FTE",
        "version": "1.0.0",
        "docs": "/docs",
        "health": "/health",
        "webhooks": {
            "gmail": "/webhooks/gmail",
            "whatsapp": "/webhooks/whatsapp",
            "web_form": "/support/submit",
        },
    }
