"""
Pytest Shared Configuration and Fixtures.

Provides reusable test fixtures with varied scopes (session, module, function)
and plain Python domain objects without requiring a live database, Redis,
or network infrastructure.
"""

import uuid
from typing import Any, Dict
from unittest.mock import AsyncMock

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.film import Film
from app.models.review import Review
from app.models.user import User


# ==============================================================================
# SESSION-SCOPED FIXTURES (Instantiated once per test session)
# ==============================================================================

@pytest.fixture(scope="session")
def session_id() -> str:
    """Session-scoped fixture providing an invariant test run correlation ID."""
    return str(uuid.uuid4())


@pytest.fixture(scope="session")
def default_app_config() -> Dict[str, Any]:
    """Session-scoped immutable base settings used across test modules."""
    return {
        "app_name": "Film Review Platform",
        "api_version": "v1",
        "token_expire_minutes": 30,
        "default_page_size": 10,
    }


# ==============================================================================
# MODULE-SCOPED FIXTURES (Instantiated once per test module / file) Prepare it once for the whole file
# ==============================================================================

@pytest.fixture(scope="module")
def sample_film_payload() -> Dict[str, Any]:
    """Module-scoped template dictionary for creating test film records."""
    return {
        "title": "Interstellar",
        "release_year": 2014,
        "genre": "Sci-Fi",
        "director": "Christopher Nolan",
        "hero": "Matthew McConaughey",
    }


@pytest.fixture(scope="module")
def sample_review_payload() -> Dict[str, Any]:
    """Module-scoped template dictionary for creating test review payloads."""
    return {
        "rating": 9,
        "review_body": "An exceptional cinematic journey through space, time, and emotional gravity.",
    }


# ==============================================================================
# FUNCTION-SCOPED FIXTURES (Instantiated fresh for each individual test)
# ==============================================================================

@pytest.fixture(scope="function")
def mock_db() -> AsyncMock:
    """Function-scoped mock database session simulating SQLAlchemy AsyncSession."""
    session = AsyncMock(spec=AsyncSession)
    session.commit = AsyncMock()
    session.rollback = AsyncMock()
    session.close = AsyncMock()
    return session


@pytest.fixture(scope="function")
def sample_film() -> Film:
    """Function-scoped sample Film entity."""
    return Film(
        id=uuid.UUID("11111111-1111-1111-1111-111111111111"),
        title="Interstellar",
        release_year=2014,
        genre="Sci-Fi",
        director="Christopher Nolan",
        hero="Matthew McConaughey",
        is_deleted=False,
        review_count=0,
        average_rating=0.0,
    )


@pytest.fixture(scope="function")
def sample_user() -> User:
    """Function-scoped regular platform User."""
    return User(
        id=uuid.UUID("22222222-2222-2222-2222-222222222222"),
        username="john_doe",
        email="john@example.com",
        role="user",
    )


@pytest.fixture(scope="function")
def critic_user() -> User:
    """Function-scoped Critic User entity with review publishing privileges."""
    return User(
        id=uuid.UUID("33333333-3333-3333-3333-333333333333"),
        username="shanks",
        email="shanks@redhair.com",
        role="critic",
    )


@pytest.fixture(scope="function")
def admin_user() -> User:
    """Function-scoped Administrator User entity with full moderation privileges."""
    return User(
        id=uuid.UUID("44444444-4444-4444-4444-444444444444"),
        username="luffy",
        email="luffy@strawhat.com",
        role="admin",
    )


@pytest.fixture(scope="function")
def sample_review(sample_film: Film, critic_user: User) -> Review:
    """Function-scoped Review entity authored by critic_user for sample_film."""
    return Review(
        id=uuid.UUID("55555555-5555-5555-5555-555555555555"),
        film_id=sample_film.id,
        user_id=critic_user.id,
        rating=9,
        review_body="Masterpiece of modern sci-fi storytelling with unforgettable visuals.",
    )


# ==============================================================================
# INTEGRATION TEST FIXTURES (Async + Isolated PostgreSQL Test Database)
# ==============================================================================

import os
from typing import AsyncGenerator
import httpx
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
from app.config import settings
from app.main import app
from app.dependencies.db_deps import get_db
from app.dependencies.security import hash_password, create_access_token


# Automatically derive TEST_DATABASE_URL from settings (.env) by replacing the db name with 'film_review_test'
_base_db_url = settings.database_url.rsplit("/", 1)[0]
TEST_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL",
    f"{_base_db_url}/film_review_test",
)
assert "film_review_test" in TEST_DATABASE_URL, (
    f"FATAL: Safety check failed! TEST_DATABASE_URL must target 'film_review_test', got: {TEST_DATABASE_URL}"
)


from sqlalchemy.pool import NullPool


@pytest.fixture(scope="function")
async def test_db_session() -> AsyncGenerator[AsyncSession, None]:
    """
    Function-scoped database session for integration tests using NullPool.
    Ensures zero cross-loop connection leakage and cleans test database tables before each test.
    """
    engine = create_async_engine(TEST_DATABASE_URL, echo=False, poolclass=NullPool)
    session_factory = async_sessionmaker(
        bind=engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autocommit=False,
        autoflush=False,
    )
    async with engine.begin() as conn:
        await conn.execute(text("TRUNCATE TABLE reviews, watchlist, films, users CASCADE;"))

    async with session_factory() as session:
        yield session

    await engine.dispose()


@pytest.fixture(scope="function")
async def async_client(test_db_session: AsyncSession) -> AsyncGenerator[httpx.AsyncClient, None]:
    """
    Async HTTP client fixture with database dependency override.
    Overrides FastAPI's get_db dependency so all API calls use test_db_session.
    Clears dependency overrides after each test.
    """
    async def override_get_db() -> AsyncGenerator[AsyncSession, None]:
        yield test_db_session

    app.dependency_overrides[get_db] = override_get_db

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        yield client

    app.dependency_overrides.clear()


@pytest.fixture(scope="function")
async def create_user_in_db(test_db_session: AsyncSession):
    """Factory fixture to create and persist users with specific roles in the test DB."""
    async def _create_user(username: str, email: str, role: str = "viewer", password: str = "Password123!") -> User:
        user = User(
            id=uuid.uuid4(),
            username=username,
            email=email,
            password=hash_password(password),
            role=role,
        )
        test_db_session.add(user)
        await test_db_session.commit()
        await test_db_session.refresh(user)
        return user
    return _create_user


@pytest.fixture(scope="function")
async def admin_auth_headers(create_user_in_db) -> Dict[str, str]:
    """Provides authorization header for a registered Admin user."""
    user = await create_user_in_db("test_admin", "admin@test.com", role="admin")
    token = create_access_token(user.id, role="admin")
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture(scope="function")
async def critic_auth_headers(create_user_in_db) -> Dict[str, str]:
    """Provides authorization header for a registered Critic user."""
    user = await create_user_in_db("test_critic", "critic@test.com", role="critic")
    token = create_access_token(user.id, role="critic")
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture(scope="function")
async def viewer_auth_headers(create_user_in_db) -> Dict[str, str]:
    """Provides authorization header for a registered Viewer user."""
    user = await create_user_in_db("test_viewer", "viewer@test.com", role="viewer")
    token = create_access_token(user.id, role="viewer")
    return {"Authorization": f"Bearer {token}"}

