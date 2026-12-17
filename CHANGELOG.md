# Changelog

All notable changes to this project are documented here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.2.1] - 2026-12-17

### Fixed

- Republished the MCP package so its npm README is the npm-first version and no longer says the package is unpublished.
- Updated the MCP server version string and package metadata to 0.2.1.

### Added

- GitHub Actions trusted-publishing workflow (`.github/workflows/publish-npm.yml`) that publishes future versions with `npm publish --provenance --access public`, using OIDC instead of long-lived npm tokens.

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
