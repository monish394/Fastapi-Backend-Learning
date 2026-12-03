from datetime import datetime, timezone
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


ReviewEventType = Literal["review.created", "review.updated"]


class ReviewEventPayload(BaseModel):
    """Minimal typed event payload for review state changes sent to SQS.

    Fulfills Event-Driven Architecture requirements:
    Contains strictly only event_type, review_id, and timestamp.
    Consumers use review_id to retrieve full review details from PostgreSQL.
    """

    model_config = ConfigDict(extra="forbid")

    event_type: ReviewEventType = Field(
        ...,
        description="The type of review event ('review.created' or 'review.updated')",
    )
    review_id: UUID = Field(
        ...,
        description="The unique identifier of the affected review",
    )
    timestamp: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="The UTC time when the event occurred",
    )

