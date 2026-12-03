Testing with pytest --- Async + Integration
Exercise Overview
Project: Film Review Platform
Goal: Test the full request lifecycle using pytest, async HTTP
requests, and an isolated PostgreSQL test database.
Use the existing PostgreSQL Docker container, but create a separate
database named film_review_test. Do not run tests against the
development database.
What to Build
1. Isolated PostgreSQL Test Database
- Create a dedicated film_review_test database inside the existing
  PostgreSQL container.
- Configure the test environment with a TEST_DATABASE_URL that
  points only to this database.
- Create the test schema using the project's Alembic migrations.
- Ensure each test starts with predictable data and that cleanup or
  rollback affects only the test database.
2. Override the Database Dependency
- Override FastAPI's database-session dependency during tests.
- Make routes, services, and DAOs use the test database session
  instead of the development session.
- Clear dependency overrides after testing so they do not affect other
  tests or normal application runs.
3. Create an Async HTTP Client Fixture
- Create a reusable httpx.AsyncClient fixture for sending requests
  to the FastAPI app.
- Configure the app's database dependency override before the client
  is used.
- Send requests through the client so the tests exercise routing,
  authentication, services, DAOs, and database operations together.
4. Test Registration and Login
- Register a user through the API.
- Log in with that user's credentials.
- Check the response status and expected token structure.
- Use the returned token to make an authenticated request and confirm
  that access is accepted.
5. Test Film CRUD
- Create a film as an Admin.
- Fetch the film by ID and verify its data.
- Update one field and verify the updated value persists.
- Attempt to delete the film as a Viewer and check the expected
  rejection status.
- Delete the film as an Admin.
- Confirm the deleted film is absent from the list response.
6. Test Role Enforcement
Test at least two additional endpoint pairs with both permitted and
forbidden access.
For each case, verify the expected HTTP status and relevant response
body. Use the roles and endpoints already defined in the application.
Key Concepts
- pytest: Runs tests and checks expected results.
- pytest-asyncio: Allows pytest to execute asynchronous test
  functions.
- Async fixtures: Set up and clean up reusable resources such as
  database sessions and HTTP clients.
- HTTPX AsyncClient: Sends asynchronous HTTP requests to the
  FastAPI app during tests.
- Dependency override: Makes FastAPI provide the test database
  session instead of the normal session.
- Integration test: Checks that multiple parts of the application
  work together through an API request.
- Test isolation: Keeps test data separate from development data
  and makes test results predictable.
Completion Checklist
- [x] A separate film_review_test PostgreSQL database exists.
- [x] Tests use TEST_DATABASE_URL, not the development database URL.
- [x] The test schema is created using Alembic migrations.
- [x] FastAPI's database dependency is overridden for tests.
- [x] An async HTTP client fixture is available.
- [x] Registration, login, token use, and authenticated access are
  tested.
- [x] Film creation, retrieval, update, role-restricted deletion, and
  final absence are tested.
- [x] At least two additional endpoint pairs have permitted and
  forbidden role tests.
- [x] Test cleanup leaves the development database unchanged.



Make sure your test cleanup or rollback logic cannot accidentally delete data from your development database.