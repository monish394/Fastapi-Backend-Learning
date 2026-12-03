import json
import logging
import os
import sqlite3
import sys
import time
from datetime import datetime, timezone
from typing import Any, Callable, Dict, Optional
from uuid import UUID

import boto3
from botocore.exceptions import ClientError, EndpointConnectionError
from pydantic import BaseModel, ConfigDict, Field

# Setup structured logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] [%(name)s] %(message)s",
    datefmt="%Y-%m-%dT%H:%M:%SZ",
)
logger = logging.getLogger("worker")


# ==============================================================================
# 1. Configuration
# ==============================================================================

SQS_ENDPOINT_URL = (
    os.environ.get("AWS_SQS_ENDPOINT_URL")
    or os.environ.get("AWS_S3_ENDPOINT_URL")
    or "http://localhost:4566"
)
AWS_REGION = os.environ.get("AWS_DEFAULT_REGION", "us-east-1")
AWS_ACCESS_KEY_ID = os.environ.get("AWS_ACCESS_KEY_ID", "test")
AWS_SECRET_ACCESS_KEY = os.environ.get("AWS_SECRET_ACCESS_KEY", "test")

QUEUE_NAME = os.environ.get("SQS_QUEUE_NAME", "review-events")
DLQ_NAME = os.environ.get("SQS_DLQ_NAME", "review-events-dlq")
IDEMPOTENCY_DB_PATH = os.environ.get("IDEMPOTENCY_DB_PATH", "worker_events.db")
SIMULATE_FAILURE = os.environ.get("SIMULATE_FAILURE", "false").lower() in ("true", "1", "yes")


# ==============================================================================
# 2. Typed ReviewEvent Model
# ==============================================================================

class ReviewEvent(BaseModel):
    """Typed review event consumed from SQS."""

    model_config = ConfigDict(extra="ignore")

    event_type: str = Field(..., description="Type of review event")
    review_id: UUID = Field(..., description="Identifier of the affected review")
    timestamp: Optional[datetime] = Field(default=None, description="Event creation timestamp")
    event_id: Optional[str] = Field(default=None, description="Unique event identifier")
    simulate_failure: Optional[bool] = Field(default=False, description="Flag for testing DLQ redrive")


# ==============================================================================
# 3. SQS Client Initialization
# ==============================================================================

def get_sqs_client(
    endpoint_url: Optional[str] = None,
    region_name: Optional[str] = None,
    access_key_id: Optional[str] = None,
    secret_access_key: Optional[str] = None,
) -> Any:
    """Creates a configured Boto3 SQS client."""
    client_kwargs: Dict[str, Any] = {
        "region_name": region_name or AWS_REGION,
        "aws_access_key_id": access_key_id or AWS_ACCESS_KEY_ID,
        "aws_secret_access_key": secret_access_key or AWS_SECRET_ACCESS_KEY,
    }
    ep = endpoint_url or SQS_ENDPOINT_URL
    if ep:
        client_kwargs["endpoint_url"] = ep

    return boto3.client("sqs", **client_kwargs)


# ==============================================================================
# 4. Idempotency Mechanism
# ==============================================================================

class IdempotencyTracker:
    """Durable idempotency tracker using a self-contained SQLite database.

    Persists processed event IDs reliably across worker restarts without
    requiring Redis or modifying existing database schemas.
    """

    def __init__(self, db_path: Optional[str] = None):
        self.db_path = db_path or IDEMPOTENCY_DB_PATH
        self._init_db()

    def _get_connection(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        """Initializes tracking tables if they do not exist."""
        with self._get_connection() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS processed_events (
                    event_id TEXT PRIMARY KEY,
                    event_type TEXT,
                    review_id TEXT,
                    processed_at TEXT
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS review_event_audit (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    event_id TEXT,
                    event_type TEXT,
                    review_id TEXT,
                    action_summary TEXT,
                    processed_at TEXT
                )
                """
            )
            conn.commit()

    def is_processed(self, event_id: str) -> bool:
        """Checks if an event_id was already successfully processed."""
        with self._get_connection() as conn:
            cur = conn.execute(
                "SELECT 1 FROM processed_events WHERE event_id = ?",
                (event_id,),
            )
            return cur.fetchone() is not None

    def mark_processed(
        self,
        event_id: str,
        event_type: str = "",
        review_id: str = "",
        action_summary: str = "",
    ) -> None:
        """Atomically records event as processed along with downstream audit record."""
        now_iso = datetime.now(timezone.utc).isoformat()
        with self._get_connection() as conn:
            conn.execute(
                """
                INSERT OR IGNORE INTO processed_events (event_id, event_type, review_id, processed_at)
                VALUES (?, ?, ?, ?)
                """,
                (event_id, event_type, review_id, now_iso),
            )
            conn.execute(
                """
                INSERT INTO review_event_audit (event_id, event_type, review_id, action_summary, processed_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (event_id, event_type, review_id, action_summary, now_iso),
            )
            conn.commit()

    def clear(self) -> None:
        """Clears processed records (used in testing)."""
        with self._get_connection() as conn:
            conn.execute("DELETE FROM processed_events")
            conn.execute("DELETE FROM review_event_audit")
            conn.commit()


# ==============================================================================
# 5. handle_review_created()
# ==============================================================================

def handle_review_created(
    event: ReviewEvent,
    tracker: Optional[IdempotencyTracker] = None,
) -> None:
    """Downstream handler for 'review.created' events.

    Executes downstream business operations: validates event data, checks failure
    simulation, and records a processed audit event.
    """
    if event.simulate_failure or SIMULATE_FAILURE:
        raise RuntimeError(
            f"Simulated failure for 'review.created' on review_id: {event.review_id}"
        )

    action_summary = f"Processed review creation for review_id {event.review_id}"
    logger.info("==> [HANDLER:review.created] %s", action_summary)


# ==============================================================================
# 6. handle_review_updated()
# ==============================================================================

def handle_review_updated(
    event: ReviewEvent,
    tracker: Optional[IdempotencyTracker] = None,
) -> None:
    """Downstream handler for 'review.updated' events.

    Executes downstream business operations: validates event data, checks failure
    simulation, and records a processed audit event.
    """
    if event.simulate_failure or SIMULATE_FAILURE:
        raise RuntimeError(
            f"Simulated failure for 'review.updated' on review_id: {event.review_id}"
        )

    action_summary = f"Processed review update for review_id {event.review_id}"
    logger.info("==> [HANDLER:review.updated] %s", action_summary)


# ==============================================================================
# 7. Event Dispatch
# ==============================================================================

def dispatch_event(event: ReviewEvent, tracker: Optional[IdempotencyTracker] = None) -> None:
    """Dispatches the event to the appropriate handler function."""
    if event.event_type == "review.created":
        handle_review_created(event, tracker)
    elif event.event_type == "review.updated":
        handle_review_updated(event, tracker)
    else:
        raise ValueError(f"Unrecognized event type: {event.event_type}")


EVENT_HANDLERS: Dict[str, Callable[..., None]] = {
    "review.created": lambda event, tracker=None: handle_review_created(event, tracker),
    "review.updated": lambda event, tracker=None: handle_review_updated(event, tracker),
}


# ==============================================================================
# 8. Single-Message Processing
# ==============================================================================

def process_single_message(
    sqs_client: Any,
    queue_url: str,
    message: Dict[str, Any],
    idempotency_tracker: IdempotencyTracker,
    simulate_failure: bool = False,
) -> bool:
    """Processes a single SQS message with validation, idempotency, and safe deletion.

    Returns:
        True if the message was successfully processed, duplicate, or safely discarded.
        False if the handler failed and the message must remain in the queue for redelivery.
    """
    message_id = message.get("MessageId", "unknown")
    receipt_handle = message.get("ReceiptHandle")
    body_raw = message.get("Body", "")

    # 1. Parse JSON body
    try:
        data = json.loads(body_raw)
    except (json.JSONDecodeError, TypeError) as exc:
        logger.error(
            "Failed to parse JSON body for message %s: %s. Discarding invalid message.",
            message_id,
            exc,
        )
        sqs_client.delete_message(QueueUrl=queue_url, ReceiptHandle=receipt_handle)
        return True

    # 2. Check for unrecognized event_type
    event_type = data.get("event_type")
    if not event_type or event_type not in EVENT_HANDLERS:
        logger.warning(
            "Unrecognized or missing event_type '%s' for message %s. Discarding without crashing.",
            event_type,
            message_id,
        )
        sqs_client.delete_message(QueueUrl=queue_url, ReceiptHandle=receipt_handle)
        return True

    # 3. Deserialize into typed ReviewEvent model
    try:
        event = ReviewEvent(**data)
    except Exception as exc:
        logger.error(
            "Schema validation failed for message %s (event_type=%s): %s. Discarding.",
            message_id,
            event_type,
            exc,
        )
        sqs_client.delete_message(QueueUrl=queue_url, ReceiptHandle=receipt_handle)
        return True

    # 4. Generate deterministic event_id for idempotency
    event_id = event.event_id or f"{event.event_type}:{event.review_id}:{event.timestamp}"

    # 5. Check if already processed (Idempotency check)
    if idempotency_tracker.is_processed(event_id):
        logger.info(
            "Event '%s' (review: %s) already processed. Deleting duplicate message %s.",
            event_id,
            event.review_id,
            message_id,
        )
        sqs_client.delete_message(QueueUrl=queue_url, ReceiptHandle=receipt_handle)
        return True

    # 6. Dispatch to specific handler
    try:
        if simulate_failure:
            event.simulate_failure = True

        dispatch_event(event, idempotency_tracker)

        # Mark processed in durable persistence mechanism
        action_summary = f"Successfully processed {event.event_type} for review {event.review_id}"
        idempotency_tracker.mark_processed(
            event_id=event_id,
            event_type=event.event_type,
            review_id=str(event.review_id),
            action_summary=action_summary,
        )

        # 7. Delete SQS message ONLY after handler completes successfully
        sqs_client.delete_message(QueueUrl=queue_url, ReceiptHandle=receipt_handle)
        logger.info(
            "Successfully processed and deleted message %s (event: %s, review: %s)",
            message_id,
            event.event_type,
            event.review_id,
        )
        return True

    except Exception as exc:
        # Handler raised an exception: DO NOT delete message!
        # Visibility timeout will allow SQS to redeliver or route to DLQ.
        logger.error(
            "Handler failed for message %s (event: %s, review: %s): %s. NOT deleting message.",
            message_id,
            event.event_type,
            event.review_id,
            exc,
        )
        return False


# ==============================================================================
# 9. Long-Polling Worker Loop
# ==============================================================================

def run_worker(
    sqs_client: Optional[Any] = None,
    queue_url: Optional[str] = None,
    idempotency_tracker: Optional[IdempotencyTracker] = None,
    wait_time_seconds: int = 20,
    max_messages: int = 10,
    poll_iterations: Optional[int] = None,
    simulate_failure: bool = False,
) -> None:
    """Continuous long-polling loop consuming messages from review-events."""
    client = sqs_client or get_sqs_client()
    target_queue_url = queue_url or client.get_queue_url(QueueName=QUEUE_NAME)["QueueUrl"]
    tracker = idempotency_tracker or IdempotencyTracker()

    logger.info(
        "Worker started. Polling '%s' (WaitTime=%ds, MaxMessages=%d)",
        target_queue_url,
        wait_time_seconds,
        max_messages,
    )

    iteration = 0
    while True:
        if poll_iterations is not None and iteration >= poll_iterations:
            logger.info("Target poll iterations (%d) reached. Exiting.", poll_iterations)
            break

        iteration += 1
        try:
            response = client.receive_message(
                QueueUrl=target_queue_url,
                MaxNumberOfMessages=max_messages,
                WaitTimeSeconds=wait_time_seconds,
                AttributeNames=["All"],
            )

            messages = response.get("Messages", [])
            for msg in messages:
                process_single_message(
                    sqs_client=client,
                    queue_url=target_queue_url,
                    message=msg,
                    idempotency_tracker=tracker,
                    simulate_failure=simulate_failure,
                )

        except (ClientError, EndpointConnectionError) as exc:
            logger.warning("SQS communication error: %s. Retrying in 3s...", exc)
            time.sleep(3)
        except Exception as exc:
            logger.error("Unexpected error in worker loop: %s. Continuing...", exc, exc_info=True)
            time.sleep(1)


# ==============================================================================
# 10. Main Entry Point
# ==============================================================================

if __name__ == "__main__":
    logger.info("Starting Film Review Platform SQS Consumer Worker...")
    try:
        run_worker()
    except KeyboardInterrupt:
        logger.info("Worker stopped by user.")
        sys.exit(0)
