<div align="center">

# pg-migration-skill

**Stop AI coding agents from shipping table-locking database migrations.**

An open **Agent Skill** (`SKILL.md`) + **MCP Server** + deterministic SQL analyzer that forces Claude Code, Codex, Cursor, and Copilot to audit, rewrite, and rollback-test PostgreSQL migrations locally, with zero cloud API keys.

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Agent Skills Spec](https://img.shields.io/badge/Agent%20Skills-Open%20Standard-brightgreen)](https://agentskills.io)
[![MCP Spec](https://img.shields.io/badge/MCP-2026--07--28-purple)](https://modelcontextprotocol.io)
[![CI](https://github.com/joe-shenouda/pg-migration-skill/actions/workflows/ci.yml/badge.svg)](https://github.com/joe-shenouda/pg-migration-skill/actions)

![pg-migration-skill catching a blocking lock and rewriting it safely](docs/assets/demo.gif)

</div>

---

## Quick Start (30 Seconds)

### Option A: Install as an Agent Skill (Recommended)

Works across **Claude Code, OpenAI Codex CLI, Cursor, GitHub Copilot, Gemini CLI, and Windsurf** through the open skills CLI:

```bash
npx skills add joe-shenouda/pg-migration-skill
```

> The skill itself is plain Markdown, Python, and Bash with no Node runtime requirement. The current `skills` CLI release requires Node 22.20+ (npm may warn on older versions), and the bundled analyzer needs Python 3.10+.

Then ask your agent in natural language:

> Audit my latest migration for production lock hazards and generate a zero-downtime version.

The skill discovers `skills/pg-migration-skill/SKILL.md` automatically. Its startup footprint is about **77 tokens** (name + description only); deep references and scripts load only when a task needs them.

### Option B: Run as a Local MCP Server (stdio)

The MCP server is published on npm as [`pg-migration-skill-mcp`](https://www.npmjs.com/package/pg-migration-skill-mcp). Add it to your MCP client configuration:

```json
{
  "mcpServers": {
    "pg-migration-skill": {
      "command": "npx",
      "args": ["-y", "pg-migration-skill-mcp@0.2.0"]
    }
  }
}
```

Pin the exact version you reviewed. `npx` downloads the self-contained package (the Python analyzer is bundled in `dist/`) on first run. The server exposes one tool, `audit_migration_sql`, which calls the bundled analyzer and returns structured findings. It requires **Python 3.10+** (`python3` on Linux/macOS, `python` on Windows) and **Node 22.20+**. Set `PG_MIGRATION_SKILL_PYTHON` if Python is not on PATH under one of those names.

<details>
<summary>Prefer to run from a local clone instead?</summary>

```bash
git clone https://github.com/joe-shenouda/pg-migration-skill.git
cd pg-migration-skill/mcp-server
npm ci && npm run build
```

Then point your MCP client at the compiled file (replace the path with the absolute path to your clone; forward slashes work on Windows):

```json
{
  "mcpServers": {
    "pg-migration-skill": {
      "command": "node",
      "args": ["/absolute/path/to/pg-migration-skill/mcp-server/dist/index.js"]
    }
  }
}
```

</details>

### Option C: Test the Analyzer in 5 Seconds (Zero Agent Setup)

```bash
git clone --depth 1 https://github.com/joe-shenouda/pg-migration-skill.git
python3 pg-migration-skill/skills/pg-migration-skill/scripts/analyze_migration.py \
  pg-migration-skill/evals/cases/01-blocking-index.sql --format text
```

On Windows, use `python` if `python3` is not on PATH. Exit code `1` is expected for this fixture: it means a CRITICAL finding (PG001) was caught.

---

## Why This Exists (Before vs. After)

Default coding agents routinely generate syntactically valid migrations that cause production outages on tables with millions of rows.

| Scenario | Raw agent output | With pg-migration-skill |
| --- | --- | --- |
| Adding an index | `CREATE INDEX ...` blocks all writes | Rewrites to `CREATE INDEX CONCURRENTLY` outside a transaction block |
| Adding a CHECK or foreign key constraint | Validates every row while holding a blocking DDL lock | Adds the constraint `NOT VALID`, then runs a separate `VALIDATE CONSTRAINT` step |
| Column type change (INT to BIGINT) | Rewrites the table and rebuilds indexes | Switches to an expand-and-contract, multi-deployment plan |
| Volatile default on a new column | `ADD COLUMN ... DEFAULT gen_random_uuid()` rewrites the table | Adds a nullable column, backfills in batches, then sets the default |
| Dropping or renaming a column | Breaks every running instance of the previous release | Expand-and-contract rollout sequence |
| Rollback safety | Unverified guess | `verify_rollback.sh` runs `up -> down -> up` against a local ephemeral Postgres database when you approve it |

---

## What a Catch & Rewrite Looks Like

Given a typical agent-generated migration:

```sql
-- Unsafe: blocks writes on orders and has no fail-fast lock_timeout
CREATE INDEX idx_orders_user_id ON orders (user_id);
ALTER TABLE orders ADD CONSTRAINT fk_orders_user FOREIGN KEY (user_id) REFERENCES users(id);
```

pg-migration-skill flags **PG001 (CRITICAL)**, **PG002 (CRITICAL)**, and **PG005 (HIGH)**, then guides the agent to rewrite it as:

```sql
SET lock_timeout = '2s';
SET statement_timeout = '5s';

-- Run this statement outside a transaction block (for example, in a non-transactional migration).
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_orders_user_id ON orders (user_id);

ALTER TABLE orders
  ADD CONSTRAINT fk_orders_user FOREIGN KEY (user_id) REFERENCES users(id) NOT VALID;

-- Validate in a separate migration or low-traffic step.
ALTER TABLE orders VALIDATE CONSTRAINT fk_orders_user;
```

The rewritten file produces **0 findings**. `CREATE INDEX CONCURRENTLY` must not be wrapped in `BEGIN ... COMMIT`; many migration runners need an explicit non-transactional flag or a separate migration file for it.

---

## Reproducible Benchmarks

Tested against **25 SQL fixtures** in [`evals/cases/`](evals/cases): 13 with CRITICAL hazards, 5 with HIGH-only rollout hazards, and 7 clean migrations. Reproduce locally in about a second:

```bash
python3 evals/run_evals.py
```

| Metric | Naive single-line regex baseline | pg-migration-skill |
| --- | --- | --- |
| Fixture verdicts correct (CRITICAL vs non-CRITICAL) | 19/25 | **25/25** |
| Expected rule detections recalled | 14/22 | **22/22** |
| Clean fixtures with zero findings | 7/7 | **7/7** |
| Unexpected extra findings | 0 | **0** |
| Startup context cost | n/a | **~77 tokens** (frontmatter only) |
| External API keys required | None | **None (100% local)** |

The baseline is a deterministic five-rule, line-by-line regex scanner (the kind of prototype this skill replaces), defined in `evals/run_evals.py` so anyone can audit it. It is not an LLM benchmark. The eval suite measures static rule detection on fixtures; the rollback script is not part of the offline eval because it requires a local `psql` and PostgreSQL server. See [`evals/README.md`](evals/README.md) for the per-fixture output.

---

## What the Analyzer Catches

| Rule | Severity | Hazard |
| --- | --- | --- |
| `PG001` | CRITICAL | `CREATE INDEX` without `CONCURRENTLY` (SHARE lock blocks writes) |
| `PG002` | CRITICAL | `ADD CONSTRAINT` CHECK/FK without `NOT VALID`, or UNIQUE/PK/EXCLUDE without `USING INDEX` |
| `PG003` | CRITICAL | `ALTER COLUMN ... TYPE` (ACCESS EXCLUSIVE; flags every type change for rewrite review) |
| `PG004` | HIGH | `DROP INDEX` without `CONCURRENTLY` |
| `PG005` | HIGH | `ALTER TABLE` without an active `lock_timeout` |
| `PG006` | CRITICAL | `CREATE/DROP INDEX CONCURRENTLY` inside an explicit transaction block |
| `PG007` | CRITICAL | Volatile `DEFAULT` on `ADD COLUMN` (for example `gen_random_uuid()`, `random()`, or `clock_timestamp()`) |
| `PG008` | HIGH | `DROP COLUMN` or `RENAME` that breaks running application versions |

The analyzer understands comments, dollar-quoted bodies, quoted identifiers, multi-line statements, multiple ALTER actions, and explicit transaction state. It does not inspect dynamic SQL inside `DO` blocks or function bodies, and it parses top-level PostgreSQL DDL rather than a full PostgreSQL grammar. Render ORM migrations to SQL first.

**PostgreSQL precision notes (target range: PostgreSQL 14 through 18):**

- **Constant defaults are fine on PG 11+.** `ADD COLUMN ... DEFAULT 'organic'` or another non-volatile default is metadata-only and does not trigger PG007. PG007 targets volatile defaults that force a full table rewrite.
- **PG003 flags every type change for rewrite review.** PostgreSQL can avoid a heap rewrite for binary-coercible widenings such as `varchar(50)` to `varchar(100)` or `text`, but the statement still takes ACCESS EXCLUSIVE and may rebuild indexes. Real rewrites such as `integer` to `bigint` need expand-and-contract.
- **PG002 locks differ by constraint type.** `ADD CHECK ... NOT VALID` takes ACCESS EXCLUSIVE briefly; `ADD FOREIGN KEY ... NOT VALID` takes SHARE ROW EXCLUSIVE, which still blocks writes but allows reads. Adding either constraint without `NOT VALID` can scan the table while holding that lock.
- **NOT NULL depends on your PostgreSQL version.** PostgreSQL 18 supports `ADD CONSTRAINT ... NOT NULL ... NOT VALID` followed by `VALIDATE CONSTRAINT`. PostgreSQL 14 through 17 use a validated `CHECK (column IS NOT NULL) NOT VALID`, then `SET NOT NULL` (which can use that proof to skip the scan), then drop the temporary CHECK. Playbooks for both are in [`references/zero-downtime-patterns.md`](skills/pg-migration-skill/references/zero-downtime-patterns.md).

---

## How This Compares to Squawk and strong_migrations

`pg-migration-skill` does not replace full-AST CI linters like [Squawk](https://github.com/sbdchd/squawk). It targets the step before CI, while an AI coding agent is writing or reviewing the migration, and guides the rewrite.

| Tool | Best used for | Agent rewrite playbooks | Local runtime | MCP support |
| --- | --- | --- | --- | --- |
| [Squawk](https://github.com/sbdchd/squawk) | CI and IDE linting, formatting, and language server with a full `libpg_query` AST | No built-in agent rewrite workflow (diagnostics and help text) | Single Rust binary (also npm, PyPI, Docker) | No built-in MCP server documented in its README as of Dec 2026 |
| [strong_migrations](https://github.com/ankane/strong_migrations) | Ruby on Rails ActiveRecord migrations | No (gem detects dangerous migration methods and gives Ruby migration guidance) | Requires Ruby and Rails | No |
| **pg-migration-skill** | Teaching coding agents to audit and rewrite SQL before a PR, plus an optional MCP audit tool | **Yes (`SKILL.md` + references)** | **Python stdlib analyzer; Node + Python for the MCP server** | **Yes (MCP v2 stdio)** |

**Recommended combo:** use `pg-migration-skill` in your coding agent to generate safer migrations on the first try, and keep Squawk in CI as a full-grammar safety net. This repository's analyzer is a deterministic top-level statement classifier, not a complete PostgreSQL parser.

---

## Independent Projects and Verify-Before-Install

The canonical repository is **https://github.com/joe-shenouda/pg-migration-skill** (GitHub account `joe-shenouda`).

Several independent, unrelated projects solve similar problems or use similar names in the PostgreSQL migration space, including `futurekynngh/pg-safe-migrate`, `defnotwig/pg-safe-migrate`, the Pg Migration Guard MCP projects (`adamblansett/pg-migration-guard-mcp` and `saimulhasnain-dev/pg-migration-guard`), [Squawk](https://github.com/sbdchd/squawk), and [strong_migrations](https://github.com/ankane/strong_migrations). These projects are **independent and unrelated to this repository**: they are not affiliated with, sponsored by, or verified by this project, and mentioning them is not an endorsement. They may have different code, lint rules, licenses, and MCP permissions.

Separately, as general security hygiene before linking **any** repository (including a fork of this one) to your agent, IDE, or MCP client, review its source, lint rules, dependencies, and MCP permissions. A similar name does not guarantee the same code or security posture.

See [`docs/verify-before-you-install.md`](docs/verify-before-you-install.md) for a five-minute review checklist and the exact commands to inspect `SKILL.md`, the analyzer, the rollback script, and the MCP server before granting access.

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
- **Canonical-source and lookalike guidance:** [`docs/verify-before-you-install.md`](docs/verify-before-you-install.md) lists what to inspect in this repo or any fork before connecting it locally. See also [`SECURITY.md`](SECURITY.md) for the full policy and threat model.
- **CI-audited:** every push and pull request validates the skill frontmatter and size budget, scans `skills/` for network patterns, runs all 25 fixtures, builds the MCP server, and executes the stdio smoke test.

---

<details>
<summary><strong>Repository Layout</strong> (click to expand)</summary>

```text
pg-migration-skill/
├── README.md
├── AGENTS.md
├── LICENSE
├── SECURITY.md
├── CONTRIBUTING.md
├── CHANGELOG.md
├── skills/pg-migration-skill/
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
│   ├── README.md
│   ├── scripts/copy-analyzer.mjs
│   ├── src/index.ts
│   └── test/smoke.test.mjs
├── evals/
│   ├── README.md
│   ├── expected.json
│   ├── run_evals.py
│   ├── validate_skill_spec.py
│   └── cases/ (25 .sql fixtures)
├── docs/
│   ├── verify-before-you-install.md
│   └── assets/
│       ├── demo.gif
│       └── social-preview.png
└── .github/
    ├── ISSUE_TEMPLATE/
    │   ├── bug_report.md
    │   └── new_rule_request.md
    └── workflows/ci.yml
```

</details>

---

## Roadmap & Contributing

- [x] PostgreSQL DDL lock hazard rules `PG001` through `PG008`
- [x] Expand-and-contract zero-downtime reference playbooks for PostgreSQL 14 through 18
- [x] Deterministic 25-fixture eval suite with a reproducible baseline comparison
- [x] MCP v2 stdio server with `outputSchema` and `structuredContent`
- [ ] MySQL / Vitess online DDL support (good first issue)
- [ ] Prisma and Drizzle migration folder auto-detection (good first issue)
- [ ] Optional read-only live catalog inspection via MCP (good first issue)

Want to add a migration rule or fixture? Check [`CONTRIBUTING.md`](CONTRIBUTING.md) and the [good first issues](https://github.com/joe-shenouda/pg-migration-skill/issues?q=is%3Aissue%20state%3Aopen%20label%3A%22good%20first%20issue%22).

## License

MIT. See [LICENSE](LICENSE).
