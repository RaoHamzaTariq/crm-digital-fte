"""
Unified Message Processor - Kafka Worker

This is the core worker that processes incoming customer messages from Kafka,
executes the AI agent, and dispatches responses through the appropriate channel.

Architecture:
1. Consumes from: tickets_incoming_standard, tickets_incoming_vip
2. Runs: Customer Success AI Agent
3. Dispatches: Gmail, WhatsApp, Web Form responses
4. Publishes: Metrics, DLQ on failures

Runs as a standalone background process (never stops unless crashed).
"""

import os
import asyncio
import logging
import time
from datetime import datetime
from typing import Optional, Dict, Any, List

from kafka_client import (
    FTEKafkaProducer,
    FTEKafkaConsumer,
    TOPICS,
    CONSUMER_GROUPS,
    KAFKA_BOOTSTRAP_SERVERS,
)

from agent.customer_success_agent import (
    customer_success_agent,
    run_agent,
    get_agent_info,
)
from agent.tools import (
    get_or_create_customer,
    create_conversation,
    save_message,
    update_conversation_sentiment,
    flag_vip_or_churn,
)
from agent.formatters import (
    format_for_email,
    format_for_whatsapp,
    format_for_web,
    apply_tone_adaptation,
)

from channels.gmail_handler import GmailHandler
from channels.whatsapp_handler import WhatsAppHandler

logger = logging.getLogger(__name__)


# =============================================================================
# Configuration
# =============================================================================

# Worker settings
WORKER_CONFIG = {
    "max_retries": 3,
    "retry_delay_seconds": 5,
    "heartbeat_interval_seconds": 30,
}

# Subscribe to both standard and VIP queues
# VIP messages will be processed first due to Kafka's ordering within partitions
INPUT_TOPICS = [
    TOPICS["tickets_incoming_standard"],
    TOPICS["tickets_incoming_vip"],
]


# =============================================================================
# Unified Message Processor
# =============================================================================


class UnifiedMessageProcessor:
    """
    Production-grade Kafka worker for processing customer messages.

    Features:
    - Consumes from both VIP and Standard queues
    - Executes AI agent with full context
    - Dispatches responses via appropriate channel
    - Publishes metrics and handles failures via DLQ
    - Never crashes - all errors are caught and logged
    """

    def __init__(self):
        self._producer: Optional[FTEKafkaProducer] = None
        self._consumer: Optional[FTEKafkaConsumer] = None
        self._gmail_handler: Optional[GmailHandler] = None
        self._whatsapp_handler: Optional[WhatsAppHandler] = None
        self._is_running = False

        logger.info("Initializing UnifiedMessageProcessor...")

    async def initialize(self) -> None:
        """Initialize all components (Kafka, handlers, etc.)."""
        try:
            # Initialize Kafka producer
            self._producer = FTEKafkaProducer()
            await self._producer.start()
            logger.info("Kafka producer initialized")

            # Initialize Kafka consumer (subscribes to both VIP and Standard)
            self._consumer = FTEKafkaConsumer(
                topics=INPUT_TOPICS,
                group_id=CONSUMER_GROUPS["message_processor"],
            )
            await self._consumer.start()
            logger.info(f"Kafka consumer initialized, subscribed to: {INPUT_TOPICS}")

            # Initialize channel handlers
            self._gmail_handler = GmailHandler()
            self._whatsapp_handler = WhatsAppHandler()
            logger.info("Channel handlers initialized")

            self._is_running = True
            logger.info("UnifiedMessageProcessor fully initialized")

        except Exception as error:
            logger.exception(f"Failed to initialize processor: {error}")
            raise

    async def shutdown(self) -> None:
        """Gracefully shutdown all components."""
        logger.info("Shutting down UnifiedMessageProcessor...")

        self._is_running = False

        if self._consumer:
            await self._consumer.stop()

        if self._producer:
            await self._producer.stop()

        logger.info("UnifiedMessageProcessor shutdown complete")

    async def start(self) -> None:
        """
        Start the message processing loop.
        Runs indefinitely until shutdown is called.
        """
        if not self._is_running:
            await self.initialize()

        logger.info("Starting message processing loop...")

        # Start consuming messages
        await self._consumer.consume(handler=self._handle_message)

    async def _handle_message(self, event_dict: Dict[str, Any]) -> bool:
        """
        Wrapper handler that catches all exceptions and sends to DLQ on failure.

        Args:
            event_dict: The deserialized Kafka message

        Returns:
            True on success, False on failure
        """
        try:
            # Extract topic from metadata
            kafka_meta = event_dict.get("_kafka_metadata", {})
            topic = kafka_meta.get("topic", "unknown")

            logger.info(
                f"Processing message: topic={topic}, "
                f"customer={event_dict.get('customer_email', event_dict.get('customer_phone', 'unknown'))}"
            )

            # Process the message
            await self.process_message(topic, event_dict)

            return True

        except Exception as error:
            logger.exception(f"Critical error in message handler: {error}")

            # Send to DLQ - never let the worker crash
            await self._send_to_dlq(
                original_event=event_dict,
                error_message=str(error),
                error_type=type(error).__name__,
            )

            return False

    async def process_message(
        self,
        topic: str,
        event_dict: Dict[str, Any],
    ) -> None:
        """
        Core message processing logic.

        Flow:
        1. Start timer (for latency tracking)
        2. Extract channel, customer info, content
        3. Resolve/Create customer in DB
        4. Get/Create conversation in DB
        5. Execute AI agent with context
        6. Format response based on channel
        7. Dispatch via channel handler
        8. Publish metrics

        Args:
            topic: Kafka topic this message came from
            event_dict: Full event payload with metadata
        """
        start_time = time.time()
        processing_success = False

        try:
            # =================================================================
            # Step 1: Extract message data
            # =================================================================
            channel = event_dict.get("channel", "unknown")
            customer_email = event_dict.get("customer_email")
            customer_phone = event_dict.get("customer_phone")
            customer_name = event_dict.get("customer_name", "Customer")
            message_content = event_dict.get("message", "")
            subject = event_dict.get("subject", "")
            thread_id = event_dict.get("thread_id")  # Gmail threading
            vip_status = event_dict.get("vip_status", False)
            priority = event_dict.get("priority", "normal")

            # Check if this is a VIP message (from routing metadata)
            routing_meta = event_dict.get("_routing", {})
            is_vip = routing_meta.get("vip_status", vip_status)
            is_priority_queue = topic == TOPICS["tickets_incoming_vip"]

            logger.info(
                f"Message extracted: channel={channel}, "
                f"customer={customer_email or customer_phone}, "
                f"vip={is_vip}, priority_queue={is_priority_queue}"
            )

            # =================================================================
            # Step 2: Resolve/Create customer in DB
            # =================================================================
            customer = await get_or_create_customer(
                email=customer_email,
                phone=customer_phone,
                name=customer_name,
                channel=channel,
            )
            customer_id = customer["id"]

            logger.info(f"Customer resolved: id={customer_id}, vip={customer.get('vip_status')}")

            # =================================================================
            # Step 3: Get/Create conversation
            # =================================================================
            # In production, you'd query for active conversation first
            # For now, create a new one per message (simplified)
            conversation_id = await create_conversation(
                customer_id=customer_id,
                initial_channel=channel,
                status="open",
            )

            logger.info(f"Conversation created: id={conversation_id}")

            # =================================================================
            # Step 4: Save inbound message to DB
            # =================================================================
            await save_message(
                conversation_id=conversation_id,
                channel=channel,
                direction="inbound",
                role="user",
                content=message_content,
                latency_ms=0,
            )

            # =================================================================
            # Step 5: Execute AI Agent
            # =================================================================
            agent_context = {
                "customer_id": customer_id,
                "conversation_id": conversation_id,
                "channel": channel,
                "vip_status": is_vip,
                "churn_risk_score": customer.get("churn_risk_score", 0.0),
                "customer_name": customer_name,
                "subject": subject,
            }

            logger.info(f"Executing AI agent with context: customer_id={customer_id}")

            agent_result = await run_agent(
                user_message=message_content,
                context=agent_context,
            )

            agent_response = agent_result.get("response", "")
            tool_calls = agent_result.get("tool_calls", [])

            logger.info(
                f"Agent response generated: {len(agent_response)} chars, "
                f"{len(tool_calls)} tool calls"
            )

            # =================================================================
            # Step 6: Analyze sentiment and update DB
            # =================================================================
            # Simple sentiment estimation (in production, use actual NLP model)
            sentiment_score = self._estimate_sentiment(message_content)
            await update_conversation_sentiment(conversation_id, sentiment_score)

            # Flag VIP/churn risk based on sentiment
            if sentiment_score < 0.4:
                await flag_vip_or_churn(
                    customer_id=customer_id,
                    sentiment_score=sentiment_score,
                    engagement_level="high" if is_vip else "normal",
                )

            # =================================================================
            # Step 7: Determine tone adaptation
            # =================================================================
            if sentiment_score < 0.4:
                tone = "empathetic"
            elif sentiment_score > 0.7:
                tone = "friendly"
            else:
                tone = "professional"

            # Apply tone adaptation to response
            adapted_response = apply_tone_adaptation(
                message=agent_response,
                tone=tone,
                sentiment_score=sentiment_score,
            )

            # =================================================================
            # Step 8: Format response for channel
            # =================================================================
            if channel == "gmail":
                formatted_response = format_for_email(
                    message=adapted_response,
                    customer_name=customer_name,
                    include_greeting=True,
                    include_closing=True,
                )
            elif channel == "whatsapp":
                # WhatsApp returns list of message chunks
                formatted_response = format_for_whatsapp(
                    message=adapted_response,
                    customer_name=customer_name,
                    include_greeting=True,
                    include_closing=True,
                    max_length=300,
                )
            elif channel == "web_form":
                formatted_response = format_for_web(
                    message=adapted_response,
                    customer_name=customer_name,
                    include_greeting=True,
                    include_closing=True,
                )
            else:
                logger.warning(f"Unknown channel: {channel}, using web format")
                formatted_response = format_for_web(
                    message=adapted_response,
                    customer_name=customer_name,
                )

            # =================================================================
            # Step 9: Dispatch response via channel handler
            # =================================================================
            dispatch_result = await self._dispatch_response(
                channel=channel,
                recipient_email=customer_email,
                recipient_phone=customer_phone,
                message=formatted_response,
                subject=subject,
                thread_id=thread_id,
            )

            logger.info(f"Response dispatched: {dispatch_result}")

            # =================================================================
            # Step 10: Save outbound message to DB
            # =================================================================
            if isinstance(formatted_response, list):
                # WhatsApp: multiple messages
                for i, chunk in enumerate(formatted_response):
                    await save_message(
                        conversation_id=conversation_id,
                        channel=channel,
                        direction="outbound",
                        role="assistant",
                        content=chunk,
                        latency_ms=int((time.time() - start_time) * 1000),
                    )
            else:
                await save_message(
                    conversation_id=conversation_id,
                    channel=channel,
                    direction="outbound",
                    role="assistant",
                    content=formatted_response,
                    latency_ms=int((time.time() - start_time) * 1000),
                )

            processing_success = True
            logger.info(f"Message processed successfully in {(time.time() - start_time) * 1000:.2f}ms")

        except Exception as error:
            logger.exception(f"Error processing message: {error}")
            raise

        finally:
            # =================================================================
            # Step 11: Publish metrics (always, even on failure)
            # =================================================================
            latency_ms = int((time.time() - start_time) * 1000)
            kafka_meta = event_dict.get("_kafka_metadata", {})

            metrics_event = {
                "event_type": "message_processed",
                "channel": channel,
                "latency_ms": latency_ms,
                "success": processing_success,
                "is_vip": is_vip,
                "is_priority_queue": is_priority_queue,
                "topic": topic,
                "timestamp": datetime.utcnow().isoformat(),
            }

            await self._producer.publish_metrics(metrics_event)
            logger.debug(f"Metrics published: latency={latency_ms}ms, success={processing_success}")

    async def _dispatch_response(
        self,
        channel: str,
        recipient_email: Optional[str],
        recipient_phone: Optional[str],
        message: Any,
        subject: str = "",
        thread_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Dispatch the formatted response via the appropriate channel handler.

        Args:
            channel: Channel type (gmail, whatsapp, web_form)
            recipient_email: For Gmail
            recipient_phone: For WhatsApp
            message: Formatted response (string or list for WhatsApp)
            subject: Email subject
            thread_id: Gmail thread ID for continuity

        Returns:
            Dispatch result dict
        """
        if channel == "gmail":
            if isinstance(message, list):
                message = "\n\n".join(message)

            result = await self._gmail_handler.send_reply(
                thread_id=thread_id or "",
                to_email=recipient_email or "",
                subject=subject,
                body=message,
            )
            return {"channel": "gmail", "result": result}

        elif channel == "whatsapp":
            # WhatsApp may have multiple message chunks
            if isinstance(message, str):
                message = [message]

            results = []
            for chunk in message:
                result = await self._whatsapp_handler.send_message(
                    to_phone=recipient_phone or "",
                    message=chunk,
                )
                results.extend(result)

            return {"channel": "whatsapp", "results": results}

        elif channel == "web_form":
            # Web form: In production, this would trigger an email or store for polling
            # For now, log and return success
            if isinstance(message, list):
                message = "\n\n".join(message)

            logger.info(
                f"[WEB FORM RESPONSE] To: {recipient_email}\n{message[:200]}..."
            )

            return {
                "channel": "web_form",
                "result": {"success": True, "status": "logged", "message": message},
            }

        else:
            logger.error(f"Unknown channel for dispatch: {channel}")
            return {"channel": channel, "result": {"success": False, "error": "Unknown channel"}}

    def _estimate_sentiment(self, text: str) -> float:
        """
        Simple sentiment estimation (placeholder for actual NLP model).

        In production, replace with:
        - OpenAI Moderation API
        - HuggingFace sentiment models
        - Google Cloud Natural Language API

        Returns:
            float: 0.0 (very negative) to 1.0 (very positive)
        """
        text_lower = text.lower()

        # Negative indicators
        negative_words = [
            "angry", "frustrated", "hate", "terrible", "awful", "worst",
            "broken", "useless", "disappointed", "unacceptable", "ridiculous",
        ]

        # Positive indicators
        positive_words = [
            "great", "awesome", "excellent", "thank", "appreciate", "love",
            "helpful", "amazing", "wonderful", "fantastic",
        ]

        negative_count = sum(1 for word in negative_words if word in text_lower)
        positive_count = sum(1 for word in positive_words if word in text_lower)

        # Urgent/critical indicators (lower sentiment)
        urgent_words = ["urgent", "asap", "immediately", "down", "emergency", "lawsuit"]
        urgent_count = sum(1 for word in urgent_words if word in text_lower)

        # Base sentiment
        total = negative_count + positive_count + 1  # +1 to avoid division by zero
        base_sentiment = (positive_count + 0.5) / total

        # Penalize for urgency
        if urgent_count > 0:
            base_sentiment *= 0.7

        return max(0.0, min(1.0, base_sentiment))

    async def _send_to_dlq(
        self,
        original_event: Dict[str, Any],
        error_message: str,
        error_type: str,
    ) -> None:
        """
        Send failed message to Dead Letter Queue for later analysis.

        Args:
            original_event: The original event that failed
            error_message: Human-readable error description
            error_type: Exception class name
        """
        dlq_event = {
            "_dlq_metadata": {
                "error_message": error_message,
                "error_type": error_type,
                "failed_at": datetime.utcnow().isoformat(),
                "worker_id": os.getenv("HOSTNAME", "unknown"),
                "retry_count": 0,
            },
            "original_event": original_event,
        }

        await self._producer.publish(TOPICS["dlq"], dlq_event)
        logger.warning(
            f"Message sent to DLQ: error_type={error_type}, "
            f"error={error_message[:100]}"
        )


# =============================================================================
# Main Entry Point
# =============================================================================

async def main():
    """
    Main entry point for the message processor worker.
    Runs indefinitely until interrupted (Ctrl+C).
    """
    # Setup logging
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    )

    processor = UnifiedMessageProcessor()

    try:
        # Initialize and start processing
        await processor.initialize()

        # Log agent info
        agent_info = get_agent_info()
        logger.info(f"Agent loaded: {agent_info}")

        # Start the consume loop (runs forever)
        await processor.start()

    except KeyboardInterrupt:
        logger.info("Received shutdown signal (Ctrl+C)")
    except Exception as error:
        logger.exception(f"Worker crashed: {error}")
    finally:
        await processor.shutdown()
        logger.info("Worker shutdown complete")


if __name__ == "__main__":
    asyncio.run(main())
