---
name: generate-endpoint-tests
description: Generate pytest tests for a FastAPI endpoint following this repo's conventions (async client, mocked DB session — no database/Docker, happy-path + auth + validation + 404 cases). Use when the user asks to write or add tests for a route/endpoint.
---

# Generate Endpoint Tests

Produce `pytest` + `pytest-asyncio` tests for a FastAPI endpoint that match this repo's standards.

## Steps

1. **Locate the endpoint.** Identify the route function, its HTTP method, path, `response_model`,
   request schema, dependencies (auth, `get_db`), and the status codes it can raise.
2. **Reuse existing fixtures.** Search `tests/conftest.py` for the async HTTP client fixture
   (`client`) and the mocked-session fixture (`mock_session`, an `AsyncMock(spec=AsyncSession)`)
   before inventing new ones. Do not create a second app instance or a real network client.
3. **Cover these cases at minimum:**
   - Happy path — valid input → expected status + response shape (assert the `response_model` fields).
   - Validation failure — malformed/missing body → `422`.
   - Not found — referencing a missing resource → `404`.
   - Auth — if the route depends on auth, one unauthorized (`401`/`403`) case.
4. **Honor the rules in `CLAUDE.md`:** use the async client (`await client.get(...)`), never hit a
   real external service or database (program the `mock_session` instead), assert that sensitive
   fields (e.g. `hashed_password`) are **absent** from responses. No state leaks between tests —
   each gets a fresh mock.
5. **Run them.** Execute `pytest <new test file> -q` and report real pass/fail output.

## Test skeleton

`asyncio_mode=auto` is set, so no `@pytest.mark.asyncio` decorator is needed. Program the
`mock_session` for each case; the `client` fixture injects it via the `get_db` override.

```python
from fastapi import status

async def test_get_user_happy_path(client, mock_session):
    mock_session.get.return_value = make_user(email="ada@example.com")   # helper builds a User
    resp = await client.get("/users/1")
    assert resp.status_code == status.HTTP_200_OK
    body = resp.json()
    assert body["email"] == "ada@example.com"
    assert "hashed_password" not in body          # rule #3: no field leakage

async def test_get_user_not_found(client, mock_session):
    mock_session.get.return_value = None
    resp = await client.get("/users/999999")
    assert resp.status_code == status.HTTP_404_NOT_FOUND

async def test_create_user_201(client, mock_session):
    async def fake_refresh(obj):                  # POST: emulate server-generated fields
        obj.id = 1
        obj.created_at = datetime(2026, 1, 1, tzinfo=timezone.utc)
    mock_session.refresh.side_effect = fake_refresh
    resp = await client.post("/users", json={"email": "g@x.io", "full_name": "G", "password": "s"})
    assert resp.status_code == status.HTTP_201_CREATED

async def test_create_user_invalid_body(client):  # Pydantic rejects before any DB call
    resp = await client.post("/users", json={"email": "not-an-email"})
    assert resp.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY
```

For a **list** endpoint, the `Result` is synchronous — build it with `MagicMock`, not an
`AsyncMock` auto-child (whose `.scalars()` would return a coroutine):

```python
result = MagicMock()
result.scalars.return_value.all.return_value = [make_user(user_id=1), make_user(user_id=2)]
mock_session.execute.return_value = result
```

Adapt names to the actual endpoint; keep one assertion focus per test.
