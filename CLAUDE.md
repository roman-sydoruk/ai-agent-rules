# Project: FastAPI + Postgres API

This is a Python REST API built with **FastAPI**, **SQLAlchemy (async)**, and **Postgres**.
The rules below are the coding standards for this repo. Follow them when writing, editing,
or reviewing code. Each rule states the convention, *why* it matters, and a quick example.

> Tone: these are balanced rules — the "always/never" ones are hard requirements; the rest
> are strong defaults you may deviate from only with a stated reason.

---

## Working principles (how to approach any task)

These govern *how you work*, before any stack-specific rule applies. *(Adapted from the
karpathy-style `CLAUDE.md` in multica-ai/andrej-karpathy-skills.)*

- **Think before coding.** State your assumptions explicitly. If the request is ambiguous or you're
  uncertain about a tradeoff, ask rather than guessing — surface confusion instead of hiding it.
- **Simplicity first.** Build only what was requested; no speculative features or abstractions. If
  you wrote 200 lines and it could be 50, rewrite it.
- **Surgical changes.** Touch only what the task requires. Preserve the surrounding style and don't
  refactor unrelated code unless asked. Clean up your own mess, not the whole file.
- **Goal-driven execution.** Define a verifiable success criterion before starting. For a bug, write
  a test that reproduces it, then make it pass — don't declare done against a vague objective.

> Apply judgment: trivial, unambiguous tasks don't need a ceremony of assumption-stating. The point
> is to favor a moment of caution over a confident wrong turn.

---

## 1. Never block the event loop inside `async def`

FastAPI route handlers and dependencies run on the async event loop. A single blocking call
(sync DB driver, `requests`, `time.sleep`, heavy CPU work) stalls **every** concurrent request,
not just the current one. This is the #1 cause of mysterious latency in FastAPI services.

- **Always** use async I/O: `httpx.AsyncClient` (not `requests`), `await asyncio.sleep()` (not `time.sleep`),
  async SQLAlchemy / `asyncpg` (not `psycopg2` sync calls).
- If you *must* call blocking code, push it off the loop with `await run_in_threadpool(...)` /
  `asyncio.to_thread(...)`.

```python
# ❌ blocks the whole event loop
@app.get("/rates")
async def rates():
    return requests.get("https://api.example.com/rates").json()

# ✅
@app.get("/rates")
async def rates(client: httpx.AsyncClient = Depends(get_client)):
    resp = await client.get("https://api.example.com/rates")
    return resp.json()
```

## 2. Parameterize every query — never build SQL with string formatting

f-strings / `.format()` / `%` interpolation into SQL is a SQL-injection hole. Use SQLAlchemy
expression constructs, or bound parameters with `text()`.

```python
# ❌ injectable
await db.execute(text(f"SELECT * FROM users WHERE email = '{email}'"))

# ✅ bound parameter
await db.execute(text("SELECT * FROM users WHERE email = :email"), {"email": email})
# ✅ or ORM
await db.execute(select(User).where(User.email == email))
```

## 3. Pydantic schemas live at the API boundary — don't leak ORM models

Define separate Pydantic request/response models. **Never** return a SQLAlchemy ORM object
directly and **never** accept a raw `dict` as the request body. Set `response_model` on every
route so responses are validated and over-posting / field leakage (e.g. `hashed_password`)
is impossible.

```python
class UserOut(BaseModel):           # no password, no internal columns
    id: int
    email: EmailStr
    model_config = ConfigDict(from_attributes=True)

@app.get("/users/{id}", response_model=UserOut)   # ✅ explicit response contract
async def get_user(id: int, db: AsyncSession = Depends(get_db)):
    ...
```

## 4. Get the DB session through dependency injection — one session per request

Acquire the `AsyncSession` via `Depends(get_db)`. Never create a session (or engine) at module
level or share one across requests. The dependency owns the session lifecycle (commit/rollback/close).
This avoids leaked connections and "DetachedInstanceError" from accessing objects after the session closed.

```python
async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with async_session_maker() as session:
        yield session   # closed automatically when the request ends
```

## 5. Use correct HTTP status codes and never leak internals in errors

Signal failure by raising `HTTPException` with the right status — don't return `200` with an
`{"error": ...}` body. Use `fastapi.status` constants, not magic numbers. Error responses sent to
clients must not contain stack traces, SQL, or raw exception strings; log those server-side instead.

```python
# ❌
if not user:
    return {"error": "not found"}        # still HTTP 200

# ✅
if not user:
    raise HTTPException(status.HTTP_404_NOT_FOUND, detail="User not found")
```

## 6. Configuration and secrets come from the environment, never hardcoded

Connection strings, API keys, and tunables load through a `pydantic-settings` `Settings` object
backed by env vars. No literals like `postgresql://user:pass@host/db` or API keys in source — not
even in defaults committed to git.

```python
class Settings(BaseSettings):
    database_url: str
    jwt_secret: str
    model_config = SettingsConfigDict(env_file=".env")

settings = Settings()   # raises loudly if a required var is missing
```

## 7. Full type hints on every signature

Annotate all function parameters and return types. FastAPI *derives* request validation, docs,
and serialization from these hints, so they are functional, not cosmetic. New/changed code must
pass `ruff` and `mypy` clean.

```python
async def list_orders(user_id: int, limit: int = 50) -> list[OrderOut]: ...
```

## 8. Schema changes go through Alembic migrations — and paginate list endpoints

- Never call `Base.metadata.create_all()` in app startup or request code to change schema; generate
  an Alembic migration and review the autogenerated diff. Never edit a migration that's already been applied.
- List endpoints must paginate (`limit`/`offset` or keyset) and have a sane max page size — never
  `SELECT *` an unbounded table into a response. Watch for N+1 loads; eager-load relationships
  with `selectinload()` / `joinedload()` when you'll access them.

## 9. Fail fast with guard clauses — keep the happy path last

Handle errors and edge cases at the *top* of a function with early returns/raises. Avoid deep
`if/else` nesting and unnecessary `else` after a return. The successful path reads as a flat
sequence at the end of the function. *(Imported from awesome-cursorrules `py-fast-api`.)*

```python
# ❌ happy path buried in nesting
async def publish(post_id: int, db: AsyncSession) -> PostOut:
    post = await db.get(Post, post_id)
    if post:
        if not post.published:
            post.published = True
            await db.commit()
            return post
        else:
            raise HTTPException(status.HTTP_409_CONFLICT, "Already published")
    else:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Not found")

# ✅ guards first, happy path last
async def publish(post_id: int, db: AsyncSession) -> PostOut:
    post = await db.get(Post, post_id)
    if post is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Not found")
    if post.published:
        raise HTTPException(status.HTTP_409_CONFLICT, "Already published")
    post.published = True
    await db.commit()
    return post
```

## 10. Use `lifespan` for startup/shutdown, and middleware for cross-cutting concerns

Manage resources that live for the app's lifetime (DB engine, HTTP client pools, caches) with a
`lifespan` async context manager — **not** the deprecated `@app.on_event("startup"/"shutdown")`.
Put logging, request IDs, and error monitoring in middleware rather than repeating them in every
handler. *(Imported from awesome-cursorrules `py-fast-api`.)*

```python
@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    app.state.http = httpx.AsyncClient()      # opened once
    yield
    await app.state.http.aclose()             # closed on shutdown

app = FastAPI(lifespan=lifespan)
```

---

### Naming conventions *(imported from awesome-cursorrules `py-fast-api`)*
- Booleans and predicates use auxiliary verbs: `is_active`, `has_permission`, `should_retry`.
- Modules/files are `lower_snake_case.py`; classes are `PascalCase`; functions/vars are `snake_case`.

> **Rejected on purpose:** the source file's "avoid classes; prefer functional/declarative" guidance
> is *not* adopted here — it conflicts with idiomatic FastAPI (Pydantic schemas, SQLAlchemy models,
> and the `Settings` object are all classes). Keep classes where the framework expects them.

---

## Testing conventions

How tests are written and run in this repo. The `generate-endpoint-tests` skill emits
tests in exactly this style — invoke it (or follow these rules by hand) when adding
coverage for a route.

- **Layout.** Tests live in `tests/`, files named `test_*.py`, one module per router/resource
  (e.g. `tests/test_users.py`). Shared fixtures go in `tests/conftest.py`.

- **No database — mock the session.** These are **unit tests only**: there is **no real
  database, no Postgres, and no Docker**. Never connect to the dev/prod DB and never spin up
  a container for the suite. Override the `get_db` dependency to yield an
  `AsyncMock(spec=AsyncSession)` and program its return values per test. Because nothing
  touches a real schema, rule 8 (Alembic) simply doesn't apply to tests.

  ```python
  mock_session.get.return_value = make_user()       # GET /users/{id}: found
  mock_session.get.return_value = None              # → 404

  result = MagicMock()                              # GET /users (list): the Result is
  result.scalars.return_value.all.return_value = [...]  # synchronous — use MagicMock, not
  mock_session.execute.return_value = result        # an AsyncMock auto-child (a coroutine)

  async def fake_refresh(obj): obj.id = 1; obj.created_at = ...   # POST /users: emulate the
  mock_session.refresh.side_effect = fake_refresh                # server-generated fields
  ```

- **Isolation — a fresh mock per test.** Each test gets its own `AsyncMock` with no shared
  state, so tests are isolated by construction — there is no transaction to roll back and no
  test may depend on another's data. Build a small `make_user(...)` helper for fully-populated
  ORM objects instead of repeating constructors across tests.

- **Async + in-process HTTP.** Use `pytest-asyncio` in `asyncio_mode=auto` (no per-test
  `@pytest.mark.asyncio` needed). Drive the API with `httpx.AsyncClient` over `ASGITransport`
  against the in-process `app` — **never** a real network port or external service (rule 1).

- **Dependency override.** Override the `get_db` dependency to yield the test's mock session,
  so every handler under test uses the mock instead of a real session:

  ```python
  async def override_get_db() -> AsyncGenerator[AsyncSession, None]:
      yield mock_session
  app.dependency_overrides[get_db] = override_get_db   # cleared on teardown
  ```

- **Cases per endpoint.** Cover, at minimum: happy path (assert status **and** response-model
  shape), validation failure → `422`, not-found → `404`, and — once a route has auth — one
  unauthorized (`401`/`403`) case.

- **Security assertion (rule 3).** Every response-body assertion must verify sensitive fields
  are absent, e.g. `assert "hashed_password" not in body`.

- **Reporting.** Run `pytest -q` and report the real pass/fail output — never claim a green
  run you didn't execute.

---

### Workflow expectations
- After changing code, run `ruff check .`, `mypy .`, and `pytest` before declaring done. Report real results.
- Tests follow the **Testing conventions** section above (`pytest` + `pytest-asyncio`, a mocked
  `AsyncSession` — no database, no Docker).
- Keep functions small and single-purpose; prefer composition over deeply nested conditionals.
