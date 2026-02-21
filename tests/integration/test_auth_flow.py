"""
tests/integration/test_auth_flow.py
-------------------------------------
Integration tests for the full payment → signup → login flow.
"""
import uuid
from unittest.mock import AsyncMock, patch

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.all_models import Course, User
from app.repositories.user_repository import UserRepository


async def _create_published_course(db: AsyncSession) -> Course:
    course = Course(
        id=uuid.uuid4(),
        title="Python for Beginners",
        slug="python-beginners",
        price=999.00,
        currency="INR",
        is_published=True,
    )
    db.add(course)
    await db.flush()
    return course


@pytest.mark.asyncio
async def test_list_courses_public(client: AsyncClient, db_session: AsyncSession):
    """Unauthenticated users can list courses."""
    await _create_published_course(db_session)
    response = await client.get("/api/v1/courses")
    assert response.status_code == 200
    data = response.json()
    assert len(data) >= 1
    assert data[0]["title"] == "Python for Beginners"


@pytest.mark.asyncio
async def test_signup_without_purchase_fails(client: AsyncClient):
    """Signup should fail if no purchase exists for the email."""
    response = await client.post(
        "/api/v1/auth/signup",
        json={
            "email": "newuser@example.com",
            "full_name": "New User",
            "password": "SecurePass1",
        },
    )
    assert response.status_code == 403
    assert response.json()["error_code"] == "NO_PURCHASE"


@pytest.mark.asyncio
async def test_login_with_invalid_credentials(client: AsyncClient):
    """Login should return 401 for wrong credentials."""
    response = await client.post(
        "/api/v1/auth/login",
        json={"email": "nobody@example.com", "password": "wrongpass"},
    )
    assert response.status_code == 401
    assert response.json()["error_code"] == "INVALID_CREDENTIALS"


@pytest.mark.asyncio
async def test_full_purchase_signup_login_flow(
    client: AsyncClient, db_session: AsyncSession
):
    """
    Full happy path:
    1. Stub user created by payment webhook (signup_allowed=True)
    2. User completes signup
    3. User logs in and gets tokens
    4. User accesses protected endpoint
    """
    # Simulate payment webhook effect: create stub user
    user_repo = UserRepository(db_session)
    stub_user = await user_repo.create_user(
        email="test@example.com",
        full_name="",
        signup_allowed=True,
    )
    await db_session.commit()

    # Step 2: Complete signup
    signup_resp = await client.post(
        "/api/v1/auth/signup",
        json={
            "email": "test@example.com",
            "full_name": "Test User",
            "password": "SecurePass1",
        },
    )
    assert signup_resp.status_code == 201
    tokens = signup_resp.json()
    assert "access_token" in tokens

    # Step 3: Login
    login_resp = await client.post(
        "/api/v1/auth/login",
        json={"email": "test@example.com", "password": "SecurePass1"},
    )
    assert login_resp.status_code == 200
    login_tokens = login_resp.json()

    # Step 4: Access /me
    me_resp = await client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {login_tokens['access_token']}"},
    )
    assert me_resp.status_code == 200
    assert me_resp.json()["email"] == "test@example.com"


@pytest.mark.asyncio
async def test_protected_route_without_token(client: AsyncClient):
    """Protected routes reject requests without a token."""
    response = await client.get("/api/v1/student/courses")
    assert response.status_code == 401