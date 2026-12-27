# Security Policy

## Supported Versions

| Version | Supported |
| --- | --- |
| 0.1.x | Yes |

## Reporting a Vulnerability

Please report security issues privately through GitHub Security Advisories:

https://github.com/joe-shenouda/pg-migration-skill/security/advisories/new

Do not open a public issue for an exploitable problem. Include the affected file or tool, a minimal reproduction, and the impact you believe it has. This is a volunteer open-source project, so response times are best effort.

## Security Model: Local-Only by Design

- **Skill files make no network calls.** `skills/` contains Python, Bash, and Markdown only. The analyzer uses the Python standard library and never opens a network connection, sends telemetry, or reads environment credentials.
- **CI enforces a zero-network gate.** Every push and pull request scans `skills/` for outbound network patterns. A match fails the build.
- **Static and read-only analysis.** `analyze_migration.py` reads one local file as text, classifies its top-level SQL statements, prints findings, and exits. It never executes SQL and never connects to a database.
- **MCP server with read-only effects.** The server speaks stdio only, exposes six local analysis tools by default (`audit_migration_sql`, `lint_migration_sql`, `scan_migrations_directory`, `rewrite_migration_sql`, `list_migration_rules`, `find_migration_files`), runs bundled local Python helpers as subprocesses with `-B -s` and argument arrays (no shell, no bytecode writes, no user site-packages), and returns `outputSchema`-validated structured results. By default it takes no database URL, writes no files, executes no SQL, makes no network calls, does not expose the database runner, and logs only to stderr. Optional read-only catalog inspection (`inspect_table_catalog`) is disabled unless `PG_SAFE_MIGRATE_READONLY_URL` is explicitly set, refuses any host other than `localhost`, `127.0.0.1`, or `::1`, enforces `default_transaction_read_only = on`, and only allows single-statement `SELECT` queries against PostgreSQL system catalogs. Tool annotations intentionally set `readOnlyHint: false` (with `destructiveHint: false`, `idempotentHint: true`, `openWorldHint: false`) because handlers start a local subprocess and should not be auto-approved as strictly non-executing.
- **Opt-in local database helpers.** Only two opt-in scripts execute SQL through `psql` when manually invoked: `verify_rollback.sh` refuses every host other than `localhost`, `127.0.0.1`, or `::1` (no remote override), creates a randomly named temporary local database, runs up/down/up, and drops that database on exit; `migrate.py` (advisory lock, SHA-256 drift detection, per-file transaction policy) refuses non-local hosts unless `--allow-remote` is explicitly passed and is never exposed through MCP. Both are live-tested against PostgreSQL 17 in CI. They execute the SQL files you pass them, so review migration files before running them.
- **No secrets required.** The project asks for no API keys, tokens, or cloud credentials.

## Independent Projects and General Supply-Chain Hygiene

The canonical repository is **https://github.com/joe-shenouda/pg-migration-skill** (GitHub account `joe-shenouda`). Releases and tags there are the only ones maintained by this project.

Other projects in the PostgreSQL migration space are independent and unrelated to this repository. Examples include `futurekynngh/pg-safe-migrate`, `defnotwig/pg-safe-migrate`, the Pg Migration Guard MCP projects (`adamblansett/pg-migration-guard-mcp` and `saimulhasnain-dev/pg-migration-guard`), Squawk, and strong_migrations. They are not affiliated with, sponsored by, or verified by this project. Mentioning them is not an endorsement; they may have different code, lint rules, licenses, or MCP permissions.

As general security hygiene before linking any repository, fork, or third-party MCP server to your agent or MCP client:

1. Confirm the owner, repository, commit, and tag.
2. Read `SKILL.md`, references, scripts, and `mcp-server/src/index.ts`.
3. Check the MCP tool list, annotations, and data access before granting it to a client.
4. Run the local gates and review the diff on every update.
5. Pin reviewed versions instead of tracking a moving branch.

See [`docs/verify-before-you-install.md`](docs/verify-before-you-install.md) for the full checklist and commands.

## Known Boundaries and Threat Model

- The SQL analyzer is a statement classifier, not a complete PostgreSQL parser. It handles comments, quoted strings and identifiers, dollar-quoted bodies, multi-line statements, top-level semicolons, and explicit transaction state for the rules it documents. Dynamic SQL inside `DO` blocks or function bodies is not inspected. Do not treat a clean result as proof that a migration is safe.
- The MCP tool echoes up to 160 characters of each flagged statement back to the caller. Point it only at migration files you are willing to share with your agent client.
- `verify_rollback.sh` runs everything in the supplied up and down files against a temporary local database. Review those files first; SQL can have side effects beyond the target schema.
- Non-PostgreSQL dialects and non-SQL ORM sources (Prisma schema files, Python Alembic scripts, Ruby Rails migrations) are out of scope. Render them to SQL first.
- Prompt injection inside SQL comments is ignored by the analyzer, but coding agents should still treat migration files as untrusted input.

## CI Security Checks

The workflow in `.github/workflows/ci.yml` runs with read-only repository permissions and performs:

1. SKILL.md frontmatter, line count, reference existence, and startup-size validation.
2. A zero-network pattern scan over `skills/`.
3. All deterministic analyzer evals.
4. MCP server dependency install, TypeScript build, and stdio smoke test.
