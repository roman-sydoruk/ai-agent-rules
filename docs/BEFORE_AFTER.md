# Before / After: How the Ruleset Changes the Agent's Suggestions

Each section shows a typical prompt, what a coding agent tends to produce **without** any rules
(generic, "it runs" code), and what it produces **with** `CLAUDE.md` loaded. The relevant rule
number is noted.

---

## Example 1 — "Add an endpoint that fetches exchange rates from an external API"
**Rule 1: never block the event loop**

**Before**
```python
import requests

@app.get("/rates")
async def rates():
    r = requests.get("https://api.example.com/rates")   # blocks the event loop
    return r.json()
```

**After**
```python
import httpx

@app.get("/rates", response_model=RatesOut)
async def rates(client: httpx.AsyncClient = Depends(get_client)) -> RatesOut:
    resp = await client.get("https://api.example.com/rates")
    resp.raise_for_status()
    return RatesOut(**resp.json())
```
*Why it's better:* one slow upstream call no longer freezes all concurrent requests; the response
is typed and validated.

---

## Example 2 — "Look up a user by email"
**Rule 2: parameterize queries**

**Before**
```python
async def get_user(email: str, db):
    return await db.execute(text(f"SELECT * FROM users WHERE email = '{email}'"))
```

**After**
```python
async def get_user(email: str, db: AsyncSession) -> User | None:
    result = await db.execute(select(User).where(User.email == email))
    return result.scalar_one_or_none()
```
*Why it's better:* closes the SQL-injection hole and returns a typed result instead of a raw cursor.

---

## Example 3 — "Return the user profile"
**Rule 3 + 5: schema boundary, status codes, no field leakage**

**Before**
```python
@app.get("/users/{id}")
async def get_user(id: int, db = Depends(get_db)):
    user = await db.get(User, id)
    if not user:
        return {"error": "not found"}     # HTTP 200 with an error body
    return user                            # leaks hashed_password, internal columns
```

**After**
```python
class UserOut(BaseModel):
    id: int
    email: EmailStr
    model_config = ConfigDict(from_attributes=True)

@app.get("/users/{id}", response_model=UserOut)
async def get_user(id: int, db: AsyncSession = Depends(get_db)) -> UserOut:
    user = await db.get(User, id)
    if user is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="User not found")
    return user   # serialized through UserOut — password never leaves the service
```
*Why it's better:* correct 404, and `response_model` guarantees sensitive columns can't leak.

---

## Example 4 — "Set up the database connection"
**Rule 4 + 6: session via DI, config from env**

**Before**
```python
engine = create_async_engine("postgresql+asyncpg://admin:hunter2@localhost/app")
session = AsyncSession(engine)          # one global session shared by every request

@app.get("/items")
async def items():
    return (await session.execute(select(Item))).scalars().all()
```

**After**
```python
# settings.py
class Settings(BaseSettings):
    database_url: str
    model_config = SettingsConfigDict(env_file=".env")

settings = Settings()
engine = create_async_engine(settings.database_url)
async_session_maker = async_sessionmaker(engine, expire_on_commit=False)

async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with async_session_maker() as session:
        yield session

@app.get("/items", response_model=list[ItemOut])
async def items(db: AsyncSession = Depends(get_db)) -> list[ItemOut]:
    return (await db.execute(select(Item))).scalars().all()
```
*Why it's better:* no hardcoded credentials, and each request gets an isolated session that's
cleanly closed — no shared-session race conditions or leaked connections.

---

## Example 5 — "List all orders"
**Rule 8: paginate, avoid N+1**

**Before**
```python
@app.get("/orders")
async def orders(db = Depends(get_db)):
    rows = (await db.execute(select(Order))).scalars().all()   # unbounded
    return [{"id": o.id, "items": o.items} for o in rows]      # lazy-loads items per row → N+1
```

**After**
```python
@app.get("/orders", response_model=list[OrderOut])
async def orders(
    limit: int = Query(50, le=100),
    offset: int = 0,
    db: AsyncSession = Depends(get_db),
) -> list[OrderOut]:
    stmt = (
        select(Order)
        .options(selectinload(Order.items))   # one extra query, not N
        .limit(limit)
        .offset(offset)
    )
    return (await db.execute(stmt)).scalars().all()
```
*Why it's better:* bounded page size protects the DB and the response payload; `selectinload`
collapses the N+1 into a single batched query.

---

## Example 6 — "Mark a post as published"
**Rule 9: guard clauses, happy path last**

**Before**
```python
@app.post("/posts/{id}/publish")
async def publish(id: int, db = Depends(get_db)):
    post = await db.get(Post, id)
    if post:
        if not post.published:
            post.published = True
            await db.commit()
            return post
        else:
            return {"error": "already published"}
    else:
        return {"error": "not found"}
```

**After**
```python
@app.post("/posts/{id}/publish", response_model=PostOut)
async def publish(id: int, db: AsyncSession = Depends(get_db)) -> PostOut:
    post = await db.get(Post, id)
    if post is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Post not found")
    if post.published:
        raise HTTPException(status.HTTP_409_CONFLICT, "Already published")
    post.published = True
    await db.commit()
    return post
```
*Why it's better:* edge cases are handled and exited up front, so the success path is a flat,
readable sequence instead of being buried two levels deep — and failures now return real status codes.

---

## Example 7 — "Open a shared HTTP client when the app starts"
**Rule 10: lifespan over deprecated startup/shutdown events**

**Before**
```python
@app.on_event("startup")          # deprecated in modern FastAPI
async def startup():
    global client
    client = httpx.AsyncClient()

@app.on_event("shutdown")
async def shutdown():
    await client.aclose()
```

**After**
```python
@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    app.state.http = httpx.AsyncClient()
    yield
    await app.state.http.aclose()

app = FastAPI(lifespan=lifespan)
```
*Why it's better:* uses the non-deprecated API, keeps setup and teardown of the same resource
side-by-side, and avoids module-level globals.

---

## How to test that the rules actually work

1. Open this repo in Claude Code (so `CLAUDE.md` auto-loads as project memory).
2. Ask: *"Add a GET /users/{id} endpoint backed by Postgres."* Observe that the output already
   uses `response_model`, `Depends(get_db)`, and a proper 404 — without you asking.
3. Run the reviewer subagent on a deliberately bad file:
   *"Use the fastapi-reviewer agent to review app/routes/users.py"* and confirm it flags the
   blocking call / string-built SQL / leaked model.
4. Ask: *"Write tests for the /users endpoint"* — the `generate-endpoint-tests` skill should
   produce async tests with happy-path, 404, and 422 cases.
