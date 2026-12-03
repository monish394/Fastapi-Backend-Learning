"""
Integration Tests: Review Creation, Lifecycle & Aggregations.

Tests review submission, retrieval, pagination, average rating calculation,
duplicate prevention, and update lifecycle against the isolated test database.
"""

from typing import Dict
import pytest
import httpx
from sqlalchemy.ext.asyncio import AsyncSession


@pytest.mark.integration
async def test_create_review_for_film_and_fetch_reviews(
    async_client: httpx.AsyncClient,
    admin_auth_headers: Dict[str, str],
    critic_auth_headers: Dict[str, str],
    test_db_session: AsyncSession,
):
    """
    Integration:
    1. Admin creates a film.
    2. Critic posts a review (POST /api/v1/films/{film_id}/reviews).
    3. Public user fetches reviews (GET /api/v1/films/{film_id}/reviews).
    4. Public user checks average rating (GET /api/v1/films/{film_id}/average-rating).
    """
    # 1. Create Film
    film_payload = {
        "title": "Oppenheimer Test",
        "release_year": 2023,
        "genre": "Biography",
        "director": "Christopher Nolan",
        "hero": "Cillian Murphy",
    }
    film_res = await async_client.post("/api/v1/films", json=film_payload, headers=admin_auth_headers)
    assert film_res.status_code == 201
    film_id = film_res.json()["id"]

    # 2. Critic posts a review
    review_payload = {
        "rating": 9,
        "review_body": "Masterful biopic exploring historical gravity, moral dilemmas, and intense sound design.",
    }
    create_rev_res = await async_client.post(
        f"/api/v1/films/{film_id}/reviews",
        json=review_payload,
        headers=critic_auth_headers,
    )
    assert create_rev_res.status_code == 201
    rev_data = create_rev_res.json()
    assert rev_data["film_id"] == film_id
    assert rev_data["rating"] == 9.0
    assert "id" in rev_data

    # 3. Fetch reviews for film
    get_revs_res = await async_client.get(f"/api/v1/films/{film_id}/reviews")
    assert get_revs_res.status_code == 200
    revs_list = get_revs_res.json()
    assert revs_list["total"] == 1
    assert len(revs_list["items"]) == 1
    assert revs_list["items"][0]["rating"] == 9.0

    # 4. Check average rating endpoint
    avg_res = await async_client.get(f"/api/v1/films/{film_id}/average-rating")
    assert avg_res.status_code == 200
    avg_data = avg_res.json()
    assert avg_data["film_id"] == film_id
    assert avg_data["average_rating"] == 9.0


@pytest.mark.integration
async def test_duplicate_review_prevention(
    async_client: httpx.AsyncClient,
    admin_auth_headers: Dict[str, str],
    critic_auth_headers: Dict[str, str],
    test_db_session: AsyncSession,
):
    """Integration: Same user cannot review the exact same film twice (409 Conflict)."""
    film_res = await async_client.post(
        "/api/v1/films",
        json={"title": "Duplicate Review Target", "release_year": 2024, "genre": "Drama", "director": "Dir", "hero": "Star"},
        headers=admin_auth_headers,
    )
    film_id = film_res.json()["id"]

    review_payload = {
        "rating": 8,
        "review_body": "This is a great movie with compelling narrative arcs and memorable cinematography.",
    }

    # First review succeeds
    first_res = await async_client.post(f"/api/v1/films/{film_id}/reviews", json=review_payload, headers=critic_auth_headers)
    assert first_res.status_code == 201

    # Second review by the exact same critic fails
    dup_res = await async_client.post(f"/api/v1/films/{film_id}/reviews", json=review_payload, headers=critic_auth_headers)
    assert dup_res.status_code == 409
    assert "already" in dup_res.text.lower()


@pytest.mark.integration
async def test_review_update_lifecycle(
    async_client: httpx.AsyncClient,
    admin_auth_headers: Dict[str, str],
    critic_auth_headers: Dict[str, str],
    test_db_session: AsyncSession,
):
    """Integration: Author critic can update review rating and body via PATCH /api/v1/reviews/{id}."""
    film_res = await async_client.post(
        "/api/v1/films",
        json={"title": "Patch Review Target", "release_year": 2022, "genre": "Sci-Fi", "director": "Dir S", "hero": "Star S"},
        headers=admin_auth_headers,
    )
    film_id = film_res.json()["id"]

    # Create review
    create_res = await async_client.post(
        f"/api/v1/films/{film_id}/reviews",
        json={"rating": 7, "review_body": "Solid initial viewing experience with promising characters and strong soundtrack."},
        headers=critic_auth_headers,
    )
    assert create_res.status_code == 201
    review_id = create_res.json()["id"]

    # Update review rating and body
    update_res = await async_client.patch(
        f"/api/v1/reviews/{review_id}",
        json={"rating": 9.5, "review_body": "Upon second viewing, this masterpiece stands out as one of the best sci-fi films ever."},
        headers=critic_auth_headers,
    )
    assert update_res.status_code == 200
    updated_data = update_res.json()
    assert updated_data["rating"] == 9.5
