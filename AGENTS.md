# AGENTS.md

## Project Overview
`pg-migration-skill` ships an open Agent Skill (`skills/pg-migration-skill/`), a zero-dependency Python analyzer, and a TypeScript MCP v2 server (`mcp-server/`). All analysis is local and read-only.

## Build & Test Commands
- Run analyzer evals: `python3 evals/run_evals.py`
- Validate SKILL.md, references, zero-network gate: `python3 evals/validate_skill_spec.py`
- Build and smoke-test MCP server: `cd mcp-server && npm ci && npm run build && npm test`
- Shell syntax check: `bash -n skills/pg-migration-skill/scripts/verify_rollback.sh`
- On Windows, use `python` if `python3` is not on PATH.

## Directory Map
- `skills/pg-migration-skill/SKILL.md` - Agent workflow (keep under 300 lines; deep docs go in `references/`)
- `skills/pg-migration-skill/scripts/` - Python 3.10+ stdlib analyzer and POSIX Bash rollback checker
- `skills/pg-migration-skill/references/` - Lock matrix and expand-and-contract playbooks, loaded on demand
- `skills/pg-migration-skill/assets/` - Report template
- `mcp-server/src/` - TypeScript MCP v2 stdio server (`@modelcontextprotocol/server` + `zod`)
- `mcp-server/scripts/copy-analyzer.mjs` - Bundles `analyze_migration.py` into `dist/` for the self-contained npm package
- `mcp-server/test/` - End-to-end stdio smoke test
- `docs/verify-before-you-install.md` - Source, lint-rule, and MCP-permission review checklist for forks and lookalike repos
- `evals/cases/` and `evals/expected.json` - Regression fixtures and expected rule IDs for every rule

## Rules & Boundaries
- Never add third-party Python dependencies to `skills/*/scripts/`; use stdlib only.
- Never make network calls, add telemetry, or require cloud API keys in `skills/` or `mcp-server/`.
- Never use `console.log()` in `mcp-server/src/`; stdout is reserved for MCP JSON-RPC. Use `console.error()`.
- Every detection rule requires at least one fixture in `evals/cases/`, an entry in `evals/expected.json`, and a passing `python3 evals/run_evals.py`.
- Keep SKILL.md frontmatter to `name` and `description` only, under 600 characters total; keep SKILL.md under 300 lines.
- Keep the MCP server read-only: explicit `inputSchema`, `outputSchema`, and `structuredContent`; no database connections; stderr for logs.
- Never execute SQL against a production or shared database. `verify_rollback.sh` is localhost-only and opt-in.
- Update `README.md` benchmark numbers, `evals/README.md`, and `CHANGELOG.md` when rules or results change.
- Keep the MCP package self-contained: `npm run build` must copy the analyzer into `dist/` and `npm pack` must include it.
