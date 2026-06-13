# Task 2 — MCP Servers

Installed and tested **2 MCP servers** relevant to a FastAPI + Postgres backend, in a practical
scenario, and wrote a comparison. The deliverable is **[COMPARISON.md](COMPARISON.md)**.

## What's here
| Path | What it is |
|------|-----------|
| `COMPARISON.md` | **The deliverable** — what each server does well, limitations, recommended use cases, captured interactions |
| `demo-app/` | Minimal FastAPI app + seeded Postgres used as the live test target (follows the Task 1 ruleset) |
| `mcp_driver.py` | Tiny MCP stdio client (real JSON-RPC: `initialize → tools/list → tools/call`) used to exercise each server |
| `postgres_spec.json` | The exact calls fed to Postgres MCP (executed) |
| `postman_spec.json` | Ready-to-run spec for Postman MCP (needs `POSTMAN_API_KEY`; not executed here) |
| `.mcp.json` | Registers both servers for Claude Code (loads next session) |

## Servers tested
1. **Postgres MCP** — `postgres-mcp` (crystaldba) — DB schema/query/explain/health, read-only mode. **Live-tested.**
2. **Postman MCP** — `@postman/postman-mcp-server` (official) — manages Postman cloud resources
   (collections/workspaces/specs); needs a `POSTMAN_API_KEY`. **Install/auth verified; not live-tested** (no key).

> An earlier round tested **Fetch MCP** and dropped it — GET-only (not an API tester) and it
> duplicates Claude Code's built-in `WebFetch`. See COMPARISON.md → "Why Fetch was dropped".

> Browser MCPs (Playwright / Chrome DevTools) were evaluated and **rejected** for this workflow —
> the service is UI-less. See COMPARISON.md.

## Reproduce
Prereqs: Docker running, `uv`/`uvx`, Python via uv.

```bash
# 1. Start + seed Postgres
docker run -d --name mcp-pg -e POSTGRES_PASSWORD=postgres -e POSTGRES_DB=appdb -p 5432:5432 postgres:16
docker exec -i mcp-pg psql -U postgres -d appdb < demo-app/seed.sql

# 2. Run the FastAPI target
cd demo-app && uv venv --python 3.12 .venv && uv pip install -r requirements.txt --python .venv
.venv/bin/uvicorn app.main:app --port 8000 &

# 3. Drive the MCP servers (from this folder)
python3 mcp_driver.py postgres_spec.json                       # executed
POSTMAN_API_KEY=PMAK-... python3 mcp_driver.py postman_spec.json   # needs your key
```

To use them as live tools, open this folder in Claude Code (it reads `.mcp.json`) and the
`postgres` and `postman` tools appear after approving the servers (Postman needs `POSTMAN_API_KEY` set).

## Teardown
```bash
docker rm -f mcp-pg
pkill -f "uvicorn app.main"
```

## Note on credentials
`.mcp.json` uses env-var expansion rather than hardcoded secrets — consistent with Task 1 rule 6
(no secrets in committed files): `${DATABASE_URL:-<local default>}` for Postgres (default points only
at the throwaway demo container) and `${POSTMAN_API_KEY}` for Postman (no default — you must export it).
`postman_spec.json` likewise reads the key from the environment, never from the file.
