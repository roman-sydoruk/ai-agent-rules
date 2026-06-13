---
name: generate-endpoint-tests
description: Generate pytest tests for a FastAPI endpoint following this repo's conventions (async client, transactional test DB, happy-path + auth + validation + 404 cases). Use when the user asks to write or add tests for a route/endpoint.
---

# Generate Endpoint Tests

Produce `pytest` + `pytest-asyncio` tests for a FastAPI endpoint that match this repo's standards.

## Steps

1. **Locate the endpoint.** Identify the route function, its HTTP method, path, `response_model`,
   request schema, dependencies (auth, `get_db`), and the status codes it can raise.
2. **Reuse existing fixtures.** Search `tests/conftest.py` for an async HTTP client fixture
   (e.g. `client`) and a transactional DB/session fixture before inventing new ones. Do not create
   a second app instance or a real network client.
3. **Cover these cases at minimum:**
   - Happy path — valid input → expected status + response shape (assert the `response_model` fields).
   - Validation failure — malformed/missing body → `422`.
   - Not found — referencing a missing resource → `404`.
   - Auth — if the route depends on auth, one unauthorized (`401`/`403`) case.
4. **Honor the rules in `CLAUDE.md`:** use the async client (`await client.get(...)`), never hit a
   real external service (mock it), assert that sensitive fields (e.g. `hashed_password`) are
   **absent** from responses, and rely on the transactional fixture so tests don't leak state.
5. **Run them.** Execute `pytest <new test file> -q` and report real pass/fail output.

## Test skeleton

```python
import pytest
from fastapi import status

@pytest.mark.asyncio
async def test_get_user_happy_path(client, seed_user):
    resp = await client.get(f"/users/{seed_user.id}")
    assert resp.status_code == status.HTTP_200_OK
    body = resp.json()
    assert body["email"] == seed_user.email
    assert "hashed_password" not in body          # rule #3: no field leakage

@pytest.mark.asyncio
async def test_get_user_not_found(client):
    resp = await client.get("/users/999999")
    assert resp.status_code == status.HTTP_404_NOT_FOUND

@pytest.mark.asyncio
async def test_create_user_invalid_body(client):
    resp = await client.post("/users", json={"email": "not-an-email"})
    assert resp.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY
```

Adapt names to the actual endpoint; keep one assertion focus per test.
