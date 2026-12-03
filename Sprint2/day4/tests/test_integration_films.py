"""
Integration Tests: Film CRUD & Full Lifecycle.

Tests film creation (Admin), retrieval by ID, updating fields,
role-restricted deletion (Viewer forbidden 403), Admin deletion,
and absence from subsequent list queries.
"""

from typing import Dict
import pytest
import httpx
from sqlalchemy.ext.asyncio import AsyncSession


@pytest.mark.integration
async def test_film_full_crud_lifecycle_and_role_restricted_deletion(
    async_client: httpx.AsyncClient,
    admin_auth_headers: Dict[str, str],
    viewer_auth_headers: Dict[str, str],
    test_db_session: AsyncSession,
):
    """
    Integration Film CRUD Lifecycle:
    1. Create film as Admin -> 201 Created.
    2. Fetch film by ID -> 200 OK and match data.
    3. Update field as Admin -> 200 OK and verify persistence.
    4. Attempt deletion as Viewer -> 403 Forbidden.
    5. Delete film as Admin -> 200 OK.
    6. Confirm deleted film is absent from list response.
    """
    create_payload = {
        "title": "Dune: Part Two",
        "release_year": 2024,
        "genre": "Sci-Fi",
        "director": "Denis Villeneuve",
        "hero": "Timothée Chalamet",
    }

    # 1. Create Film as Admin
    create_res = await async_client.post(
        "/api/v1/films",
        json=create_payload,
        headers=admin_auth_headers,
    )
    assert create_res.status_code == 201
    created_data = create_res.json()
    film_id = created_data["id"]
    assert created_data["title"] == "Dune: Part Two"
    assert created_data["release_year"] == 2024
    assert created_data["director"] == "Denis Villeneuve"

    # 2. Fetch Film by ID
    get_res = await async_client.get(f"/api/v1/films/{film_id}")
    assert get_res.status_code == 200
    fetched_data = get_res.json()
    assert fetched_data["id"] == film_id
    assert fetched_data["title"] == "Dune: Part Two"
    assert fetched_data["hero"] == "Timothée Chalamet"

    # 3. Update field (director) as Admin
    update_payload = {"director": "Denis Villeneuve (Special Edition)"}
    patch_res = await async_client.patch(
        f"/api/v1/films/{film_id}",
        json=update_payload,
        headers=admin_auth_headers,
    )
    assert patch_res.status_code == 200
    updated_data = patch_res.json()
    assert updated_data["director"] == "Denis Villeneuve (Special Edition)"

    # Verify persistence by re-fetching
    verify_get = await async_client.get(f"/api/v1/films/{film_id}")
    assert verify_get.status_code == 200
    assert verify_get.json()["director"] == "Denis Villeneuve (Special Edition)"

    # 4. Attempt to delete as Viewer -> Must be rejected with 403 Forbidden
    viewer_delete_res = await async_client.delete(
        f"/api/v1/films/{film_id}",
        headers=viewer_auth_headers,
    )
    assert viewer_delete_res.status_code == 403
    assert "access_denied" in viewer_delete_res.text.lower() or "forbidden" in viewer_delete_res.text.lower()

    # Film must still exist after rejected deletion
    check_exists_res = await async_client.get(f"/api/v1/films/{film_id}")
    assert check_exists_res.status_code == 200

    # 5. Delete Film as Admin -> Permitted
    admin_delete_res = await async_client.delete(
        f"/api/v1/films/{film_id}",
        headers=admin_auth_headers,
    )
    assert admin_delete_res.status_code == 200

    # 6. Confirm deleted film is absent from list response
    list_res = await async_client.get("/api/v1/films")
    assert list_res.status_code == 200
    list_data = list_res.json()
    items = list_data.get("items", [])
    item_ids = [item["id"] for item in items]
    assert film_id not in item_ids


@pytest.mark.integration
async def test_duplicate_film_title_creation_fails(
    async_client: httpx.AsyncClient,
    admin_auth_headers: Dict[str, str],
    test_db_session: AsyncSession,
):
    """Integration: Attempting to create two films with the exact same title raises 409 Conflict."""
    film_payload = {
        "title": "Unique Film Title",
        "release_year": 2023,
        "genre": "Drama",
        "director": "Acclaimed Director",
        "hero": "Protagonist",
    }
    first_res = await async_client.post(
        "/api/v1/films",
        json=film_payload,
        headers=admin_auth_headers,
    )
    assert first_res.status_code == 201

    # Second attempt with identical title
    dup_res = await async_client.post(
        "/api/v1/films",
        json=film_payload,
        headers=admin_auth_headers,
    )
    assert dup_res.status_code == 409
    assert "already exists" in dup_res.text.lower()


@pytest.mark.integration
async def test_film_list_pagination_and_genre_filtering(
    async_client: httpx.AsyncClient,
    admin_auth_headers: Dict[str, str],
    test_db_session: AsyncSession,
):
    """Integration: Tests offset-based pagination and filtering by genre through API."""
    # Seed 3 films with different genres
    films_to_create = [
        {"title": "SciFi Master 1", "release_year": 2020, "genre": "Sci-Fi", "director": "Dir A", "hero": "Hero A"},
        {"title": "SciFi Master 2", "release_year": 2022, "genre": "Sci-Fi", "director": "Dir B", "hero": "Hero B"},
        {"title": "Comedy Classic", "release_year": 2021, "genre": "Comedy", "director": "Dir C", "hero": "Hero C"},
    ]
    for p in films_to_create:
        res = await async_client.post("/api/v1/films", json=p, headers=admin_auth_headers)
        assert res.status_code == 201

    # Filter by genre=Sci-Fi
    scifi_res = await async_client.get("/api/v1/films?genre=Sci-Fi&page=1&page_size=10")
    assert scifi_res.status_code == 200
    scifi_data = scifi_res.json()
    assert scifi_data["total"] == 2
    assert len(scifi_data["items"]) == 2
    for item in scifi_data["items"]:
        assert item["genre"] == "Sci-Fi"

    # Paginate page_size=1
    page1_res = await async_client.get("/api/v1/films?page=1&page_size=1")
    assert page1_res.status_code == 200
    page1_data = page1_res.json()
    assert len(page1_data["items"]) == 1
    assert page1_data["total"] == 3
