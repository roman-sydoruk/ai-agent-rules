# ai-agent-rules

A learning project: a **personal ruleset for an AI coding agent (Claude Code)**, tailored to a
**Python · FastAPI · async SQLAlchemy · Postgres** API. No application code — the deliverable is
the *rules, skill, and agent* themselves, plus evidence they change agent behavior.

## What's here

| Path | What it is | Mechanism |
|------|-----------|-----------|
| `CLAUDE.md` | The **10 custom rules** (the core deliverable) | Project memory — auto-loaded by Claude Code |
| `.claude/skills/generate-endpoint-tests/SKILL.md` | A **skill** that writes pytest tests for an endpoint to spec | Invoked on demand |
| `.claude/agents/fastapi-reviewer.md` | A **subagent** that reviews changes against the rules | Specialized reviewer |
| `docs/BEFORE_AFTER.md` | **Before/after examples** showing each rule's effect | Evidence |

## The 10 rules at a glance
1. Never block the event loop inside `async def`.
2. Parameterize every query — no string-built SQL.
3. Pydantic schemas at the boundary — don't leak ORM models.
4. One DB session per request via `Depends(get_db)`.
5. Correct HTTP status codes; never leak internals in errors.
6. Config & secrets from the environment, never hardcoded.
7. Full type hints on every signature.
8. Schema changes via Alembic migrations; paginate list endpoints.
9. Fail fast with guard clauses — keep the happy path last. *(imported)*
10. Use `lifespan` for startup/shutdown; middleware for cross-cutting concerns. *(imported)*

Rules 9–10 plus the naming conventions were imported from awesome-cursorrules `py-fast-api`;
see that file's note on the one rule deliberately **not** adopted.

`CLAUDE.md` also opens with a **Working principles** section (think before coding, simplicity
first, surgical changes, goal-driven execution) — *behavioral* meta-rules adapted from
multica-ai/andrej-karpathy-skills, distinct from the stack-specific technical rules below them.

See `CLAUDE.md` for the rationale and examples behind each, and `docs/BEFORE_AFTER.md` for
side-by-side proof.

## How the three artifact types map across tools
This exercise uses Claude Code's primitives, but the concepts transfer:

| Concept | Claude Code | Cursor | skills.sh |
|--------|-------------|--------|-----------|
| Always-on rules | `CLAUDE.md` | `.cursorrules` / `.cursor/rules/*.mdc` | n/a |
| On-demand capability | `.claude/skills/*/SKILL.md` | n/a | a published *skill* |
| Specialized reviewer/agent | `.claude/agents/*.md` | custom modes | n/a |

## Inspirations
- **awesome-cursorrules** — https://github.com/PatrickJS/awesome-cursorrules — community
  `.cursorrules` files; the `python` / `fastapi` entries informed rules 1–8. The big lesson from
  that repo: pair every rule with a *why*, and keep rules specific to one stack rather than generic.
- **skills.sh** — https://skills.sh/ — catalog of reusable agent *skills*; the structure of
  `generate-endpoint-tests` (a named, single-purpose, invocable capability with clear steps and a
  template) follows that model.
- **multica-ai/andrej-karpathy-skills** — https://github.com/multica-ai/andrej-karpathy-skills —
  a karpathy-style `CLAUDE.md` of *behavioral* principles (think before coding, simplicity first,
  surgical changes, goal-driven execution). Adapted into the **Working principles** section. The
  lesson: separate *how the agent should work* from *what the code should look like* — they're
  different layers of a ruleset.

## Try it
Open this folder in Claude Code and run the checks in the last section of `docs/BEFORE_AFTER.md`.

## License
Released under the [MIT License](LICENSE) © 2026 Roman Sydoruk. Adapted rules retain attribution
to their sources (see **Inspirations** above); awesome-cursorrules is MIT-licensed.
