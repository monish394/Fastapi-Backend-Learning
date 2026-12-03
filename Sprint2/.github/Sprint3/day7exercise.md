Day 7 — Testing with pytest: Mocking, Patching & Coverage
Exercise: Film Review Platform — Mocking, Patching & Coverage
Some components—Redis, the background aggregation task, and the structured logger—cannot be included in every test run without significant infrastructure overhead. These are verified through mocking, their interactions asserted precisely, and coverage measured to surface any remaining gaps.
Requirements
1. Redis caching tests
Use a mock Redis client.
- Cache miss: Assert that the database is queried and the result is written to the cache.
- Cache hit: Assert that the cached result is returned and the database is not queried.
2. Logout endpoint test
Test the logout endpoint with a mock Redis client.
- Assert that the correct Redis key is deleted.
- Assert that the exact key passed to the delete operation is correct.
- Assert that the delete operation is called the expected number of times.
3. Centralized exception-handler tests
Trigger a domain exception from within a route.

Assert that the HTTP response contains:
- The correct HTTP status code.
- The expected type field value.
- A non-empty message.
4. Background aggregation task test
Call the background aggregation task function directly from the test.

Then query the test database and confirm that the film's:
- review_count
- average_rating
were updated to the values calculated from the reviews in the test database.
5. Coverage and missing branches
Generate a test coverage report.
- Identify at least three untested code paths or branches anywhere in the codebase.
- Write targeted tests for those gaps.
- Run coverage again and confirm that each identified gap is fully covered.
Test-environment notes
- Reuse the existing PostgreSQL test database/container from Day 6 for tests that need real database behavior.
- Mock Redis in tests that verify caching and logout interactions; these tests do not need a running Redis server for the mocked calls.
- Use the existing async_client fixture to call FastAPI routes directly through the ASGI app; a separate FastAPI server process is not required for these tests.
- For the aggregation task, use the real test database so the test can verify the persisted values.
- Mock the structured logger when a test needs to verify logging behavior or avoid depending on external logging infrastructure.
- The Day 6 reset_redis_pool fixture creates and closes a Redis client/pool; it does not mock Redis. Use a mock in the relevant Day 7 tests.
Suggested execution order
1. Write cache-miss and cache-hit tests.
2. Write the logout Redis-key deletion test.
3. Test the centralized exception handler.
4. Test the background aggregation task against the test database.
5. Run coverage, identify at least three uncovered branches, and add targeted tests.
Coverage command
If pytest-cov is installed in the project, generate a terminal report with missing line numbers:
uv run pytest --cov=app --cov-report=term-missing
Review the missing lines, write targeted tests, and rerun the co