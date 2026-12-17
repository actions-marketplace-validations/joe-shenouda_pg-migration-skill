<div align="center">

# pg-safe-migrate

**Stop AI coding agents from shipping table-locking database migrations.**

An open **Agent Skill** (`SKILL.md`) + **MCP Server** + deterministic SQL analyzer that forces Claude Code, Codex, Cursor, and Copilot to audit, rewrite, and rollback-test PostgreSQL migrations locally, with zero cloud API keys.

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Agent Skills Spec](https://img.shields.io/badge/Agent%20Skills-Open%20Standard-brightgreen)](https://agentskills.io)
[![MCP Spec](https://img.shields.io/badge/MCP-2026--07--28-purple)](https://modelcontextprotocol.io)
[![CI](https://github.com/joe-shenouda/pg-safe-migrate/actions/workflows/ci.yml/badge.svg)](https://github.com/joe-shenouda/pg-safe-migrate/actions)

![pg-safe-migrate catching a blocking lock and rewriting it safely](docs/assets/demo.gif)

</div>

---

## Quick Start (30 Seconds)

### Option A: Install as an Agent Skill (Recommended)

Works across **Claude Code, OpenAI Codex CLI, Cursor, GitHub Copilot, Gemini CLI, and Windsurf** through the open skills CLI (requires Node 22.20+):

```bash
npx skills add joe-shenouda/pg-safe-migrate
```

Then ask your agent in natural language:

> Audit my latest migration for production lock hazards and generate a zero-downtime version.

The skill discovers `skills/pg-safe-migrate/SKILL.md` automatically. Its startup footprint is about **76 tokens** (name + description only); deep references and scripts load only when a task needs them.

### Option B: Run as a Local MCP Server

The MCP server is a small read-only stdio process. It is not published to npm yet, so run it from a local clone:

```bash
git clone https://github.com/joe-shenouda/pg-safe-migrate.git
cd pg-safe-migrate/mcp-server
npm ci && npm run build
```

Add it to your MCP client configuration. Replace the path with the absolute path to your clone (forward slashes work on Windows):

```json
{
  "mcpServers": {
    "pg-safe-migrate": {
      "command": "node",
      "args": ["/absolute/path/to/pg-safe-migrate/mcp-server/dist/index.js"]
    }
  }
}
```

The server exposes one tool, `audit_migration_sql`, which calls the bundled Python analyzer and returns structured findings. It requires **Python 3.10+** (`python3` on Linux/macOS, `python` on Windows) and **Node 22.20+**. Set `PG_SAFE_MIGRATE_PYTHON` if Python is not on PATH under one of those names.

---

## Why This Exists (Before vs. After)

Default coding agents routinely generate syntactically valid migrations that cause production outages on tables with millions of rows.

| Scenario | Raw agent output | With pg-safe-migrate |
| --- | --- | --- |
| Adding an index | `CREATE INDEX ...` blocks all writes | Rewrites to `CREATE INDEX CONCURRENTLY` outside a transaction block |
| Adding a CHECK or foreign key constraint | Validates every row under an ACCESS EXCLUSIVE lock | Adds the constraint `NOT VALID`, then runs a separate `VALIDATE CONSTRAINT` step |
| Column type change (INT to BIGINT) | Rewrites the table and rebuilds indexes | Switches to an expand-and-contract, multi-deployment plan |
| Volatile default on a new column | `ADD COLUMN ... DEFAULT gen_random_uuid()` rewrites the table | Adds a nullable column, backfills in batches, then sets the default |
| Dropping or renaming a column | Breaks every running instance of the previous release | Expand-and-contract rollout sequence |
| Rollback safety | Unverified guess | `verify_rollback.sh` runs `up -> down -> up` against a local ephemeral Postgres database when you approve it |

---

## Reproducible Benchmarks

Tested against **25 SQL fixtures** in [`evals/cases/`](evals/cases): 13 with CRITICAL hazards, 5 with HIGH-only rollout hazards, and 7 clean migrations. Reproduce locally in about a second:

```bash
python3 evals/run_evals.py
```

| Metric | Naive single-line regex baseline | pg-safe-migrate |
| --- | --- | --- |
| Fixture verdicts correct (CRITICAL vs non-CRITICAL) | 19/25 | **25/25** |
| Expected rule detections recalled | 14/22 | **22/22** |
| Clean fixtures with zero findings | 7/7 | **7/7** |
| Unexpected extra findings | 0 | **0** |
| Startup context cost | n/a | **~76 tokens** (frontmatter only) |
| External API keys required | None | **None (100% local)** |

The baseline is a deterministic five-rule, line-by-line regex scanner (the kind of prototype this skill replaces), defined in `evals/run_evals.py` so anyone can audit it. It is not an LLM benchmark. The eval suite measures static rule detection on fixtures; the rollback script is not part of the offline eval because it requires a local `psql` and PostgreSQL server. See [`evals/README.md`](evals/README.md) for the per-fixture output.

---

## What the Analyzer Catches

| Rule | Severity | Hazard |
| --- | --- | --- |
| `PG001` | CRITICAL | `CREATE INDEX` without `CONCURRENTLY` (SHARE lock blocks writes) |
| `PG002` | CRITICAL | `ADD CONSTRAINT` CHECK/FK without `NOT VALID`, or UNIQUE/PK/EXCLUDE without `USING INDEX` |
| `PG003` | CRITICAL | `ALTER COLUMN ... TYPE` (ACCESS EXCLUSIVE, table rewrite and index rebuild risk) |
| `PG004` | HIGH | `DROP INDEX` without `CONCURRENTLY` |
| `PG005` | HIGH | `ALTER TABLE` without an active `lock_timeout` |
| `PG006` | CRITICAL | `CREATE/DROP INDEX CONCURRENTLY` inside an explicit transaction block |
| `PG007` | CRITICAL | Volatile `DEFAULT` on `ADD COLUMN` (full table rewrite) |
| `PG008` | HIGH | `DROP COLUMN` or `RENAME` that breaks running application versions |

The analyzer understands comments, dollar-quoted bodies, quoted identifiers, multi-line statements, multiple ALTER actions, and explicit transaction state. It does not inspect dynamic SQL inside `DO` blocks or function bodies, and it parses top-level PostgreSQL DDL rather than a full PostgreSQL grammar. Render ORM migrations to SQL first.

---

## Client Compatibility

| Client | Agent Skill (`SKILL.md`) | MCP Server (stdio) |
| --- | --- | --- |
| Claude Code | Supported via `npx skills add` | Supported |
| OpenAI Codex CLI | Supported via `npx skills add` | Supported |
| Cursor | Supported via `npx skills add` | Supported |
| GitHub Copilot (VS Code / CLI) | Supported via `npx skills add` | Supported |
| Gemini CLI / Antigravity | Supported via `npx skills add` | Supported |
| Windsurf | Supported via `npx skills add` | Supported |

The Agent Skill uses only the standard `name` and `description` frontmatter and the `skills/<name>/SKILL.md` layout. The MCP server uses `@modelcontextprotocol/server` v2 and stdio, with explicit `inputSchema`, `outputSchema`, and `structuredContent`. CI builds it and runs an end-to-end stdio smoke test; individual IDE clients are not each tested in this repository.

---

## Security & Trust Model

- **100% local execution:** zero telemetry, zero network calls from skill files, and zero mandatory API keys. CI enforces a zero-network pattern gate over `skills/` on every push and pull request.
- **Read-only analyzer:** `analyze_migration.py` uses only the Python standard library, opens one local SQL file, and never connects to a database or executes SQL. `PG001` through `PG008` are deterministic rules, not LLM guesses.
- **Read-only MCP server:** the server speaks stdio only, spawns the bundled analyzer with an argument array (no shell interpolation), returns typed structured results, and accepts no database URL. Logs go to stderr so stdout stays reserved for JSON-RPC.
- **Local-only rollback checks:** `verify_rollback.sh` is opt-in, refuses any host other than `localhost`, `127.0.0.1`, or `::1`, creates a uniquely named temporary database, runs `up -> down -> up`, and drops that database on exit. It still executes the SQL in the two files you pass it, so review migration files before running it.
- **CI-audited:** every push and pull request validates the skill frontmatter and size budget, scans `skills/` for network patterns, runs all 25 fixtures, builds the MCP server, and executes the stdio smoke test. See [`SECURITY.md`](SECURITY.md) for the full policy and threat model.

---

## Repository Layout

```text
pg-safe-migrate/
├── README.md
├── AGENTS.md
├── LICENSE
├── SECURITY.md
├── CONTRIBUTING.md
├── CHANGELOG.md
├── skills/pg-safe-migrate/
│   ├── SKILL.md
│   ├── scripts/
│   │   ├── analyze_migration.py
│   │   └── verify_rollback.sh
│   ├── references/
│   │   ├── lock-matrix.md
│   │   └── zero-downtime-patterns.md
│   └── assets/migration-report-template.md
├── mcp-server/
│   ├── package.json
│   ├── package-lock.json
│   ├── tsconfig.json
│   ├── src/index.ts
│   └── test/smoke.test.mjs
├── evals/
│   ├── README.md
│   ├── expected.json
│   ├── run_evals.py
│   ├── validate_skill_spec.py
│   └── cases/ (25 .sql fixtures)
├── docs/assets/
│   ├── demo.gif
│   └── social-preview.png
└── .github/
    ├── ISSUE_TEMPLATE/
    │   ├── bug_report.md
    │   └── new_rule_request.md
    └── workflows/ci.yml
```

---

## Roadmap & Contributing

- [x] PostgreSQL DDL lock hazard rules `PG001` through `PG008`
- [x] Expand-and-contract zero-downtime reference playbooks
- [x] Deterministic 25-fixture eval suite with a reproducible baseline comparison
- [x] MCP v2 stdio server with `outputSchema` and `structuredContent`
- [ ] MySQL / Vitess online DDL support (good first issue)
- [ ] Prisma and Drizzle migration folder auto-detection (good first issue)
- [ ] Optional read-only live catalog inspection via MCP (good first issue)

Want to add a migration rule or fixture? Check [`CONTRIBUTING.md`](CONTRIBUTING.md) and the [good first issues](https://github.com/joe-shenouda/pg-safe-migrate/issues?q=is%3Aissue%20state%3Aopen%20label%3A%22good%20first%20issue%22).

## License

MIT. See [LICENSE](LICENSE).
