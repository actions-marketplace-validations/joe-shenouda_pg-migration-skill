# Changelog

All notable changes to this project are documented here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.4.0] - 2026-12-28

### Added

- Opt-in `--dialect mysql` (MySQL / Vitess Online DDL) analysis mode in `analyze_migration.py` (`MY001`–`MY006`) with deterministic eval fixtures under `evals/cases-mysql/` and optional `dialect` parameter on MCP audit/lint/rules tools (`#1`).
- Opt-in local read-only catalog inspection (`inspect_table_catalog` + `mcp-server/src/catalog.ts`) gated strictly on `PG_SAFE_MIGRATE_READONLY_URL` (`localhost`/`127.0.0.1`/`::1` only, catalog-view allowlist, disabled when unset) (`#3`).

### Changed

- Synced `mcp-server/package.json`, `mcp-server/src/index.ts`, and `analyze_migration.py` versions to `0.4.0`.
- Published npm package remains at `0.3.0`; repository and MCP metadata are versioned `0.4.0` for this GitHub release.
- Added the project homepage source at `docs/shenouda-page/index.html`, published at https://www.shenouda.nl/pg-migration-skill/, and pointed the npm package `homepage` field and MCP Registry `server.json` `websiteUrl` there.

### Security

- MCP handlers now run bundled Python helpers with `-B -s` plus `PYTHONDONTWRITEBYTECODE=1` and `PYTHONNOUSERSITE=1`, guaranteeing no bytecode or user-site writes.
- MCP tool annotations now set `readOnlyHint: false` (with `destructiveHint: false`, `idempotentHint: true`, `openWorldHint: false`) because each handler executes a local subprocess and should not be auto-approved as strictly non-executing.
- All six MCP tool descriptions now explicitly disclose bundled local Python subprocess execution and state that no files, SQL, database connections, or network access occur.

## [0.3.3] - 2026-12-19

### Security

- `migrate.py` no longer passes a password embedded in the database URL as a `psql` command-line argument; it strips the password from the conninfo argument and passes it via the `PGPASSWORD` environment variable, with regression tests.

## [0.3.1] - 2026-12-17

CI, verification, and documentation alignment release. The npm package `pg-migration-skill-mcp` remains at `0.3.0`; no npm republish is required for this release.

### Added

- CI job `postgres-integration` running against a live PostgreSQL 17 service: tests `migrate.py` status/up/verify, second-run idempotency, CONCURRENTLY transaction auto-policy, checksum drift refusal, and `verify_rollback.sh` up/down/up.
- CI job `test-composite-action` that invokes the local composite `action.yml` on clean fixtures (expect pass) and a failing fixture (expect fail).

### Changed

- README front page keeps the competitor matrix focused on Squawk, strong_migrations, raw AI agents, and pg-migration-skill; the broader ecosystem matrix moved to `docs/comparison.md`.
- Added an explicit "Read-Only by Default, Opt-In Database Helpers" section to README and clarified SECURITY.md, docs/verify-before-you-install.md, and evals/README.md: only `verify_rollback.sh` (localhost-only) and `migrate.py` (localhost by default, `--allow-remote` required otherwise) execute SQL; all other tools are strictly read-only.

### Fixed

- `migrate.py` now accepts `--db` as an alias for `--database`.
- Fixed the CI rollback step to use the renamed `PG_MIGRATION_SKILL_ADMIN_URL` environment variable.

## [0.3.0] - 2026-12-17

### Added

- Seven new deterministic rules: PG009 DROP TABLE, PG010 TRUNCATE, PG011 full-table UPDATE/DELETE without WHERE, PG012 ADD COLUMN NOT NULL without DEFAULT, PG013 SET NOT NULL without validated-CHECK proof, PG014 blocking REINDEX, and PG015 VACUUM FULL/CLUSTER (15 rules total).
- Context-aware analysis: tables created earlier in the same migration are exempt from later table-level hazards; PG013 recognizes validated CHECK (col IS NOT NULL) proofs; PG007 now covers SERIAL and stored generated columns; PG002 covers PostgreSQL 18 NOT NULL table constraints.
- Multi-path/directory scanning, stdin input, `--fail-on critical|high|warn|never`, `--assume-transaction`, `--ignore`, `--config` JSON, `--list-rules`, and `--version`.
- New output formats: SARIF 2.1.0, GitHub workflow annotations, and Markdown reports alongside JSON and text.
- Inline suppressions with mandatory reasons: `-- pg-migration-skill: ignore-next-line PG001 reason: ...`.
- Deterministic auto-rewriter `rewrite_migration.py` (CONCURRENTLY for indexes, NOT VALID for CHECK/FOREIGN KEY constraints, lock_timeout header) with diff/JSON/text output, opt-in `--write`, and remaining-findings tracking.
- Optional safe migration runner `migrate.py`: PostgreSQL advisory lock, SHA-256 checksum drift detection, `status`/`verify`/`up` commands, `--dry-run`, `--tx auto|always|never`, and localhost-by-default URL guard.
- Prisma and Drizzle migration discovery via `find_migrations.py`, merged from community PR #4 by @emrygt3452-gif.
- Composite GitHub Action at `action.yml` with configurable paths, fail-on, format, ignore, and assume-transaction inputs.
- Expanded MCP server to 6 read-only tools: `audit_migration_sql`, `lint_migration_sql`, `scan_migrations_directory`, `rewrite_migration_sql`, `list_migration_rules`, and `find_migration_files`.
- 15 new fixtures (40 total) and 24 Python unit tests covering analyzer rules, CLI formats, rewriter, runner planning/drift logic, and migration discovery.
- Expanded README with a full competitor feature matrix, advantages list, auto-rewrite and runner documentation, and GitHub Action/CI examples.

### Changed

- Repository, skill, MCP server, and npm package renamed to `pg-migration-skill` / `pg-migration-skill-mcp` (v0.2.0) and now updated to 0.3.0 with refreshed npm README.
- README Option B leads with `npx -y pg-migration-skill-mcp@0.3.0`; local-clone instructions remain in a collapsible block.
- CI now also runs `python3 -m unittest discover -s evals -p "test_*.py"`.
- Benchmark numbers updated: analyzer 40/40 verdicts, 34/34 expected rule detections, 10/10 clean fixtures, 0 extra findings.

## [0.2.0] - 2026-12-17

### Changed

- Renamed the project, GitHub repository, Agent Skill folder and frontmatter name, and MCP server name from `pg-safe-migrate` to **`pg-migration-skill`**. GitHub redirects the old repository URLs.
- Renamed the npm package to `pg-migration-skill-mcp` and bumped it to `0.2.0`. The package remains self-contained with `analyze_migration.py` bundled into `dist/`.
- Renamed environment variables to `PG_MIGRATION_SKILL_PYTHON`, `PG_MIGRATION_SKILL_ADMIN_URL`, and `PG_MIGRATION_SKILL_TEST_DB`, and the temporary database prefix to `pg_migration_skill_verify_`.
- Updated all install commands, badges, links, docs paths, analyzer paths, tests, and repository metadata for the new name.
- Regenerated `docs/assets/demo.gif` and `docs/assets/social-preview.png` with the new brand and the updated 77-token startup footprint.
- Reworded third-party project references to state explicitly that those projects are independent and unrelated, not affiliated with, sponsored by, or verified by this project.
- Published `pg-migration-skill-mcp@0.2.0` on npm and updated both READMEs so Option B leads with the `npx -y pg-migration-skill-mcp@0.2.0` configuration, with local-clone instructions in a collapsible fallback.
- Added the npm registry page link and pinned package version to the README and package README.

## [0.1.1] - 2026-12-17

### Added

- "What a Catch & Rewrite Looks Like" section with a concrete unsafe migration, the three rules it triggers (PG001, PG002, PG005), and a verified zero-finding rewrite.
- "How This Compares to Squawk and strong_migrations" section with a recommended combined workflow.
- "Option C" zero-agent 5-second analyzer test in the README.
- Supply-chain verification guide at `docs/verify-before-you-install.md`, plus SECURITY.md guidance on lookalike repositories, forks, and MCP permission review.
- PostgreSQL 14-18 precision notes covering constant versus volatile defaults, binary-coercible type changes, constraint lock differences, and PostgreSQL 18 `NOT NULL ... NOT VALID`.
- Self-contained npm packaging for the MCP server: the analyzer is bundled into `dist/`, a package README and LICENSE are included, and `npm pack` is tested.

### Changed

- PG002 findings now report the accurate lock level per constraint type (ACCESS EXCLUSIVE for CHECK, SHARE ROW EXCLUSIVE for FOREIGN KEY, ACCESS EXCLUSIVE for index-building constraints).
- PG003 remediation now distinguishes binary-coercible widenings from true table rewrites and still requires rewrite review.
- PG007 documentation now states explicitly that constant and other non-volatile defaults are metadata-only on PostgreSQL 11+ and are not flagged.
- README Option A moves the `skills` CLI Node requirement into a note; Option B explains the npm package status accurately.
- Repository Layout is now collapsed inside a `details` block to shorten the README on mobile.
- Added `postgres`, `codex`, and `agents-md` repository topics alongside the existing launch topics.

## [0.1.0] - 2026-12-17

### Added

- Open Agent Skill at `skills/pg-safe-migrate/SKILL.md` with a four-step audit, rewrite, and verification workflow.
- Zero-dependency Python analyzer `scripts/analyze_migration.py` with rules PG001 through PG008 for blocking indexes, constraints, column type changes, lock timeouts, concurrent indexes inside transactions, volatile defaults, and breaking drops or renames.
- References for PostgreSQL lock behavior and expand-and-contract zero-downtime patterns, plus a migration report template.
- Opt-in local rollback verifier `scripts/verify_rollback.sh` that runs `up -> down -> up` on an ephemeral localhost database and cleans it up.
- MCP v2 stdio server in `mcp-server/` exposing `audit_migration_sql` with explicit `inputSchema`, `outputSchema`, and `structuredContent`.
- 25 deterministic SQL fixtures, expected results manifest, eval runner with a documented naive baseline comparison, and a SKILL.md/security validator.
- GitHub Actions CI workflow that validates the skill, enforces the zero-network gate, runs evals, builds the MCP server, and runs its stdio smoke test.
- Demo GIF, social preview image, contributor docs, issue templates, and security policy.
