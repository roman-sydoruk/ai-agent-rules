"""Endpoint unit tests for the users API — mock the AsyncSession, no real database."""
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock

from fastapi import status
from httpx import AsyncClient

from app.models import User


def make_user(
    *,
    user_id: int = 1,
    email: str = "ada@example.com",
    full_name: str = "Ada Lovelace",
) -> User:
    """Build a fully-populated User the way a real query would return it."""
    return User(
        id=user_id,
        email=email,
        full_name=full_name,
        hashed_password="hashed::secret1",
        created_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
    )


async def test_health_ok(client: AsyncClient) -> None:
    resp = await client.get("/health")
    assert resp.status_code == status.HTTP_200_OK
    assert resp.json() == {"status": "ok"}


async def test_get_user_happy_path(client: AsyncClient, mock_session: AsyncMock) -> None:
    user = make_user()
    mock_session.get.return_value = user

    resp = await client.get(f"/users/{user.id}")

    assert resp.status_code == status.HTTP_200_OK
    body = resp.json()
    assert body["email"] == user.email
    assert body["full_name"] == user.full_name
    assert "hashed_password" not in body  # rule 3: sensitive field must never leak


async def test_get_user_not_found(client: AsyncClient, mock_session: AsyncMock) -> None:
    mock_session.get.return_value = None

    resp = await client.get("/users/999999")

    assert resp.status_code == status.HTTP_404_NOT_FOUND


async def test_list_users_happy_path(client: AsyncClient, mock_session: AsyncMock) -> None:
    users = [make_user(user_id=1), make_user(user_id=2, email="grace@example.com")]
    # execute() is awaited; its Result is synchronous, so build it with MagicMock
    # (an AsyncMock auto-child would make .scalars() return a coroutine).
    result = MagicMock()
    result.scalars.return_value.all.return_value = users
    mock_session.execute.return_value = result

    resp = await client.get("/users")

    assert resp.status_code == status.HTTP_200_OK
    body = resp.json()
    assert [u["email"] for u in body] == [u.email for u in users]
    assert all("hashed_password" not in u for u in body)  # rule 3


async def test_create_user_201(client: AsyncClient, mock_session: AsyncMock) -> None:
    # The handler builds the User and calls db.refresh(user) to load server-generated
    # fields; emulate that by populating them as a side-effect.
    async def fake_refresh(obj: User) -> None:
        obj.id = 1
        obj.created_at = datetime(2026, 1, 1, tzinfo=timezone.utc)

    mock_session.refresh.side_effect = fake_refresh

    payload = {
        "email": "grace@example.com",
        "full_name": "Grace Hopper",
        "password": "s3cret",
    }
    resp = await client.post("/users", json=payload)

    assert resp.status_code == status.HTTP_201_CREATED
    body = resp.json()
    assert body["email"] == payload["email"]
    assert body["full_name"] == payload["full_name"]
    assert "id" in body and "created_at" in body
    assert "hashed_password" not in body  # rule 3: sensitive field must never leak
    assert "password" not in body
    mock_session.commit.assert_awaited_once()


async def test_create_user_invalid_email(client: AsyncClient) -> None:
    payload = {"email": "not-an-email", "full_name": "Nope", "password": "x"}
    resp = await client.post("/users", json=payload)
    assert resp.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY
