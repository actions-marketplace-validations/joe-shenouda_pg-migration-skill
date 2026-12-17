<div align="center">

# pg-migration-skill

**Stop AI coding agents from shipping table-locking database migrations.**

An open **Agent Skill** (`SKILL.md`) + **MCP Server** (6 tools) + deterministic SQL analyzer + safe rewriter + local migration runner for PostgreSQL 14-18. Zero cloud API keys, zero telemetry, 100% local.

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Agent Skills Spec](https://img.shields.io/badge/Agent%20Skills-Open%20Standard-brightgreen)](https://agentskills.io)
[![MCP Spec](https://img.shields.io/badge/MCP-2026--07--28-purple)](https://modelcontextprotocol.io)
[![npm](https://img.shields.io/npm/v/pg-migration-skill-mcp.svg)](https://www.npmjs.com/package/pg-migration-skill-mcp)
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

# SARIF for GitHub code scanning, or Markdown for a PR comment
python3 skills/pg-migration-skill/scripts/analyze_migration.py migrations/ --format sarif > migration-safety.sarif
python3 skills/pg-migration-skill/scripts/analyze_migration.py migrations/ --format markdown > migration-report.md

# Other options
python3 skills/pg-migration-skill/scripts/analyze_migration.py --list-rules
python3 skills/pg-migration-skill/scripts/analyze_migration.py migrations/ --assume-transaction
python3 skills/pg-migration-skill/scripts/analyze_migration.py migrations/ --ignore PG004,PG005
python3 skills/pg-migration-skill/scripts/analyze_migration.py migrations/ --config .pg-migration-skill.json
```

Use the repository as a composite GitHub Action:

```yaml
- uses: joe-shenouda/pg-migration-skill@v0.3.0
  with:
    paths: prisma/migrations drizzle
    fail-on: high
    format: github
```

`--format json|text|sarif|github|markdown` are supported, along with `--fail-on critical|high|warn|never`, `--assume-transaction`, `--ignore`, `--config`, `--list-rules`, and `-` for stdin. Default `--fail-on` is `critical`, preserving backward-compatible exit codes: `0` below threshold, `1` at/above threshold, `2` usage or config error.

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

## Reproducible Benchmarks

Tested against **40 SQL fixtures** in [`evals/cases/`](evals/cases): 18 with CRITICAL hazards, 12 with HIGH-only rollout hazards, and 10 clean migrations. Reproduce locally in about a second:

```bash
python3 evals/run_evals.py
```

| Metric | Naive single-line regex baseline | pg-migration-skill |
| --- | --- | --- |
| Fixture verdicts correct (CRITICAL vs non-CRITICAL) | 28/40 | **40/40** |
| Expected rule detections recalled | 15/34 | **34/34** |
| Clean fixtures with zero findings | 8/10 | **10/10** |
| Unexpected extra findings | 3 | **0** |
| Startup context cost | n/a | **~77 tokens** (frontmatter only) |
| External API keys required | None | **None (100% local)** |

The baseline is a deterministic five-rule, line-by-line regex scanner (the kind of prototype this skill replaces), defined in `evals/run_evals.py` so anyone can audit it. It is not an LLM benchmark. The eval suite measures static rule detection on fixtures; live database components (`verify_rollback.sh` and `migrate.py`) are unit-tested for planning/security logic but require `psql` and a local PostgreSQL server for full execution. See [`evals/README.md`](evals/README.md) for the per-fixture output.

---

## What the Analyzer Catches (15 Deterministic Rules)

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

Automatic fixes: insert `CONCURRENTLY` into blocking CREATE/DROP INDEX, append `NOT VALID` to CHECK and FOREIGN KEY constraints (including multiple comma-separated constraints), and prepend `SET lock_timeout = '2s';` when ALTER TABLE is present. It never weakens manual-review items: PG003, PG006, PG007 through PG015 remain in `remaining_findings`. Exit code is `0` when no CRITICAL finding remains, `1` when CRITICAL manual work remains, `2` on error. The MCP tool `rewrite_migration_sql` exposes the same engine without writing files.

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

---

## MCP Server Tools (6 Read-Only Tools)

| Tool | What it does |
| --- | --- |
| `audit_migration_sql` | Audit a local `.sql` file with all 15 rules |
| `lint_migration_sql` | Audit raw SQL text, optionally assuming a transaction wrapper |
| `scan_migrations_directory` | Recursively audit every `.sql` file in a directory and return a summary |
| `rewrite_migration_sql` | Deterministically rewrite a file or raw SQL and return the diff + remaining manual findings |
| `list_migration_rules` | List or explain any rule (PG001-PG015) |
| `find_migration_files` | Discover Prisma and Drizzle SQL migration files under a project root |

Every tool declares explicit `inputSchema`, `outputSchema`, and `structuredContent`, speaks stdio only, makes no network calls, accepts no database URL, and logs only to stderr.

---

## How This Compares to Other PostgreSQL Migration Tools

`pg-migration-skill` does not replace full-AST CI linters like [Squawk](https://github.com/sbdchd/squawk), and it is honest about being a deterministic top-level statement classifier rather than a complete PostgreSQL parser. It targets the step before CI, while an AI coding agent is writing or reviewing the migration, and combines auditing, rewriting, and safe execution in one local toolkit.

| Tool | Best used for | Deterministic rules | Agent rewrite playbook | Auto-rewrite | MCP tools | Runtime |
| --- | --- | --- | --- | --- | --- | --- |
| [Squawk](https://github.com/sbdchd/squawk) | CI/IDE linting, formatting, language server with full `libpg_query` AST | Yes | No built-in agent workflow | No (diagnostics) | No built-in MCP server documented | Single Rust binary |
| [strong_migrations](https://github.com/ankane/strong_migrations) | Rails ActiveRecord migrations | Yes | Ruby migration guidance | No | No | Ruby/Rails gem |
| IndieKit `@indiekitai/pg-safe-migrate` | JS/TS `check` CLI with 15 checks and MCP server | 15 checks | No | No | 3 tools | Node.js |
| `defnotwig/pg-safe-migrate` / `futurekynngh/pg-safe-migrate` | Node.js migration engine: apply/status, advisory locks, drift, 10 rules, GitHub Action | 10 rules | No | No | No | Node.js + DB driver |
| `adamblansett/pg-migration-guard-mcp` | Raw SQL lint, safe rewrites, EXPLAIN analysis, pgvector sizing | 12 rules | No | Yes (MCP rewrite) | 5 tools | Node.js |
| `saimulhasnain-dev/pg-migration-guard` | CLI + MCP server with transaction and PostgreSQL-version flags | 14+ rules | Guidance in findings | No | 2 tools | Node.js |
| **pg-migration-skill** | Agent-time audit + rewrite + optional safe execution | **15 context-aware rules** | **Yes (`SKILL.md` + references + deterministic rewriter)** | **Yes (CLI + MCP)** | **6 tools** | **Python stdlib analyzer/rewriter/finder; `psql` for runner; Node + Python for MCP** |

### Advantages Over Every Alternative

1. **Agent-native first:** a progressive-disclosure Agent Skill plus 6 MCP tools plus a deterministic rewriter, not just a linter or just a runner.
2. **Context-aware rules:** 15 rules, tables created in the same migration are exempted, PG013 recognizes validated-CHECK proofs, explicit or assumed transactions are tracked, and inline suppressions require a written reason.
3. **Mechanical fixes, not just warnings:** the rewriter returns a unified diff, supports `--write`, and refuses to hide PG003/PG006/PG007-PG015 manual work.
4. **Execution parity with a safer runner:** advisory lock, SHA-256 drift detection, per-file transaction policy, dry-run, and a localhost-by-default URL guard (`--allow-remote` required otherwise).
5. **CI-native formats:** GitHub annotations, SARIF 2.1.0, Markdown reports, JSON, `--fail-on` thresholds, config ignores, and a composite GitHub Action.
6. **Framework discovery:** Prisma and Drizzle migration folder detection, built with a merged community PR.
7. **Proof over hype:** 40 deterministic fixtures with an auditable baseline, 24 unit tests, no fabricated LLM benchmark, and zero mandatory API keys.

**Recommended combo:** use `pg-migration-skill` inside your coding agent to generate and rewrite migrations safely, keep Squawk in CI as a full-grammar AST safety net, and use the optional runner for local or staging execution.

---

## Independent Projects and Verify-Before-Install

The canonical repository is **https://github.com/joe-shenouda/pg-migration-skill** (GitHub account `joe-shenouda`).

Several independent, unrelated projects solve similar problems or use similar names in the PostgreSQL migration space, including `futurekynngh/pg-safe-migrate`, `defnotwig/pg-safe-migrate`, `adamblansett/pg-migration-guard-mcp`, `saimulhasnain-dev/pg-migration-guard`, [Squawk](https://github.com/sbdchd/squawk), and [strong_migrations](https://github.com/ankane/strong_migrations). These projects are **independent and unrelated to this repository**: they are not affiliated with, sponsored by, or verified by this project, and mentioning them is not an endorsement. They may have different code, lint rules, licenses, and MCP permissions.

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

The Agent Skill uses only the standard `name` and `description` frontmatter and the `skills/<name>/SKILL.md` layout. The MCP server uses `@modelcontextprotocol/server` v2 and stdio. CI validates the skill, runs 40 fixtures and 24 unit tests, builds the MCP server, and runs an end-to-end stdio smoke test covering all six tools; individual IDE clients are not each tested in this repository.

---

## Security & Trust Model

- **100% local execution:** zero telemetry, zero network calls from skill files, and zero mandatory API keys. CI enforces a zero-network pattern gate over `skills/` on every push and pull request.
- **Read-only analyzer, rewriter, and MCP server:** the analyzer parses SQL text and never connects to a database or executes SQL. The rewriter never writes files unless `--write` is passed and never writes from MCP. The MCP server speaks stdio only, spawns bundled Python scripts with argument arrays (no shell), returns typed structured results, and accepts no database URL.
- **Suppression requires a reason:** inline `ignore-next-line` directives without `reason: ...` do nothing, and CLI/config ignores are explicit and auditable.
- **Guarded database components:** `verify_rollback.sh` and `migrate.py` are opt-in, local-first, and refuse non-local hosts unless `--allow-remote` is passed explicitly. Review migration files before running them; SQL can have side effects beyond the target schema.
- **Canonical-source and lookalike guidance:** [`docs/verify-before-you-install.md`](docs/verify-before-you-install.md) lists what to inspect in this repo or any fork before connecting it locally. See also [`SECURITY.md`](SECURITY.md) for the full policy and threat model.
- **CI-audited:** every push and pull request validates the skill frontmatter and size budget, scans `skills/` for network patterns, runs all 40 fixtures, runs 24 unit tests, builds the MCP server, and executes the stdio smoke test.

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
- [x] 40-fixture eval suite with a reproducible baseline comparison
- [x] MCP v2 stdio server with 6 read-only tools, `outputSchema`, and `structuredContent`
- [x] Composite GitHub Action, SARIF 2.1.0, GitHub annotations, and Markdown reports
- [x] Prisma and Drizzle migration discovery (community PR #4)
- [ ] MySQL / Vitess online DDL support (good first issue)
- [ ] VS Code extension using the same analyzer (good first issue)
- [ ] Optional EXPLAIN plan and index-size analysis via MCP (good first issue)

Want to add a migration rule or fixture? Check [`CONTRIBUTING.md`](CONTRIBUTING.md) and the [good first issues](https://github.com/joe-shenouda/pg-migration-skill/issues?q=is%3Aissue%20state%3Aopen%20label%3A%22good%20first%20issue%22).

## License

MIT. See [LICENSE](LICENSE).
