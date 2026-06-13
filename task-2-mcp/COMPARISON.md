# MCP Server Comparison — Postgres MCP vs Postman MCP

**Context:** evaluating MCP servers for a **Python · FastAPI · async SQLAlchemy · Postgres**
backend (headless API, no UI).

> **Testing status — read first.**
> - **Postgres MCP** was **live-tested** against a seeded Postgres + running FastAPI app (`demo-app/`);
>   the transcripts below are real captured output.
> - **Postman MCP** was **installed and verified to launch**, but **not live-tested** — it requires a
>   `POSTMAN_API_KEY` tied to a Postman account, which wasn't available for this exercise. Its section
>   is based on the official README + the install behavior I *did* verify, with interactions marked
>   *(not executed)*. No output is fabricated.
> - An earlier round tested **Fetch MCP** (`mcp-server-fetch`); it was removed and replaced with
>   Postman MCP because (a) it's GET-only — not an API-testing tool — and (b) it largely duplicates
>   Claude Code's built-in `WebFetch`. See "Why Fetch was dropped" below.

| | **Postgres MCP** | **Postman MCP** |
|---|---|---|
| Package | `postgres-mcp` (crystaldba, "Postgres MCP Pro") | `@postman/postman-mcp-server` (official) |
| Version | 1.27.2 | latest (npm) |
| Language / run | Python, `uvx --python 3.12 postgres-mcp` | Node, `npx @postman/postman-mcp-server [--full]` |
| Transport | stdio (and SSE) | stdio (local) / HTTP (remote `mcp.postman.com`) |
| Auth | DB connection string | **`POSTMAN_API_KEY` required** (Postman account) |
| # tools exposed | 9 | ~minimal set (default) / **100+ with `--full`** |
| Role in workflow | Talk to the database | Manage Postman cloud resources (collections, specs, envs) |
| Tested live here? | ✅ yes | ⚠️ no (no API key) |

> **Why these two (and not Playwright/Chrome DevTools):** the service is UI-less. Browser-automation
> MCPs were *evaluated and rejected* — pointing a browser at a JSON API just renders raw JSON; the
> browser tools (click, snapshot, screenshot) have nothing to act on. They'd earn their place only
> once a frontend exists.

---

## 1. Postgres MCP (`postgres-mcp`)

### What it does well
- **Rich, DB-aware toolset (9 tools)**, not just a raw query pipe: `list_schemas`, `list_objects`,
  `get_object_details`, `execute_sql`, `explain_query`, `analyze_db_health`, `analyze_workload_indexes`,
  `analyze_query_indexes`, `get_top_queries`.
- **Read-only safety via `--access-mode restricted`** — write statements are rejected before
  execution. Verified: a `DELETE` was blocked and the row count stayed at 4. This is exactly the
  guardrail you want when an agent has DB access.
- **`explain_query` returns the real planner output** in a compact form — genuinely useful for the
  kind of N+1 / index questions our Task 1 rule 8 cares about.
- **Structured results** (`structuredContent` alongside text), so a model gets clean rows.

### Limitations
- **Needs Python 3.12** — default `uvx` (Python 3.14) failed to build its `pglast` dependency; had
  to pin `--python 3.12`. A real onboarding gotcha worth documenting.
- **Connection string in the launch args** — if put directly in `.mcp.json`, that's a committed
  secret (violates our own rule 6). Mitigated here with `${DATABASE_URL:-...}` env expansion.
- Heavier dependency tree (psycopg, pglast, openai, cryptography → 63 packages); first install ~6s + downloads.
- `restricted` mode is statement-validation based, not a substitute for a properly-scoped read-only
  DB role for anything sensitive.

### Recommended use cases
- Letting the agent **inspect schema and data** while writing/reviewing code ("what columns does
  `users` have?", "show me 5 sample rows").
- **Debugging query plans** (`explain_query`) and **index/health analysis** during perf work.
- Read-only data exploration in dev/staging. Keep it `restricted`; never point it at prod with
  `unrestricted`.

### Example interactions (captured)
```text
### connected: postgres-mcp v1.27.2 (protocol 2024-11-05) — 9 tools

CALL execute_sql({"sql": "SELECT id, email, full_name FROM users ORDER BY id"})
RESULT → [{'id': 1, 'email': 'ada@example.com', 'full_name': 'Ada Lovelace'},
          {'id': 2, 'email': 'alan@example.com', 'full_name': 'Alan Turing'},
          {'id': 3, 'email': 'grace@example.com', 'full_name': 'Grace Hopper'},
          {'id': 4, 'email': 'linus@example.com', 'full_name': 'Linus Torvalds'}]

CALL explain_query({"sql": "SELECT * FROM users WHERE email = 'ada@example.com'"})
RESULT → "→ Index Scan (Cost: 0.15..8.17) on users [Rows: 1]"     # uses the email index

CALL execute_sql({"sql": "DELETE FROM users WHERE id = 1"})          # write attempt
RESULT → "Error: Error validating query: DELETE FROM users WHERE id = 1"   # blocked by restricted mode
         (row count still 4 afterwards ✓)
```

---

## 2. Postman MCP (`@postman/postman-mcp-server`)

> **What it's actually for (read this first):** despite the "API testing" reputation, the Postman MCP
> server is a **Postman-platform management tool**, not a generic HTTP client. It wraps the **Postman
> API** so a model can CRUD your Postman *cloud resources* — collections, workspaces, environments,
> API specs — and generate code from them. Per the official README it ships a small **default
> (minimal)** toolset, or **100+ tools with `--full`**. Crucially, **the README documents no tool that
> sends an ad-hoc HTTP request or runs a collection against a live endpoint.**

### Verified locally (without an API key)
- Package resolves and runs: `npx @postman/postman-mcp-server`.
- It **hard-requires `POSTMAN_API_KEY`** — even `--help` aborts without it:
  `Invalid environment variables ... POSTMAN_API_KEY: { _errors: [ 'Required' ] }`. So there is **no
  unauthenticated mode** and no way to test it further without a Postman account.

### What it does well (per docs)
- **Deep Postman-platform integration** — manage collections, workspaces, environments, mocks,
  monitors, and API specs directly; `--full` exposes 100+ operations.
- **Two transports**: local stdio (API-key auth) or a hosted remote server (`mcp.postman.com`, OAuth).
- Good fit if your team already lives in Postman and wants the agent to **author/maintain collections
  and specs** as part of a workflow.

### Limitations (important for *our* "test my API" goal)
- **Not a request runner.** It manages Postman *resources*; the README lists no "send request" /
  "run collection" tool. So it **does not** directly fire a `POST /users` at `localhost:8000` and show
  you the response — which is exactly what we hoped a "Postman" MCP would do. (The local server exists
  partly so any future localhost-reaching features have network access the remote server lacks.)
- **Account + key required** — a hard dependency on a Postman cloud account; nothing works offline.
- **Cloud-state side effects** — `--full` can *create/modify* real collections/workspaces in your
  account, so it needs the same "agent has write access" caution as an unrestricted DB.
- **Heavier stack** (Node, many transitive deps; several deprecation warnings on install).

### Recommended use cases
- Teams **standardized on Postman** who want the agent to keep collections/specs in sync with code.
- **Generating client code** from existing collections.
- **Not** the tool for "exercise my local FastAPI endpoints" — for that, use `httpx`/`curl` directly,
  the Postman *desktop app* runner, or a generic HTTP-request MCP. This is the key expectation-reset.

### Example interactions *(NOT executed — no `POSTMAN_API_KEY`)*
A ready-to-run spec lives at `postman_spec.json`. With a key exported, the test would be:
```text
# POSTMAN_API_KEY=PMAK-... python3 mcp_driver.py postman_spec.json   (not run here)

EXPECTED connect: postman-mcp-server — tools/list shows ~100+ tools in --full mode
EXPECTED CALL: a workspace/collection listing tool  → returns the account's workspaces
EXPECTED GAP:  searching tools/list for a "send request / run" tool → none documented,
               confirming Postman MCP manages resources rather than testing endpoints
```
> Only the *install/auth* facts above were verified live; everything in this block is the documented
> expectation, deliberately left unexecuted rather than fabricated.

### Why Fetch was dropped
The previously-tested **Fetch MCP** (`mcp-server-fetch`) was removed because: it's **GET-only**
(schema is just `{url, max_length, start_index, raw}` — no method/headers/body, so no POST or auth),
it treats JSON as a fallback ("cannot be simplified to markdown"), and it **duplicates Claude Code's
built-in `WebFetch`**. Lesson kept for the verdict: *check whether an MCP duplicates a built-in tool
before adding it.*

---

## Verdict / recommendation for this workflow

| Need | Use |
|------|-----|
| Inspect schema / sample data / query plans while coding | **Postgres MCP** (restricted) — keep it |
| Keep Postman collections/specs in sync with code; generate client code | **Postman MCP** (`--full`, with account) |
| **Actually fire requests at my local FastAPI endpoints** (POST, headers, assert body) | **Neither MCP** — use `httpx`/`curl` or the Postman desktop runner |
| Let the model read live web docs / changelogs | built-in **`WebFetch`** (don't re-add Fetch MCP) |
| Anything UI / e2e | revisit Playwright/Chrome DevTools MCP *once a frontend exists* |

**Bottom line:** Postgres MCP is the clear keeper — high-value, live-verified, with a real read-only
safety mode. Postman MCP is valuable **only if your team already uses Postman**; it manages Postman
*resources*, and — surprisingly — is **not** the "send a request to my endpoint" tool its name
suggests. The honest conclusion across both rounds: **no MCP we tried is a true ad-hoc HTTP client
for a local API** — that job still belongs to `httpx`/`curl` or the Postman app. And before adding
any MCP, check it isn't just duplicating a built-in tool (the Fetch-vs-`WebFetch` lesson).

---

## How this was tested (reproducible)
Because newly-added MCP servers only become live tools in a *fresh* Claude Code session, each server
is driven directly over its real stdio JSON-RPC protocol with `mcp_driver.py`
(`initialize → tools/list → tools/call`). See `README.md` for exact commands.
- **Postgres MCP** — fully executed; transcripts above are real (`postgres_spec.json`).
- **Postman MCP** — install/auth behavior verified; full run left as `postman_spec.json`, runnable
  once `POSTMAN_API_KEY` is set. `.mcp.json` registers both servers for next session (Postman via
  `${POSTMAN_API_KEY}` so no secret is committed).
