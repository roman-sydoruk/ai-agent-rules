# Live Demo: fastapi-reviewer output on `bad_users.py`

This is the actual output from running the `fastapi-reviewer` subagent against the deliberately
rule-violating `examples/bad_users.py`. It demonstrates the ruleset is *enforceable*, not just
documentation — every one of the 10 rules was checked and the violations flagged with fixes.

> Reproduce: open this folder in Claude Code and run
> *"Use the fastapi-reviewer agent to review examples/bad_users.py"*.

---

🔴 **Rule 6** — `bad_users.py:13` — hardcoded connection string + credentials.
Fix: load `settings.database_url` from a `pydantic-settings` `Settings` object backed by env vars.

🔴 **Rule 4** — `bad_users.py:13-14` — `engine`/`session` created at module scope and shared
across all requests (connection leaks, `DetachedInstanceError`).
Fix: `async def get_db()` yielding a per-request session, injected via `Depends(get_db)`.

🔴 **Rule 2** — `bad_users.py:27` — f-string-built SQL → injection.
Fix: bound params `text("... :email", {"email": email})` or `select(User).where(User.email == email)`.

🔴 **Rule 1** — `bad_users.py:25` — blocking `requests.post(...)` inside `async def`, stalls the event loop.
Fix: injected `httpx.AsyncClient` + `await client.post(...)`.

🔴 **Rule 3** — `bad_users.py:31,33,39` — returns raw ORM/row objects, no `response_model`; leaks every column.
Fix: define `UserOut(BaseModel)` and set `response_model=UserOut` / `list[UserOut]`.

🔴 **Rule 5** — `bad_users.py:33` — HTTP 200 with `{"error": ...}` and leaked raw content.
Fix: `raise HTTPException(status.HTTP_404_NOT_FOUND, detail="User not found")`; log internals server-side.

🟡 **Rule 8** — `bad_users.py:38` — unbounded `SELECT * FROM users`, no pagination.
Fix: add `limit`/`offset` with a max page size.

🟡 **Rule 10** — `bad_users.py:17` — deprecated `@app.on_event("startup")`.
Fix: `lifespan` async context manager passed to `FastAPI(lifespan=...)`.

🟡 **Rule 7** — `bad_users.py:23` — `email` param unannotated, no return type; fails `mypy`.
Fix: `async def get_user(email: str, db: AsyncSession = Depends(get_db)) -> UserOut:`.

🟢 **Rule 9** — `bad_users.py:30-33` — `if user: ... else:` instead of a guard clause.
Fix: `if user is None: raise HTTPException(...)`, then return the user as the flat happy path.

---

**Verdict: BLOCKED.** Six 🔴 must-fix issues. Not mergeable until resolved.
