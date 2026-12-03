"""
Tests for Standalone SQS Consumer Worker (Day 8 Cloud Exercise).

Verifies requirements:
1. Standalone worker: Does NOT import API routes, handlers, services, or FastAPI.
2. Message consumption and dispatch: Deserializes into typed ReviewEvent, dispatches
   to review.created and review.updated handlers; discards unrecognized event types without crashing.
3. Idempotent handlers: Duplicate deliveries produce the same outcome and prevent repeated side effects.
4. Message deletion and failure handling: Deletes SQS message ONLY after handler completes successfully;
   if handler raises exception, message is NOT deleted.
5. Dead-letter queue: Uses existing review-events and review-events-dlq queues;
   simulated failures verify message is not deleted and redelivery/DLQ routing is respected.
"""

import ast
import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from botocore.exceptions import ClientError

from worker import (
    DLQ_NAME,
    EVENT_HANDLERS,
    QUEUE_NAME,
    IdempotencyTracker,
    ReviewEvent,
    dispatch_event,
    handle_review_created,
    handle_review_updated,
    process_single_message,
    run_worker,
)


@pytest.fixture
def sqlite_tracker(tmp_path):
    """Provides an isolated SQLite IdempotencyTracker for tests."""
    db_file = str(tmp_path / "test_idempotency.db")
    tracker = IdempotencyTracker(db_path=db_file)
    return tracker


# ==============================================================================
# 1. Architectural Constraint Tests (Requirement 1)
# ==============================================================================

def test_worker_does_not_import_api_routes_or_services():
    """Ensure worker.py does not import from app.routes, app.handlers, app.services, or fastapi."""
    worker_path = Path(__file__).resolve().parent.parent / "worker.py"
    assert worker_path.exists(), f"worker.py not found at {worker_path}"

    with open(worker_path, "r", encoding="utf-8") as f:
        tree = ast.parse(f.read(), filename="worker.py")

    forbidden_modules = [
        "app.routes",
        "app.handlers",
        "app.services",
        "fastapi",
    ]

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                for forbidden in forbidden_modules:
                    assert not alias.name.startswith(forbidden), (
                        f"Forbidden import found in worker.py: import {alias.name}"
                    )
        elif isinstance(node, ast.ImportFrom):
            mod = node.module or ""
            for forbidden in forbidden_modules:
                assert not mod.startswith(forbidden), (
                    f"Forbidden import found in worker.py: from {mod} import ..."
                )


# ==============================================================================
# 2. Typed Event Structure Tests (Requirement 2)
# ==============================================================================

def test_review_event_model_valid():
    """Verify ReviewEvent successfully deserializes valid event payloads."""
    test_id = uuid.uuid4()
    now_utc = datetime.now(timezone.utc)

    event = ReviewEvent(
        event_type="review.created",
        review_id=test_id,
        timestamp=now_utc,
    )
    assert event.event_type == "review.created"
    assert event.review_id == test_id
    assert event.timestamp == now_utc
    assert event.simulate_failure is False


def test_review_event_model_extra_fields_ignored():
    """Verify ReviewEvent ignores unknown extra fields gracefully."""
    test_id = uuid.uuid4()
    event = ReviewEvent(
        event_type="review.updated",
        review_id=test_id,
        unexpected_extra_field="ignored_value",
    )
    assert event.event_type == "review.updated"
    assert event.review_id == test_id


# ==============================================================================
# 3. Message Dispatch and Unrecognized Event Handling (Requirement 2)
# ==============================================================================

def test_process_single_message_review_created_success(sqlite_tracker):
    """Verify review.created messages are dispatched, audited, and deleted on success."""
    sqs_mock = MagicMock()
    test_id = str(uuid.uuid4())
    msg_body = json.dumps({
        "event_type": "review.created",
        "review_id": test_id,
        "timestamp": "2026-11-17T12:00:00Z",
    })
    msg = {
        "MessageId": "msg-001",
        "ReceiptHandle": "rh-001",
        "Body": msg_body,
    }

    result = process_single_message(
        sqs_client=sqs_mock,
        queue_url="https://sqs.mock/queue",
        message=msg,
        idempotency_tracker=sqlite_tracker,
    )

    assert result is True
    # Verified SQS message deleted after handler completes
    sqs_mock.delete_message.assert_called_once_with(
        QueueUrl="https://sqs.mock/queue",
        ReceiptHandle="rh-001",
    )
    # Verified recorded in SQLite persistence
    event_id = f"review.created:{test_id}:2026-11-17 12:00:00+00:00"
    assert sqlite_tracker.is_processed(event_id)


def test_process_single_message_review_updated_success(sqlite_tracker):
    """Verify review.updated messages are dispatched, audited, and deleted on success."""
    sqs_mock = MagicMock()
    test_id = str(uuid.uuid4())
    msg_body = json.dumps({
        "event_type": "review.updated",
        "review_id": test_id,
        "timestamp": "2026-11-17T12:00:00Z",
    })
    msg = {
        "MessageId": "msg-002",
        "ReceiptHandle": "rh-002",
        "Body": msg_body,
    }

    result = process_single_message(
        sqs_client=sqs_mock,
        queue_url="https://sqs.mock/queue",
        message=msg,
        idempotency_tracker=sqlite_tracker,
    )

    assert result is True
    sqs_mock.delete_message.assert_called_once_with(
        QueueUrl="https://sqs.mock/queue",
        ReceiptHandle="rh-002",
    )


def test_process_unrecognized_event_type_discarded_without_crashing(sqlite_tracker):
    """Verify unrecognized event types are safely logged and discarded without crashing."""
    sqs_mock = MagicMock()
    msg_body = json.dumps({
        "event_type": "review.unknown_action",
        "review_id": str(uuid.uuid4()),
    })
    msg = {
        "MessageId": "msg-unrecognized",
        "ReceiptHandle": "rh-unrecognized",
        "Body": msg_body,
    }

    result = process_single_message(
        sqs_client=sqs_mock,
        queue_url="https://sqs.mock/queue",
        message=msg,
        idempotency_tracker=sqlite_tracker,
    )

    # Discarded safely, SQS message removed
    assert result is True
    sqs_mock.delete_message.assert_called_once_with(
        QueueUrl="https://sqs.mock/queue",
        ReceiptHandle="rh-unrecognized",
    )


def test_process_malformed_json_discarded_without_crashing(sqlite_tracker):
    """Verify malformed JSON messages are discarded without crashing the worker."""
    sqs_mock = MagicMock()
    msg = {
        "MessageId": "msg-malformed",
        "ReceiptHandle": "rh-malformed",
        "Body": "INVALID_JSON_NOT_A_DICT",
    }

    result = process_single_message(
        sqs_client=sqs_mock,
        queue_url="https://sqs.mock/queue",
        message=msg,
        idempotency_tracker=sqlite_tracker,
    )

    assert result is True
    sqs_mock.delete_message.assert_called_once_with(
        QueueUrl="https://sqs.mock/queue",
        ReceiptHandle="rh-malformed",
    )


# ==============================================================================
# 4. Idempotency Tests (Requirement 3)
# ==============================================================================

def test_idempotent_duplicate_message_handling(sqlite_tracker):
    """Verify processing duplicate events produces identical outcome and deletes duplicate message."""
    sqs_mock = MagicMock()
    test_id = str(uuid.uuid4())
    msg_body = json.dumps({
        "event_type": "review.created",
        "review_id": test_id,
        "event_id": f"event-{test_id}",
    })
    msg = {
        "MessageId": "msg-dup",
        "ReceiptHandle": "rh-dup",
        "Body": msg_body,
    }

    with patch("worker.handle_review_created") as mock_created:
        # First delivery
        first_result = process_single_message(
            sqs_client=sqs_mock,
            queue_url="https://sqs.mock/queue",
            message=msg,
            idempotency_tracker=sqlite_tracker,
        )
        assert first_result is True
        assert mock_created.call_count == 1
        assert sqs_mock.delete_message.call_count == 1

        # Second delivery (duplicate delivery)
        second_result = process_single_message(
            sqs_client=sqs_mock,
            queue_url="https://sqs.mock/queue",
            message=msg,
            idempotency_tracker=sqlite_tracker,
        )
        assert second_result is True
        # Handler MUST NOT be called again
        assert mock_created.call_count == 1
        # Duplicate SQS message safely deleted
        assert sqs_mock.delete_message.call_count == 2


def test_idempotency_tracker_persists_across_instances(tmp_path):
    """Verify SQLite tracker retains processed event IDs across new instances (worker restart simulation)."""
    db_file = str(tmp_path / "restart_test.db")
    tracker1 = IdempotencyTracker(db_path=db_file)
    tracker1.mark_processed("event-123", "review.created", "rev-123")
    assert tracker1.is_processed("event-123")

    # Simulate worker restart with new tracker instance pointing to same db
    tracker2 = IdempotencyTracker(db_path=db_file)
    assert tracker2.is_processed("event-123")
    assert not tracker2.is_processed("event-999")


# ==============================================================================
# 5. Message Deletion and Failure Handling (Requirement 4)
# ==============================================================================

def test_handler_failure_does_not_delete_message(sqlite_tracker):
    """Verify when a handler raises an exception, the SQS message is NOT deleted."""
    sqs_mock = MagicMock()
    test_id = str(uuid.uuid4())
    msg_body = json.dumps({
        "event_type": "review.created",
        "review_id": test_id,
    })
    msg = {
        "MessageId": "msg-fail",
        "ReceiptHandle": "rh-fail",
        "Body": msg_body,
    }

    with patch("worker.handle_review_created", side_effect=RuntimeError("Database failure")):
        result = process_single_message(
            sqs_client=sqs_mock,
            queue_url="https://sqs.mock/queue",
            message=msg,
            idempotency_tracker=sqlite_tracker,
        )

        assert result is False
        # SQS message MUST NOT be deleted so visibility timeout redelivers it
        sqs_mock.delete_message.assert_not_called()
        # Event MUST NOT be marked processed
        event_key = f"review.created:{test_id}:None"
        assert not sqlite_tracker.is_processed(event_key)


def test_worker_loop_handles_unexpected_exception_and_continues(sqlite_tracker):
    """Verify worker polling loop catches unexpected errors without terminating early."""
    sqs_mock = MagicMock()
    # Simulate an error on first receive, then a clean empty response on second
    sqs_mock.get_queue_url.return_value = {"QueueUrl": "https://sqs.mock/review-events"}
    sqs_mock.receive_message.side_effect = [
        ClientError({"Error": {"Code": "InternalError", "Message": "Boom"}}, "ReceiveMessage"),
        {"Messages": []},
    ]

    with patch("time.sleep") as mock_sleep:
        # Run exactly 2 iterations
        run_worker(
            sqs_client=sqs_mock,
            queue_url="https://sqs.mock/review-events",
            idempotency_tracker=sqlite_tracker,
            poll_iterations=2,
            wait_time_seconds=0,
        )

        assert sqs_mock.receive_message.call_count == 2
        mock_sleep.assert_called()


# ==============================================================================
# 6. Dead-Letter Queue & Simulated Failure (Requirement 5)
# ==============================================================================

def test_simulated_failure_flag_raises_in_handler():
    """Verify simulate_failure triggers an exception in both handlers."""
    test_id = uuid.uuid4()
    failing_event = ReviewEvent(
        event_type="review.created",
        review_id=test_id,
        simulate_failure=True,
    )

    with pytest.raises(RuntimeError, match="Simulated failure for 'review.created'"):
        handle_review_created(failing_event)

    failing_update = ReviewEvent(
        event_type="review.updated",
        review_id=test_id,
        simulate_failure=True,
    )

    with pytest.raises(RuntimeError, match="Simulated failure for 'review.updated'"):
        handle_review_updated(failing_update)
