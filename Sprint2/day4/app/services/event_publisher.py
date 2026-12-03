import asyncio
import logging
from datetime import datetime, timezone
from typing import Any, Dict, Optional, Union
from uuid import UUID

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError, EndpointConnectionError

from app.config import settings
from app.schemas.event_schemas import ReviewEventPayload, ReviewEventType

logger = logging.getLogger("event_publisher")


class EventPublisherService:
    """Centralized service managing SQS event publishing for the Film Review Platform.

    Encapsulates all Boto3 SQS client operations, message serialization,
    queue URL resolution, and safe error handling. Ensures non-blocking
    asynchronous execution using asyncio.to_thread for FastAPI background tasks.
    """

    def __init__(
        self,
        queue_name: Optional[str] = None,
        endpoint_url: Optional[str] = None,
        region_name: Optional[str] = None,
        access_key_id: Optional[str] = None,
        secret_access_key: Optional[str] = None,
    ) -> None:
        self.queue_name = queue_name or settings.sqs_queue_name
        self.endpoint_url = (
            endpoint_url
            or settings.aws_sqs_endpoint_url
            or settings.aws_s3_endpoint_url
            or settings.aws_secrets_endpoint_url
            or "http://localhost:4566"
        )
        self.region_name = region_name or settings.aws_region or "us-east-1"
        self.access_key_id = access_key_id or settings.aws_access_key_id or "test"
        self.secret_access_key = secret_access_key or settings.aws_secret_access_key or "test"

        self._sqs_client: Optional[Any] = None
        self._queue_url: Optional[str] = None

    @property
    def sqs_client(self) -> Any:
        """Lazily creates and returns the Boto3 SQS client."""
        if self._sqs_client is None:
            client_kwargs: Dict[str, Any] = {
                "region_name": self.region_name,
                "aws_access_key_id": self.access_key_id,
                "aws_secret_access_key": self.secret_access_key,
                "config": Config(
                    connect_timeout=2,
                    read_timeout=2,
                    retries={"max_attempts": 1},
                ),
            }
            if self.endpoint_url:
                client_kwargs["endpoint_url"] = self.endpoint_url

            self._sqs_client = boto3.client("sqs", **client_kwargs)
        return self._sqs_client

    @sqs_client.setter
    def sqs_client(self, client: Any) -> None:
        self._sqs_client = client

    @sqs_client.deleter
    def sqs_client(self) -> None:
        self._sqs_client = None

    def _ensure_queue(self) -> str:
        """Retrieves or creates the target SQS queue and caches its URL."""
        if self._queue_url:
            return self._queue_url

        try:
            response = self.sqs_client.get_queue_url(QueueName=self.queue_name)
            self._queue_url = response["QueueUrl"]
            logger.info("Connected to existing SQS queue '%s' at %s", self.queue_name, self._queue_url)
            return self._queue_url
        except ClientError as e:
            error_code = e.response.get("Error", {}).get("Code", "")
            if error_code in ("QueueDoesNotExist", "AWS.SimpleQueueService.NonExistentQueue", "404"):
                create_resp = self.sqs_client.create_queue(QueueName=self.queue_name)
                self._queue_url = create_resp["QueueUrl"]
                logger.info("Created SQS queue '%s' at %s", self.queue_name, self._queue_url)
                return self._queue_url
            raise

    def init_queue(self) -> Optional[str]:
        """Startup check for SQS queue availability.

        Logs a clear warning if unavailable and returns None without raising,
        satisfying non-blocking startup requirements.
        """
        try:
            return self._ensure_queue()
        except (ClientError, EndpointConnectionError, Exception) as exc:
            logger.warning(
                "SQS '%s' queue check failed or SQS is unavailable at '%s': %s",
                self.queue_name,
                self.endpoint_url,
                exc,
            )
            return None

    def _sync_publish_event(
        self,
        event_type: ReviewEventType,
        review_id: Union[UUID, str],
        timestamp: Optional[datetime] = None,
    ) -> Optional[str]:
        """Synchronously constructs the minimal typed payload and sends it to SQS."""
        parsed_id = UUID(str(review_id))
        event_time = timestamp or datetime.now(timezone.utc)

        # Validate against strict schema containing only event_type, review_id, timestamp
        payload = ReviewEventPayload(
            event_type=event_type,
            review_id=parsed_id,
            timestamp=event_time,
        )

        message_body = payload.model_dump_json()
        queue_url = self._ensure_queue()

        response = self.sqs_client.send_message(
            QueueUrl=queue_url,
            MessageBody=message_body,
        )
        message_id = response.get("MessageId")
        logger.info(
            "Published '%s' event for review '%s' to SQS (MessageId=%s)",
            event_type,
            parsed_id,
            message_id,
        )
        return message_id

    async def publish_review_event(
        self,
        event_type: ReviewEventType,
        review_id: Union[UUID, str],
        timestamp: Optional[datetime] = None,
    ) -> Optional[str]:
        """Asynchronously publishes a review event to SQS.

        Designed for FastAPI BackgroundTasks: Catches and logs any individual
        failures safely without raising or affecting the returned HTTP response.
        """
        try:
            return await asyncio.to_thread(
                self._sync_publish_event,
                event_type=event_type,
                review_id=review_id,
                timestamp=timestamp,
            )
        except Exception as exc:
            logger.error(
                "Failed to publish '%s' event for review '%s' to SQS: %s",
                event_type,
                review_id,
                exc,
                exc_info=True,
            )
            return None

    async def publish_review_created(self, review_id: Union[UUID, str]) -> Optional[str]:
        """Convenience method to publish a 'review.created' event."""
        return await self.publish_review_event(event_type="review.created", review_id=review_id)

    async def publish_review_updated(self, review_id: Union[UUID, str]) -> Optional[str]:
        """Convenience method to publish a 'review.updated' event."""
        return await self.publish_review_event(event_type="review.updated", review_id=review_id)


# Singleton instance for centralized event publishing across the application
event_publisher = EventPublisherService()
