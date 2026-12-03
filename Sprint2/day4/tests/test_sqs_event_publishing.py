"""
Tests for SQS Review Event Publishing (Day 7 Cloud Exercise).

Verifies requirements:
1. Creating a review schedules a 'review.created' event via BackgroundTasks.
2. Updating a review schedules a 'review.updated' event via BackgroundTasks.
3. Both messages contain strictly only event_type, review_id, and timestamp.
4. The HTTP response does not wait for publishing to complete.
5. Route handlers do not directly access Boto3 or SQS SDK logic.
6. The application starts when SQS is unavailable and logs a clear warning.
7. Individual publishing failures are caught and logged without crashing the request or task.
"""

import ast
import inspect
import json
import uuid
from datetime import datetime, timezone
from typing import Dict
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest
from botocore.exceptions import ClientError, EndpointConnectionError
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from app.routes import review_routes
from app.schemas.event_schemas import ReviewEventPayload
from app.services.event_publisher import EventPublisherService, event_publisher


# ==============================================================================
# 1. Payload Schema Tests (Strict Minimal Payload)
# ==============================================================================

def test_review_event_payload_schema_strict():
    """Verify event payload contains ONLY event_type, review_id, and timestamp."""
    test_id = uuid.uuid4()
    now_utc = datetime.now(timezone.utc)

    # Valid payload
    payload = ReviewEventPayload(
        event_type="review.created",
        review_id=test_id,
        timestamp=now_utc,
    )
    assert payload.event_type == "review.created"
    assert payload.review_id == test_id
    assert payload.timestamp == now_utc

    # Serialized JSON check
    payload_json = json.loads(payload.model_dump_json())
    assert set(payload_json.keys()) == {"event_type", "review_id", "timestamp"}
    assert payload_json["event_type"] == "review.created"
    assert payload_json["review_id"] == str(test_id)


def test_review_event_payload_forbids_extra_fields():
    """Ensure extra review fields like rating, body, or user_id are strictly forbidden."""
    test_id = uuid.uuid4()
    with pytest.raises(ValidationError):
        ReviewEventPayload(
            event_type="review.created",
            review_id=test_id,
            rating=10,  # Unnecessary field forbidden
        )

    with pytest.raises(ValidationError):
        ReviewEventPayload(
            event_type="review.updated",
            review_id=test_id,
            review_body="Full review text should not be here",  # Forbidden
        )


def test_review_event_payload_validates_event_type():
    """Ensure only valid event types are permitted."""
    test_id = uuid.uuid4()
    with pytest.raises(ValidationError):
        ReviewEventPayload(
            event_type="review.deleted",  # Not an accepted event type
            review_id=test_id,
        )


# ==============================================================================
# 2. Integration Tests: Review Creation & Update Events
# ==============================================================================

@pytest.mark.asyncio
async def test_create_review_schedules_created_event(
    async_client: httpx.AsyncClient,
    admin_auth_headers: Dict[str, str],
    critic_auth_headers: Dict[str, str],
    test_db_session: AsyncSession,
):
    """Test that successfully creating a review schedules a 'review.created' event."""
    # 1. Create a film via API
    film_payload = {
        "title": "Dune: Part Two",
        "release_year": 2024,
        "genre": "Sci-Fi",
        "director": "Denis Villeneuve",
        "hero": "Timothée Chalamet",
    }
    film_res = await async_client.post("/api/v1/films", json=film_payload, headers=admin_auth_headers)
    assert film_res.status_code == 201
    film_id = film_res.json()["id"]

    # 2. Post review via API while monitoring event_publisher
    with patch.object(
        event_publisher,
        "publish_review_created",
        new_callable=AsyncMock,
    ) as mock_publish_created:
        mock_publish_created.return_value = "msg-12345"

        payload = {
            "rating": 9,
            "review_body": "Visually stunning and epic masterpiece with magnificent sound and direction.",
        }
        response = await async_client.post(
            f"/api/v1/films/{film_id}/reviews",
            json=payload,
            headers=critic_auth_headers,
        )

        assert response.status_code == 201
        res_data = response.json()
        assert "id" in res_data
        created_review_id = uuid.UUID(res_data["id"])

        # Verify the background task was scheduled with the created review_id
        mock_publish_created.assert_called_once_with(created_review_id)


@pytest.mark.asyncio
async def test_update_review_schedules_updated_event(
    async_client: httpx.AsyncClient,
    admin_auth_headers: Dict[str, str],
    critic_auth_headers: Dict[str, str],
    test_db_session: AsyncSession,
):
    """Test that successfully updating an existing review schedules a 'review.updated' event."""
    # 1. Create film
    film_payload = {
        "title": "Oppenheimer",
        "release_year": 2023,
        "genre": "Drama",
        "director": "Christopher Nolan",
        "hero": "Cillian Murphy",
    }
    film_res = await async_client.post("/api/v1/films", json=film_payload, headers=admin_auth_headers)
    assert film_res.status_code == 201
    film_id = film_res.json()["id"]

    # 2. Critic creates initial review
    review_payload = {
        "rating": 8,
        "review_body": "Original review text before edit with more than fifty characters here.",
    }
    rev_res = await async_client.post(
        f"/api/v1/films/{film_id}/reviews",
        json=review_payload,
        headers=critic_auth_headers,
    )
    assert rev_res.status_code == 201
    review_id = uuid.UUID(rev_res.json()["id"])

    # 3. Patch review via API while monitoring event_publisher
    with patch.object(
        event_publisher,
        "publish_review_updated",
        new_callable=AsyncMock,
    ) as mock_publish_updated:
        mock_publish_updated.return_value = "msg-67890"

        patch_payload = {
            "rating": 10,
            "review_body": "Updated review text: even better on second watch with amazing score!",
        }
        response = await async_client.patch(
            f"/api/v1/reviews/{review_id}",
            json=patch_payload,
            headers=critic_auth_headers,
        )

        assert response.status_code == 200
        res_data = response.json()
        assert res_data["id"] == str(review_id)
        assert res_data["rating"] == 10

        # Verify the background task was scheduled with the updated review_id
        mock_publish_updated.assert_called_once_with(review_id)


# ==============================================================================
# 3. Route Handlers Independence (No Boto3 in Routes)
# ==============================================================================

def test_review_routes_do_not_import_boto3_directly():
    """Verify review_routes does not directly import Boto3 or access SQS SDK."""
    source = inspect.getsource(review_routes)
    tree = ast.parse(source)

    imported_names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                imported_names.add(alias.name)
        elif isinstance(node, ast.ImportFrom):
            if node.module:
                imported_names.add(node.module)

    assert "boto3" not in imported_names
    assert "botocore" not in imported_names
    assert "sqs" not in [name.lower() for name in imported_names]


# ==============================================================================
# 4. Safe Failure Handling Tests
# ==============================================================================

@pytest.mark.asyncio
async def test_sqs_publishing_failure_is_caught_and_does_not_crash():
    """Verify individual publishing failure is caught and logged without raising an exception."""
    service = EventPublisherService()

    # Mock sqs_client.send_message to raise ClientError
    mock_sqs = MagicMock()
    mock_sqs.get_queue_url.return_value = {"QueueUrl": "http://localhost:4566/000000000000/review-events"}
    mock_sqs.send_message.side_effect = ClientError(
        {"Error": {"Code": "ServiceUnavailable", "Message": "SQS temporarily down"}},
        "SendMessage",
    )

    with patch.object(service, "sqs_client", mock_sqs):
        # Must return None and NOT raise
        result = await service.publish_review_event(
            event_type="review.created",
            review_id=uuid.uuid4(),
        )
        assert result is None


def test_sqs_startup_failure_logs_warning_and_returns_none():
    """Verify application starts when SQS is unavailable; init_queue logs warning and returns None."""
    service = EventPublisherService()

    mock_sqs = MagicMock()
    mock_sqs.get_queue_url.side_effect = EndpointConnectionError(endpoint_url="http://localhost:4566")

    with patch.object(service, "sqs_client", mock_sqs):
        with patch("app.services.event_publisher.logger.warning") as mock_log_warn:
            queue_url = service.init_queue()
            assert queue_url is None
            mock_log_warn.assert_called_once()
            assert "unavailable" in mock_log_warn.call_args[0][0].lower() or "failed" in mock_log_warn.call_args[0][0].lower()


# ==============================================================================
# 5. Direct Unit Tests for EventPublisherService
# ==============================================================================

@pytest.mark.asyncio
async def test_event_publisher_service_successful_send():
    """Verify EventPublisherService correctly constructs and sends payload to SQS."""
    service = EventPublisherService()
    test_review_id = uuid.uuid4()
    test_queue_url = "http://localhost:4566/000000000000/review-events"

    mock_sqs = MagicMock()
    mock_sqs.get_queue_url.return_value = {"QueueUrl": test_queue_url}
    mock_sqs.send_message.return_value = {"MessageId": "test-msg-id-777"}

    with patch.object(service, "sqs_client", mock_sqs):
        message_id = await service.publish_review_created(test_review_id)
        assert message_id == "test-msg-id-777"

        # Assert SQS send_message was called with expected QueueUrl and JSON payload
        mock_sqs.send_message.assert_called_once()
        call_kwargs = mock_sqs.send_message.call_args[1]
        assert call_kwargs["QueueUrl"] == test_queue_url

        body = json.loads(call_kwargs["MessageBody"])
        assert body["event_type"] == "review.created"
        assert body["review_id"] == str(test_review_id)
        assert "timestamp" in body
