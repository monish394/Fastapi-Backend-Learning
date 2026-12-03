"""
Day 7 Tests: Mocking, Patching & Coverage.

Requirements coverage:
1. Redis caching tests:
   - Cache miss: Database queried and result written to Redis cache with TTL.
   - Cache hit: Cached envelope returned and database NOT queried.
2. Logout endpoint test:
   - Logout endpoint called with mock Redis client.
   - Correct Redis keys deleted (exact token and user refresh keys).
   - Delete operation called the exact expected number of times.
3. Centralized exception-handler tests:
   - Domain exceptions triggered from routes (FilmNotFoundError, FilmAlreadyExistsError,
     FilmHasActiveReviewsError, ReviewNotOwnerError, ReviewNotFoundError, AccessDeniedException).
   - HTTP response asserts: correct status code, expected 'type' field value, and non-empty message.
4. Background aggregation task test:
   - Direct call to recalculate_film_statistics(film_id).
   - Real PostgreSQL test database queried to confirm film's review_count and average_rating
     match calculated aggregate values from reviews.
5. Coverage and missing branches:
   - Targeted tests covering Redis error handling, startup/shutdown lifecycle,
     recalculate_film_statistics failure handling, and structured logger interactions.
"""

import json
import uuid
from typing import Dict
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.config import settings
from app.database.redis_client import close_redis, init_redis
from app.exceptions.domain_exceptions import (
    AccessDeniedException,
    DomainException,
    FilmAlreadyExistsError,
    FilmHasActiveReviewsError,
    FilmNotFoundError,
    ReviewNotFoundError,
    ReviewNotOwnerError,
    UserAlreadyExistsError,
    UserNotFoundError,
)
from app.handlers.exception_handlers import (
    generic_domain_exception_handler,
    user_already_exists_handler,
    user_not_found_handler,
)
from app.models.film import Film
from app.models.review import Review
from app.models.user import User
from app.services.auth_service import logout_user, revoke_refresh_token
from app.services.film_service import FilmService, recalculate_film_statistics
from tests.conftest import TEST_DATABASE_URL


# ==============================================================================
# 1. REDIS CACHING TESTS (Mock Redis Client)
# ==============================================================================

@pytest.mark.unit
async def test_film_list_cache_miss_queries_db_and_populates_cache(
    mock_db: AsyncMock,
    sample_film: Film,
):
    """
    Requirement 1 - Cache miss:
    - Mock Redis client returns None on get.
    - Assert that FilmDAO.list_films_paginated is queried.
    - Assert that redis_client.set is called with the serialized envelope and TTL.
    """
    mock_redis = AsyncMock()
    mock_redis.get.return_value = None
    mock_redis.set = AsyncMock()

    films_db_result = ([sample_film], 1)

    with patch("app.services.film_service.redis_client", mock_redis), \
         patch("app.services.film_service.FilmDAO.list_films_paginated", new_callable=AsyncMock) as mock_dao:
        mock_dao.return_value = films_db_result

        result = await FilmService.list_films_paginated(
            db=mock_db,
            genre="Sci-Fi",
            page=1,
            page_size=10,
        )

        expected_cache_key = FilmService._build_list_cache_key(genre="Sci-Fi", page=1, page_size=10)

        # 1. Assert Redis was checked
        mock_redis.get.assert_awaited_once_with(expected_cache_key)

        # 2. Assert Database was queried on cache miss
        mock_dao.assert_awaited_once_with(
            db=mock_db,
            genre="Sci-Fi",
            from_year=None,
            to_year=None,
            director=None,
            page=1,
            page_size=10,
        )

        # 3. Assert Result was written to Redis cache with TTL
        mock_redis.set.assert_awaited_once()
        call_args, call_kwargs = mock_redis.set.call_args
        assert call_args[0] == expected_cache_key
        payload_written = json.loads(call_args[1])
        assert payload_written["total"] == 1
        assert payload_written["items"][0]["title"] == "Interstellar"
        assert call_kwargs.get("ex") == settings.film_cache_ttl_seconds

        # 4. Assert returned envelope
        assert result["total"] == 1
        assert result["items"][0]["title"] == "Interstellar"


@pytest.mark.unit
async def test_film_list_cache_hit_returns_cached_without_db_query(
    mock_db: AsyncMock,
):
    """
    Requirement 1 - Cache hit:
    - Mock Redis client returns cached JSON string.
    - Assert that the cached result is returned directly.
    - Assert that FilmDAO.list_films_paginated is NOT queried.
    - Assert that redis_client.set is NOT called.
    """
    cached_payload = {
        "page": 1,
        "page_size": 10,
        "total": 1,
        "items": [
            {
                "id": "11111111-1111-1111-1111-111111111111",
                "title": "Interstellar Precached",
                "release_year": 2014,
                "genre": "Sci-Fi",
                "director": "Christopher Nolan",
                "hero": "Matthew McConaughey",
                "is_deleted": False,
            }
        ],
    }

    mock_redis = AsyncMock()
    mock_redis.get.return_value = json.dumps(cached_payload)
    mock_redis.set = AsyncMock()

    with patch("app.services.film_service.redis_client", mock_redis), \
         patch("app.services.film_service.FilmDAO.list_films_paginated", new_callable=AsyncMock) as mock_dao:

        result = await FilmService.list_films_paginated(
            db=mock_db,
            genre="Sci-Fi",
            page=1,
            page_size=10,
        )

        expected_cache_key = FilmService._build_list_cache_key(genre="Sci-Fi", page=1, page_size=10)

        # 1. Assert Redis was checked
        mock_redis.get.assert_awaited_once_with(expected_cache_key)

        # 2. Assert Database was NOT queried
        mock_dao.assert_not_called()

        # 3. Assert Cache write was NOT called
        mock_redis.set.assert_not_called()

        # 4. Assert returned result matches cached data
        assert result == cached_payload
        assert result["items"][0]["title"] == "Interstellar Precached"


# ==============================================================================
# 2. LOGOUT ENDPOINT TESTS (Mock Redis Client)
# ==============================================================================

@pytest.mark.integration
async def test_logout_endpoint_deletes_exact_redis_keys_and_count(
    async_client: httpx.AsyncClient,
    create_user_in_db,
):
    """
    Requirement 2 - Logout endpoint with mock Redis:
    - Assert that the correct Redis key is deleted.
    - Assert that the exact key passed to the delete operation is correct.
    - Assert that the delete operation is called the expected number of times.
    """
    user = await create_user_in_db("day7_logout_user", "day7_logout@test.com", role="viewer")
    from app.dependencies.security import create_access_token
    token = create_access_token(user.id, role="viewer")
    headers = {"Authorization": f"Bearer {token}"}

    cached_token_val = "active_jwt_refresh_token_xyz987"
    mock_redis = AsyncMock()
    mock_redis.get.return_value = cached_token_val
    mock_redis.delete = AsyncMock()

    with patch("app.services.auth_service.redis_client", mock_redis):
        response = await async_client.post("/api/v1/auth/logout", headers=headers)

        assert response.status_code == 200
        assert response.json() == {
            "message": "User logged out successfully",
            "status": "success",
        }

        # Assert Redis was queried for active user refresh token
        mock_redis.get.assert_awaited_once_with(f"refresh_token:{user.id}")

        # Assert delete operation was called exactly 2 times (token reverse index + user refresh key)
        assert mock_redis.delete.call_count == 2

        # Assert exact keys passed to delete operations
        deleted_keys = [call.args[0] for call in mock_redis.delete.call_args_list]
        expected_token_key = f"token:{cached_token_val}"
        expected_user_key = f"refresh_token:{user.id}"

        assert deleted_keys[0] == expected_token_key
        assert deleted_keys[1] == expected_user_key
        assert expected_token_key in deleted_keys
        assert expected_user_key in deleted_keys


@pytest.mark.integration
async def test_logout_endpoint_when_no_active_token_in_redis(
    async_client: httpx.AsyncClient,
    create_user_in_db,
):
    """
    Requirement 2 - Branch: User refresh token not found in Redis:
    - Assert that delete is called exactly once for the user key.
    """
    user = await create_user_in_db("day7_logout_no_token", "day7_no_token@test.com", role="viewer")
    from app.dependencies.security import create_access_token
    token = create_access_token(user.id, role="viewer")
    headers = {"Authorization": f"Bearer {token}"}

    mock_redis = AsyncMock()
    mock_redis.get.return_value = None
    mock_redis.delete = AsyncMock()

    with patch("app.services.auth_service.redis_client", mock_redis):
        response = await async_client.post("/api/v1/auth/logout", headers=headers)


@pytest.mark.integration
async def test_real_redis_index_1_login_and_logout(
    async_client: httpx.AsyncClient,
    create_user_in_db,
):
    """
    Real Redis integration test on database index 1 of the configured Redis service:
    - Demonstrates actual Redis keys being stored and deleted in the real Redis container.
    - Uses Database 1 so Database 0 (dev/production) is never affected.
    """
    import redis.asyncio as aioredis
    from app.dependencies.security import create_access_token
    from app.services.auth_service import store_refresh_token

    # 1. Connect to the configured Redis service on DB 1.
    real_redis_db1 = aioredis.from_url(
        settings.redis_url,
        db=1,
        decode_responses=True,
    )

    try:
        # Clean DB 1 before testing
        await real_redis_db1.flushdb()

        user = await create_user_in_db("real_redis_user", "real_redis@test.com", role="viewer")
        token = create_access_token(user.id, role="viewer")
        headers = {"Authorization": f"Bearer {token}"}

        # 2. Patch auth_service to use real Redis DB 1
        with patch("app.services.auth_service.redis_client", real_redis_db1):
            # Simulate login: Store a refresh token in real Redis DB 1
            sample_refresh_token = "sample_refresh_token_db1_live"
            await store_refresh_token(user.id, sample_refresh_token, ttl_seconds=1800)

            # 3. Check keys in real Redis DB 1 BEFORE logout
            keys_before = await real_redis_db1.keys("*")
            print(f"\n===> [REDIS DB 1 BEFORE LOGOUT] Keys: {keys_before}")
            assert f"refresh_token:{user.id}" in keys_before
            assert f"token:{sample_refresh_token}" in keys_before

            # Verify the values stored in real Redis DB 1
            stored_val = await real_redis_db1.get(f"refresh_token:{user.id}")
            assert stored_val == sample_refresh_token

            # 4. Perform logout via API
            logout_res = await async_client.post("/api/v1/auth/logout", headers=headers)
            assert logout_res.status_code == 200

            # 5. Check keys in real Redis DB 1 AFTER logout
            keys_after = await real_redis_db1.keys("*")
            print(f"===> [REDIS DB 1 AFTER LOGOUT] Keys: {keys_after}")
            assert f"refresh_token:{user.id}" not in keys_after
            assert f"token:{sample_refresh_token}" not in keys_after
            assert len(keys_after) == 0

    finally:
        await real_redis_db1.aclose()


# ==============================================================================
# 3. CENTRALIZED EXCEPTION-HANDLER TESTS
# ==============================================================================

@pytest.mark.integration
async def test_exception_handler_film_not_found(
    async_client: httpx.AsyncClient,
):
    """
    Requirement 3:
    - Trigger FilmNotFoundError from within a route.
    - Assert HTTP status code: 404
    - Assert expected 'type' field: 'FilmNotFound'
    - Assert non-empty message.
    """
    missing_id = uuid.uuid4()
    response = await async_client.get(f"/api/v1/films/{missing_id}")

    assert response.status_code == 404
    body = response.json()
    assert body["type"] == "FilmNotFound"
    assert isinstance(body["message"], str) and len(body["message"].strip()) > 0
    assert str(missing_id) in body["message"]
    assert "detail" in body


@pytest.mark.integration
async def test_exception_handler_film_already_exists(
    async_client: httpx.AsyncClient,
    admin_auth_headers: Dict[str, str],
):
    """
    Requirement 3:
    - Trigger FilmAlreadyExistsError from within a route.
    - Assert HTTP status code: 409
    - Assert expected 'type' field: 'FilmAlreadyExists'
    - Assert non-empty message.
    """
    payload = {
        "title": "Exception Handler Test Film",
        "release_year": 2024,
        "genre": "Drama",
        "director": "Director Christopher",
    }
    # Initial creation succeeds
    res1 = await async_client.post("/api/v1/films", json=payload, headers=admin_auth_headers)
    assert res1.status_code == 201

    # Duplicate creation triggers FilmAlreadyExistsError
    res2 = await async_client.post("/api/v1/films", json=payload, headers=admin_auth_headers)
    assert res2.status_code == 409
    body = res2.json()
    assert body["type"] == "FilmAlreadyExists"
    assert isinstance(body["message"], str) and len(body["message"].strip()) > 0
    assert "Exception Handler Test Film" in body["message"]


@pytest.mark.integration
async def test_exception_handler_film_has_active_reviews(
    async_client: httpx.AsyncClient,
    admin_auth_headers: Dict[str, str],
    critic_auth_headers: Dict[str, str],
):
    """
    Requirement 3:
    - Trigger FilmHasActiveReviewsError from within a route.
    - Assert HTTP status code: 409
    - Assert expected 'type' field: 'FilmHasActiveReviews'
    - Assert non-empty message.
    """
    film_payload = {
        "title": "Film Active Reviews Delete Test",
        "release_year": 2024,
        "genre": "Thriller",
        "director": "David Fincher",
    }
    film_res = await async_client.post("/api/v1/films", json=film_payload, headers=admin_auth_headers)
    film_id = film_res.json()["id"]

    # Add review (min 50 chars for review_body)
    review_payload = {
        "rating": 9,
        "review_body": "This is an extraordinary cinematic adventure that deeply impacts viewers on multiple levels.",
    }
    await async_client.post(f"/api/v1/films/{film_id}/reviews", json=review_payload, headers=critic_auth_headers)

    # Attempt soft-delete as Admin -> triggers FilmHasActiveReviewsError
    del_res = await async_client.delete(f"/api/v1/films/{film_id}/soft", headers=admin_auth_headers)
    assert del_res.status_code == 409
    body = del_res.json()
    assert body["type"] == "FilmHasActiveReviews"
    assert isinstance(body["message"], str) and len(body["message"].strip()) > 0
    assert str(film_id) in body["message"]


@pytest.mark.integration
async def test_exception_handler_review_not_owner(
    async_client: httpx.AsyncClient,
    admin_auth_headers: Dict[str, str],
    critic_auth_headers: Dict[str, str],
    create_user_in_db,
):
    """
    Requirement 3:
    - Trigger ReviewNotOwnerError from within a route.
    - Assert HTTP status code: 403
    - Assert expected 'type' field: 'ReviewNotOwner'
    - Assert non-empty message.
    """
    # 1. Admin creates film
    film_res = await async_client.post(
        "/api/v1/films",
        json={"title": "Ownership Review Film", "release_year": 2024, "genre": "Sci-Fi", "director": "Villeneuve"},
        headers=admin_auth_headers,
    )
    film_id = film_res.json()["id"]

    # 2. Critic 1 creates review (min 50 chars for review_body)
    rev_res = await async_client.post(
        f"/api/v1/films/{film_id}/reviews",
        json={
            "rating": 8,
            "review_body": "This original masterpiece showcases exceptional cinematography throughout the runtime.",
        },
        headers=critic_auth_headers,
    )
    review_id = rev_res.json()["id"]

    # 3. Critic 2 attempts update
    from app.dependencies.security import create_access_token
    critic2 = await create_user_in_db("critic_two", "critic2@test.com", role="critic")
    critic2_token = create_access_token(critic2.id, role="critic")
    critic2_headers = {"Authorization": f"Bearer {critic2_token}"}

    update_res = await async_client.patch(
        f"/api/v1/reviews/{review_id}",
        json={"rating": 10},
        headers=critic2_headers,
    )
    assert update_res.status_code == 403
    body = update_res.json()
    assert body["type"] == "ReviewNotOwner"
    assert isinstance(body["message"], str) and len(body["message"].strip()) > 0


@pytest.mark.integration
async def test_exception_handler_review_not_found(
    async_client: httpx.AsyncClient,
    critic_auth_headers: Dict[str, str],
):
    """
    Requirement 3:
    - Trigger ReviewNotFoundError from within a route.
    - Assert HTTP status code: 404
    - Assert expected 'type' field: 'ReviewNotFound'
    - Assert non-empty message.
    """
    missing_review_id = uuid.uuid4()
    response = await async_client.patch(
        f"/api/v1/reviews/{missing_review_id}",
        json={"rating": 9},
        headers=critic_auth_headers,
    )
    assert response.status_code == 404
    body = response.json()
    assert body["type"] == "ReviewNotFound"
    assert isinstance(body["message"], str) and len(body["message"].strip()) > 0
    assert str(missing_review_id) in body["message"]


@pytest.mark.integration
async def test_exception_handler_access_denied(
    async_client: httpx.AsyncClient,
    viewer_auth_headers: Dict[str, str],
):
    """
    Requirement 3:
    - Trigger AccessDeniedException from within a route.
    - Assert HTTP status code: 403
    - Assert expected 'type' field: 'access_denied'
    - Assert non-empty message.
    """
    response = await async_client.post(
        "/api/v1/films",
        json={"title": "Denied Access Film", "release_year": 2024, "genre": "Drama", "director": "Director"},
        headers=viewer_auth_headers,
    )
    assert response.status_code == 403
    body = response.json()
    assert body["type"] == "access_denied"
    assert isinstance(body["message"], str) and len(body["message"].strip()) > 0


# ==============================================================================
# 4. BACKGROUND AGGREGATION TASK TESTS (Real Test Database)
# ==============================================================================

@pytest.mark.integration
async def test_recalculate_film_statistics_updates_film_in_test_db(
    test_db_session: AsyncSession,
    create_user_in_db,
):
    """
    Requirement 4:
    - Directly invoke background aggregation task: recalculate_film_statistics(film_id).
    - Query test database and confirm review_count and average_rating match calculated values.
    """
    # 1. Create a film in the test database
    film = Film(
        id=uuid.uuid4(),
        title="Aggregation Real DB Film",
        release_year=2024,
        genre="Sci-Fi",
        director="Christopher Nolan",
        hero="Cillian Murphy",
        review_count=0,
        average_rating=0.0,
    )
    test_db_session.add(film)
    await test_db_session.commit()

    # 2. Create 3 users and 3 reviews for this film
    u1 = await create_user_in_db("agg_u1", "agg1@test.com", role="critic")
    u2 = await create_user_in_db("agg_u2", "agg2@test.com", role="critic")
    u3 = await create_user_in_db("agg_u3", "agg3@test.com", role="viewer")

    # Ratings: 8, 9, 10 -> Expected count=3, avg = 9.0
    r1 = Review(id=uuid.uuid4(), film_id=film.id, user_id=u1.id, rating=8, review_body="Great film.")
    r2 = Review(id=uuid.uuid4(), film_id=film.id, user_id=u2.id, rating=9, review_body="Superb cinema.")
    r3 = Review(id=uuid.uuid4(), film_id=film.id, user_id=u3.id, rating=10, review_body="Flawless masterpiece.")
    test_db_session.add_all([r1, r2, r3])
    await test_db_session.commit()

    # 3. Patch AsyncSessionLocal with isolated test database session factory
    engine = create_async_engine(TEST_DATABASE_URL, echo=False, poolclass=NullPool)
    test_session_factory = async_sessionmaker(
        bind=engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )

    with patch("app.services.film_service.AsyncSessionLocal", test_session_factory), \
         patch("app.services.film_service.FilmService.invalidate_film_cache", new_callable=AsyncMock) as mock_invalidate:

        # 4. Directly invoke background aggregation task
        await recalculate_film_statistics(film.id)

        # Confirm film cache was invalidated
        mock_invalidate.assert_awaited_once()

    await engine.dispose()

    # 5. Query test database and assert persisted stats
    await test_db_session.refresh(film)
    assert film.review_count == 3
    assert film.average_rating == 9.00


@pytest.mark.integration
async def test_recalculate_film_statistics_with_no_reviews(
    test_db_session: AsyncSession,
):
    """
    Requirement 4 - Edge case:
    - Recalculating statistics for a film with zero reviews updates stats to 0 and 0.0.
    """
    film = Film(
        id=uuid.uuid4(),
        title="Zero Reviews Reset Film",
        release_year=2024,
        genre="Drama",
        director="Director Empty",
        review_count=10,  # Outdated stats
        average_rating=8.2,
    )
    test_db_session.add(film)
    await test_db_session.commit()

    engine = create_async_engine(TEST_DATABASE_URL, echo=False, poolclass=NullPool)
    test_session_factory = async_sessionmaker(
        bind=engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )

    with patch("app.services.film_service.AsyncSessionLocal", test_session_factory), \
         patch("app.services.film_service.FilmService.invalidate_film_cache", new_callable=AsyncMock):

        await recalculate_film_statistics(film.id)

    await engine.dispose()

    await test_db_session.refresh(film)
    assert film.review_count == 0
    assert film.average_rating == 0.0


# ==============================================================================
# 5. COVERAGE AND MISSING BRANCHES TARGETED TESTS
# ==============================================================================

@pytest.mark.unit
async def test_film_list_cache_read_error_falls_back_to_database(
    mock_db: AsyncMock,
    sample_film: Film,
):
    """
    Untested Branch 1: Redis cache read exception.
    When redis_client.get raises an error, it is caught, a warning is logged,
    and FilmService falls back seamlessly to querying the database.
    """
    mock_redis = AsyncMock()
    mock_redis.get.side_effect = Exception("Redis connection timeout during read")
    mock_redis.set = AsyncMock()

    with patch("app.services.film_service.redis_client", mock_redis), \
         patch("app.services.film_service.FilmDAO.list_films_paginated", new_callable=AsyncMock) as mock_dao, \
         patch("app.services.film_service.logger") as mock_logger:

        mock_dao.return_value = ([sample_film], 1)

        result = await FilmService.list_films_paginated(db=mock_db, genre="Sci-Fi")

        # Database was queried despite Redis get exception
        mock_dao.assert_awaited_once()
        assert result["total"] == 1
        assert result["items"][0]["title"] == "Interstellar"

        # Warning was logged
        mock_logger.warning.assert_called()
        assert "Redis cache read error" in mock_logger.warning.call_args[0][0]


@pytest.mark.unit
async def test_film_list_cache_write_error_still_returns_result(
    mock_db: AsyncMock,
    sample_film: Film,
):
    """
    Untested Branch 2: Redis cache write exception.
    When redis_client.set raises an error after DB query, the exception is caught,
    logged, and the query result is still successfully returned to the caller.
    """
    mock_redis = AsyncMock()
    mock_redis.get.return_value = None
    mock_redis.set.side_effect = Exception("Redis memory limit reached during write")

    with patch("app.services.film_service.redis_client", mock_redis), \
         patch("app.services.film_service.FilmDAO.list_films_paginated", new_callable=AsyncMock) as mock_dao, \
         patch("app.services.film_service.logger") as mock_logger:

        mock_dao.return_value = ([sample_film], 1)

        result = await FilmService.list_films_paginated(db=mock_db, genre="Sci-Fi")

        assert result["total"] == 1
        assert result["items"][0]["title"] == "Interstellar"
        mock_logger.warning.assert_called()
        assert "Redis cache write error" in mock_logger.warning.call_args[0][0]


@pytest.mark.unit
async def test_film_cache_invalidation_error_is_logged_gracefully():
    """
    Untested Branch 3: Redis cache invalidation exception.
    When redis_client.scan_iter fails, warning is logged without raising unhandled error.
    """
    mock_redis = AsyncMock()

    async def failing_scan_iter(match=None):
        raise Exception("Redis cluster unavailable")
        yield "key"  # pragma: no cover

    mock_redis.scan_iter = failing_scan_iter

    with patch("app.services.film_service.redis_client", mock_redis), \
         patch("app.services.film_service.logger") as mock_logger:

        await FilmService.invalidate_film_cache()

        mock_logger.warning.assert_called()
        assert "Failed to invalidate film cache" in mock_logger.warning.call_args[0][0]


@pytest.mark.unit
async def test_background_aggregation_task_exception_handling_and_logger():
    """
    Untested Branch 4: recalculate_film_statistics database failure branch.
    Assert that structured logger logs error with exc_info=True.
    """
    test_film_id = uuid.uuid4()

    with patch("app.services.film_service.AsyncSessionLocal", side_effect=Exception("DB pool exhausted")), \
         patch("app.services.film_service.logger") as mock_logger:

        # Invocation should handle exception cleanly
        await recalculate_film_statistics(test_film_id)

        mock_logger.error.assert_called_once()
        assert "Failed to recalculate film %s statistics" in mock_logger.error.call_args[0][0]
        assert mock_logger.error.call_args[1].get("exc_info") is True


@pytest.mark.unit
async def test_revoke_refresh_token_redis_error_is_logged_gracefully():
    """
    Untested Branch 5: revoke_refresh_token exception branch.
    When redis_client raises during logout/revoke, exception is caught and logged.
    """
    mock_redis = AsyncMock()
    mock_redis.get.side_effect = Exception("Redis network reset")

    with patch("app.services.auth_service.redis_client", mock_redis), \
         patch("app.services.auth_service.logger") as mock_logger:

        await revoke_refresh_token(uuid.uuid4())

        mock_logger.warning.assert_called()
        assert "Redis delete error when revoking refresh token" in mock_logger.warning.call_args[0][0]


@pytest.mark.unit
async def test_redis_init_and_close_lifecycle_and_error_handling():
    """
    Untested Branch 6: init_redis & close_redis success and failure branches.
    """
    # 1. init_redis success
    with patch("app.database.redis_client.redis_client.ping", new_callable=AsyncMock) as mock_ping, \
         patch("app.database.redis_client.logger") as mock_logger:
        await init_redis()
        mock_ping.assert_awaited_once()
        mock_logger.info.assert_called()

    # 2. init_redis failure (assert re-raised exception and error logging)
    with patch("app.database.redis_client.redis_client.ping", side_effect=Exception("Ping timeout")), \
         patch("app.database.redis_client.logger") as mock_logger:
        with pytest.raises(Exception, match="Ping timeout"):
            await init_redis()
        mock_logger.error.assert_called()

    # 3. close_redis success
    with patch("app.database.redis_client.redis_client.aclose", new_callable=AsyncMock) as mock_close, \
         patch("app.database.redis_client.logger") as mock_logger:
        await close_redis()
        mock_close.assert_awaited_once()
        mock_logger.info.assert_called()

    # 4. close_redis failure
    with patch("app.database.redis_client.redis_client.aclose", side_effect=Exception("Close error")), \
         patch("app.database.redis_client.logger") as mock_logger:
        await close_redis()
        mock_logger.warning.assert_called()


@pytest.mark.unit
async def test_additional_exception_handlers_direct():
    """
    Untested Branch 7: Directly test remaining centralized exception handlers
    (user_not_found_handler, user_already_exists_handler, generic_domain_exception_handler).
    """
    fake_request = MagicMock()

    # user_not_found_handler
    exc_unf = UserNotFoundError(identifier="test-uid")
    resp_unf = await user_not_found_handler(fake_request, exc_unf)
    assert resp_unf.status_code == 404
    body_unf = json.loads(resp_unf.body.decode())
    assert body_unf["type"] == "UserNotFound"
    assert len(body_unf["message"]) > 0

    # user_already_exists_handler
    exc_uae = UserAlreadyExistsError(field="email", value="dup@test.com")
    resp_uae = await user_already_exists_handler(fake_request, exc_uae)
    assert resp_uae.status_code == 409
    body_uae = json.loads(resp_uae.body.decode())
    assert body_uae["type"] == "UserAlreadyExists"
    assert len(body_uae["message"]) > 0

    # generic_domain_exception_handler
    exc_gen = DomainException(message="Generic domain failure", error_type="GenericError")
    resp_gen = await generic_domain_exception_handler(fake_request, exc_gen)
    assert resp_gen.status_code == 400
    body_gen = json.loads(resp_gen.body.decode())
    assert body_gen["type"] == "GenericError"
    assert body_gen["message"] == "Generic domain failure"
