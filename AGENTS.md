# AGENTS.md

## Project Overview
`pg-migration-skill` ships an open Agent Skill (`skills/pg-migration-skill/`), a zero-dependency Python analyzer/rewriter/runner set, and a TypeScript MCP v2 server (`mcp-server/`). All analysis is local and read-only; database-touching scripts are opt-in and local-first.

## Build & Test Commands
- Run analyzer evals (40 fixtures): `python3 evals/run_evals.py`
- Run unit tests: `python3 -m unittest discover -s evals -p "test_*.py" -v`
- Validate SKILL.md, references, zero-network gate: `python3 evals/validate_skill_spec.py`
- Build and smoke-test MCP server: `cd mcp-server && npm ci && npm run build && npm test`
- Shell syntax check: `bash -n skills/pg-migration-skill/scripts/verify_rollback.sh`
- On Windows, use `python` if `python3` is not on PATH.

## Directory Map
- `skills/pg-migration-skill/SKILL.md` - Agent workflow (keep under 300 lines; deep docs go in `references/`)
- `skills/pg-migration-skill/scripts/` - `analyze_migration.py` (15 rules, 5 output formats), `rewrite_migration.py`, `migrate.py`, `find_migrations.py`, `verify_rollback.sh`
- `skills/pg-migration-skill/references/` - Lock matrix and expand-and-contract playbooks, loaded on demand
- `skills/pg-migration-skill/assets/` - Report template
- `mcp-server/src/` - TypeScript MCP v2 stdio server with 6 local analysis tools (read-only effects; handlers run bundled Python helpers as subprocesses) (`@modelcontextprotocol/server` + `zod`)
- `mcp-server/scripts/copy-scripts.mjs` - Bundles all Python helper scripts into `dist/` for the self-contained npm package
- `mcp-server/test/` - End-to-end stdio smoke test covering all six tools
- `action.yml` - Composite GitHub Action
- `evals/cases/` and `evals/expected.json` - Regression fixtures and expected rule IDs for PG001-PG015
- `evals/test_*.py` - Unit tests for analyzer, rewriter, runner, and migration discovery
- `docs/verify-before-you-install.md` - Source, lint-rule, and MCP-permission review checklist

## Rules & Boundaries
- Never add third-party Python dependencies to `skills/*/scripts/`; use stdlib only.
- Never make network calls, add telemetry, or require cloud API keys in `skills/` or `mcp-server/`.
- Never use `console.log()` in `mcp-server/src/`; stdout is reserved for MCP JSON-RPC. Use `console.error()`.
- Every detection rule requires at least one fixture in `evals/cases/`, an entry in `evals/expected.json`, and a passing `python3 evals/run_evals.py`.
- Keep SKILL.md frontmatter to `name` and `description` only, under 600 characters total; keep SKILL.md under 300 lines.
- Keep the MCP server's effects read-only: explicit `inputSchema`, `outputSchema`, and `structuredContent`; handlers may run bundled local Python helpers as subprocesses with `-B -s` (no file, database, or network writes); no database connections; stderr for logs; keep tool annotations accurate (`readOnlyHint: false` while handlers spawn a subprocess).
- Never execute SQL against a production or shared database. `verify_rollback.sh` and `migrate.py` are localhost-only unless `--allow-remote` is explicitly requested by the user.
- Keep the MCP package self-contained: `npm run build` must copy all Python scripts into `dist/` and `npm pack` must include them.
- Update `README.md` benchmark numbers, `evals/README.md`, and `CHANGELOG.md` when rules or results change.
