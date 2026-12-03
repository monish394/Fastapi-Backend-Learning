# Exercise: Publish Review Events Using SQS in FastAPI

Implement the producer side of Event-Driven Architecture in the existing Film Review Platform.

## Requirements

### 1. Publish events for review changes
- Publish an event whenever a review is successfully created.
- Publish an event whenever an existing review is successfully updated.
- Use `review.created` and `review.updated` as the respective event types.
- Use FastAPI `BackgroundTasks` so the HTTP response does not wait for the SQS publishing operation to complete.
- Do not change the existing review creation or update business logic unnecessarily.

### 2. Define a minimal typed event payload
Each event must contain only:
- `event_type`: The type of review event.
- `review_id`: The identifier of the affected review.
- `timestamp`: The UTC time when the event occurred.

Do not include the complete review record or unnecessary review fields in the message.

The consumer should be able to use `review_id` to retrieve the latest review state from PostgreSQL.

Use an appropriate typed schema for the event payload.

### 3. Centralize event publishing
- Implement a single centralized event-publishing interface/service.
- Keep all SQS-specific operations, message serialization, and SDK interactions inside this service.
- Review route handlers must call the publishing interface without directly accessing Boto3 or knowing the underlying queue implementation.
- Avoid duplicating publishing logic across route handlers.
- Use the existing project structure and conventions where possible.

### 4. Handle SQS failures safely
- The application must start even if the SQS queue is unavailable during startup.
- Log a clear warning when the queue connection or availability check fails.
- Individual event publishing failures must be caught and logged.
- A publishing failure must not crash the background task or affect the already-returned HTTP response.
- Do not allow SQS initialization failures to prevent FastAPI startup.

## Implementation constraints
- Use the existing FastAPI application, review routes, and project configuration.
- Use Boto3 and the existing Floci SQS environment.
- Use the dedicated `review-events` queue.
- Keep queue configuration and environment-specific values outside the route handlers.
- Follow the existing dependency injection and service patterns where appropriate.
- Do not introduce unnecessary abstractions or additional dependencies.

## Out of scope
- Do not implement SQS consumers.
- Do not implement search indexing, notifications, or audit-log processing.
- Do not introduce additional event types or unrelated features.
- Do not redesign the existing review module or database schema.
- Do not add retries, monitoring systems, or complex messaging infrastructure beyond the exercise requirements.

## Verification
Verify that:
1. Creating a review schedules a `review.created` event.
2. Updating a review schedules a `review.updated` event.
3. Both messages contain only `event_type`, `review_id`, and `timestamp`.
4. The HTTP response does not wait for publishing to complete.
5. The route handlers do not directly contain SQS or Boto3 publishing logic.
6. The application starts when SQS is unavailable and logs a warning.
7. Individual publishing failures are logged without crashing the request or application.

Implement only what is necessary to satisfy these requirements. Preserve existing functionality and avoid unrelated code changes.