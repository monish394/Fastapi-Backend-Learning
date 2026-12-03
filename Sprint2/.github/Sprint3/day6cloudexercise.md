# Exercise: Add File Storage to the Film Review Platform Using S3

Implement the Day 6 file-storage exercise in the existing Film Review project using FastAPI, Python, boto3, and the existing Floci S3 environment.

Follow the requirements below strictly. Reuse the existing project structure, configuration, conventions, and exception-handling patterns. Do not introduce unnecessary abstractions, dependencies, features, or unrelated refactoring.

## 1. Centralized Storage Service

- Create a single `StorageService` responsible for all S3 operations.
- Keep all boto3 imports and S3 client interactions inside the storage service module.
- No API route, business logic module, or other application module may import boto3 or interact directly with the S3 client.
- Configure the S3 client to connect to the existing Floci endpoint using the project's existing configuration conventions.
- Use the existing `film-review-storage` bucket.

## 2. File Upload

- Expose a FastAPI endpoint that accepts file uploads using multipart form data.
- Store uploaded file contents in S3.
- Generate a unique, stable file identifier for each uploaded file.
- Maintain a consistent mapping between the file identifier and its S3 object key.
- Preserve the original filename and content type where appropriate.
- Return the file identifier after a successful upload.

## 3. File Retrieval

- Expose an endpoint that retrieves a stored file using its identifier.
- Retrieve the object through `StorageService`.
- Stream the file contents back to the client.
- Preserve the appropriate content type and filename in the response.
- Return a meaningful HTTP 404 response when the requested file does not exist.

## 4. File Listing

- Support listing stored files under a specified S3 key prefix.
- Use `list_objects_v2` and handle pagination when necessary.
- Expose this functionality through the storage service interface and a FastAPI endpoint.
- Do not access the S3 client directly from the route.

## 5. File Deletion

- Support deleting a stored file using its stable file identifier.
- Expose this functionality through `StorageService` and a FastAPI endpoint.
- Ensure the identifier is correctly resolved to its corresponding S3 object key.

## 6. Async Compatibility

- boto3 operations are synchronous.
- Ensure S3 operations can safely be invoked from asynchronous FastAPI route handlers.
- Manage the synchronous-to-asynchronous boundary internally within `StorageService`, using `asyncio.to_thread` where appropriate.
- Route handlers must not need to implement their own thread-management logic.

## 7. Error Handling

- Handle boto3 `ClientError` exceptions inside the storage service.
- Recognize relevant S3 errors, including `NoSuchKey` and `NoSuchBucket`.
- Map storage failures to appropriate application-level domain exceptions.
- Integrate with the project's existing centralized FastAPI exception handlers.
- Return meaningful HTTP responses instead of exposing raw AWS errors or causing unexpected server crashes.

## 8. Frontend Integration

- Add a minimal file-upload interface to the existing Film Review frontend.
- Allow users to select a file and submit it to the backend upload endpoint.
- Display the returned file identifier.
- Display the stored files using the backend listing endpoint.
- Allow users to retrieve/download and delete files through the corresponding backend endpoints.
- Use the existing frontend API integration patterns and styling conventions.
- Do not introduce direct frontend access to S3 or expose AWS credentials.

## Constraints

- Inspect the existing project before making changes.
- Reuse existing configuration, API clients, domain exceptions, and architectural patterns wherever applicable.
- Do not duplicate S3 client configuration or create multiple storage services.
- Do not add presigned URLs, bulk deletion, authentication changes, database metadata persistence, or unrelated features.
- Do not modify unrelated files or functionality.
- Do not add dependencies unless they are genuinely required.
- Ensure existing functionality remains intact.

## Verification

After implementation:

1. Verify that the backend can connect to Floci S3.
2. Verify file upload and confirm the object exists in S3.
3. Verify file retrieval and streaming.
4. Verify listing by prefix, including pagination handling.
5. Verify file deletion.
6. Verify that nonexistent file identifiers return HTTP 404.
7. Verify that S3 operations are encapsulated inside `StorageService`.
8. Verify that asynchronous route handlers do not execute synchronous boto3 calls directly.
9. Verify frontend upload, listing, retrieval, and deletion.
10. Run the relevant existing tests and build checks.

Implement only what is necessary to satisfy these requirements. Report the files changed and the verification results, including any failures or unverified requirements.