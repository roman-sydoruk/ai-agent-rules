"""Shared pytest fixtures: a mocked AsyncSession injected via dependency override.

These are *unit* tests — no database, no Docker, no Postgres. The `get_db` dependency is
overridden to yield an ``AsyncMock(spec=AsyncSession)``; each test programs that mock's
return values (``.get``, ``.execute``, ``.refresh`` …). Tests are therefore isolated by
construction — every test gets a fresh mock with no shared state, so there is no
transaction to roll back.
"""
from collections.abc import AsyncGenerator
from unittest.mock import AsyncMock

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.main import app


@pytest.fixture
def mock_session() -> AsyncMock:
    """A stand-in AsyncSession. Tests set ``.get`` / ``.execute`` / ``.refresh`` behavior.

    With ``spec=AsyncSession`` the async methods (``get``, ``execute``, ``commit``,
    ``refresh``) become awaitable mocks, while the synchronous ``add`` becomes a no-op
    ``MagicMock`` — matching how the handlers call them.
    """
    return AsyncMock(spec=AsyncSession)


@pytest_asyncio.fixture
async def client(mock_session: AsyncMock) -> AsyncGenerator[AsyncClient, None]:
    """Async HTTP client wired to the in-process app, with ``get_db`` mocked.

    The real engine in ``app.db`` is created lazily and never connects, because the
    dependency override means ``async_session_maker`` is never used.
    """

    async def override_get_db() -> AsyncGenerator[AsyncSession, None]:
        yield mock_session

    app.dependency_overrides[get_db] = override_get_db
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
    app.dependency_overrides.clear()
