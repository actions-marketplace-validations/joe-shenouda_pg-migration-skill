<div align="center">

# pg-migration-skill

**Stop AI coding agents from shipping table-locking database migrations.**

An open **Agent Skill** (`SKILL.md`) + **MCP Server** (7 tools) + deterministic SQL analyzer for PostgreSQL 14-18 and MySQL/Vitess Online DDL + safe rewriter + local migration runner. Zero cloud API keys, zero telemetry, 100% local.

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![M8ven Verified](https://m8ven.ai/badge/mcp/joe-shenouda/pg-migration-skill?variant=verified)](https://m8ven.ai/mcp/joe-shenouda/pg-migration-skill?s=readme)
[![Pg Migration Skill MCP server](https://mcprush.com/badge/pg-migration-skill-mcp/compact.svg)](https://mcprush.com/to/pg-migration-skill-mcp?ref=badge)
[![Privacy policy](https://img.shields.io/badge/privacy-policy-0d8f7d.svg)](PRIVACY.md)
[![Agent Skills Spec](https://img.shields.io/badge/Agent%20Skills-Open%20Standard-brightgreen)](https://agentskills.io)
[![MCP Spec](https://img.shields.io/badge/MCP-2026--07--28-purple)](https://modelcontextprotocol.io)
[![npm](https://badgen.net/npm/v/pg-migration-skill-mcp?color=007ec6)](https://www.npmjs.com/package/pg-migration-skill-mcp)
[![CI](https://github.com/joe-shenouda/pg-migration-skill/actions/workflows/ci.yml/badge.svg)](https://github.com/joe-shenouda/pg-migration-skill/actions)
[![OpenSSF Scorecard](https://raw.githubusercontent.com/joe-shenouda/joe-shenouda/main/assets/badges/scorecard-pg-migration-skill.svg)](https://securityscorecards.dev/viewer/?uri=github.com/joe-shenouda/pg-migration-skill)
[![GitHub Marketplace](https://img.shields.io/badge/GitHub%20Marketplace-pg--migration--skill-blue.svg)](https://github.com/marketplace/actions/pg-migration-skill)

![pg-migration-skill HTML safety dashboard showing a 0/100 safety score, lock-impact matrix rows and zero-downtime strategies](docs/assets/screenshot.png)

![pg-migration-skill terminal demo: PostgreSQL analysis, lock-impact matrix, Phase-2 follow-up rewrite, MySQL/Vitess dialect rules and the offline HTML dashboard](docs/assets/demo.gif)

</div>

---


Project page: [www.shenouda.nl/pg-migration-skill](https://www.shenouda.nl/pg-migration-skill/).

## Quick Start (30 Seconds)

### Option A: Install as an Agent Skill (Recommended)

Works across **Claude Code, OpenAI Codex CLI, Cursor, GitHub Copilot, Gemini CLI, and Windsurf** through the open skills CLI:

```bash
npx skills add joe-shenouda/pg-migration-skill
```

> The skill itself is plain Markdown, Python, and Bash with no Node runtime requirement. The current `skills` CLI release requires Node 22.20+ (npm may warn on older versions), and the bundled analyzer needs Python 3.10+.

Then ask your agent in natural language:

> Audit my latest migration for production lock hazards and rewrite it safely.

The skill discovers `skills/pg-migration-skill/SKILL.md` automatically. Its startup footprint is about **77 tokens** (name + description only); deep references and scripts load only when a task needs them.

### Option B: Run as a Local MCP Server (stdio)

The MCP server is published on npm as [`pg-migration-skill-mcp`](https://www.npmjs.com/package/pg-migration-skill-mcp). Add it to your MCP client configuration:

```json
{
  "mcpServers": {
    "pg-migration-skill": {
      "command": "npx",
      "args": ["-y", "pg-migration-skill-mcp@0.3.0"]
    }
  }
}
```

Pin the exact version you reviewed. `npx` downloads the self-contained package (the analyzer, rewriter, runner, and migration finder are bundled in `dist/`) on first run. It requires **Python 3.10+** (`python3` on Linux/macOS, `python` on Windows) and **Node 22.20+**. Set `PG_MIGRATION_SKILL_PYTHON` if Python is not on PATH under one of those names.

> Note: the published npm package `pg-migration-skill-mcp` remains at `0.3.0`. The repository on `main` (version `0.4.0`) adds the optional `dialect` parameter (`postgres` or `mysql`) on the audit, lint and rules tools and the opt-in `inspect_table_catalog` tool; build from the local clone below to use those changes before they are published.

<details>
<summary>Prefer to run from a local clone instead?</summary>

```bash
git clone https://github.com/joe-shenouda/pg-migration-skill.git
cd pg-migration-skill/mcp-server
npm ci && npm run build
```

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

### Option D: CLI, CI, and GitHub Action

```bash
# Single file or a whole directory (recursive .sql discovery)
python3 skills/pg-migration-skill/scripts/analyze_migration.py migrations/ --format text --fail-on high

# SARIF for GitHub code scanning, Lock-Hazard Matrix, or Standalone HTML Dashboard
python3 skills/pg-migration-skill/scripts/analyze_migration.py migrations/ --format sarif > migration-safety.sarif
python3 skills/pg-migration-skill/scripts/analyze_migration.py migrations/ --format matrix
python3 skills/pg-migration-skill/scripts/analyze_migration.py migrations/ --format html > migration-safety.html
python3 skills/pg-migration-skill/scripts/analyze_migration.py migrations/ --format markdown > migration-report.md

# Deterministic auto-fix + Phase-2 VALIDATE CONSTRAINT follow-up generator
python3 skills/pg-migration-skill/scripts/rewrite_migration.py migration.sql --statement-timeout 30s --emit-followup 002_validate.sql --format text

# MySQL / Vitess Online DDL dialect (MY001-MY006)
python3 skills/pg-migration-skill/scripts/analyze_migration.py migrations/ --dialect mysql --format text
python3 skills/pg-migration-skill/scripts/analyze_migration.py --dialect mysql --list-rules

# Other options
python3 skills/pg-migration-skill/scripts/analyze_migration.py --list-rules
python3 skills/pg-migration-skill/scripts/analyze_migration.py migrations/ --assume-transaction
python3 skills/pg-migration-skill/scripts/analyze_migration.py migrations/ --ignore PG004,PG005
python3 skills/pg-migration-skill/scripts/analyze_migration.py migrations/ --config .pg-migration-skill.json
```

Use the repository as a composite GitHub Action:

```yaml
- uses: joe-shenouda/pg-migration-skill@v0.4.0
  with:
    paths: prisma/migrations drizzle
    fail-on: high
    format: github
```

`--format json|text|sarif|github|markdown|matrix|html` are supported, along with `--dialect postgres|mysql`, `--fail-on critical|high|warn|never`, `--assume-transaction`, `--ignore`, `--config`, `--list-rules`, and `-` for stdin. Default `--fail-on` is `critical`, preserving backward-compatible exit codes: `0` below threshold, `1` at/above threshold, `2` usage or config error.

Also available on the [GitHub Marketplace](https://github.com/marketplace/actions/pg-migration-skill) (`code-quality`, `security`).

---

## Why This Exists (Before vs. After)

Default coding agents routinely generate syntactically valid migrations that cause production outages on tables with millions of rows.

| Scenario | Raw agent output | With pg-migration-skill |
| --- | --- | --- |
| Adding an index | `CREATE INDEX ...` blocks all writes | Rewrites to `CREATE INDEX CONCURRENTLY` outside a transaction block |
| Adding a CHECK or foreign key constraint | Validates every row while holding a blocking DDL lock | Adds the constraint `NOT VALID`, then runs a separate `VALIDATE CONSTRAINT` step |
| Column type change (INT to BIGINT) | Rewrites the table and rebuilds indexes | Switches to an expand-and-contract, multi-deployment plan |
| Volatile default, SERIAL, or stored generated column | Rewrites the whole table | Adds a nullable column, backfills in batches, then sets the default |
| Dropping a table, truncating, or unbounded UPDATE/DELETE | Irreversible data loss or full-table locks | Requires a reviewed plan: archive, batched writes, or expand-and-contract |
| Rollback and drift safety | Unverified guess | `verify_rollback.sh` for up/down/up, plus optional runner with advisory lock, checksum drift detection, and transaction policy |

---

## What a Catch & Rewrite Looks Like

Given a typical agent-generated migration:

```sql
-- Unsafe: blocks writes on orders and has no fail-fast lock_timeout
CREATE INDEX idx_orders_user_id ON orders (user_id);
ALTER TABLE orders ADD CONSTRAINT fk_orders_user FOREIGN KEY (user_id) REFERENCES users(id);
```

pg-migration-skill flags **PG001 (CRITICAL)**, **PG002 (CRITICAL)**, and **PG005 (HIGH)**. The deterministic rewriter applies all three mechanical fixes:

```bash
python3 skills/pg-migration-skill/scripts/rewrite_migration.py migration.sql --format diff
```

```sql
SET lock_timeout = '2s';

CREATE INDEX CONCURRENTLY idx_orders_user_id ON orders (user_id);
ALTER TABLE orders ADD CONSTRAINT fk_orders_user FOREIGN KEY (user_id) REFERENCES users(id) NOT VALID;
```

The rewritten file produces **0 findings**. `CREATE INDEX CONCURRENTLY` must not be wrapped in `BEGIN ... COMMIT`; many migration runners need an explicit non-transactional flag or a separate migration file for it. Validate the foreign key in a separate migration or low-traffic step.

---

## Lock-Hazard Impact Matrix, HTML Dashboard & Phase-2 Follow-Up

The analyzer can turn the same findings into a rollout plan and a shareable report:

```bash
# Markdown impact matrix with 0-100 Safety Score & Grade
python3 skills/pg-migration-skill/scripts/analyze_migration.py migrations/ --format matrix

# Standalone, filterable offline HTML safety dashboard
python3 skills/pg-migration-skill/scripts/analyze_migration.py migrations/ --format html > migration-safety.html

# Rewrite with a statement_timeout guard and emit Phase-2 VALIDATE CONSTRAINT SQL
python3 skills/pg-migration-skill/scripts/rewrite_migration.py migrations/001.sql \
  --statement-timeout 30s --emit-followup 002_validate.sql --format text
```

- `--format matrix` prints one row per hazard with File, Line, Rule, Severity, Lock Level, Blocks SELECT, Blocks DML, Table Rewrite and Rollout Strategy, plus a 0-100 Safety Score & Grade.
- `--format html` writes one self-contained file with KPI cards (total hazards, reads blocked, writes blocked, full table rewrites), All / Critical / High / Warn filters, search by file, rule ID or SQL, and copy-ready SQL per row.
- `--statement-timeout 30s` prepends a matching `SET statement_timeout` guard. `--emit-followup PATH` writes a separate Phase-2 migration containing `ALTER TABLE ... VALIDATE CONSTRAINT ...` for every NOT VALID constraint (or print it with `--format followup`; JSON output carries `followup_sql`).
- The rewriter also converts `REINDEX` to `REINDEX ... CONCURRENTLY` (PG014) and adds `NOT VALID` to PG18 `ADD CONSTRAINT ... NOT NULL`.

---

## Reproducible Benchmarks

Tested against **40 SQL fixtures** in [`evals/cases/`](evals/cases): 18 with CRITICAL hazards, 12 with HIGH-only rollout hazards, and 10 clean migrations. Reproduce locally in about a second:

```bash
python3 evals/run_evals.py
python3 -m unittest evals/test_mysql_dialect.py
```

| Metric | Naive single-line regex baseline | pg-migration-skill |
| --- | --- | --- |
| Fixture verdicts correct (CRITICAL vs non-CRITICAL) | 28/40 | **40/40** |
| Expected rule detections recalled | 15/34 | **34/34** |
| Clean fixtures with zero findings | 8/10 | **10/10** |
| Unexpected extra findings | 3 | **0** |
| MySQL / Vitess fixtures (`MY001`-`MY006`) | n/a | **6/6** expected rule sets matched |
| Startup context cost | n/a | **~77 tokens** (frontmatter only) |
| External API keys required | None | **None (100% local)** |

The baseline is a deterministic five-rule, line-by-line regex scanner (the kind of prototype this skill replaces), defined in `evals/run_evals.py` so anyone can audit it. It is not an LLM benchmark. The eval suite measures static rule detection on fixtures. Live database components are exercised in CI against a PostgreSQL 17 service container (see the `postgres-integration` job), and their pure planning, drift, policy, and host-guard logic is covered by unit tests. See [`evals/README.md`](evals/README.md) for the per-fixture output.

---

## What the Analyzer Catches (21 Deterministic Rules: 15 PostgreSQL + 6 MySQL/Vitess)

| Rule | Severity | Hazard |
| --- | --- | --- |
| `PG001` | CRITICAL | `CREATE INDEX` without `CONCURRENTLY` (SHARE lock blocks writes) |
| `PG002` | CRITICAL | `ADD CONSTRAINT` CHECK/FK/NOT NULL without `NOT VALID`, or UNIQUE/PK/EXCLUDE without `USING INDEX` |
| `PG003` | CRITICAL | `ALTER COLUMN ... TYPE` (ACCESS EXCLUSIVE; flags every type change for rewrite review) |
| `PG004` | HIGH | `DROP INDEX` without `CONCURRENTLY` |
| `PG005` | HIGH | `ALTER TABLE` without an active `lock_timeout` |
| `PG006` | CRITICAL | `CREATE/DROP INDEX CONCURRENTLY` inside a transaction block |
| `PG007` | CRITICAL | Table-rewriting `ADD COLUMN`: volatile DEFAULT, SERIAL/BIGSERIAL/SMALLSERIAL type, or stored generated column |
| `PG008` | HIGH | `DROP COLUMN` or `RENAME` that breaks running application versions |
| `PG009` | CRITICAL | `DROP TABLE` (ACCESS EXCLUSIVE, irreversible data loss) |
| `PG010` | CRITICAL | `TRUNCATE` (ACCESS EXCLUSIVE, irreversible without backup) |
| `PG011` | HIGH | Full-table `UPDATE` or `DELETE` without a real top-level `WHERE` |
| `PG012` | HIGH | `ADD COLUMN ... NOT NULL` without `DEFAULT` (fails on non-empty tables) |
| `PG013` | HIGH | `SET NOT NULL` without a validated `CHECK (column IS NOT NULL)` proof |
| `PG014` | HIGH | `REINDEX` without `CONCURRENTLY` |
| `PG015` | HIGH | `VACUUM FULL` or `CLUSTER` (full-table ACCESS EXCLUSIVE rewrite) |

The analyzer understands comments, dollar-quoted bodies, quoted identifiers, multi-line statements, multiple ALTER actions, explicit or assumed transactions (`--assume-transaction`), and tables created earlier in the same migration (treated as empty and exempt from later table-level hazards). It does not inspect dynamic SQL inside `DO` blocks or function bodies, and it parses top-level PostgreSQL DDL rather than a full PostgreSQL grammar. Render ORM migrations to SQL first.

Switch to MySQL / Vitess Online DDL rules with `--dialect mysql` (or `dialect: mysql` on the MCP audit, lint and rules tools):

| Rule | Severity | Hazard |
| --- | --- | --- |
| `MY001` | CRITICAL | `ALTER TABLE` without `ALGORITHM=INSTANT/INPLACE, LOCK=NONE` or with `ALGORITHM=COPY` / `LOCK=EXCLUSIVE` (blocks concurrent writes in InnoDB) |
| `MY002` | CRITICAL | `CREATE INDEX` or `DROP INDEX` without `ALGORITHM=INPLACE, LOCK=NONE` |
| `MY003` | CRITICAL | `MODIFY COLUMN`, `CHANGE COLUMN`, `CONVERT TO CHARACTER SET` or `ENGINE=` table rebuild |
| `MY004` | CRITICAL | `DROP TABLE` or `TRUNCATE TABLE` (exclusive metadata lock, data loss) |
| `MY005` | HIGH | Breaking column or table drop/rename during rolling deploys |
| `MY006` | HIGH | Unbounded `UPDATE` or `DELETE` without a selective `WHERE` |

**PostgreSQL precision notes (target range: PostgreSQL 14 through 18):**

- **Constant defaults are fine on PG 11+.** `ADD COLUMN ... DEFAULT 'organic'` or another non-volatile default is metadata-only and does not trigger PG007. PG007 targets volatile defaults, SERIAL types, and stored generated columns that force a full table rewrite.
- **PG003 flags every type change for rewrite review.** PostgreSQL can avoid a heap rewrite for binary-coercible widenings such as `varchar(50)` to `varchar(100)` or `text`, but the statement still takes ACCESS EXCLUSIVE and may rebuild indexes. Real rewrites such as `integer` to `bigint` need expand-and-contract.
- **PG002 locks differ by constraint type.** `ADD CHECK ... NOT VALID` takes ACCESS EXCLUSIVE briefly; `ADD FOREIGN KEY ... NOT VALID` takes SHARE ROW EXCLUSIVE, which still blocks writes but allows reads. Adding either constraint without `NOT VALID` can scan the table while holding that lock.
- **NOT NULL depends on your PostgreSQL version.** PostgreSQL 18 supports `ADD CONSTRAINT ... NOT NULL ... NOT VALID` followed by `VALIDATE CONSTRAINT`. PostgreSQL 14 through 17 use a validated `CHECK (column IS NOT NULL) NOT VALID`, then `SET NOT NULL` (which can use that proof to skip the scan), then drop the temporary CHECK. PG013 also recognizes and exempts the validated-CHECK proof pattern inside a migration.
- **Inline suppression requires a reason.** Use `-- pg-migration-skill: ignore-next-line PG001 reason: <why>` on the preceding line, or `-- pg-migration-skill: ignore PG001 reason: <why>` on the same line. Missing a reason means the finding stays active.

---

## Deterministic Auto-Rewrite

Instead of only describing the fix, `rewrite_migration.py` applies the mechanical zero-downtime transformations and prints a unified diff:

```bash
# Preview the patch without changing the file
python3 skills/pg-migration-skill/scripts/rewrite_migration.py migration.sql --format diff

# Inspect JSON (rewritten_sql, applied_fixes, remaining_findings, safe)
python3 skills/pg-migration-skill/scripts/rewrite_migration.py migration.sql --format json

# Apply the rewrite to the file (explicit opt-in)
python3 skills/pg-migration-skill/scripts/rewrite_migration.py migration.sql --write
```

Automatic fixes (PostgreSQL): insert `CONCURRENTLY` into blocking CREATE/DROP INDEX, append `NOT VALID` to CHECK and FOREIGN KEY constraints (including multiple comma-separated constraints), and prepend `SET lock_timeout = '2s';` when ALTER TABLE is present. It never weakens manual-review items: PG003, PG006, PG007 through PG015 remain in `remaining_findings`. MySQL/Vitess rules are reported by the analyzer without auto-rewriting. Exit code is `0` when no CRITICAL finding remains, `1` when CRITICAL manual work remains, `2` on error. The MCP tool `rewrite_migration_sql` exposes the same engine without writing files.

---

## Safe Migration Runner (Advisory Lock + Drift + Transaction Policy)

`migrate.py` is an optional, local-first `psql` runner that adds the execution guardrails of a migration engine without a Node database driver:

```bash
# Show applied, pending, drift, and missing files
python3 skills/pg-migration-skill/scripts/migrate.py status --dir migrations --database "$DATABASE_URL"

# Check SHA-256 checksums of applied migrations without changing anything
python3 skills/pg-migration-skill/scripts/migrate.py verify --dir migrations --database "$DATABASE_URL"

# Preview what would be applied and which transaction mode each file gets
python3 skills/pg-migration-skill/scripts/migrate.py up --dir migrations --database "$DATABASE_URL" --dry-run

# Apply pending migrations under one PostgreSQL advisory lock
python3 skills/pg-migration-skill/scripts/migrate.py up --dir migrations --database "$DATABASE_URL" --tx auto
```

- **Advisory lock:** the entire apply run holds `pg_advisory_lock(hashtext('pg_migration_skill'))`, so two runners cannot race.
- **Drift detection:** applied files are stored with SHA-256 checksums. Changing or deleting an applied migration blocks `verify` and `up` before any DDL runs.
- **Transaction policy:** `--tx auto` (default) wraps ordinary files in a transaction, detects files containing `CONCURRENTLY` or explicit transaction control, and runs those outside a wrapper. `always` refuses files containing `CONCURRENTLY`; `never` disables wrapping.
- **Safety guard:** non-local database URLs are refused unless `--allow-remote` is explicitly passed. This runner requires `psql`; it is never invoked by the Agent Skill without explicit user approval.
- **Credential hygiene:** a password embedded in the database URL is removed from the `psql` command-line connection string and passed only through the `PGPASSWORD` environment variable, so it does not appear in local process listings.

---

## MCP Server Tools (7 Local MCP Tools)

| Tool | What it does |
| --- | --- |
| `audit_migration_sql` | Audit a local `.sql` file with all 21 rules (PostgreSQL by default, or `dialect: mysql`) |
| `lint_migration_sql` | Audit raw SQL text with optional `dialect` and transaction-wrapper handling |
| `scan_migrations_directory` | Recursively audit every `.sql` file in a directory and return a summary |
| `rewrite_migration_sql` | Deterministically rewrite a file or raw SQL and return the diff + remaining manual findings |
| `list_migration_rules` | List or explain any rule (PG001-PG015 or MY001-MY006) |
| `find_migration_files` | Discover Prisma and Drizzle SQL migration files under a project root |
| `inspect_table_catalog` | Opt-in local read-only PostgreSQL catalog inspection for a schema and table via `psql`; gated on `PG_SAFE_MIGRATE_READONLY_URL` pointing at `localhost`, `127.0.0.1` or `::1`, with a catalog-view allowlist, and disabled when unset |

Every tool declares explicit `inputSchema`, `outputSchema`, and `structuredContent`, speaks stdio only, writes no files, and logs only to stderr. The six analysis tools make no network calls and accept no database URL; the audit, lint and rules tools take an optional `dialect` of `postgres` or `mysql`. The seventh tool, `inspect_table_catalog`, is disabled unless `PG_SAFE_MIGRATE_READONLY_URL` points at a loopback host and only runs allowlisted catalog-view queries. Each handler runs its bundled local Python helper as a subprocess with `-B -s` (no bytecode writes, no user site-packages, no shell). Because the handlers start a subprocess, their MCP annotations deliberately set `readOnlyHint: false` (with `destructiveHint: false`, `idempotentHint: true`, `openWorldHint: false`) so clients do not auto-approve execution based on a static annotation.

---

## Read-Only by Default, Opt-In Database Helpers

| Layer | Components | Database access |
| --- | --- | --- |
| **Read-only effects (no database access)** | `analyze_migration.py`, `rewrite_migration.py`, `find_migrations.py`, the six analysis MCP tools, and the composite GitHub Action | Never writes files or connects to a database; accepts no database URL; no SQL execution. Each MCP handler executes a bundled local Python helper in a subprocess with bytecode disabled, so all tools set `readOnlyHint: false`. |
| **Opt-in local database access** | `verify_rollback.sh` (localhost-only, no remote override), `migrate.py` (localhost by default; non-local requires explicit `--allow-remote`), and the MCP tool `inspect_table_catalog` (read-only catalog views only, enabled only when `PG_SAFE_MIGRATE_READONLY_URL` points at loopback) | Runs only when manually invoked or when the read-only loopback URL is explicitly configured; `inspect_table_catalog` is disabled by default and uses an allowlist of catalog queries |

Both database helpers are integration-tested against a live **PostgreSQL 17** service in CI (see the `postgres-integration` job), but they remain opt-in tools: review migration files and use `--dry-run` before applying anything outside local development.

---

## How This Compares

`pg-migration-skill` does not replace full-AST CI linters like [Squawk](https://github.com/sbdchd/squawk), and it is honest about being a deterministic top-level statement classifier rather than a complete PostgreSQL parser. It targets the step before CI, while an AI coding agent is writing or reviewing the migration, and combines auditing, rewriting, and optional safe execution locally.

| Tool | Best used for | Agent rewrite playbook | Deterministic rules | MCP tools | Runtime |
| --- | --- | --- | --- | --- | --- |
| [Squawk](https://github.com/sbdchd/squawk) | CI/IDE linting, formatting, and language server with full `libpg_query` AST | No built-in agent workflow | Yes | No built-in MCP server documented | Single Rust binary |
| [strong_migrations](https://github.com/ankane/strong_migrations) | Rails ActiveRecord migrations | Ruby migration guidance | Yes | No | Ruby/Rails gem |
| Raw AI coding agent | Fast migration drafting | No deterministic audit | No | No | Whatever the agent uses |
| **pg-migration-skill** | Agent-time audit, rewrite, and optional safe execution | **Yes (`SKILL.md` + references + deterministic rewriter)** | **21 context-aware rules (15 PostgreSQL + 6 MySQL/Vitess)** | **7 local MCP tools** | **Python stdlib; `psql` only for opt-in helpers** |

For a detailed matrix covering additional agent/MCP and PostgreSQL migration projects, see [`docs/comparison.md`](docs/comparison.md). Those projects are independent and unrelated to this repository and are not endorsed or verified here.

---

## Independent Projects and Verify-Before-Install

The canonical repository is **https://github.com/joe-shenouda/pg-migration-skill** (GitHub account `joe-shenouda`). Other independent projects with similar names or goals are listed neutrally in [`docs/comparison.md`](docs/comparison.md); they are not affiliated with, sponsored by, or verified by this project.

As general security hygiene before linking **any** repository (including a fork of this one) to your agent, IDE, or MCP client, review its source, lint rules, dependencies, and MCP permissions. See [`docs/verify-before-you-install.md`](docs/verify-before-you-install.md) for the five-minute checklist.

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

The Agent Skill uses only the standard `name` and `description` frontmatter and the `skills/<name>/SKILL.md` layout. The MCP server uses `@modelcontextprotocol/server` v2 and stdio. CI validates the skill, runs 40 fixtures and 27 unit tests, builds the MCP server, runs an end-to-end stdio smoke test covering all six tools, self-tests the composite GitHub Action, and runs live PostgreSQL 17 integration jobs; individual IDE clients are not each tested in this repository.

---

## Security & Trust Model

- **100% local execution:** zero telemetry, zero network calls from skill files, and zero mandatory API keys. CI enforces a zero-network pattern gate over `skills/` on every push and pull request.
- **Read-only effects, disclosed subprocess execution:** the analyzer parses SQL text and never connects to a database or executes SQL. The rewriter never writes files unless `--write` is passed and never writes from MCP. The MCP server speaks stdio only, runs bundled Python helpers as subprocesses with `-B -s` and argument arrays (no shell, no bytecode writes, no user site-packages), returns typed structured results, accepts no database URL, writes no files, and makes no network calls. Tool annotations set `readOnlyHint: false` because handlers start a subprocess and should not be auto-approved; `destructiveHint: false`, `idempotentHint: true`, and `openWorldHint: false` remain set.
- **Suppression requires a reason:** inline `ignore-next-line` directives without `reason: ...` do nothing, and CLI/config ignores are explicit and auditable.
- **Opt-in database execution separated from analysis tools:** `analyze_migration.py`, `rewrite_migration.py`, `find_migrations.py`, all six MCP tools, and the composite GitHub Action never connect to a database. Only `verify_rollback.sh` (strictly localhost-only, no remote override) and `migrate.py` (localhost by default; non-local requires explicit `--allow-remote`) execute SQL through `psql`, and only when manually invoked. Both are live-tested against PostgreSQL 17 in CI. Review migration files before running them; SQL can have side effects beyond the target schema.
- **Canonical-source and lookalike guidance:** [`docs/verify-before-you-install.md`](docs/verify-before-you-install.md) lists what to inspect in this repo or any fork before connecting it locally. See also [`SECURITY.md`](SECURITY.md) for the full policy and threat model.
- **CI-audited:** every push and pull request validates the skill, scans `skills/` for network patterns, runs all 40 fixtures and 27 unit tests, builds and tests the MCP server, self-tests the composite GitHub Action on clean and expected-failure fixtures, and runs live PostgreSQL 17 integration for `migrate.py` (status/up/verify, CONCURRENTLY transaction policy, drift refusal) and `verify_rollback.sh`.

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
├── action.yml                         # Composite GitHub Action
├── skills/pg-migration-skill/
│   ├── SKILL.md
│   ├── scripts/
│   │   ├── analyze_migration.py       # 15-rule analyzer, 5 output formats
│   │   ├── rewrite_migration.py       # deterministic auto-rewriter
│   │   ├── migrate.py                 # advisory-lock + checksum + tx runner
│   │   ├── find_migrations.py         # Prisma/Drizzle discovery (community PR #4)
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
│   ├── scripts/copy-scripts.mjs
│   ├── src/index.ts                   # 6 MCP tools
│   └── test/smoke.test.mjs
├── evals/
│   ├── README.md
│   ├── expected.json
│   ├── run_evals.py
│   ├── validate_skill_spec.py
│   ├── test_*.py                      # unit tests
│   └── cases/ (40 .sql fixtures)
├── docs/
│   ├── comparison.md
│   ├── verify-before-you-install.md
│   └── assets/
│       ├── demo.gif
│       └── social-preview.png
└── .github/
    ├── ISSUE_TEMPLATE/
    └── workflows/ci.yml
```

</details>

---

## Roadmap & Contributing

- [x] PostgreSQL DDL lock hazard rules `PG001` through `PG015` with same-migration context
- [x] Expand-and-contract zero-downtime reference playbooks for PostgreSQL 14 through 18
- [x] Deterministic auto-rewriter with diff, JSON, text, and MCP interfaces
- [x] Safe runner with advisory lock, SHA-256 drift detection, and transaction policy
- [x] 40 PostgreSQL fixtures plus 6 MySQL/Vitess fixtures with a reproducible baseline comparison
- [x] MCP v2 stdio server with 7 local MCP tools (optional `dialect`, opt-in read-only catalog inspection; subprocess execution disclosed), `outputSchema`, and `structuredContent`
- [x] Composite GitHub Action, SARIF 2.1.0, GitHub annotations, and Markdown reports
- [x] Prisma and Drizzle migration discovery (community PR #4)
- [x] MySQL / Vitess online DDL rules `MY001` through `MY006` via `--dialect mysql` and MCP `dialect` parameter
- [x] Opt-in local read-only catalog inspection (`inspect_table_catalog`, gated on `PG_SAFE_MIGRATE_READONLY_URL`)
- [ ] VS Code extension using the same analyzer (good first issue)
- [ ] Optional EXPLAIN plan and index-size analysis via MCP (good first issue)

Want to add a migration rule or fixture? Check [`CONTRIBUTING.md`](CONTRIBUTING.md) and the [good first issues](https://github.com/joe-shenouda/pg-migration-skill/issues?q=is%3Aissue%20state%3Aopen%20label%3A%22good%20first%20issue%22).

## Related tools by the same author

- [defenderskills](https://github.com/joe-shenouda/defenderskills) — blue-team and DFIR Agent Skill suite with a read-only offline forensic CLI and 6-tool stdio MCP server.
- [diffscope](https://github.com/joe-shenouda/diffscope) — semantic, risk-first local PR and Git diff reviewer that flags DS001-DS010 risks and emits SARIF.
- [agent-airlock](https://github.com/joe-shenouda/agent-airlock) — local-first firewall, secret-exfiltration guard, stdio MCP proxy and hidden-git shadow time-machine for AI coding agents.

## License

MIT. See [LICENSE](LICENSE).
