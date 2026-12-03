## Exercise: Build a Worker That Processes Review Events

Implement a standalone SQS consumer worker for the existing Film Review Platform.

### Requirements

1. **Standalone worker**
   - Create a `worker.py` process that runs independently of FastAPI.
   - Do not embed the worker inside the FastAPI application.
   - Do not import API routes, handlers, or services into the worker.
   - Use the existing SQS configuration and Boto3 setup conventions where appropriate.

2. **Message consumption and dispatch**
   - Implement a continuous long-polling loop to receive messages from the existing `review-events` SQS queue.
   - Deserialize each message's JSON body into an appropriate typed event structure.
   - Dispatch messages to the correct handler based on `event_type`, supporting the existing `review.created` and `review.updated` events.
   - Log and discard messages with unrecognized event types without crashing the worker.

3. **Idempotent handlers**
   - Ensure processing the same event multiple times produces the same final business outcome as processing it once.
   - Use the event ID and an appropriate persistence mechanism to prevent duplicate business effects.
   - Do not assume SQS delivers messages exactly once.

4. **Message deletion and failure handling**
   - Delete an SQS message only after its handler completes successfully.
   - If a handler raises an exception, do not delete the message.
   - Allow SQS visibility timeout and redelivery to handle unsuccessful processing.
   - Ensure unexpected processing failures are logged without terminating the worker loop.

5. **Dead-letter queue verification**
   - Use the existing `review-events-dlq` queue.
   - Verify that the `review-events` queue has the correct redrive policy pointing to this DLQ, with `maxReceiveCount` set to `3`.
   - Temporarily simulate a processing failure by deliberately raising an exception inside a handler.
   - Confirm that the repeatedly failing message eventually moves to `review-events-dlq`.

### Constraints

- Implement only what is required for this exercise.
- Do not modify existing producer behavior or API endpoints.
- Do not introduce unrelated features, additional services, or unnecessary abstractions.
- Keep the implementation minimal and consistent with the existing project structure.
- Do not delete or acknowledge failed messages.