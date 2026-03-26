"""
Kafka Event Streaming Layer

This module provides production-grade Kafka producer and consumer clients
using aiokafka for async event streaming in the Customer Success Digital FTE.

Features:
- Priority routing (VIP vs Standard queues)
- Dead Letter Queue (DLQ) for failed messages
- JSON serialization/deserialization
- Robust error handling and logging
"""

import os
import json
import logging
from typing import Optional, Dict, Any, Callable, Awaitable, List
from datetime import datetime

from aiokafka import AIOKafkaProducer, AIOKafkaConsumer
from aiokafka.errors import KafkaError, KafkaTimeoutError

logger = logging.getLogger(__name__)


# =============================================================================
# Configuration
# =============================================================================

# Kafka bootstrap servers from environment
KAFKA_BOOTSTRAP_SERVERS = os.getenv(
    "KAFKA_BOOTSTRAP_SERVERS", "kafka:9092"
)

# Topic definitions
TOPICS = {
    # Standard incoming tickets (normal priority)
    "tickets_incoming_standard": "tickets_incoming_standard",
    # INNOVATION: Express queue for VIP/urgent messages (processed first)
    "tickets_incoming_vip": "tickets_incoming_vip",
    # Escalations requiring human agent handoff
    "escalations": "escalations",
    # Performance metrics and monitoring
    "metrics": "metrics",
    # Dead Letter Queue for failed/unprocessable messages
    "dlq": "dlq",
}

# Consumer group IDs
CONSUMER_GROUPS = {
    "message_processor": "fte-message-processor-group",
    "metrics_collector": "fte-metrics-collector-group",
    "escalation_handler": "fte-escalation-handler-group",
}

# Producer/Consumer settings
PRODUCER_CONFIG = {
    "acks": "all",  # Wait for all replicas to acknowledge
    "retries": 5,
    "retry_backoff_ms": 100,
    "compression_type": "gzip",  # Reduce network payload
    "max_batch_size": 16384,
    "linger_ms": 10,  # Small delay to batch messages
}

CONSUMER_CONFIG = {
    "auto_offset_reset": "earliest",
    "enable_auto_commit": True,
    "auto_commit_interval_ms": 1000,
    "max_poll_interval_ms": 300000,
    "session_timeout_ms": 30000,
    "heartbeat_interval_ms": 10000,
}


# =============================================================================
# FTE Kafka Producer
# =============================================================================


class FTEKafkaProducer:
    """
    Production-grade Kafka producer with intelligent routing.

    Features:
    - Automatic VIP routing based on priority/vip_status
    - JSON serialization
    - Dead Letter Queue for failed publishes
    - Metrics publishing
    """

    def __init__(
        self,
        bootstrap_servers: str = KAFKA_BOOTSTRAP_SERVERS,
        **producer_config,
    ):
        self.bootstrap_servers = bootstrap_servers
        self.config = {**PRODUCER_CONFIG, **producer_config}
        self._producer: Optional[AIOKafkaProducer] = None
        self._is_running = False

        logger.info(
            f"Initializing FTEKafkaProducer with servers={bootstrap_servers}"
        )

    async def start(self) -> None:
        """Start the Kafka producer connection."""
        if self._is_running:
            logger.warning("Producer already running, skipping start")
            return

        try:
            self._producer = AIOKafkaProducer(
                bootstrap_servers=self.bootstrap_servers.split(","),
                **self.config,
            )
            await self._producer.start()
            self._is_running = True
            logger.info("FTEKafkaProducer started successfully")

            # Verify broker connection
            await self._producer.client.cluster.update_metadata()
            logger.info("Connected to Kafka cluster")

        except KafkaError as error:
            logger.exception(f"Failed to start Kafka producer: {error}")
            raise
        except Exception as error:
            logger.exception(f"Unexpected error starting producer: {error}")
            raise

    async def stop(self) -> None:
        """Gracefully stop the Kafka producer."""
        if not self._is_running:
            return

        try:
            await self._producer.stop()
            self._is_running = False
            logger.info("FTEKafkaProducer stopped")
        except Exception as error:
            logger.error(f"Error stopping producer: {error}")

    async def publish(
        self,
        topic: str,
        event_dict: Dict[str, Any],
        key: Optional[str] = None,
    ) -> bool:
        """
        Publish an event to a specific Kafka topic.

        Args:
            topic: Target topic name
            event_dict: Event payload (will be JSON serialized)
            key: Optional message key for partitioning

        Returns:
            True if published successfully, False otherwise
        """
        if not self._is_running:
            logger.error("Cannot publish: producer not running")
            return False

        try:
            # Serialize to JSON
            message_value = json.dumps(event_dict, default=str).encode("utf-8")
            message_key = key.encode("utf-8") if key else None

            # Add metadata
            event_dict["_metadata"] = {
                "published_at": datetime.utcnow().isoformat(),
                "topic": topic,
            }

            # Send message
            future = await self._producer.send_and_wait(
                topic,
                message_value,
                key=message_key,
            )

            logger.debug(
                f"Published to {topic}: partition={future.partition}, "
                f"offset={future.offset}"
            )

            return True

        except KafkaTimeoutError as error:
            logger.error(f"Kafka publish timeout for topic {topic}: {error}")
            # Send to DLQ
            await self._send_to_dlq(event_dict, str(error), topic)
            return False

        except KafkaError as error:
            logger.exception(f"Kafka error publishing to {topic}: {error}")
            await self._send_to_dlq(event_dict, str(error), topic)
            return False

        except Exception as error:
            logger.exception(f"Unexpected error publishing to {topic}: {error}")
            return False

    async def publish_ticket(self, event_dict: Dict[str, Any]) -> bool:
        """
        INNOVATION: Intelligent ticket routing.

        Automatically routes tickets to VIP or Standard queue based on:
        - vip_status: True → VIP queue
        - priority: 'high' or 'urgent' → VIP queue
        - churn_risk_score > 0.7 → VIP queue

        Args:
            event_dict: Ticket event payload

        Returns:
            True if published successfully, False otherwise
        """
        # Extract routing criteria
        vip_status = event_dict.get("vip_status", False)
        priority = event_dict.get("priority", "normal").lower()
        churn_risk = float(event_dict.get("churn_risk_score", 0.0))

        # Determine target topic
        if vip_status or priority in ("high", "urgent") or churn_risk > 0.7:
            target_topic = TOPICS["tickets_incoming_vip"]
            logger.info(
                f"VIP ROUTING: Routing to VIP queue | "
                f"vip_status={vip_status}, priority={priority}, "
                f"churn_risk={churn_risk:.2f} | "
                f"customer={event_dict.get('customer_email', 'unknown')}"
            )
        else:
            target_topic = TOPICS["tickets_incoming_standard"]
            logger.debug(
                f"Standard routing: customer={event_dict.get('customer_email', 'unknown')}"
            )

        # Add routing metadata
        event_dict["_routing"] = {
            "original_topic": target_topic,
            "vip_status": vip_status,
            "priority": priority,
            "churn_risk_score": churn_risk,
            "routed_at": datetime.utcnow().isoformat(),
        }

        return await self.publish(target_topic, event_dict)

    async def publish_escalation(self, event_dict: Dict[str, Any]) -> bool:
        """
        Publish an escalation event for human handoff.

        Args:
            event_dict: Escalation payload with ticket_id, summary_tldr, etc.

        Returns:
            True if published successfully, False otherwise
        """
        event_dict["_event_type"] = "escalation"
        return await self.publish(TOPICS["escalations"], event_dict)

    async def publish_metrics(self, event_dict: Dict[str, Any]) -> bool:
        """
        Publish performance metrics.

        Args:
            event_dict: Metrics payload (latency, success_rate, etc.)

        Returns:
            True if published successfully, False otherwise
        """
        event_dict["_event_type"] = "metrics"
        return await self.publish(TOPICS["metrics"], event_dict)

    async def _send_to_dlq(
        self,
        original_event: Dict[str, Any],
        error_message: str,
        original_topic: str,
    ) -> bool:
        """
        Send failed message to Dead Letter Queue for later analysis.

        Args:
            original_event: The original event that failed
            error_message: Error description
            original_topic: The topic it was supposed to go to

        Returns:
            True if DLQ publish succeeded
        """
        dlq_event = {
            "_dlq_metadata": {
                "original_topic": original_topic,
                "error_message": error_message,
                "failed_at": datetime.utcnow().isoformat(),
                "retry_count": 0,
            },
            "original_event": original_event,
        }

        logger.warning(
            f"Message sent to DLQ: topic={original_topic}, error={error_message}"
        )

        return await self.publish(TOPICS["dlq"], dlq_event)


# =============================================================================
# FTE Kafka Consumer
# =============================================================================


class FTEKafkaConsumer:
    """
    Production-grade Kafka consumer with robust error handling.

    Features:
    - Subscribe to multiple topics
    - JSON deserialization
    - Async handler coroutines
    - Graceful shutdown
    """

    def __init__(
        self,
        topics: List[str],
        group_id: str,
        bootstrap_servers: str = KAFKA_BOOTSTRAP_SERVERS,
        **consumer_config,
    ):
        self.topics = topics
        self.group_id = group_id
        self.bootstrap_servers = bootstrap_servers
        self.config = {**CONSUMER_CONFIG, **consumer_config}
        self._consumer: Optional[AIOKafkaConsumer] = None
        self._is_running = False

        logger.info(
            f"Initializing FTEKafkaConsumer: topics={topics}, group_id={group_id}"
        )

    async def start(self) -> None:
        """Start the Kafka consumer connection."""
        if self._is_running:
            logger.warning("Consumer already running, skipping start")
            return

        try:
            self._consumer = AIOKafkaConsumer(
                *self.topics,
                bootstrap_servers=self.bootstrap_servers.split(","),
                group_id=self.group_id,
                **self.config,
            )
            await self._consumer.start()
            self._is_running = True
            logger.info(
                f"FTEKafkaConsumer started, subscribed to: {self.topics}"
            )

        except KafkaError as error:
            logger.exception(f"Failed to start Kafka consumer: {error}")
            raise
        except Exception as error:
            logger.exception(f"Unexpected error starting consumer: {error}")
            raise

    async def stop(self) -> None:
        """Gracefully stop the Kafka consumer."""
        if not self._is_running:
            return

        try:
            await self._consumer.stop()
            self._is_running = False
            logger.info("FTEKafkaConsumer stopped")
        except Exception as error:
            logger.error(f"Error stopping consumer: {error}")

    async def consume(
        self,
        handler: Callable[[Dict[str, Any]], Awaitable[bool]],
    ) -> None:
        """
        Consume messages and pass them to an async handler coroutine.

        Args:
            handler: Async function to process each message.
                     Should return True on success, False on failure.

        The consumer runs in an infinite loop until stopped.
        Failed messages are logged but not automatically retried
        (retries are handled by Kafka's consumer group rebalancing).
        """
        if not self._is_running:
            logger.error("Cannot consume: consumer not running")
            return

        logger.info(f"Starting consume loop for topics: {self.topics}")

        try:
            async for message in self._consumer:
                try:
                    # Deserialize JSON
                    event_dict = json.loads(message.value.decode("utf-8"))

                    # Add Kafka metadata
                    event_dict["_kafka_metadata"] = {
                        "topic": message.topic,
                        "partition": message.partition,
                        "offset": message.offset,
                        "timestamp": message.timestamp,
                        "key": message.key.decode("utf-8") if message.key else None,
                    }

                    logger.debug(
                        f"Received message: topic={message.topic}, "
                        f"partition={message.partition}, offset={message.offset}"
                    )

                    # Call the handler
                    success = await handler(event_dict)

                    if not success:
                        logger.warning(
                            f"Handler returned False for message: "
                            f"topic={message.topic}, offset={message.offset}"
                        )

                except json.JSONDecodeError as error:
                    logger.error(
                        f"Failed to deserialize message: {error}. "
                        f"Raw value: {message.value[:200]}"
                    )
                    # Could send to DLQ here

                except Exception as error:
                    logger.exception(
                        f"Error processing message: {error}. "
                        f"topic={message.topic}, offset={message.offset}"
                    )
                    # Continue processing other messages

        except Exception as error:
            logger.exception(f"Consumer loop error: {error}")
            raise

    def get_subscription(self) -> List[str]:
        """Get the list of subscribed topics."""
        return self.topics


# =============================================================================
# Factory Functions
# =============================================================================


async def create_producer() -> FTEKafkaProducer:
    """
    Factory function to create and start a producer.
    """
    producer = FTEKafkaProducer()
    await producer.start()
    return producer


async def create_consumer(
    topics: List[str],
    group_id: str,
) -> FTEKafkaConsumer:
    """
    Factory function to create and start a consumer.
    """
    consumer = FTEKafkaConsumer(topics=topics, group_id=group_id)
    await consumer.start()
    return consumer


# =============================================================================
# Example Usage
# =============================================================================

if __name__ == "__main__":
    import asyncio

    async def example_handler(event: Dict[str, Any]) -> bool:
        """Example message handler."""
        logger.info(f"Processing event: {event.get('customer_email', 'unknown')}")
        return True

    async def main():
        # Create producer
        producer = await create_producer()

        # Publish a test ticket
        await producer.publish_ticket({
            "customer_email": "test@example.com",
            "vip_status": True,
            "priority": "high",
            "message": "Test message",
        })

        # Create consumer
        consumer = FTEKafkaConsumer(
            topics=[TOPICS["tickets_incoming_vip"], TOPICS["tickets_incoming_standard"]],
            group_id=CONSUMER_GROUPS["message_processor"],
        )
        await consumer.start()

        # Start consuming (runs forever)
        # await consumer.consume(example_handler)

        # Cleanup
        await producer.stop()
        await consumer.stop()

    # asyncio.run(main())
