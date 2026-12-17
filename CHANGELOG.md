# Changelog

All notable changes to this project are documented here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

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
