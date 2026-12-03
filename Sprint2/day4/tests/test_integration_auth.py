"""
Integration Tests: Authentication & User Lifecycle.

Tests full request lifecycle: user registration, login, token issuance,
token validation, and authenticated endpoint access using the isolated
test database and httpx.AsyncClient.
"""

import pytest
import httpx
from sqlalchemy.ext.asyncio import AsyncSession


@pytest.mark.integration
async def test_user_registration_login_and_authenticated_access(
    async_client: httpx.AsyncClient,
    test_db_session: AsyncSession,
):
    """
    Integration Lifecycle:
    1. Register user via POST /api/v1/auth/register.
    2. Log in with credentials via POST /api/v1/auth/login.
    3. Assert token structure (access_token, refresh_token, token_type).
    4. Access protected endpoint GET /api/v1/me using the returned token.
    """
    register_payload = {
        "username": "cinephile_test",
        "email": "cinephile@example.com",
        "password": "SecurePassword123!",
        "role": "viewer",
    }

    # Step 1: Register User
    reg_response = await async_client.post("/api/v1/auth/register", json=register_payload)
    assert reg_response.status_code == 201
    user_data = reg_response.json()
    assert user_data["username"] == "cinephile_test"
    assert user_data["email"] == "cinephile@example.com"
    assert user_data["role"] == "viewer"
    assert "id" in user_data

    # Step 2: Login with credentials
    login_payload = {
        "username": "cinephile_test",
        "password": "SecurePassword123!",
    }
    login_response = await async_client.post("/api/v1/auth/login", json=login_payload)
    assert login_response.status_code == 200
    token_data = login_response.json()

    # Step 3: Check expected token structure
    assert "access_token" in token_data
    assert "refresh_token" in token_data
    assert token_data["token_type"].lower() == "bearer"
    access_token = token_data["access_token"]
    refresh_token = token_data["refresh_token"]
    assert isinstance(access_token, str) and len(access_token) > 20
    assert isinstance(refresh_token, str) and len(refresh_token) > 20

    # Step 4: Use returned token to access protected GET /api/v1/me
    auth_headers = {"Authorization": f"Bearer {access_token}"}
    me_response = await async_client.get("/api/v1/me", headers=auth_headers)
    assert me_response.status_code == 200
    me_data = me_response.json()
    assert me_data["id"] == user_data["id"]
    assert me_data["username"] == "cinephile_test"
    assert me_data["role"] == "viewer"


@pytest.mark.integration
async def test_protected_access_rejected_without_token(
    async_client: httpx.AsyncClient,
):
    """Integration: Requests to authenticated endpoints without an Authorization header fail with 401."""
    response = await async_client.get("/api/v1/me")
    assert response.status_code == 401
    assert "missing" in response.text.lower() or "token" in response.text.lower()


@pytest.mark.integration
async def test_protected_access_rejected_with_invalid_token(
    async_client: httpx.AsyncClient,
):
    """Integration: Requests to authenticated endpoints with a forged or invalid token fail with 401."""
    headers = {"Authorization": "Bearer this.is.a.completely.invalid.token"}
    response = await async_client.get("/api/v1/me", headers=headers)
    assert response.status_code == 401


@pytest.mark.integration
async def test_login_with_incorrect_password_fails(
    async_client: httpx.AsyncClient,
    test_db_session: AsyncSession,
):
    """Integration: Login attempts with incorrect password are rejected with 401."""
    # First register user
    register_payload = {
        "username": "user_for_login_fail",
        "email": "loginfail@example.com",
        "password": "CorrectPassword123!",
        "role": "viewer",
    }
    reg_response = await async_client.post("/api/v1/auth/register", json=register_payload)
    assert reg_response.status_code == 201

    # Attempt login with wrong password
    bad_login = {
        "username": "user_for_login_fail",
        "password": "WrongPassword!",
    }
    response = await async_client.post("/api/v1/auth/login", json=bad_login)
    assert response.status_code == 401

