"""
Integration Tests: Role Enforcement & Permission Boundaries.

Tests multiple endpoint pairs verifying permitted and forbidden access
across Admin, Critic, and Viewer roles with exact HTTP status codes
and structured error bodies.
"""

from typing import Dict
import uuid
import pytest
import httpx
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.film import Film
from app.models.review import Review
from app.models.user import User
from app.dependencies.security import hash_password, create_access_token


@pytest.mark.integration
async def test_role_pair_film_creation_admin_permitted_viewer_forbidden(
    async_client: httpx.AsyncClient,
    admin_auth_headers: Dict[str, str],
    viewer_auth_headers: Dict[str, str],
    critic_auth_headers: Dict[str, str],
    test_db_session: AsyncSession,
):
    """
    Role Enforcement Pair 1: POST /api/v1/films
    - Permitted: Admin role (201 Created)
    - Forbidden: Viewer role (403 Forbidden)
    - Forbidden: Critic role (403 Forbidden)
    """
    film_payload = {
        "title": "Role Test Film",
        "release_year": 2024,
        "genre": "Action",
        "director": "Director Test",
        "hero": "Lead Actor",
    }

    # 1. Viewer attempt -> 403 Forbidden
    viewer_res = await async_client.post(
        "/api/v1/films",
        json=film_payload,
        headers=viewer_auth_headers,
    )
    assert viewer_res.status_code == 403
    viewer_body = viewer_res.json()
    assert viewer_body.get("type") == "access_denied"
    assert viewer_body.get("role") == "viewer"

    # 2. Critic attempt -> 403 Forbidden (Only Admin can create films)
    critic_res = await async_client.post(
        "/api/v1/films",
        json=film_payload,
        headers=critic_auth_headers,
    )
    assert critic_res.status_code == 403
    assert critic_res.json().get("type") == "access_denied"

    # 3. Admin attempt -> 201 Created
    admin_res = await async_client.post(
        "/api/v1/films",
        json=film_payload,
        headers=admin_auth_headers,
    )
    assert admin_res.status_code == 201
    assert admin_res.json()["title"] == "Role Test Film"


@pytest.mark.integration
async def test_role_pair_review_creation_critic_permitted_viewer_forbidden(
    async_client: httpx.AsyncClient,
    admin_auth_headers: Dict[str, str],
    critic_auth_headers: Dict[str, str],
    viewer_auth_headers: Dict[str, str],
    test_db_session: AsyncSession,
):
    """
    Role Enforcement Pair 2: POST /api/v1/films/{film_id}/reviews
    - Permitted: Critic role (201 Created)
    - Forbidden: Viewer role (403 Forbidden)
    """
    # Create film as admin first
    film_res = await async_client.post(
        "/api/v1/films",
        json={
            "title": "Review Target Film",
            "release_year": 2023,
            "genre": "Drama",
            "director": "Director A",
            "hero": "Hero A",
        },
        headers=admin_auth_headers,
    )
    film_id = film_res.json()["id"]

    review_payload = {
        "rating": 9,
        "review_body": "This exceptional motion picture captivates audiences from start to final scene.",
    }

    # 1. Viewer attempt -> 403 Forbidden
    viewer_res = await async_client.post(
        f"/api/v1/films/{film_id}/reviews",
        json=review_payload,
        headers=viewer_auth_headers,
    )
    assert viewer_res.status_code == 403
    assert viewer_res.json().get("type") == "access_denied"

    # 2. Critic attempt -> 201 Created
    critic_res = await async_client.post(
        f"/api/v1/films/{film_id}/reviews",
        json=review_payload,
        headers=critic_auth_headers,
    )
    assert critic_res.status_code == 201
    assert critic_res.json()["rating"] == 9.0
    assert critic_res.json()["film_id"] == film_id


@pytest.mark.integration
async def test_role_pair_review_update_owner_permitted_non_owner_forbidden(
    async_client: httpx.AsyncClient,
    create_user_in_db,
    admin_auth_headers: Dict[str, str],
    test_db_session: AsyncSession,
):
    """
    Role Enforcement Pair 3: PATCH /api/v1/reviews/{review_id}
    - Permitted: Original review author Critic (200 OK)
    - Permitted: Admin override (200 OK)
    - Forbidden: Unrelated user (403 Forbidden)
    """
    # Create two critics
    author_critic = await create_user_in_db("original_critic", "author@critic.com", role="critic")
    other_critic = await create_user_in_db("intruder_critic", "intruder@critic.com", role="critic")

    author_token = create_access_token(author_critic.id, role="critic")
    author_headers = {"Authorization": f"Bearer {author_token}"}

    other_token = create_access_token(other_critic.id, role="critic")
    other_headers = {"Authorization": f"Bearer {other_token}"}

    # Create a film
    film = Film(
        id=uuid.uuid4(),
        title="Film for Review Edit",
        release_year=2022,
        genre="Thriller",
        director="Director X",
        hero="Hero X",
    )
    test_db_session.add(film)

    # Create review authored by author_critic
    review = Review(
        id=uuid.uuid4(),
        film_id=film.id,
        user_id=author_critic.id,
        rating=8,
        review_body="Original captivating narrative with stellar performances throughout the movie.",
    )
    test_db_session.add(review)
    await test_db_session.commit()

    update_payload = {
        "rating": 9.5,
        "review_body": "Updated review text that exceeds fifty characters required by the schema validator.",
    }

    # 1. Other critic attempts to update review -> 403 Forbidden
    unauthorized_res = await async_client.patch(
        f"/api/v1/reviews/{review.id}",
        json=update_payload,
        headers=other_headers,
    )
    assert unauthorized_res.status_code == 403

    # 2. Original author updates review -> 200 OK
    author_res = await async_client.patch(
        f"/api/v1/reviews/{review.id}",
        json=update_payload,
        headers=author_headers,
    )
    assert author_res.status_code == 200
    assert author_res.json()["rating"] == 9.5

    # 3. Admin updates review (override) -> 200 OK
    admin_edit_payload = {
        "review_body": "Admin moderated and approved review meeting community standards and guidelines.",
    }
    admin_res = await async_client.patch(
        f"/api/v1/reviews/{review.id}",
        json=admin_edit_payload,
        headers=admin_auth_headers,
    )
    assert admin_res.status_code == 200


@pytest.mark.integration
async def test_role_pair_find_user_by_email_admin_permitted_viewer_forbidden(
    async_client: httpx.AsyncClient,
    admin_auth_headers: Dict[str, str],
    viewer_auth_headers: Dict[str, str],
    test_db_session: AsyncSession,
):
    """
    Role Enforcement Pair 4: GET /api/v1/users/by-email?email=...
    - Permitted: Admin role (200 OK)
    - Forbidden: Viewer role (403 Forbidden)
    """
    target_email = "admin@test.com"

    # 1. Viewer attempts user lookup by email -> 403 Forbidden
    viewer_res = await async_client.get(
        f"/api/v1/users/by-email?email={target_email}",
        headers=viewer_auth_headers,
    )
    assert viewer_res.status_code == 403
    assert viewer_res.json().get("type") == "access_denied"

    # 2. Admin attempts user lookup by email -> 200 OK
    admin_res = await async_client.get(
        f"/api/v1/users/by-email?email={target_email}",
        headers=admin_auth_headers,
    )
    assert admin_res.status_code == 200
    assert admin_res.json()["email"] == target_email
