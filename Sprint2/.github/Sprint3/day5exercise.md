# Testing with pytest — Foundations

## 1. What I Learned Today

Today I learned the fundamentals of testing in Python using **pytest**. I understood the difference between unit testing and integration testing and how unit tests verify individual business rules without requiring a database, HTTP client, or running application. I learned how to use fixtures to provide reusable test data and resources, and how `conftest.py` makes shared fixtures available across multiple test files. I also explored fixture scopes (`function`, `module`, and `session`), which control how often fixtures are created and when they are cleaned up.

## 2. Key Concepts

- **Unit Testing:** Tests individual functions or business rules independently using plain Python objects and sample data.
- **Assertions:** Use `assert` to check whether the actual result matches the expected result.
- **Fixtures:** Reusable setup functions that provide the data or resources required by tests.
- **`conftest.py`:** A shared test configuration file where reusable fixtures can be defined without importing them manually into each test file.
- **Fixture Scopes:** `function` creates a fixture for each test, `module` reuses it within a test file, and `session` reuses it across the entire pytest run.
- **Parametrization:** Runs the same test logic against multiple input and expected-output combinations.
- **Exception Testing:** Verifies that a specific custom exception is raised and checks relevant details, such as the resource ID it carries.
- **Test Markers:** Categorize tests so unit tests can run separately from future integration tests that require external services.

## 3. Application to the Film Review Platform

Today's exercise focuses on testing the existing business logic in `FilmService` and `ReviewService`. The tests cover rules such as preventing duplicate reviews and rejecting review updates by users who are not the original authors. Shared fixtures provide film, user, and review objects for these tests.

Filtering or calculation functions are tested with multiple input/output combinations using parametrization. Custom exceptions are checked for both their type and relevant resource identifiers. All tests written today must run without a database, Redis, HTTP client, or other running infrastructure.

## 4. Testing Workflow

The tests are maintained separately from the application code in the `tests/` directory. The shared fixtures are defined in `conftest.py`, while individual test files cover the relevant business rules. Pytest discovers and runs the tests, reports assertion failures, and helps verify that the existing business logic behaves as expected.

## 5. Running Tests

Run the test suite using:

`uv run pytest`

Tests can also be selected using markers, allowing unit tests to run independently from integration tests as the project grows.

## 6. Key Takeaway

Pytest provides a repeatable way to verify business rules and catch regressions. Fixtures reduce repeated setup, parametrization covers multiple scenarios, and exception assertions verify failure cases. Keeping unit tests independent of external infrastructure makes them fast and reliable.